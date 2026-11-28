#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Parallel headless LLM-as-judge runner for `bmad-eval` help run folders.

Walks one or more run directories holding `<config>/<case-id>[/run-N]/`, distills
each run's `transcript.jsonl` + workspace artifacts alongside `case.json`, and invokes
the configured `bmad-eval` harness inside an isolated clean room to write `grading.json`.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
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
IGNORE_PREFIXES = (".git/", ".agents/", ".claude/", "_bmad/scripts/")
MAX_TOOL_OUTPUT_CHARS = 20000
MAX_ARTIFACT_PREVIEW_CHARS = 1500
JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*\n(.*?)\n```\s*$", re.DOTALL)


def extract_transcript_summary(transcript_path: Path) -> dict[str, object]:
    """Distill `transcript.jsonl` (`agy` step_update, Claude stream-json, or plain text)."""
    if not transcript_path.is_file():
        return {
            "final_response": "",
            "tool_calls": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        }
    raw_text = transcript_path.read_text(encoding="utf-8", errors="replace")
    parsed_events: list[dict] = []
    for line in raw_text.splitlines():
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

    # First collect Claude tool_result texts if any exist so each tool_use pairs cleanly.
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
        # agy stream-json schema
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
                        "output_preview": output[:MAX_TOOL_OUTPUT_CHARS]
                        + ("\n... [truncated]" if len(output) > MAX_TOOL_OUTPUT_CHARS else ""),
                    }
                )
        elif evt.get("event") == "result" and isinstance(evt.get("result"), dict):
            resp = evt["result"].get("response")
            if isinstance(resp, str) and resp.strip():
                result_response = resp

        # Claude stream-json schema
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
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = "<unreadable>"
        artifacts.append(
            {
                "path": rel,
                "bytes": path.stat().st_size,
                "preview": text[:MAX_ARTIFACT_PREVIEW_CHARS]
                + ("\n... [truncated]" if len(text) > MAX_ARTIFACT_PREVIEW_CHARS else ""),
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
        "Return ONLY raw JSON (no markdown fences, no commentary) following the exact schema from the contract.\n"
        "Preserve each expectation string verbatim in `expectations[i].text`.\n"
        f"{retry_note}\n"
        "## Grader Contract\n"
        f"{grader_contract}\n\n"
        "## Assertions to Grade (in exact order)\n"
        f"{rubric_lines}\n\n"
        "## Case Evidence\n"
        f"{json.dumps(payload, indent=2)}\n"
    )


def parse_judge_json(raw_output: str, case_id: str, rubric: list[str], judge_model: str) -> dict[str, object]:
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
        evidence = str(item.get("evidence") or "").strip()
        if not evidence:
            raise ValueError(f"expectation {idx} missing non-empty 'evidence'")
        normalized_exps.append({"text": expected_text, "passed": item["passed"], "evidence": evidence})

    passed_count = sum(1 for e in normalized_exps if e["passed"])
    total_count = len(normalized_exps)
    fb = data.get("rubric_feedback")
    if not isinstance(fb, dict):
        fb = {"weak": [], "uncovered": [], "overall": "No suggestions; the rubric looks discriminating."}

    return {
        "case_id": case_id,
        "judge_model": judge_model,
        "expectations": normalized_exps,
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
    """Locate every leaf run folder holding `case.json` + `transcript.jsonl`."""
    found: list[Path] = []
    for root in run_dirs:
        if not root.exists():
            raise FileNotFoundError(f"run directory not found: {root}")
        for case_json in sorted(root.rglob("case.json")):
            parent = case_json.parent
            if "bare" in parent.relative_to(root).parts:
                continue
            if (parent / "transcript.jsonl").is_file():
                found.append(parent)
    return found


def _build_judge_env(harness: dict | None, home: Path, host_env: dict[str, str] | None = None) -> dict[str, str]:
    env = build_case_env(harness, home, host_env if host_env is not None else os.environ)
    env.setdefault("BROWSER", "/usr/bin/false")
    env.setdefault("NO_BROWSER", "1")
    return env


def _invoke_judge(prompt: str, *, harness: dict, timeout: int) -> str:
    validate_harness(harness)
    with tempfile.TemporaryDirectory(prefix="bmad-judge-") as tmp:
        room = Path(tmp)
        cwd = room / "cwd"
        cwd.mkdir()
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        subprocess.run(["git", "init", "-q", str(cwd)], capture_output=True, env=git_env)
        home = make_home(harness, room)
        env = _build_judge_env(harness, home, os.environ)
        argv = build_argv(harness, prompt, str(cwd))
        proc = subprocess.run(
            argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, cwd=str(cwd), env=env, timeout=timeout
        )
        if proc.returncode != 0:
            raise RuntimeError(f"judge CLI exited {proc.returncode}: {proc.stderr.strip()[-400:]}")
        return proc.stdout


def grade_case_dir(
    case_dir: Path,
    *,
    harness: dict,
    judge_label: str,
    timeout: int = 180,
    grader_contract: str,
    force: bool = False,
) -> dict[str, object]:
    """Grade one run folder and write `grading.json` atomically."""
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

    last_err: str | None = None
    for attempt in range(2):
        prompt = build_judge_prompt(
            case_id=case_id,
            prompt_input=prompt_input,
            rubric=rubric,
            summary=summary,
            artifacts=artifacts,
            grader_contract=grader_contract,
            retry_error=last_err if attempt > 0 else None,
        )
        raw = _invoke_judge(prompt, harness=harness, timeout=timeout)
        try:
            verdict = parse_judge_json(raw, case_id, rubric, judge_label)
            tmp_path = case_dir / "grading.json.tmp"
            tmp_path.write_text(json.dumps(verdict, indent=2) + "\n", encoding="utf-8")
            tmp_path.replace(grading_path)
            return {"case_dir": str(case_dir), "status": "graded", "pass_rate": verdict["summary"]["pass_rate"]}
        except (json.JSONDecodeError, ValueError) as e:
            last_err = str(e)
    raise RuntimeError(f"judge returned unparseable JSON after retry: {last_err}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", action="append", required=True, type=Path, help="Run directory to grade")
    parser.add_argument("--harness", type=Path, default=None, help="Explicit judge harness JSON file")
    parser.add_argument(
        "--harness-name",
        default=None,
        help="Named harness under `[workflow.harnesses.<name>]` in bmad-eval customization",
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
    harness, source = resolve_harness(project_root, args.harness, name=args.harness_name)
    if harness is None:
        print(f"error: {source}", file=sys.stderr)
        return 3

    judge_label = args.judge_label or args.harness_name or (args.harness.stem if args.harness else "default")
    grader_contract = GRADER_CONTRACT_PATH.read_text(encoding="utf-8")
    case_dirs = find_case_dirs(args.run_dir)
    if not case_dirs:
        print(json.dumps({"graded": 0, "skipped": 0, "errors": 0, "total": 0}))
        return 0

    graded = skipped = errors = 0
    error_details: list[dict[str, str]] = []
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {
            pool.submit(
                grade_case_dir,
                cdir,
                harness=harness,
                judge_label=judge_label,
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
                    label = f"{cdir.parent.name}/{cdir.name}" if cdir.name.startswith("run-") else cdir.name
                    print(f"[graded] {label} pass_rate={res['pass_rate']}", file=sys.stderr, flush=True)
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
                "errors": errors,
                "error_details": error_details,
            },
            indent=2,
        )
    )
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
