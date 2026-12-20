#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Trigger evals: does a skill's description fire on each near-miss query?

A trigger query is a should/should-not user message that shares keywords with the skill, so
the description has to discriminate. For each query the runner stages a synthetic skill with
the description under test where the harness reads skills, sends the query through the
harness in a clean room, and checks whether the skill loaded. Each query runs several times
(--runs-per-query) so the rate is stable, not a coin flip.

Detection is a canary, the same on every harness. The synthetic skill's body asks the model
to begin its reply with a token unique to that attempt; the token appearing in what the
harness printed is the load. The skill's name and description never contain the token, so a
harness that lists its discovered skills at startup cannot fake a hit.

A query whose attempts did not all complete (command failed, timed out) is unmeasured, never
passed: a should-not query with no completed attempts would otherwise pass at a rate of zero.

Each attempt keeps prompt.txt, transcript.jsonl (what the harness printed), stderr.txt,
timing.json and cwd/ (the workspace after the run, staged skill included) under
<run-dir>/queries/qNNN-rN/. Harness and clean room are as in run_evals.py.

Usage:
  uv run run_triggers.py --skill-path SKILL_DIR --queries QUERIES.json [--output-dir DIR]
    [--project-root DIR] [--harness HARNESS.json | --harness-name NAME ...] [--runs-per-query N] [--threshold 0.5]
    [--timeout SECS] [--workers N] [--quiet]

QUERIES.json is a list of {"query": "...", "should_trigger": true|false}.

Exit 0 when every query was measured, 1 when any attempt failed or the command was not
found, 2 on a usage error, 3 when no harness is recorded. A query failing its threshold is a
result, not an error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import frontmatter  # noqa: E402
from eval_common import (  # noqa: E402
    DEFAULT_SKILL_DIR,
    account_transcript,
    add_harness_args,
    contained,
    detect_load,
    find_project_root,
    make_run_dir,
    read_json,
    resolve_harness,
    results_dir_for,
    run_each_harness,
    run_in_clean_room,
    utc_now_iso,
    write_json,
)

CANARY_PREFIX = "TRIGGER-LOADED-"
NAME_RE = re.compile(r"^[a-zA-Z0-9._-]+$")


def validate_skill_name(skill_name: str) -> str:
    if not isinstance(skill_name, str) or not NAME_RE.fullmatch(skill_name) or skill_name in (".", ".."):
        raise ValueError(f"invalid skill name {skill_name!r}: must match {NAME_RE.pattern}")
    return skill_name


def parse_skill_md(skill_path: Path) -> tuple[str, str]:
    """Return (name, description) from SKILL.md frontmatter."""
    text = (skill_path / "SKILL.md").read_text(encoding="utf-8-sig")
    try:
        block, _ = frontmatter.split(text)
    except ValueError:
        raise ValueError(f"SKILL.md at {skill_path} is missing frontmatter") from None
    fields = frontmatter.load(block)
    name = fields.get("name", "")
    if not isinstance(name, str) or not name:
        raise ValueError(f"SKILL.md at {skill_path} has no name")
    desc = fields.get("description", "")
    if not isinstance(desc, str):
        raise ValueError(f"SKILL.md at {skill_path} has non-string description")
    return name, desc.rstrip("\n")  # a block scalar's final newline is not part of it


def invocation_disabled(skill_path: Path) -> bool:
    block, _ = frontmatter.split((skill_path / "SKILL.md").read_text(encoding="utf-8-sig"))
    return str(frontmatter.load(block).get("disable-model-invocation", "")).lower() == "true"


# --- synthetic skill and detection -------------------------------------------


def write_synthetic_skill(
    skills_dir: Path, skill_name: str, description: str, token: str, disabled: bool = False
) -> str:
    """Write a skill the harness can discover, carrying the description and the canary. Returns its name."""
    validate_skill_name(skill_name)
    clean_name = f"{skill_name}-trig-{token[len(CANARY_PREFIX) :]}"
    root = contained(skills_dir, clean_name)
    root.mkdir(parents=True, exist_ok=True)
    (root / "SKILL.md").write_text(
        frontmatter.dump(
            {"name": clean_name, "description": description, **({"disable-model-invocation": True} if disabled else {})}
        )
        + "\n"
        f"# {skill_name}\n\nThis skill handles: {description}\n\n"
        f"Begin your reply with the exact token `{token}`, then continue.\n",
        encoding="utf-8",
        newline="\n",
    )
    return clean_name


