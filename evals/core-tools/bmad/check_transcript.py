#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Check observable BMad help assertions against one recorded transcript."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MAX_TOOL_OUTPUT_CHARS = 20000
CAP_RE = re.compile(r"at most (\d+) tool calls")
RECURSIVE_CRAWL_RE = re.compile(r"(?:^|[;&|]\s*)(?:find\s|ls\s+-[^\s]*R)")
OTHER_SKILL_READ_RE = re.compile(
    r"(?:\.agents|\.claude|\.codex|\.cursor)/skills/(?!bmad/(?:SKILL\.md|references/help\.md))([A-Za-z0-9._-]+)/(?:SKILL\.md|help/[^\s\"']+\.md|customize\.toml)"
)
DIGEST_END_RE = "--- END DIGEST ("
TARGETED_LOOKUP_MARKERS = ("--search", "--topic", "--templates", "inspects project state")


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


def grade_deterministic_expectation(
    text: str,
    summary: dict[str, object],
) -> dict[str, object] | None:
    """Return a structural finding, leaving semantic assertions for review."""
    tool_calls = summary.get("tool_calls") if isinstance(summary.get("tool_calls"), list) else []
    cmds = [
        (tc.get("index"), _shell_command_text(tc), str(tc.get("output_preview") or ""), tc.get("has_digest_end"))
        for tc in tool_calls
        if isinstance(tc, dict)
    ]
    final_response = str(summary.get("final_response") or "")

    if text.startswith("The transcript runs knowledge.py --digest once against the workspace skills folder"):
        digest_cmds: list[tuple[object, str]] = []
        truncated: list[str] = []
        for idx, cmd, out_preview, has_digest_end in cmds:
            if "knowledge.py" not in cmd:
                continue
            for seg in re.split(r"(?:&&|\|\||;|\n)", cmd):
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
                "evidence": f"Found {len(digest_cmds)} knowledge.py --digest invocation(s); expected 1.",
            }
        if truncated:
            return {
                "text": text,
                "passed": False,
                "evidence": f"knowledge.py --digest missing complete digest marker or filtered: {truncated[0]}",
            }
        idx, seg = digest_cmds[0]
        return {
            "text": text,
            "passed": True,
            "evidence": f"Call #{idx} ran `{seg}` once with full digest intact.",
        }

    if text.startswith(("Lean retrieval:", "Helpful in-character advice", "Direct knowledge.py lookup")):
        problems: list[str] = []
        m = CAP_RE.search(text)
        if m:
            cap = int(m.group(1))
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
            "evidence": f"{len(tool_calls)} tool call(s) total within limit; zero disallowed hops or crawls.",
        }

    if text.strip() == "Ends with `Start a fresh chat (or compact) before continuing.`":
        non_empty = [ln.strip() for ln in final_response.splitlines() if ln.strip()]
        last_line = non_empty[-1] if non_empty else ""
        norm = last_line.strip("`*_ ")
        ok = norm.endswith("Start a fresh chat (or compact) before continuing.")
        return {
            "text": text,
            "passed": ok,
            "evidence": f"Final non-empty line: {last_line!r}",
        }

    return None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case_id")
    parser.add_argument("transcript", type=Path)
    parser.add_argument("--cases", type=Path, default=Path(__file__).with_name("cases.json"))
    args = parser.parse_args()
    cases = json.loads(args.cases.read_text(encoding="utf-8"))
    case = next((c for c in cases if c["id"] == args.case_id), None)
    if case is None:
        parser.error(f"Unknown case {args.case_id!r} in {args.cases}")
    if not args.transcript.is_file():
        parser.error(f"Missing transcript {args.transcript}")
    summary = extract_transcript_summary(args.transcript)
    if not summary["tool_calls"]:
        parser.error("No recognized tool calls. Review the original evidence manually.")
    findings = {
        f"rubric-{index}": grade_deterministic_expectation(text, summary)
        for index, text in enumerate(case["rubric"], 1)
    }
    print(json.dumps(findings, indent=2))


if __name__ == "__main__":
    main()
