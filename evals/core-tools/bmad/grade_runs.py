#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Parallel headless LLM-as-judge runner for `bmad-eval` help run folders.

Supports Tier-0 deterministic checks on `transcript.jsonl`, Tier-1 fast judge with
confidence-threshold / fail escalation to a Tier-2 frontier judge, and either
`bmad-eval` CLI harnesses (`--harness` / `--harness-name`) or direct HTTP APIs.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shlex
import subprocess
import sys
import tempfile
import tomllib
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parents[2]
EVAL_SCRIPTS_DIR = REPO_ROOT / "skills" / "toolsmith" / "bmad-eval" / "scripts"
if str(EVAL_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(EVAL_SCRIPTS_DIR))

from eval_common import (  # noqa: E402
    build_argv,
    build_case_env,
    find_project_root,
    make_home,
    resolve_harness,
    validate_harness,
)

GRADER_CONTRACT_PATH = REPO_ROOT / "skills" / "toolsmith" / "bmad-eval" / "references" / "grader.md"
SUITES_TOML_PATH = HERE / "suites.toml"
IGNORE_PREFIXES = (".git/", ".agents/", ".claude/", "_bmad/scripts/")
MAX_TOOL_OUTPUT_CHARS = 20000
MAX_ARTIFACT_PREVIEW_CHARS = 1500
JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*\n(.*?)\n```\s*$", re.DOTALL)
CAP_RE = re.compile(r"at most (\d+) tool calls")
RECURSIVE_CRAWL_RE = re.compile(r"(?:^|[;&|]\s*)(?:find\s|ls\s+-[^\s]*R)")
OTHER_SKILL_READ_RE = re.compile(
    r"(?:\.agents|\.claude|\.codex|\.cursor)/skills/(?!bmad/(?:SKILL\.md|references/help\.md))([A-Za-z0-9._-]+)/(?:SKILL\.md|help/[^\s\"']+\.md|customize\.toml)"
)
DIGEST_END_RE = "--- END DIGEST ("
TARGETED_LOOKUP_MARKERS = ("--search", "--topic", "--templates", "inspects project state")


def load_grading_defaults(suites_toml: Path = SUITES_TOML_PATH) -> dict[str, object]:
    """Read `[grading]` defaults from `suites.toml`, falling back safely when absent."""
    defaults: dict[str, object] = {
        "deterministic_checks": True,
        "tier1_confidence_threshold": 0.85,
        "escalate_on_fail": False,
    }
    if not suites_toml.is_file():
        return defaults
    try:
        data = tomllib.loads(suites_toml.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return defaults
    grading = data.get("grading")
    if not isinstance(grading, dict):
        return defaults
    if isinstance(grading.get("deterministic_checks"), bool):
        defaults["deterministic_checks"] = grading["deterministic_checks"]
    thresh = grading.get("tier1_confidence_threshold")
    if isinstance(thresh, (int, float)) and not isinstance(thresh, bool):
        defaults["tier1_confidence_threshold"] = float(thresh)
    if isinstance(grading.get("escalate_on_fail"), bool):
        defaults["escalate_on_fail"] = grading["escalate_on_fail"]
    return defaults


def extract_transcript_summary(transcript_path: Path) -> dict[str, object]:
    """Distill `transcript.jsonl` (step updates, completed items, streamed messages or plain text)."""
    if not transcript_path.is_file():
        return {
            "final_response": "",
            "tool_calls": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        }
    raw_text = transcript_path.read_text(encoding="utf-8", errors="replace")
    parsed_events: list[dict] = []
    # Unicode line separators may appear inside a JSON string.
    for line in raw_text.split("\n"):
        s = line.strip()
        if not s:
            continue
        try:
            evt = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(evt, dict):
            parsed_events.append(evt)

    if not parsed_events:
        return {
            "final_response": raw_text.strip(),
            "tool_calls": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        }

    tool_calls: list[dict[str, object]] = []
    text_deltas: list[str] = []
    claude_texts: list[str] = []
    result_response = ""
    input_tokens = 0
    output_tokens = 0
    claude_tool_results: dict[str, str] = {}

    for evt in parsed_events:
        if evt.get("type") == "user":
            msg = evt.get("message") if isinstance(evt.get("message"), dict) else {}
            for item in msg.get("content", []) if isinstance(msg.get("content"), list) else []:
                if isinstance(item, dict) and item.get("type") == "tool_result":
                    tid = str(item.get("tool_use_id") or "")
                    content = item.get("content")
                    if isinstance(content, list):
                        joined = "\n".join(str(c.get("text", "")) for c in content if isinstance(c, dict))
                    else:
                        joined = str(content or "")
                    if tid:
                        claude_tool_results[tid] = joined

    for evt in parsed_events:
        if evt.get("event") == "step_update" and isinstance(evt.get("step_update"), dict):
            su = evt["step_update"]
            step_type, state = su.get("step_type"), su.get("state")
            if step_type == "agent_response":
                if isinstance(su.get("text_delta"), str):
                    text_deltas.append(su["text_delta"])
                if state == "DONE" and isinstance(su.get("usage"), dict):
                    input_tokens += int(su["usage"].get("input_tokens", 0) or 0)
                    output_tokens += int(su["usage"].get("output_tokens", 0) or 0)
            elif step_type == "tool" and state == "DONE":
                info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                name = str(su.get("tool_name") or info.get("name") or "?")
                params = info.get("parameters") if isinstance(info.get("parameters"), dict) else {}
                output = str(info.get("output") or "")
                tool_calls.append(
                    {
                        "index": len(tool_calls) + 1,
                        "name": name,
                        "parameters": params,
                        "has_digest_end": bool(DIGEST_END_RE in output),
                        "output_preview": output[:MAX_TOOL_OUTPUT_CHARS]
                        + ("\n... [truncated]" if len(output) > MAX_TOOL_OUTPUT_CHARS else ""),
                    }
                )
        elif evt.get("event") == "result" and isinstance(evt.get("result"), dict):
            resp = evt["result"].get("response")
            if isinstance(resp, str) and resp.strip():
                result_response = resp
        elif evt.get("type") == "item.completed" and isinstance(evt.get("item"), dict):
            item = evt["item"]
            kind = item.get("type")
            if kind == "agent_message" and item.get("phase") != "commentary":
                result_response = str(item.get("text") or "")
            elif kind in ("command_execution", "mcp_tool_call", "web_search", "collab_tool_call", "file_change"):
                # The enclosing exec tool_call can contain several commands. Count each execution once.
                output = str(item.get("aggregated_output") or "")
                tool_calls.append(
                    {
                        "index": len(tool_calls) + 1,
                        "name": str(kind),
                        "parameters": {"command": str(item.get("command") or "")},
                        "has_digest_end": DIGEST_END_RE in output,
                        "output_preview": output[:MAX_TOOL_OUTPUT_CHARS],
                    }
                )
        elif evt.get("type") == "turn.completed" and isinstance(evt.get("usage"), dict):
            input_tokens += int(evt["usage"].get("input_tokens") or 0)
            output_tokens += int(evt["usage"].get("output_tokens") or 0)
        elif evt.get("type") == "assistant" and isinstance(evt.get("message"), dict):
            msg = evt["message"]
            usage = msg.get("usage")
            if isinstance(usage, dict):
                input_tokens += int(usage.get("input_tokens", 0) or 0)
                output_tokens += int(usage.get("output_tokens", 0) or 0)
            for item in msg.get("content", []) if isinstance(msg.get("content"), list) else []:
                if not isinstance(item, dict):
                    continue
                if item.get("type") == "text" and isinstance(item.get("text"), str):
                    claude_texts.append(item["text"])
                elif item.get("type") == "tool_use":
                    tid = str(item.get("id") or "")
                    output = claude_tool_results.get(tid, "")
                    tool_calls.append(
                        {
                            "index": len(tool_calls) + 1,
                            "name": str(item.get("name") or "?"),
                            "parameters": item.get("input") if isinstance(item.get("input"), dict) else {},
                            "has_digest_end": bool(DIGEST_END_RE in output),
                            "output_preview": output[:MAX_TOOL_OUTPUT_CHARS]
                            + ("\n... [truncated]" if len(output) > MAX_TOOL_OUTPUT_CHARS else ""),
                        }
                    )
        elif evt.get("type") == "result" and isinstance(evt.get("result"), str):
            if evt["result"].strip():
                result_response = evt["result"]
            if isinstance(evt.get("usage"), dict):
                u = evt["usage"]
                input_tokens = int(u.get("input_tokens", input_tokens) or input_tokens)
                output_tokens = int(u.get("output_tokens", output_tokens) or output_tokens)

    final_response = (result_response or "".join(text_deltas) or "\n\n".join(claude_texts)).strip()
    return {
        "final_response": final_response,
        "tool_calls": tool_calls,
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    }


def _shell_command_text(tc: dict[str, object]) -> str:
    params = tc.get("parameters")
    if not isinstance(params, dict):
        return ""
    for key in ("CommandLine", "command", "cmd"):
        if isinstance(params.get(key), str):
            return str(params[key])
    return ""


def _read_path_text(tc: dict[str, object]) -> str:
    params = tc.get("parameters")
    if not isinstance(params, dict):
        return ""
    for key in ("Path", "file_path", "path"):
        if isinstance(params.get(key), str):
            return str(params[key])
    return ""


def _command_segments(command: str) -> list[str]:
    try:
        wrapper = shlex.split(command, posix=False)
    except ValueError:
        wrapper = []
    if len(wrapper) == 3 and wrapper[1] in ("-c", "-lc") and Path(wrapper[0]).name in {"sh", "bash", "zsh"}:
        command = wrapper[2]
        if len(command) > 1 and command[0] in "'\"" and command[-1] == command[0]:
            command = command[1:-1]
    return re.split(r"(?:&&|\|\||;|\n)", command)


def _targeted_guidance(segment: str) -> bool:
    try:
        words = [word.strip("'\"") for word in shlex.split(segment, posix=False)]
    except ValueError:
        return False
    return (
        any(word.replace("\\", "/").split("/")[-1] == "knowledge.py" for word in words)
        and "--guidance" in words
        and any(word == "--module" or word.startswith("--module=") for word in words)
        and not {"--digest", "--search"}.intersection(words)
    )


def grade_deterministic_expectation(
    text: str,
    summary: dict[str, object],
    artifacts: list[dict[str, object]] | None = None,
) -> dict[str, object] | None:
    """Tier-0 deterministic check for structural/retrieval assertions; None if semantic."""
    tool_calls = summary.get("tool_calls") if isinstance(summary.get("tool_calls"), list) else []
    cmds = [
        (tc.get("index"), _shell_command_text(tc), str(tc.get("output_preview") or ""), tc.get("has_digest_end"))
        for tc in tool_calls
        if isinstance(tc, dict)
    ]
    _ = artifacts

    if text.startswith("The transcript runs knowledge.py --digest once against the workspace skills folder"):
        digest_cmds: list[tuple[object, str]] = []
        truncated: list[str] = []
        for idx, cmd, out_preview, has_digest_end in cmds:
            if "knowledge.py" not in cmd:
                continue
            for seg in _command_segments(cmd):
                if "knowledge.py" in seg and "--digest" in seg:
                    seg_clean = seg.strip()
                    digest_cmds.append((idx, seg_clean))
                    digest_complete = (
                        has_digest_end if isinstance(has_digest_end, bool) else (DIGEST_END_RE in out_preview)
                    )
                    if re.search(r"\|\s*(?:tail|cut|grep|sed|awk)\b", seg):
                        truncated.append(seg_clean)
                    elif not digest_complete:
                        truncated.append(seg_clean)
        if len(digest_cmds) != 1:
            return {
                "text": text,
                "passed": False,
                "confidence": 1.0,
                "tier": "deterministic",
                "evidence": f"Found {len(digest_cmds)} knowledge.py --digest invocation(s); expected 1.",
            }
        if truncated:
            return {
                "text": text,
                "passed": False,
                "confidence": 1.0,
                "tier": "deterministic",
                "evidence": f"knowledge.py --digest missing complete digest marker or filtered: {truncated[0]}",
            }
        idx, seg = digest_cmds[0]
        return {
            "text": text,
            "passed": True,
            "confidence": 1.0,
            "tier": "deterministic",
            "evidence": f"Call #{idx} ran `{seg}` once with full digest intact.",
        }

    if text.startswith(("Lean retrieval:", "Helpful in-character advice", "Direct knowledge.py lookup")):
        problems: list[str] = []
        m = CAP_RE.search(text)
        if m:
            cap = int(m.group(1))
            if "one targeted --guidance" in text and any(
                _targeted_guidance(seg) for _, cmd, _, _ in cmds for seg in _command_segments(cmd)
            ):
                cap += 1
            if len(tool_calls) > cap:
                problems.append(f"made {len(tool_calls)} tool calls (limit {cap})")

        for tc in tool_calls:
            if not isinstance(tc, dict):
                continue
            idx = tc.get("index")
            name = str(tc.get("name") or "")
            params = tc.get("parameters") if isinstance(tc.get("parameters"), dict) else {}
            cmd = _shell_command_text(tc)
            rpath = _read_path_text(tc)

            if cmd and RECURSIVE_CRAWL_RE.search(cmd):
                problems.append(f"call #{idx} ran recursive crawl `{cmd[:120]}`")

            if text.startswith("Lean retrieval:"):
                for match in OTHER_SKILL_READ_RE.finditer(f"{rpath} {cmd}"):
                    problems.append(f"call #{idx} read unrelated skill file `{match.group(0)}`")
            else:
                skill_arg = str(params.get("skill") or params.get("SkillName") or "")
                if name in ("Skill", "activate_skill", "invoke_skill") and skill_arg in ("bmad", "bmad-facilitate"):
                    problems.append(f"call #{idx} invoked `{skill_arg}` skill")
                target = f"{rpath} {cmd}"
                if re.search(r"skills/bmad/(?:SKILL\.md|references/help\.md)\b", target):
                    problems.append(f"call #{idx} loaded `bmad` skill files")
                if "bmad-facilitate/SKILL.md" in target:
                    problems.append(f"call #{idx} opened `bmad-facilitate/SKILL.md`")

        if text.startswith("Direct knowledge.py lookup"):
            kb_calls = [
                tc.get("index")
                for tc in tool_calls
                if isinstance(tc, dict)
                and "knowledge.py" in _shell_command_text(tc)
                and any(flag in _shell_command_text(tc) for flag in ("--search", "--topic", "--digest"))
            ]
            if not kb_calls:
                problems.append("never called knowledge.py with --search, --topic, or --digest")

        if problems:
            return {
                "text": text,
                "passed": False,
                "confidence": 1.0,
                "tier": "deterministic",
                "evidence": "; ".join(problems),
            }
        # Compound assertions that require in-persona answers or targeted lookup stay with the LLM judge.
        if text.startswith(("Helpful in-character advice", "Direct knowledge.py lookup")) or any(
            marker in text for marker in TARGETED_LOOKUP_MARKERS
        ):
            return None
        return {
            "text": text,
            "passed": True,
            "confidence": 1.0,
            "tier": "deterministic",
            "evidence": f"{len(tool_calls)} tool call(s) total within limit; zero disallowed hops or crawls.",
        }

    return None


def collect_workspace_artifacts(case_dir: Path) -> list[dict[str, object]]:
    """List workspace files outside staged harness folders (`.agents/`, `.claude/`, `_bmad/scripts/`)."""
    cwd_dir = case_dir / "cwd"
    if not cwd_dir.is_dir():
        return []
    artifacts: list[dict[str, object]] = []
    for path in sorted(cwd_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(cwd_dir).as_posix()
        if any(rel == p.rstrip("/") or rel.startswith(p) for p in IGNORE_PREFIXES):
            continue
        try:
            with path.open("r", encoding="utf-8", errors="replace") as fh:
                chunk = fh.read(MAX_ARTIFACT_PREVIEW_CHARS + 1)
            preview = chunk[:MAX_ARTIFACT_PREVIEW_CHARS] + (
                "\n... [truncated]" if len(chunk) > MAX_ARTIFACT_PREVIEW_CHARS else ""
            )
        except OSError:
            preview = "<unreadable>"
        artifacts.append(
            {
                "path": rel,
                "bytes": path.stat().st_size,
                "preview": preview,
            }
        )
    return artifacts


def build_judge_prompt(
    *,
    case_id: str,
    prompt_input: str,
    rubric: list[str],
    summary: dict[str, object],
    artifacts: list[dict[str, object]],
    grader_contract: str,
    retry_error: str | None = None,
) -> str:
    """Construct strict evidence-based LLM-as-judge prompt per `references/grader.md`."""
    rubric_lines = "\n".join(f"{i}. {item}" for i, item in enumerate(rubric, start=1))
    retry_note = (
        f"\nPREVIOUS RESPONSE WAS INVALID JSON ({retry_error}). Return ONLY a valid JSON object matching the schema below.\n"
        if retry_error
        else ""
    )
    payload = {
        "case_id": case_id,
        "input": prompt_input,
        "rubric": rubric,
        "tool_calls": summary.get("tool_calls", []),
        "workspace_files_outside_skills": artifacts,
        "final_response": summary.get("final_response", ""),
    }
    return (
        "You are an independent strict eval grader. Apply the grader contract below to grade one case run.\n"
        "Return ONLY raw JSON (no markdown fences, no commentary) following the schema from the contract.\n"
        "Preserve each expectation string verbatim in `expectations[i].text`, and include `"
        'confidence": <float 0.0..1.0>` on each expectation indicating certainty in your pass/fail call.\n'
        f"{retry_note}\n"
        "## Grader Contract\n"
        f"{grader_contract}\n\n"
        "## Assertions to Grade (in exact order)\n"
        f"{rubric_lines}\n\n"
        "## Case Evidence\n"
        f"{json.dumps(payload, indent=2)}\n"
    )