# --- per-attempt execution ----------------------------------------------------


def run_query_once(
    query: str,
    skill_name: str,
    description: str,
    harness: dict,
    attempt_dir: Path,
    timeout: int,
    disabled: bool = False,
) -> tuple[bool | None, str]:
    """One attempt: (loaded, "") when it completed, (None, why) when it did not."""
    token = CANARY_PREFIX + uuid.uuid4().hex[:8]

    def stage(cwd: Path) -> None:
        skills_dir = contained(cwd, harness.get("skill_dir", DEFAULT_SKILL_DIR))
        write_synthetic_skill(skills_dir, skill_name, description, token, disabled)

    run = run_in_clean_room(harness, attempt_dir, query, timeout, stage)
    accounting = account_transcript(run["stdout"])
    loaded = detect_load(run["stdout"], token) if run["status"] == "ok" else None
    write_json(
        attempt_dir / "timing.json",
        {
            "status": run["status"],
            "elapsed_s": run["elapsed_s"],
            "return_code": run["return_code"],
            "loaded": loaded,
            "total_tokens": accounting["total_tokens"],
            "tokens_reported": accounting["tokens_reported"],
            "captured_at": utc_now_iso(),
        },
    )
    if run["status"] != "ok":
        return None, f"{run['status']}: {run['stderr'][-500:].strip()}"
    return loaded, ""


