#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Run eval cases through the recorded harness.

A case is `input + rubric + optional state_prefix + optional files + optional skills`. Each file is
a path relative to the project root or the cases file, or a GitHub file URL pinned to a ref, or
`{"from": <either>, "to": <workspace path>}` to stage it under another name; absolute paths are
refused and a missing fixture stops the run before it starts. `skills` lists skill folders staged
beside the skill under test, for a skill that hands work to another; the bare config gets none. For each case and
config the runner makes a clean room outside the project, copies the skill under test into
the folder the harness reads skills from, stages the fixtures, runs the harness command once
from the workspace, and records what it printed with timing and token usage. Grading happens
elsewhere, from the transcript and artifacts left behind.

Modes (--mode) decide which configs each case runs under:

  quality  : one config, "skill", the skill staged in the workspace.
  baseline : "skill" and "bare" (nothing staged), same input, so the bare-model floor is
             measured under identical conditions.
  variant  : "skill" (--skill-path) and "variant" (--variant-path).

Run layout: <run-dir>/<config>/<case-id>/ (plus /run-N/ when --runs > 1), each holding
prompt.txt, transcript.jsonl, stderr.txt, timing.json and cwd/ (the workspace after the run),
so `aggregate_benchmark.py --baseline <run-dir>/bare --variant <run-dir>/skill` compares
configs from the timing.json files.

Harness: `[workflow.harness]` in this skill's customization, read through the project's
resolver; `--harness <json>` with the same keys for a project without BMad. The keys and the
clean room are described in eval_common.py. Without a harness the runner stages every case,
records each as skipped and exits 3.

Usage:
  uv run run_evals.py --cases CASES.json --skill-path SKILL_DIR [--output-dir DIR]
    [--mode quality|baseline|variant] [--variant-path SKILL_DIR] [--project-root DIR]
    [--harness HARNESS.json | --harness-name NAME ...] [--case-ids A1,B3] [--runs N] [--timeout SECS]
    [--workers N] [--read-only] [--label NAME] [--resume RUN_DIR] [--quiet]

CASES.json is a list of cases or {"cases": [...]}. Each case:
  {"id": "...", "input": "...", "rubric": [...], "state_prefix": "..."?, "files": ["..." | {"from", "to"}]?,
   "skills": ["<skill folder>"]?}

Exit 0 when every run completed, 1 when any run errored or timed out or the command was
not found, 2 on a usage error, 3 when no harness is recorded.
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import quote, unquote

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from eval_common import (  # noqa: E402
    DEFAULT_SKILL_DIR,
    RESULTS_DIR,
    CleanRoomPool,
    account_transcript,
    add_harness_args,
    contained,
    find_project_root,
    has_parent_escape,
    is_machine_path,
    make_run_dir,
    read_json,
    resolve_harness,
    results_dir_for,
    run_each_harness,
    run_in_clean_room,
    safe_name,
    utc_now_iso,
    write_json,
)

FAILURE_STATUSES = ("error", "timeout", "exception", "harness-missing")

# --- staging: skill under test + fixtures ------------------------------------


def stage_skill(skill_path: Path, cwd: Path, skills_subdir: str) -> Path:
    """Copy the skill where the harness discovers skills inside the workspace.

    A copy, not a symlink: a run that edits its staged skill must not touch the source or
    the other cases. A skill's own `evals/` and `.eval-results/` stay behind, so the run never sees its rubric or earlier reports.
    """
    skills_root = contained(cwd, skills_subdir)
    dest = contained(skills_root, skill_path.name)
    skip = shutil.ignore_patterns("__pycache__", ".git", RESULTS_DIR)

    def ignore(folder: str, names: list[str]) -> set[str]:
        return skip(folder, names) | ({"evals"} if Path(folder) == skill_path else set())

    shutil.copytree(skill_path, dest, dirs_exist_ok=True, ignore=ignore)
    return dest


GITHUB_FILE = re.compile(r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/]+)/blob/(?P<ref>[^/]+)/(?P<path>.+)$")