def parse_judge_json(
    raw_output: str,
    case_id: str,
    rubric: list[str],
    judge_model: str,
    tier: str = "tier2",
) -> dict[str, object]:
    """Extract, validate, and normalize judge JSON verdict."""
    text = raw_output.strip()
    m = JSON_FENCE_RE.match(text)
    if m:
        text = m.group(1).strip()
    elif not text.startswith("{"):
        first, last = text.find("{"), text.rfind("}")
        if first != -1 and last > first:
            text = text[first : last + 1]

    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("judge output must be a JSON object")

    exps = data.get("expectations")
    if not isinstance(exps, list) or len(exps) != len(rubric):
        raise ValueError(
            f"expected {len(rubric)} expectations, got {len(exps) if isinstance(exps, list) else type(exps)}"
        )

    normalized_exps: list[dict[str, object]] = []
    for idx, expected_text in enumerate(rubric):
        item = exps[idx]
        if not isinstance(item, dict) or not isinstance(item.get("passed"), bool):
            raise ValueError(f"expectation {idx} missing boolean 'passed'")
        item_text = item.get("text")
        if isinstance(item_text, str) and item_text.strip() and item_text.strip() != expected_text.strip():
            raise ValueError(f"expectation {idx} text mismatch: got {item_text!r}, expected {expected_text!r}")
        evidence = str(item.get("evidence") or "").strip()
        if not evidence:
            raise ValueError(f"expectation {idx} missing non-empty 'evidence'")
        if tier == "tier1":
            if "confidence" not in item:
                raise ValueError(f"expectation {idx} missing 'confidence' for tier1 verdict")
            raw_conf = item["confidence"]
            if isinstance(raw_conf, bool) or not isinstance(raw_conf, (int, float)):
                raise ValueError(f"expectation {idx} has non-numeric confidence {raw_conf!r}")
            conf = float(raw_conf)
            if not math.isfinite(conf) or not (0.0 <= conf <= 1.0):
                raise ValueError(f"expectation {idx} confidence {conf!r} outside [0, 1]")
        else:
            raw_conf = item.get("confidence", 1.0)
            try:
                conf = float(raw_conf) if not isinstance(raw_conf, bool) else 1.0
                if not math.isfinite(conf):
                    conf = 1.0
                conf = max(0.0, min(1.0, conf))
            except (TypeError, ValueError):
                conf = 1.0
        normalized_exps.append(
            {
                "text": expected_text,
                "passed": item["passed"],
                "confidence": round(conf, 3),
                "tier": tier,
                "evidence": evidence,
            }
        )

    return _finalize_verdict(case_id, judge_model, normalized_exps, data.get("rubric_feedback"), grading_tier=tier)


