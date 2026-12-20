#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Convert eval cases between the skill-creator and the runner formats.

skill-creator's evals.json:
  {"skill_name": "...", "evals": [{"id": 1, "prompt": "...", "expected_output": "...",
                                   "files": [...], "expectations": [...]}]}

The runner's cases.json:
  [{"id": "1", "input": "...", "rubric": [...], "state_prefix": null, "files": [...]}]

Toward the runner, `expected_output` lands at the end of the rubric as
"output matches: <text>". Toward skill-creator, that rubric line becomes
`expected_output` again and a canonical decimal id becomes an int. Leading zeros survive.

Usage:
  uv run convert_cases.py EVALS.json [--to runner|skill-creator] [--output OUT.json]
         [--skill-name NAME] [--allow-lossy]

Without --output the result goes to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

OUTPUT_PREFIX = "output matches: "


def to_runner(data: dict) -> list[dict]:
    evals = data.get("evals")
    if not isinstance(evals, list):
        raise ValueError("skill-creator input must have an 'evals' list")
    cases = []
    for idx, ev in enumerate(evals):
        if not isinstance(ev, dict):
            raise ValueError(f"evals[{idx}] must be a JSON object")
        if "id" not in ev or ev["id"] is None or ev["id"] == "":
            raise ValueError(f"evals[{idx}] is missing 'id'")
        expectations = ev.get("expectations", [])
        if not isinstance(expectations, list):
            raise ValueError(f"evals[{idx}].expectations must be a list")
        files = ev.get("files", [])
        if not isinstance(files, list):
            raise ValueError(f"evals[{idx}].files must be a list")
        rubric = [str(e) for e in expectations]
        expected = ev.get("expected_output")
        if expected:
            rubric.append(f"{OUTPUT_PREFIX}{expected}")
        cases.append(
            {
                "id": str(ev["id"]),
                "input": ev.get("prompt", ""),
                "rubric": rubric,
                "state_prefix": None,
                "files": list(files),
            }
        )
    return cases


def to_skill_creator(cases: list[dict], skill_name: str) -> dict:
    evals = []
    for idx, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"cases[{idx}] must be a JSON object")
        if "id" not in case or case["id"] is None or case["id"] == "":
            raise ValueError(f"cases[{idx}] is missing 'id'")
        rubric = case.get("rubric", [])
        if not isinstance(rubric, list):
            raise ValueError(f"cases[{idx}].rubric must be a list")
        files = case.get("files", [])
        if not isinstance(files, list):
            raise ValueError(f"cases[{idx}].files must be a list")
        raw_id = str(case["id"])
        expectations = []
        expected_output = ""
        for item in rubric:
            text = str(item)
            if text.startswith(OUTPUT_PREFIX) and not expected_output:
                expected_output = text[len(OUTPUT_PREFIX) :]
            else:
                expectations.append(text)
        evals.append(
            {
                "id": int(raw_id) if raw_id.isascii() and raw_id.isdigit() and str(int(raw_id)) == raw_id else raw_id,
                "prompt": case.get("input", ""),
                "expected_output": expected_output,
                "files": list(files),
                "expectations": expectations,
            }
        )
    return {"skill_name": skill_name, "evals": evals}


def load_cases(data: object) -> list[dict]:
    if isinstance(data, dict) and "cases" in data:
        data = data["cases"]
    if not isinstance(data, list):
        raise ValueError("runner cases must be a list or {'cases': [...]}")
    return data


def default_skill_name(path: Path) -> str:
    # <skill>/evals/cases.json names the skill two levels up; evals/<module>/<skill>/cases.json, one.
    parent = path.resolve().parent
    return parent.parent.name if parent.name == "evals" else parent.name


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("input", type=Path, help="evals.json (skill-creator) or cases.json (runner)")
    p.add_argument("--to", choices=("runner", "skill-creator"), default="runner")
    p.add_argument("--output", type=Path, default=None, help="write here instead of stdout")
    p.add_argument("--skill-name", default=None, help="skill_name for --to skill-creator")
    p.add_argument("--allow-lossy", action="store_true", help="acknowledge fields missing in the destination format")
    args = p.parse_args(argv)

    try:
        data = json.loads(args.input.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: could not read {args.input}: {exc}", file=sys.stderr)
        return 2
    try:
        if args.to == "runner":
            if not isinstance(data, dict) or not isinstance(data.get("evals"), list):
                print("error: skill-creator input must be an object with an 'evals' list", file=sys.stderr)
                return 2
            result: object = to_runner(data)
        else:
            cases = load_cases(data)
            result = to_skill_creator(cases, args.skill_name or default_skill_name(args.input))
            losses = []
            for case in cases:
                omitted = sorted(
                    k for k, v in case.items() if k not in {"id", "input", "rubric", "files"} and v is not None
                )
                if omitted:
                    losses.append(f"{case['id']}: {', '.join(omitted)}")
            if losses:
                print("Fields omitted on export: " + " | ".join(losses), file=sys.stderr)
                if not args.allow_lossy:
                    raise ValueError("use --allow-lossy to confirm export")
        rows = result["evals"] if isinstance(result, dict) else result
        seen = set()
        for row in rows:
            key = str(row["id"])
            if key in seen:
                raise ValueError(f"duplicate id after conversion: {key}")
            seen.add(key)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    text = json.dumps(result, indent=2, ensure_ascii=False) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