def fixture_entry(entry: object) -> tuple[str, str | None]:
    """A `files` entry as (source, explicit destination or None)."""
    if isinstance(entry, dict):
        return (
            "" if entry.get("from") is None else str(entry["from"]),
            "" if entry.get("to") is None else str(entry["to"]),
        )
    return str(entry), None


def _resolve_local_fixture(entry: str, project_root: Path, cases_dir: Path) -> tuple[Path | None, bool]:
    """Resolve a relative local fixture contained within `project_root` or `cases_dir`."""
    if is_machine_path(entry) or has_parent_escape(entry):
        return None, True
    escaped = False
    for root in (project_root, cases_dir):
        try:
            candidate = contained(root, entry)
        except ValueError:
            escaped = True
            continue
        if candidate.is_file():
            return candidate, False
    return None, escaped


def fixture_problems(files: list, project_root: Path, cases_dir: Path) -> list[str]:
    """Why each `files` entry cannot be staged on any machine, checked before anything runs.

    An entry is a path relative to the project root or the cases file's folder, or a GitHub
    file URL, optionally as `{"from", "to"}`. An absolute or home path is refused: it names one
    person's machine.
    """
    problems, dests = [], {}
    for raw in files or []:
        entry, to = fixture_entry(raw)
        if to is not None and (not entry or not to):
            problems.append(f"{raw}: a renamed fixture needs both `from` and `to`")
            continue
        if to is not None and (is_machine_path(to) or has_parent_escape(to)):
            problems.append(f"{raw}: `to` must be a path inside the workspace")
            continue
        m = GITHUB_FILE.match(entry)
        dest = Path(to or (Path(unquote(m["path"])).name if m else entry)).as_posix()
        if dest in dests:
            problems.append(f"{entry}: lands at {dest}, as {dests[dest]} does; one would replace the other")
        dests.setdefault(dest, entry)
        if m:
            if has_parent_escape(unquote(m["path"])) or ".." in unquote(m["ref"]):
                problems.append(f"{entry}: a GitHub fixture path cannot contain '..'")
            continue
        if "://" in entry:
            problems.append(
                f"{entry}: a URL fixture must be a GitHub file URL, https://github.com/<owner>/<repo>/blob/<ref>/<path>"
            )
        elif is_machine_path(entry):
            problems.append(
                f"{entry}: absolute paths break on other machines; use a path relative to the project root "
                "or the cases file, or a GitHub file URL pinned to a commit"
            )
        elif has_parent_escape(entry):
            problems.append(f"{entry}: fixture path cannot contain '..' or escape the project/cases root")
        else:
            found_src, escaped = _resolve_local_fixture(entry, project_root, cases_dir)
            if found_src is None:
                if escaped:
                    problems.append(f"{entry}: fixture path escapes {project_root} or {cases_dir}")
                else:
                    problems.append(f"{entry}: not found under {project_root} or {cases_dir}")
    return problems