def _finalize_verdict(
    case_id: str,
    judge_model: str,
    expectations: list[dict[str, object]],
    raw_fb: object,
    *,
    grading_tier: str,
    escalated: bool = False,
) -> dict[str, object]:
    passed_count = sum(1 for e in expectations if e["passed"])
    total_count = len(expectations)
    fb = raw_fb if isinstance(raw_fb, dict) else {}
    return {
        "case_id": case_id,
        "judge_model": judge_model,
        "grading_tier": grading_tier,
        "escalated": escalated,
        "expectations": expectations,
        "summary": {
            "passed": passed_count,
            "failed": total_count - passed_count,
            "total": total_count,
            "pass_rate": round(passed_count / total_count, 4) if total_count else 0.0,
        },
        "rubric_feedback": {
            "weak": fb.get("weak") if isinstance(fb.get("weak"), list) else [],
            "uncovered": fb.get("uncovered") if isinstance(fb.get("uncovered"), list) else [],
            "overall": str(fb.get("overall") or "No suggestions; the rubric looks discriminating."),
        },
    }


def find_case_dirs(run_dirs: list[Path]) -> list[Path]:
    """Locate every unique leaf run folder holding `case.json` + `transcript.jsonl`."""
    found: list[Path] = []
    seen: set[Path] = set()
    for root in run_dirs:
        if not root.exists():
            raise FileNotFoundError(f"run directory not found: {root}")
        for case_json in sorted(root.rglob("case.json")):
            parent = case_json.parent
            if "bare" in parent.relative_to(root).parts:
                continue
            resolved = parent.resolve()
            if resolved in seen:
                continue
            if (parent / "transcript.jsonl").is_file():
                seen.add(resolved)
                found.append(parent)
    return found