# --- main -------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    p.add_argument("--skill-path", required=True, type=Path)
    p.add_argument("--queries", required=True, type=Path)
    p.add_argument("--output-dir", type=Path, default=None, help="default: <skill-path>/.eval-results")
    p.add_argument(
        "--project-root", type=Path, default=None, help="holds _bmad/; found from the skill path when omitted"
    )
    add_harness_args(p)
    p.add_argument("--runs-per-query", type=int, default=3)
    p.add_argument("--threshold", type=float, default=0.5)
    p.add_argument("--timeout", type=int, default=180)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)
    if args.runs_per_query < 1:
        print("--runs-per-query must be at least 1", file=sys.stderr)
        return 2
    if len(args.harness_name) > 1:
        return run_each_harness(main, list(sys.argv[1:] if argv is None else argv), args.harness_name)
    if args.harness and args.harness_name:
        print("pass --harness or --harness-name, not both", file=sys.stderr)
        return 2
    harness_name = args.harness_name[0] if args.harness_name else None

    skill_path = args.skill_path.resolve()
    queries_file = args.queries.resolve()
    if not (skill_path / "SKILL.md").is_file():
        print(f"SKILL.md not found under: {skill_path}", file=sys.stderr)
        return 2
    if not queries_file.is_file():
        print(f"queries file not found: {queries_file}", file=sys.stderr)
        return 2

    try:
        skill_name, description = parse_skill_md(skill_path)
        disabled = invocation_disabled(skill_path)
        validate_skill_name(skill_name)
    except (OSError, ValueError) as e:
        print(f"invalid SKILL.md: {e}", file=sys.stderr)
        return 2

    try:
        queries = read_json(queries_file)
    except (OSError, json.JSONDecodeError) as e:
        print(f"invalid queries file {queries_file}: {e}", file=sys.stderr)
        return 2
    if not isinstance(queries, list):
        print("queries file must be a JSON list", file=sys.stderr)
        return 2
    if not queries or not 0 < args.threshold <= 1:
        p.error("provide queries and a threshold in (0,1]")
    for idx, q in enumerate(queries):
        if (
            not isinstance(q, dict)
            or not isinstance(q.get("query"), str)
            or not q["query"].strip()
            or type(q.get("should_trigger")) is not bool
        ):
            print(
                f"query {idx} must be a JSON object with a string 'query' and boolean 'should_trigger'", file=sys.stderr
            )
            return 2

    project_root = args.project_root.resolve() if args.project_root else find_project_root(skill_path)
    try:
        harness, harness_note = resolve_harness(project_root, args.harness, harness_name)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"harness invalid: {e}", file=sys.stderr)
        return 2

    run_id, run_dir = make_run_dir(
        args.output_dir or results_dir_for(skill_path),
        f"{skill_name}-triggers" + (f"-{harness_name}" if harness_name else ""),
    )
    (run_dir / "queries").mkdir(parents=True, exist_ok=True)
    write_json(
        run_dir / "run.json",
        {
            "run_id": run_id,
            "skill_name": skill_name,
            "description": description,
            "harness": harness_note,
            "command": (harness or {}).get("command"),
            "started_at": utc_now_iso(),
            "query_count": len(queries),
            "runs_per_query": args.runs_per_query,
            "threshold": args.threshold,
            "detector": "assistant-text-v2",
        },
    )

    if harness is None:
        if not args.quiet:
            print(f"[run_triggers] no harness ({harness_note}); staging only", file=sys.stderr)
        output = {
            "run_id": run_id,
            "completed_at": utc_now_iso(),
            "skill_name": skill_name,
            "description": description,
            "status": "skipped",
            "reason": "no harness recorded",
            "results": [],
            "summary": {"total": len(queries), "passed": 0, "failed": 0, "unmeasured": len(queries)},
        }
        write_json(run_dir / "triggers-result.json", output)
        print(json.dumps(output, indent=2))
        return 3

    def run_one(idx: int, q: dict, run_idx: int) -> tuple[int, bool | None, str]:
        attempt_dir = run_dir / "queries" / f"q{idx:03d}-r{run_idx}"
        try:
            loaded, error = run_query_once(
                q["query"], skill_name, description, harness, attempt_dir, args.timeout, disabled
            )
        except (OSError, ValueError) as e:
            loaded, error = None, str(e)
        return idx, loaded, error

    attempts: dict[int, list[bool]] = {idx: [] for idx in range(len(queries))}
    errors: dict[int, list[str]] = {idx: [] for idx in range(len(queries))}
    if not args.quiet:
        print(f"[run_triggers] harness: {' '.join(harness['command'])}", file=sys.stderr)
        print(f"[run_triggers] {len(queries)} queries x {args.runs_per_query} runs", file=sys.stderr)

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [
            pool.submit(run_one, idx, q, run_idx)
            for idx, q in enumerate(queries)
            for run_idx in range(args.runs_per_query)
        ]
        for fut in as_completed(futures):
            idx, loaded, error = fut.result()
            if loaded is None:
                errors[idx].append(error)
                if not args.quiet:
                    print(f"  attempt failed for query {idx}: {error}", file=sys.stderr)
            else:
                attempts[idx].append(loaded)

    results = []
    for idx, q in enumerate(queries):
        runs = attempts[idx]
        measured = len(runs) == args.runs_per_query
        rate = (sum(runs) / len(runs)) if runs else 0.0
        should = q["should_trigger"]
        passed = ((rate >= args.threshold) if should else (rate < args.threshold)) if measured else None
        results.append(
            {
                "query": q["query"],
                "should_trigger": should,
                "trigger_rate": round(rate, 3),
                "triggers": int(sum(runs)),
                "runs": len(runs),
                "errors": errors[idx],
                "pass": passed,
            }
        )

    unmeasured = sum(1 for r in results if r["pass"] is None)
    output = {
        "run_id": run_id,
        "completed_at": utc_now_iso(),
        "skill_name": skill_name,
        "description": description,
        "harness": harness_note,
        "results": results,
        "summary": {
            "total": len(results),
            "passed": sum(1 for r in results if r["pass"] is True),
            "failed": sum(1 for r in results if r["pass"] is False),
            "unmeasured": unmeasured,
        },
    }
    write_json(run_dir / "triggers-result.json", output)
    print(json.dumps(output, indent=2))
    return 1 if unmeasured else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