def fetch_github(m: re.Match, into: Path) -> Path:
    """Download one GitHub file at its ref through `gh`, so private repos work too."""
    path = unquote(m["path"])
    api = f"repos/{m['owner']}/{m['repo']}/contents/{quote(path)}?ref={quote(unquote(m['ref']), safe='')}"
    data = subprocess.run(
        ["gh", "api", "-H", "Accept: application/vnd.github.raw", api], capture_output=True, check=True, timeout=60
    ).stdout
    dest = contained(into, f"{m['owner']}/{m['repo']}/{unquote(m['ref'])}/{path}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)
    return dest


def resolve_fixtures(files: list, project_root: Path, cases_dir: Path, fetch_dir: Path) -> list[tuple[Path, str]]:
    """Map each `files` entry to (source, dest-relative-path).

    A relative entry keeps its own path inside the workspace, so a bare filename lands at its
    root and a nested path keeps its directory structure, matching the path the case input
    references. A GitHub file lands at the workspace root under its file name.
    """
    out: list[tuple[Path, str]] = []
    for raw in files or []:
        entry, to = fixture_entry(raw)
        m = GITHUB_FILE.match(entry)
        if m:
            out.append((fetch_github(m, fetch_dir), to or Path(unquote(m["path"])).name))
            continue
        src, escaped = _resolve_local_fixture(entry, project_root, cases_dir)
        if src is None:
            if escaped:
                raise ValueError(f"fixture path escapes root: {entry}")
            raise ValueError(f"fixture not found: {entry}")
        out.append((src, to or entry))
    return out


def companion_skills(
    skills: list,
    project_root: Path,
    cases_dir: Path,
    reserved_names: dict[str, str] | None = None,
) -> tuple[list[Path], list[str]]:
    """Each `skills` entry as a skill folder, and why any cannot be staged."""
    found, problems, seen_names = [], [], {}
    for entry in map(str, skills or []):
        if is_machine_path(entry) or has_parent_escape(entry):
            problems.append(f"{entry}: a companion skill must be a path relative to the project root or the cases file")
            continue
        folder = None
        for root in (project_root, cases_dir):
            try:
                candidate = contained(root, entry)
            except ValueError:
                continue
            if (candidate / "SKILL.md").is_file():
                folder = candidate
                break
        if folder is None:
            problems.append(f"{entry}: no SKILL.md under {project_root} or {cases_dir}")
        elif reserved_names and folder.name in reserved_names:
            problems.append(
                f"{entry}: companion skill folder name `{folder.name}` collides with {reserved_names[folder.name]}"
            )
        elif folder.name in seen_names:
            problems.append(
                f"{entry}: companion skill folder name `{folder.name}` collides with {seen_names[folder.name]}"
            )
        else:
            seen_names[folder.name] = entry
            found.append(folder)
    return found, problems


def stage_fixtures(fixtures: list[tuple[Path, str]], cwd: Path) -> None:
    for src, dest_rel in fixtures:
        dest = contained(cwd, dest_rel)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)


def compose_prompt(case: dict) -> str:
    """Prepend the state_prefix, a bracketed prime that places the skill mid-workflow."""
    input_text = str(case.get("input", ""))
    prefix = case.get("state_prefix")
    if prefix:
        return f"{str(prefix).rstrip()}\n\n{input_text}"
    return input_text


# --- per-case execution -----------------------------------------------------


def sandbox_fingerprint(
    config_name: str,
    skill_path: Path | None,
    companions: list[Path],
    fixtures: list[tuple[Path, str]],
) -> str:
    """Stable hash of staged skill, companion skills, and fixtures for read-only workspace reuse."""
    payload = {
        "config": config_name,
        "skill": str(skill_path) if skill_path else None,
        "companions": [str(c) for c in companions],
        "fixtures": [[str(src), dest] for src, dest in fixtures],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode("utf-8")).hexdigest()[:16]