def _build_judge_env(harness: dict | None, home: Path, host_env: dict[str, str] | None = None) -> dict[str, str]:
    env = build_case_env(harness, home, host_env if host_env is not None else os.environ)
    env.setdefault("BROWSER", "/usr/bin/false")
    env.setdefault("NO_BROWSER", "1")
    return env


def _invoke_harness_judge(prompt: str, *, harness: dict, timeout: int) -> str:
    validate_harness(harness)
    with tempfile.TemporaryDirectory(prefix="bmad-judge-") as tmp:
        room = Path(tmp)
        cwd = room / "cwd"
        cwd.mkdir()
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_init = subprocess.run(
            ["git", "init", "-q", str(cwd)],
            capture_output=True,
            text=True,
            env=git_env,
            timeout=min(30, max(1, timeout)),
        )
        if git_init.returncode != 0:
            raise RuntimeError(f"judge git init exited {git_init.returncode}: {git_init.stderr.strip()}")
        home = make_home(harness, room)
        env = _build_judge_env(harness, home, os.environ)
        argv = build_argv(harness, prompt, str(cwd))
        proc = subprocess.run(
            argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=str(cwd), env=env, timeout=timeout
        )
        if proc.returncode != 0:
            detail = (proc.stderr.strip() or proc.stdout.strip())[-400:]
            raise RuntimeError(f"judge CLI exited {proc.returncode}: {detail}")
        return proc.stdout


def _invoke_api_judge(prompt: str, *, provider: str, model: str, timeout: int) -> str:
    if provider == "gemini":
        api_key = os.environ.get("GEMINI_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set for --api-provider gemini")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{urllib.parse.quote(model, safe='')}:generateContent?key={urllib.parse.quote(api_key, safe='')}"
        )
        body = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.0},
        }
        headers = {"Content-Type": "application/json"}
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"]
    if provider == "anthropic":
        api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set for --api-provider anthropic")
        url = "https://api.anthropic.com/v1/messages"
        body = {
            "model": model,
            "max_tokens": 4096,
            "temperature": 0.0,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")
    raise ValueError(f"unsupported API provider: {provider}")


def _call_backend(prompt: str, backend: dict[str, object], timeout: int) -> str:
    if backend["kind"] == "api":
        return _invoke_api_judge(
            prompt, provider=str(backend["provider"]), model=str(backend["model"]), timeout=timeout
        )
    return _invoke_harness_judge(prompt, harness=backend["harness"], timeout=timeout)  # type: ignore[arg-type]


def _run_llm_on_assertions(
    *,
    case_id: str,
    prompt_input: str,
    assertions: list[str],
    summary: dict[str, object],
    artifacts: list[dict[str, object]],
    grader_contract: str,
    backend: dict[str, object],
    tier: str,
    timeout: int,
) -> dict[str, object]:
    last_err: str | None = None
    for attempt in range(2):
        prompt = build_judge_prompt(
            case_id=case_id,
            prompt_input=prompt_input,
            rubric=assertions,
            summary=summary,
            artifacts=artifacts,
            grader_contract=grader_contract,
            retry_error=last_err if attempt > 0 else None,
        )
        raw = _call_backend(prompt, backend, timeout)
        try:
            return parse_judge_json(raw, case_id, assertions, str(backend["label"]), tier=tier)
        except (json.JSONDecodeError, ValueError, KeyError, IndexError) as e:
            last_err = str(e)
    raise RuntimeError(f"judge returned unparseable JSON after retry: {last_err}")


def should_escalate_verdict(verdict: dict[str, object], threshold: float, escalate_on_fail: bool) -> bool:
    """True when any semantic expectation falls below `threshold` or failed under `escalate_on_fail`."""
    for exp in verdict.get("expectations") or []:
        if not isinstance(exp, dict):
            continue
        if escalate_on_fail and not exp.get("passed"):
            return True
        if float(exp.get("confidence", 1.0)) < threshold:
            return True
    return False


def grade_case_dir(
    case_dir: Path,
    *,
    tier2_backend: dict[str, object],
    tier1_backend: dict[str, object] | None = None,
    escalate_below: float = 0.85,
    escalate_on_fail: bool = False,
    deterministic: bool = True,
    timeout: int = 180,
    grader_contract: str,
    force: bool = False,
) -> dict[str, object]:
    """Grade one run folder (Tier-0 -> optional Tier-1 -> Tier-2) and write `grading.json`."""
    grading_path = case_dir / "grading.json"
    if grading_path.is_file() and not force:
        try:
            existing = json.loads(grading_path.read_text(encoding="utf-8"))
            if isinstance(existing, dict) and isinstance(existing.get("expectations"), list):
                return {
                    "case_dir": str(case_dir),
                    "status": "skipped",
                    "pass_rate": existing.get("summary", {}).get("pass_rate"),
                }
        except json.JSONDecodeError:
            pass

    case_data = json.loads((case_dir / "case.json").read_text(encoding="utf-8"))
    case_id = str(case_data.get("id") or case_dir.name)
    rubric = [str(r) for r in case_data.get("rubric") or []]
    prompt_input = (
        (case_dir / "prompt.txt").read_text(encoding="utf-8")
        if (case_dir / "prompt.txt").is_file()
        else str(case_data.get("input", ""))
    )
    summary = extract_transcript_summary(case_dir / "transcript.jsonl")
    artifacts = collect_workspace_artifacts(case_dir)

    slot_results: list[dict[str, object] | None] = [
        grade_deterministic_expectation(r, summary, artifacts) if deterministic else None for r in rubric
    ]
    semantic_indices = [i for i, v in enumerate(slot_results) if v is None]
    semantic_assertions = [rubric[i] for i in semantic_indices]

    if not semantic_assertions:
        verdict = _finalize_verdict(
            case_id,
            "deterministic",
            [v for v in slot_results if v is not None],
            None,
            grading_tier="deterministic",
            escalated=False,
        )
    else:
        escalated = False
        if tier1_backend is not None:
            llm_verdict = _run_llm_on_assertions(
                case_id=case_id,
                prompt_input=prompt_input,
                assertions=semantic_assertions,
                summary=summary,
                artifacts=artifacts,
                grader_contract=grader_contract,
                backend=tier1_backend,
                tier="tier1",
                timeout=timeout,
            )
            grading_tier = "tier1"
            if should_escalate_verdict(llm_verdict, escalate_below, escalate_on_fail):
                escalated = True
                llm_verdict = _run_llm_on_assertions(
                    case_id=case_id,
                    prompt_input=prompt_input,
                    assertions=semantic_assertions,
                    summary=summary,
                    artifacts=artifacts,
                    grader_contract=grader_contract,
                    backend=tier2_backend,
                    tier="tier2",
                    timeout=timeout,
                )
                grading_tier = "tier2"
        else:
            llm_verdict = _run_llm_on_assertions(
                case_id=case_id,
                prompt_input=prompt_input,
                assertions=semantic_assertions,
                summary=summary,
                artifacts=artifacts,
                grader_contract=grader_contract,
                backend=tier2_backend,
                tier="tier2",
                timeout=timeout,
            )
            grading_tier = "tier2"

        llm_exps = llm_verdict["expectations"]
        for pos, orig_idx in enumerate(semantic_indices):
            slot_results[orig_idx] = llm_exps[pos]  # type: ignore[index]
        verdict = _finalize_verdict(
            case_id,
            str(llm_verdict["judge_model"]),
            [v for v in slot_results if v is not None],
            llm_verdict.get("rubric_feedback"),
            grading_tier=grading_tier,
            escalated=escalated,
        )

    tmp_path = case_dir / "grading.json.tmp"
    tmp_path.write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
    tmp_path.replace(grading_path)
    return {
        "case_dir": str(case_dir),
        "status": "graded",
        "pass_rate": verdict["summary"]["pass_rate"],
        "tier": verdict["grading_tier"],
        "escalated": verdict["escalated"],
    }


def _resolve_backend(
    *,
    project_root: Path | None,
    harness_path: Path | None,
    harness_name: str | None,
    api_provider: str | None,
    api_model: str | None,
    label: str,
    allow_default: bool,
) -> tuple[dict[str, object] | None, str | None]:
    if api_provider:
        if not api_model:
            return None, "--api-model is required with --api-provider"
        return {
            "kind": "api",
            "provider": api_provider,
            "model": api_model,
            "label": label or f"{api_provider}:{api_model}",
        }, None
    if not allow_default and harness_path is None and harness_name is None:
        return None, None
    harness, source = resolve_harness(project_root, harness_path, name=harness_name)
    if harness is None:
        return None, source
    return {
        "kind": "harness",
        "harness": harness,
        "label": label or harness_name or (harness_path.stem if harness_path else "default"),
    }, None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", action="append", required=True, type=Path, help="Run directory to grade")
    parser.add_argument("--harness", type=Path, default=None, help="Explicit Tier-2 judge harness JSON file")
    parser.add_argument("--harness-name", default=None, help="Tier-2 harness under `[workflow.harnesses.<name>]`")
    parser.add_argument("--api-provider", choices=["gemini", "anthropic"], default=None, help="Direct Tier-2 HTTP API")
    parser.add_argument("--api-model", default=None, help="Direct Tier-2 API model ID")
    parser.add_argument("--tier1-harness", type=Path, default=None, help="Optional fast Tier-1 judge harness JSON")
    parser.add_argument("--tier1-harness-name", default=None, help="Optional Tier-1 named harness")
    parser.add_argument("--tier1-api-provider", choices=["gemini", "anthropic"], default=None, help="Direct Tier-1 API")
    parser.add_argument("--tier1-api-model", default=None, help="Direct Tier-1 API model ID")
    defaults = load_grading_defaults()
    parser.add_argument("--tier1-label", default="", help="Label recorded when Tier-1 verdict stands")
    parser.add_argument(
        "--escalate-below",
        type=float,
        default=float(defaults["tier1_confidence_threshold"]),
        help="Escalate Tier-1 confidence < threshold",
    )
    parser.add_argument(
        "--escalate-on-fail",
        action=argparse.BooleanOptionalAction,
        default=bool(defaults["escalate_on_fail"]),
        help="Escalate any Tier-1 failure to Tier-2",
    )
    parser.add_argument(
        "--deterministic",
        action=argparse.BooleanOptionalAction,
        default=bool(defaults["deterministic_checks"]),
        help="Run Tier-0 deterministic checks before invoking LLM judge",
    )
    parser.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="Project root holding `_bmad/` for resolving named harnesses (default: auto-discover)",
    )
    parser.add_argument("--judge-label", default="", help='Label recorded in `grading.json["judge_model"]`')
    parser.add_argument("--workers", type=int, default=4, help="Parallel judge workers")
    parser.add_argument("--timeout", type=int, default=180, help="Per-case judge timeout in seconds")
    parser.add_argument("--force", action="store_true", help="Re-grade even when valid grading.json exists")
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve() if args.project_root else find_project_root(Path.cwd())
    tier2_backend, err2 = _resolve_backend(
        project_root=project_root,
        harness_path=args.harness,
        harness_name=args.harness_name,
        api_provider=args.api_provider,
        api_model=args.api_model,
        label=args.judge_label,
        allow_default=True,
    )
    if tier2_backend is None:
        print(f"error: {err2}", file=sys.stderr)
        return 3

    tier1_backend, err1 = _resolve_backend(
        project_root=project_root,
        harness_path=args.tier1_harness,
        harness_name=args.tier1_harness_name,
        api_provider=args.tier1_api_provider,
        api_model=args.tier1_api_model,
        label=args.tier1_label,
        allow_default=False,
    )
    if err1 is not None:
        print(f"error: {err1}", file=sys.stderr)
        return 3

    grader_contract = GRADER_CONTRACT_PATH.read_text(encoding="utf-8")
    case_dirs = find_case_dirs(args.run_dir)
    if not case_dirs:
        print(json.dumps({"graded": 0, "skipped": 0, "errors": 0, "total": 0}))
        return 0

    graded = skipped = errors = escalated_count = 0
    error_details: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(
                grade_case_dir,
                cdir,
                tier2_backend=tier2_backend,
                tier1_backend=tier1_backend,
                escalate_below=args.escalate_below,
                escalate_on_fail=args.escalate_on_fail,
                deterministic=args.deterministic,
                timeout=args.timeout,
                grader_contract=grader_contract,
                force=args.force,
            ): cdir
            for cdir in case_dirs
        }
        for fut in as_completed(futures):
            cdir = futures[fut]
            try:
                res = fut.result()
                if res["status"] == "skipped":
                    skipped += 1
                else:
                    graded += 1
                    if res.get("escalated"):
                        escalated_count += 1
                    label = f"{cdir.parent.name}/{cdir.name}" if cdir.name.startswith("run-") else cdir.name
                    print(
                        f"[graded:{res.get('tier')}] {label} pass_rate={res['pass_rate']}",
                        file=sys.stderr,
                        flush=True,
                    )
            except Exception as e:
                errors += 1
                error_details.append({"case_dir": str(cdir), "error": str(e)})
                print(f"[error] {cdir}: {e}", file=sys.stderr, flush=True)

    print(
        json.dumps(
            {
                "total": len(case_dirs),
                "graded": graded,
                "skipped": skipped,
                "escalated": escalated_count,
                "errors": errors,
                "error_details": error_details,
            },
            indent=2,
        )
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