def run_case(
    case: dict,
    case_dir: Path,
    run_dir: Path,
    harness: dict | None,
    timeout: int,
    config: str,
    skill_path: Path | None,
    fixtures: list[tuple[Path, str]],
    companions: list[Path] = (),
    pool: CleanRoomPool | None = None,
    fingerprint: str = "",
) -> dict:
    case_id = str(case.get("id", "unnamed"))
    case_dir.mkdir(parents=True, exist_ok=True)
    prompt = compose_prompt(case)
    write_json(case_dir / "case.json", case)

    def timing(status: str, **extra: object) -> None:
        write_json(case_dir / "timing.json", {"case_id": case_id, "config": config, "status": status, **extra})

    def result(status: str, **extra: object) -> dict:
        return {
            "case_id": case_id,
            "config": config,
            "status": status,
            "case_dir": str(case_dir.relative_to(run_dir)),
            **extra,
        }

    def stage(cwd: Path) -> None:
        stage_fixtures(fixtures, cwd)
        if skill_path is not None:
            skills_subdir = (harness or {}).get("skill_dir", DEFAULT_SKILL_DIR)
            stage_skill(skill_path, cwd, skills_subdir)
            for companion in companions:
                stage_skill(companion, cwd, skills_subdir)

    if harness is None:
        (case_dir / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
        try:
            stage(case_dir / "cwd")
        except ValueError as e:
            timing("error", reason=str(e), captured_at=utc_now_iso())
            return result("error", reason=str(e))
        timing("skipped", captured_at=utc_now_iso())
        return result("skipped", reason="no harness recorded", prompt_chars=len(prompt))

    try:
        if pool is not None:
            run = pool.run(fingerprint, case_dir, prompt, timeout, stage)
        else:
            run = run_in_clean_room(harness, case_dir, prompt, timeout, stage)
    except ValueError as e:
        timing("error", reason=str(e), captured_at=utc_now_iso())
        return result("error", reason=str(e))

    accounting = account_transcript(run["stdout"])
    extra_timing: dict[str, object] = {}
    if "workspace_mutations" in run:
        extra_timing["workspace_mutations"] = run["workspace_mutations"]
    timing(
        run["status"],
        elapsed_s=run["elapsed_s"],
        return_code=run["return_code"],
        input_tokens=accounting["input_tokens"],
        output_tokens=accounting["output_tokens"],
        total_tokens=accounting["total_tokens"],
        tokens_reported=accounting["tokens_reported"],
        total_steps=accounting["total_steps"],
        total_tool_calls=accounting["total_tool_calls"],
        captured_at=utc_now_iso(),
        **extra_timing,
    )
    return result(
        run["status"],
        elapsed_s=run["elapsed_s"],
        return_code=run["return_code"],
        tokens=accounting["total_tokens"],
        tool_calls=accounting["tool_calls"],
        error_tail=run["stderr"][-2000:],
    )


# --- main -------------------------------------------------------------------


def load_cases(cases_file: Path) -> list[dict]:
    data = read_json(cases_file)
    if isinstance(data, dict) and "cases" in data:
        cases = data["cases"]
    elif isinstance(data, list):
        cases = data
    else:
        raise ValueError("cases file must be a list or {'cases': [...]}")
    if not isinstance(cases, list):
        raise ValueError("'cases' must be a list")
    if not all(isinstance(c, dict) for c in cases):
        raise ValueError("every case entry must be a JSON object")
    return cases


def load_ok_timing(case_dir: Path) -> dict | None:
    """Return parsed timing.json when an existing attempt completed with status == 'ok', else None."""
    timing_path = case_dir / "timing.json"
    if not timing_path.is_file():
        return None
    try:
        data = read_json(timing_path)
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(data, dict) and data.get("status") == "ok":
        return data
    return None


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    p.add_argument("--cases", type=Path, default=None)
    p.add_argument("--skill-path", type=Path, default=None, help="the skill under test (holds SKILL.md)")
    p.add_argument("--output-dir", type=Path, default=None, help="default: <skill-path>/.eval-results")
    p.add_argument("--mode", choices=("quality", "baseline", "variant"), default=None)
    p.add_argument("--variant-path", type=Path, default=None, help="variant mode: the stripped or prior skill")
    p.add_argument(
        "--project-root",
        type=Path,
        default=None,
        help="holds _bmad/ and anchors fixture paths; found from the skill path when omitted",
    )
    add_harness_args(p)
    p.add_argument("--case-ids", default=None, help="comma-separated subset of case ids to run")
    p.add_argument("--runs", type=int, default=None, help="repeats per case per config for the variance benchmark")
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--read-only", action="store_true", help="pool warm clean rooms and cached read-only sandboxes")
    p.add_argument("--label", default="evals", help="label for the run id")
    p.add_argument(
        "--resume",
        type=Path,
        default=None,
        help="existing run folder to resume: skip attempts whose timing.json has status=='ok' and rerun the rest",
    )
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)
    if args.resume is not None and len(args.harness_name) > 1:
        print("--resume accepts at most one --harness-name", file=sys.stderr)
        return 2
    if len(args.harness_name) > 1:
        return run_each_harness(main, list(sys.argv[1:] if argv is None else argv), args.harness_name)
    if args.harness and args.harness_name:
        print("pass --harness or --harness-name, not both", file=sys.stderr)
        return 2
    harness_name = args.harness_name[0] if args.harness_name else None

    resume_dir: Path | None = None
    run_meta: dict = {}
    if args.resume is not None:
        resume_dir = args.resume.resolve()
        if not resume_dir.is_dir():
            print(f"resume directory not found: {resume_dir}", file=sys.stderr)
            return 2
        run_json_path = resume_dir / "run.json"
        if run_json_path.is_file():
            try:
                loaded_meta = read_json(run_json_path)
            except (OSError, json.JSONDecodeError) as e:
                print(f"invalid run.json in {resume_dir}: {e}", file=sys.stderr)
                return 2
            if not isinstance(loaded_meta, dict):
                print(f"invalid run.json in {resume_dir}: expected JSON object", file=sys.stderr)
                return 2
            run_meta = loaded_meta

    cases_arg = args.cases or (Path(run_meta["cases_file"]) if run_meta.get("cases_file") else None)
    skill_arg = args.skill_path or (Path(run_meta["skill_path"]) if run_meta.get("skill_path") else None)
    mode = args.mode or str(run_meta.get("mode") or "quality")
    if mode not in ("quality", "baseline", "variant"):
        print(f"invalid mode in run.json: {mode}", file=sys.stderr)
        return 2
    variant_arg = args.variant_path or (Path(run_meta["variant_path"]) if run_meta.get("variant_path") else None)
    raw_runs = args.runs if args.runs is not None else run_meta.get("runs_per_case", 1)
    try:
        runs_per_case = int(raw_runs)
    except (TypeError, ValueError):
        print(f"invalid --runs value: {raw_runs!r}", file=sys.stderr)
        return 2
    if runs_per_case < 1:
        print("--runs must be at least 1", file=sys.stderr)
        return 2
    read_only = bool(args.read_only or run_meta.get("read_only", False))

    if harness_name is None and args.harness is None:
        saved_harness_name = run_meta.get("harness_name")
        if isinstance(saved_harness_name, str) and saved_harness_name.strip():
            harness_name = saved_harness_name.strip()

    selected_case_ids: list[str] | None = None
    if args.case_ids is not None:
        selected_case_ids = list(dict.fromkeys(x.strip() for x in args.case_ids.split(",") if x.strip()))
    elif isinstance(run_meta.get("case_ids"), list):
        saved_ids = [str(x).strip() for x in run_meta["case_ids"] if str(x).strip()]
        if saved_ids:
            selected_case_ids = list(dict.fromkeys(saved_ids))

    if cases_arg is None or skill_arg is None:
        print("--cases and --skill-path are required (or must be recorded in <resume-dir>/run.json)", file=sys.stderr)
        return 2

    cases_file = cases_arg.resolve()
    if not cases_file.is_file():
        print(f"cases file not found: {cases_file}", file=sys.stderr)
        return 2

    skill_path = skill_arg.resolve()
    if not (skill_path / "SKILL.md").is_file():
        print(f"skill path has no SKILL.md: {skill_path}", file=sys.stderr)
        return 2

    if mode == "variant":
        if variant_arg is None:
            print("--mode variant requires --variant-path", file=sys.stderr)
            return 2
        variant_path = variant_arg.resolve()
        if not (variant_path / "SKILL.md").is_file():
            print(f"variant path has no SKILL.md: {variant_path}", file=sys.stderr)
            return 2
    else:
        variant_path = None

    project_root = args.project_root.resolve() if args.project_root else find_project_root(skill_path)
    fixture_root = project_root or cases_file.parent

    if mode == "baseline":
        configs: list[tuple[str, Path | None]] = [("skill", skill_path), ("bare", None)]
    elif mode == "variant":
        configs = [("skill", skill_path), ("variant", variant_path)]
    else:
        configs = [("skill", skill_path)]

    try:
        cases = load_cases(cases_file)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"invalid cases file {cases_file}: {e}", file=sys.stderr)
        return 2
    if selected_case_ids:
        wanted = set(selected_case_ids)
        cases = [c for c in cases if str(c.get("id")) in wanted]

    try:
        harness, harness_note = resolve_harness(project_root, args.harness, harness_name)
    except (ValueError, json.JSONDecodeError) as e:
        print(f"harness invalid: {e}", file=sys.stderr)
        return 2

    reserved = {skill_path.name: f"the skill under test ({skill_path.name})"}
    if variant_path is not None:
        reserved.setdefault(variant_path.name, f"the variant skill ({variant_path.name})")
    companions = {
        id(c): companion_skills(c.get("skills", []), fixture_root, cases_file.parent, reserved) for c in cases
    }
    problems = [
        f"case {c.get('id')}: {x}"
        for c in cases
        for x in [*fixture_problems(c.get("files", []), fixture_root, cases_file.parent), *companions[id(c)][1]]
    ]
    if problems:
        print("fixtures cannot be staged:\n  " + "\n  ".join(problems), file=sys.stderr)
        return 2

    if resume_dir is not None:
        run_dir = resume_dir
        run_id = str(run_meta.get("run_id") or resume_dir.name)
        started_at = str(run_meta.get("started_at") or utc_now_iso())
    else:
        run_id, run_dir = make_run_dir(
            args.output_dir or results_dir_for(skill_path),
            safe_name(args.label + (f"-{harness_name}" if harness_name else "")),
        )
        started_at = utc_now_iso()

    skill_dir_value = (
        harness.get("skill_dir", DEFAULT_SKILL_DIR)
        if harness is not None
        else str(run_meta.get("skill_dir") or DEFAULT_SKILL_DIR)
    )
    run_record: dict[str, object] = {
        "run_id": run_id,
        "cases_file": str(cases_file),
        "skill_path": str(skill_path),
        "skill_dir": skill_dir_value,
        "variant_path": str(variant_path) if variant_path else None,
        "mode": mode,
        "configs": [name for name, _ in configs],
        "runs_per_case": runs_per_case,
        "read_only": read_only,
        "harness": harness_note,
        "command": (harness or {}).get("command"),
        "started_at": started_at,
        "case_count": len(cases),
    }
    if harness_name:
        run_record["harness_name"] = harness_name
    if selected_case_ids:
        run_record["case_ids"] = selected_case_ids
    if resume_dir is not None:
        run_record["resumed_at"] = utc_now_iso()
    write_json(run_dir / "run.json", run_record)

    if not args.quiet:
        if harness is None:
            print(f"[run_evals] no harness ({harness_note}); staging cases only", file=sys.stderr)
        else:
            print(f"[run_evals] harness: {' '.join(harness['command'])}", file=sys.stderr)
        print(
            f"[run_evals] {len(cases)} cases x {len(configs)} configs x {runs_per_case} runs, "
            f"mode={mode}, run_dir={run_dir}" + (" (resuming)" if resume_dir is not None else ""),
            file=sys.stderr,
        )

    fixtures: dict[int, list[tuple[Path, str]]] = {}
    try:
        for c in cases:
            fixtures[id(c)] = resolve_fixtures(
                c.get("files", []), fixture_root, cases_file.parent, run_dir / "fixtures"
            )
    except (subprocess.SubprocessError, OSError, ValueError) as e:
        detail = getattr(e, "stderr", b"") or b""
        print(f"could not resolve fixture: {e} {detail.decode(errors='replace').strip()}", file=sys.stderr)
        return 2

    jobs: list[tuple[str, dict, Path, Path | None]] = []
    for config_name, config_skill in configs:
        for c in cases:
            base = run_dir / config_name / safe_name(c.get("id", "unnamed"))
            for i in range(max(1, runs_per_case)):
                case_dir = base / f"run-{i + 1}" if runs_per_case > 1 else base
                jobs.append((config_name, c, case_dir, config_skill))

    preserved_results: list[dict] = []
    pending_jobs: list[tuple[str, dict, Path, Path | None]] = []
    if resume_dir is not None:
        for config_name, c, case_dir, config_skill in jobs:
            existing = load_ok_timing(case_dir)
            if existing is not None:
                preserved_results.append(
                    {
                        "case_id": str(existing.get("case_id") or c.get("id", "unnamed")),
                        "config": str(existing.get("config") or config_name),
                        "status": "ok",
                        "case_dir": str(case_dir.relative_to(run_dir)),
                        "elapsed_s": existing.get("elapsed_s", 0),
                        "return_code": existing.get("return_code", 0),
                        "tokens": existing.get("total_tokens", 0),
                        "resumed_skip": True,
                    }
                )
                if not args.quiet:
                    print(
                        f"  [preserved] {config_name}/{c.get('id')} ({case_dir.relative_to(run_dir)})", file=sys.stderr
                    )
                continue
            # Clear stale artifacts from an earlier failed/incomplete attempt before rerunning.
            stale_cwd = case_dir / "cwd"
            if stale_cwd.exists():
                shutil.rmtree(stale_cwd, ignore_errors=True)
            stale_grading = case_dir / "grading.json"
            if stale_grading.is_file():
                stale_grading.unlink()
            pending_jobs.append((config_name, c, case_dir, config_skill))
    else:
        pending_jobs = jobs

    rerun_results: list[dict] = []
    if pending_jobs:
        with contextlib.ExitStack() as stack:
            pool = (
                stack.enter_context(CleanRoomPool(harness, args.workers))
                if (read_only and harness is not None)
                else None
            )
            executor = stack.enter_context(ThreadPoolExecutor(max_workers=max(1, args.workers)))
            fut_to_case = {
                executor.submit(
                    run_case,
                    c,
                    case_dir,
                    run_dir,
                    harness,
                    int(c.get("timeout", args.timeout)),
                    config_name,
                    config_skill,
                    fixtures[id(c)],
                    companions[id(c)][0],
                    pool=pool,
                    fingerprint=sandbox_fingerprint(config_name, config_skill, companions[id(c)][0], fixtures[id(c)])
                    if pool is not None
                    else "",
                ): c
                for config_name, c, case_dir, config_skill in pending_jobs
            }
            for fut in as_completed(fut_to_case):
                c = fut_to_case[fut]
                try:
                    res = fut.result()
                except Exception as e:
                    res = {"case_id": str(c.get("id")), "status": "exception", "reason": str(e)}
                rerun_results.append(res)
                if not args.quiet:
                    print(
                        f"  [{res.get('status')}] {res.get('config', '?')}/{res.get('case_id')} "
                        f"({res.get('elapsed_s', 0)}s)",
                        file=sys.stderr,
                    )

    results = [*preserved_results, *rerun_results]
    failures = sum(1 for r in results if r.get("status") in FAILURE_STATUSES)
    summary: dict[str, object] = {
        "run_id": run_id,
        "completed_at": utc_now_iso(),
        "mode": mode,
        "harness": harness_note,
        "total": len(jobs),
        "executed": sum(1 for r in results if r.get("status") == "ok"),
        "skipped": sum(1 for r in results if r.get("status") == "skipped"),
        "failures": failures,
        "run_dir": str(run_dir),
        "results": results,
    }
    if resume_dir is not None:
        summary["resumed"] = True
        summary["preserved"] = len(preserved_results)
        summary["rerun"] = len(pending_jobs)
    write_json(run_dir / "execution-summary.json", summary)
    print(json.dumps(summary, indent=2))
    if harness is None and (pending_jobs or resume_dir is None):
        return 3
    return 1 if failures else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
