#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["tomlkit>=0.13,<1"]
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
  customization: control and candidate from a separate --plan, same installed skill.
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
    [--mode quality|baseline|variant|customization] [--variant-path SKILL_DIR] [--project-root DIR]
    [--plan PLAN.json] [--core-scripts TRUSTED_DIR] [--inspect-only]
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
import tempfile
import unicodedata
import uuid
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
    account_turns,
    add_harness_args,
    case_rows,
    contained,
    digest,
    execution_id,
    file_digest,
    find_project_root,
    has_parent_escape,
    inventory,
    is_machine_path,
    judge_source,
    make_run_dir,
    read_json,
    resolve_harness,
    results_dir_for,
    run_each_harness,
    run_in_clean_room,
    run_writer,
    safe_name,
    source_receipt,
    utc_now_iso,
    write_json,
)

FAILURE_STATUSES = ("error", "timeout", "exception", "harness-missing")

# --- staging: skill under test + fixtures ------------------------------------


def stage_skill(skill_path: Path, cwd: Path, skills_subdir: str, alias: str | None = None) -> Path:
    """Copy the skill where the harness discovers skills inside the workspace.

    A copy, not a symlink: a run that edits its staged skill must not touch the source or
    the other cases. A skill's own `evals/` and `.eval-results/` stay behind, so the run never sees its rubric or earlier reports.
    """
    skills_root = contained(cwd, skills_subdir)
    dest = contained(skills_root, alias or skill_path.name)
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
        if isinstance(raw, dict) and "judge_source" in raw:
            if not isinstance(raw["judge_source"], bool):
                problems.append(f"{entry}: judge_source must be a boolean")
            elif raw["judge_source"] and not judge_source(raw):
                problems.append(f"{entry}: judge_source requires visible fixture paths outside _bmad/")
        if to is not None and (not entry or not to):
            problems.append(f"{raw}: a renamed fixture needs both `from` and `to`")
            continue
        if to is not None and (is_machine_path(to) or has_parent_escape(to)):
            problems.append(f"{raw}: `to` must be a path inside the workspace")
            continue
        m = GITHUB_FILE.match(entry)
        dest = Path(to or (Path(unquote(m["path"])).name if m else entry)).as_posix()
        if dest == ".":
            problems.append(f"{entry}: fixture destination must name a file")
            continue
        key = unicodedata.normalize("NFC", dest).casefold()
        if key in dests:
            problems.append(f"{entry}: lands at {dest}, as {dests[key]} does; one would replace the other")
        dests.setdefault(key, entry)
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
    for path, source in dests.items():
        for parent in Path(path).parents:
            if parent.as_posix() in dests:
                problems.append(f"{source}: lands at {path} under another fixture file {parent}")
                break
    return problems


def fetch_github(m: re.Match, dest: Path) -> None:
    """Download one GitHub file at its ref through `gh`, so private repos work too."""
    path = unquote(m["path"])
    api = f"repos/{m['owner']}/{m['repo']}/contents/{quote(path)}?ref={quote(unquote(m['ref']), safe='')}"
    data = subprocess.run(
        ["gh", "api", "-H", "Accept: application/vnd.github.raw", api], capture_output=True, check=True, timeout=60
    ).stdout
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)


def resolve_fixtures(files: list, project_root: Path, cases_dir: Path, fetch_dir: Path) -> list[tuple[Path, str]]:
    """Freeze each distinct input once in this run’s scratch directory and map it to its destination.

    A relative entry keeps its own path inside the workspace, so a bare filename lands at its
    root and a nested path keeps its directory structure, matching the path the case input
    references. A GitHub file lands at the workspace root under its file name.
    """
    out: list[tuple[Path, str]] = []
    for raw in files or []:
        entry, to = fixture_entry(raw)
        m = GITHUB_FILE.match(entry)
        if m:
            frozen = fetch_dir / digest(["github", entry])
            if not frozen.is_file():
                fetch_github(m, frozen)
            out.append((frozen, to or Path(unquote(m["path"])).name))
            continue
        src, escaped = _resolve_local_fixture(entry, project_root, cases_dir)
        if src is None:
            if escaped:
                raise ValueError(f"fixture path escapes root: {entry}")
            raise ValueError(f"fixture not found: {entry}")
        frozen = fetch_dir / digest(["local", src])
        if not frozen.is_file():
            fetch_dir.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, frozen)
        out.append((frozen, to or entry))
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
        if dest.exists():
            raise ValueError(f"fixture destination already staged: {dest_rel}")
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
    subject_name: str | None = None,
    pair_id: str = "",
    arm: Path | None = None,
    allow_outputs: tuple[str, ...] = (),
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
        if arm:
            import customization

            customization.stage(arm, cwd)
        if skill_path is not None:
            skills_subdir = (harness or {}).get("skill_dir", DEFAULT_SKILL_DIR)
            stage_skill(skill_path, cwd, skills_subdir, subject_name)
            for companion in companions:
                stage_skill(companion, cwd, skills_subdir)

        receipts = {}
        for entry, (src, target) in zip(case.get("files", []), fixtures, strict=True):
            if dest := judge_source(entry):
                fingerprint = file_digest(src)
                if dest != Path(target).as_posix() or file_digest(contained(cwd, dest)) != fingerprint:
                    raise ValueError(f"staged source differs from approved fixture: {dest}")
                receipts[dest] = source_receipt(entry, fingerprint)
        if receipts:
            write_json(case_dir / "sources.json", receipts)

    def install(cwd: Path, turn: dict):
        subdir = harness.get("skill_dir", DEFAULT_SKILL_DIR)
        for path in turn["install"]:
            src = contained(cwd, path)
            target = contained(contained(cwd, subdir), src.name)
            if (
                not (src / "SKILL.md").is_file()
                or target.is_relative_to(src)
                or src.is_relative_to(target)
                or target.exists()
            ):
                raise ValueError(f"expected a new, separate installable folder: {path}")
            stage_skill(src, cwd, subdir)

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
            run = run_in_clean_room(
                harness, case_dir, prompt, timeout, stage, turns=case.get("turns", []), prepare_turn=install
            )
    except ValueError as e:
        timing("error", reason=str(e), captured_at=utc_now_iso())
        return result("error", reason=str(e))

    accounting = account_turns(run.get("outputs", [run["stdout"]]))
    extra_timing: dict[str, object] = {}
    if arm:
        import customization

        unexpected = customization.unexpected_writes(case_dir, allow_outputs)
        if unexpected or run.get("outer_changed"):
            run["status"] = "error"
            if run.get("outer_changed"):
                unexpected.append("workspace/_bmad/")
            run["stderr"] += "Unexpected writes: " + ", ".join(unexpected)
            extra_timing["unexpected_writes"] = unexpected
    if "workspace_mutations" in run:
        extra_timing["workspace_mutations"] = run["workspace_mutations"]
        extra_timing["workspace_deletions"] = run["workspace_deletions"]
    timing(
        run["status"],
        elapsed_s=run["elapsed_s"],
        return_code=run["return_code"],
        input_tokens=accounting["input_tokens"],
        output_tokens=accounting["output_tokens"],
        total_tokens=accounting["total_tokens"],
        tokens_reported=accounting["tokens_reported"],
        cache_usage=accounting["cache_usage"],
        pair_id=pair_id,
        execution_id=execution_id(case_dir),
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
    from grade_evals import validate_cases_checks

    cases = case_rows(read_json(cases_file))
    errors, _ = validate_cases_checks(cases)
    for case in cases:
        for key in ("skills", "files", "rubric"):
            if not isinstance(case.get(key, []), list):
                errors.append(f"{key} must be a list")
        if not isinstance(case.get("input"), str) or not case["input"].strip():
            errors.append("each input must be a nonempty string")
        if isinstance(case.get("rubric"), list) and not all(isinstance(r, str) and r.strip() for r in case["rubric"]):
            errors.append("invalid rubric")
        turns = case.get("turns", [])
        if not isinstance(turns, list):
            errors.append("turns must be a list")
            continue
        for turn in turns:
            if (
                not isinstance(turn, dict)
                or set(turn) - {"input", "session", "install"}
                or not isinstance(turn.get("input"), str)
                or not turn["input"].strip()
                or turn.get("session", "continue") not in ("continue", "fresh")
            ):
                errors.append("each turn needs input and session continue or fresh")
                continue
            if "install" in turn and (
                turn.get("session") != "fresh"
                or not isinstance(turn["install"], list)
                or not turn["install"]
                or any(
                    not isinstance(name, str) or not name or is_machine_path(name) or has_parent_escape(name)
                    for name in turn["install"]
                )
            ):
                errors.append("install requires workspace skill folders and a fresh session")
        if "timeout" in case and (type(case["timeout"]) is not int or case["timeout"] <= 0):
            errors.append("invalid case timeout")
    if errors:
        raise ValueError(", ".join(errors))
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
    if isinstance(data, dict) and data.get("status") == "ok" and data.get("execution_id") == execution_id(case_dir):
        return data
    return None


def main(argv: list[str] | None = None) -> int:
    with tempfile.TemporaryDirectory(prefix="bmad-pair-") as scratch, contextlib.ExitStack() as stack:
        return run_suite(argv, Path(scratch).resolve(), stack)


Job = tuple[str, dict, Path, Path | None]


def plan_attempts(
    run_dir: Path, configs: list[tuple[str, Path | None]], cases: list[dict], runs_per_case: int, *, alternate: bool
) -> list[Job]:
    """Choose stable attempt paths and execution order before staging subjects."""
    jobs: list[Job] = []
    for config_name, config_skill in configs:
        for c in cases:
            base = run_dir / config_name / safe_name(c["id"])
            for i in range(runs_per_case):
                case_dir = base / f"run-{i + 1}" if runs_per_case > 1 else base
                jobs.append((config_name, c, case_dir, config_skill))

    if alternate:
        # Alternate the first arm across consecutive case/replicate pairs.
        half = len(jobs) // 2
        jobs = [
            job
            for i, pair in enumerate(zip(jobs[:half], jobs[half:], strict=True))
            for job in (pair[::-1] if i % 2 else pair)
        ]
    return jobs


def resume_attempts(run_dir: Path, jobs: list[Job], pairs: dict[int, str], quiet: bool) -> tuple[list[dict], list[Job]]:
    """Preserve valid results and archive each superseded attempt before retrying it."""
    preserved = []
    pending = []
    for job in jobs:
        config, case, folder, _ = job
        relative = folder.relative_to(run_dir)
        timing = load_ok_timing(folder)
        if timing and timing.get("pair_id") == pairs[id(case)] and timing.get("config") == config:
            preserved.append(
                {
                    "case_id": str(case["id"]),
                    "config": config,
                    "status": "ok",
                    "case_dir": str(relative),
                    "elapsed_s": timing.get("elapsed_s", 0),
                    "return_code": timing.get("return_code", 0),
                    "tokens": timing.get("total_tokens", 0),
                    "resumed_skip": True,
                }
            )
            if not quiet:
                print(f"  [preserved] {config}/{case['id']} ({relative})", file=sys.stderr)
        else:
            if folder.exists():
                archive = run_dir / ".history" / uuid.uuid4().hex / relative
                archive.parent.mkdir(parents=True, exist_ok=True)
                folder.rename(archive)
            pending.append(job)
    return preserved, pending


def run_suite(argv: list[str] | None, scratch: Path, stack: contextlib.ExitStack) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    p.add_argument("--cases", type=Path, default=None)
    p.add_argument("--skill-path", type=Path, default=None, help="the skill under test (holds SKILL.md)")
    p.add_argument("--output-dir", type=Path, default=None, help="default: <skill-path>/.eval-results")
    p.add_argument("--mode", choices=("quality", "baseline", "variant", "customization"), default=None)
    p.add_argument(
        "--show-key", action="append", default=[], help="locally display an effective key with --inspect-only"
    )
    p.add_argument("--plan", type=Path, help="customization comparison JSON")
    p.add_argument(
        "--core-scripts",
        type=Path,
        help="trusted Core scripts for customization (default: Core installed alongside Eval)",
    )
    p.add_argument("--inspect-only", action="store_true", help="inspect effective settings without running a harness")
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
    p.add_argument("--timeout", type=int, default=None)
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

    def claim(folder: Path) -> None:
        try:
            stack.enter_context(run_writer(folder))
        except (OSError, ValueError) as exc:
            p.error(str(exc))

    resume_dir: Path | None = None
    run_meta: dict = {}
    if args.resume is not None:
        resume_dir = args.resume.resolve()
        if not resume_dir.is_dir():
            print(f"resume directory not found: {resume_dir}", file=sys.stderr)
            return 2
        claim(resume_dir)
        try:
            run_meta = read_json(resume_dir / "run.json")
        except (OSError, ValueError) as exc:
            p.error(f"invalid run.json in {resume_dir}: {exc}")
        if not isinstance(run_meta, dict) or not isinstance(run_meta.get("attempts"), list):
            p.error("resume requires a recorded attempt plan")
        if args.mode and args.mode != run_meta.get("mode"):
            p.error("resume mode differs from the recorded plan")

    args.timeout = args.timeout if args.timeout is not None else run_meta.get("timeout", 600)
    if args.timeout <= 0:
        p.error("--timeout must be positive")
    if args.harness is None and not harness_name and run_meta.get("harness_file"):
        args.harness = Path(run_meta["harness_file"])
    if not args.project_root and run_meta.get("project_root"):
        args.project_root = Path(run_meta["project_root"])
    cases_arg = args.cases or (Path(run_meta["cases_file"]) if run_meta.get("cases_file") else None)
    skill_arg = args.skill_path or (Path(run_meta["skill_path"]) if run_meta.get("skill_path") else None)
    mode = args.mode or str(run_meta.get("mode") or "quality")
    if args.show_key and not args.inspect_only:
        p.error("--show-key requires --inspect-only")
    arms = {}
    inspection = None
    custom = {}
    scripts = None
    if mode == "customization":
        if args.read_only or args.variant_path or not skill_arg or not args.project_root:
            p.error("customization needs --skill-path and --project-root and fresh workspaces")
        import customization

        plan_path = args.plan or (Path(run_meta["plan_file"]) if run_meta.get("plan_file") else None)
        if not plan_path:
            p.error("customization requires --plan")
        scripts = scratch / "core"
        try:
            core_identity = customization.freeze_core(args.core_scripts, scripts, run_meta if resume_dir else None)
            custom = read_json(plan_path)
            inspection, arms = customization.prepare(
                custom, skill_arg.resolve(), args.project_root.resolve(), scripts, scratch, show_keys=args.show_key
            )
        except (ValueError, OSError, TypeError, subprocess.SubprocessError, AttributeError) as exc:
            p.error(f"cannot prepare customization pair: {exc}")
        if args.inspect_only or inspection["equivalent"]:
            if resume_dir and not args.inspect_only:
                p.error("resolved inputs now equivalent, cannot resume")
            print(json.dumps({"mode": mode, "inspection": inspection, "executed": 0}, indent=2))
            return 0
        if not args.output_dir:
            args.output_dir = args.project_root / RESULTS_DIR
        if args.output_dir.resolve().is_relative_to(skill_arg.resolve()):
            p.error("keep private customization results outside the skill")
    elif args.plan or args.core_scripts or args.inspect_only:
        p.error("use --mode customization with --plan, --core-scripts or --inspect-only")
    if mode not in ("quality", "baseline", "variant", "customization"):
        print(f"invalid mode in run.json: {mode}", file=sys.stderr)
        return 2
    variant_arg = args.variant_path or (Path(run_meta["variant_path"]) if run_meta.get("variant_path") else None)
    raw_runs = args.runs if args.runs is not None else run_meta.get("runs_per_case", custom.get("runs", 1))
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

    selected_case_ids: list[str] | None = custom.get("cases")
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

    configs: list[tuple[str, Path | None]]
    if mode == "customization":
        configs = [(name, skill_path) for name in arms]
    elif mode == "baseline":
        configs = [("skill", skill_path), ("bare", None)]
    elif mode == "variant":
        configs = [("skill", skill_path), ("variant", variant_path)]
    else:
        configs = [("skill", skill_path)]

    try:
        cases = load_cases(cases_file)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"invalid cases file {cases_file}: {e}", file=sys.stderr)
        return 2
    if selected_case_ids is not None:
        wanted = set(selected_case_ids)
        if not wanted or wanted - {str(c["id"]) for c in cases}:
            p.error("empty or unknown --case-ids selection")
        cases = [c for c in cases if str(c.get("id")) in wanted]

    if read_only and any(c.get("turns") for c in cases):
        p.error("multi-turn cases need fresh workspaces, omit --read-only")
    if read_only and any(judge_source(f) for c in cases for f in c.get("files") or []):
        p.error("judge_source requires a captured workspace, omit --read-only")
    try:
        harness, harness_note = resolve_harness(project_root, args.harness, harness_name, core_scripts=scripts)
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

    if args.output_dir:
        for subject in (skill_path, variant_path, *(p for paths, _ in companions.values() for p in paths)):
            if subject and args.output_dir.resolve().is_relative_to(subject):
                if RESULTS_DIR not in args.output_dir.resolve().relative_to(subject).parts:
                    p.error("choose an output directory outside staged skills or under .eval-results")
    if resume_dir is not None:
        run_dir = resume_dir
        run_id = str(run_meta.get("run_id") or resume_dir.name)
        started_at = str(run_meta.get("started_at") or utc_now_iso())
    else:
        run_id, run_dir = make_run_dir(
            args.output_dir or results_dir_for(skill_path),
            safe_name(args.label + (f"-{harness_name}" if harness_name else "")),
        )
        claim(run_dir)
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
    if inspection:
        run_record.update(inspection=inspection, plan_file=str(plan_path.resolve()), **core_identity)
    if harness_name:
        run_record["harness_name"] = harness_name
    if selected_case_ids:
        run_record["case_ids"] = selected_case_ids
    if resume_dir is not None:
        run_record["resumed_at"] = utc_now_iso()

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
                c.get("files", []), fixture_root, cases_file.parent, scratch / "fixtures"
            )
    except (subprocess.SubprocessError, OSError, ValueError) as e:
        detail = getattr(e, "stderr", b"") or b""
        print(f"could not resolve fixture: {e} {detail.decode(errors='replace').strip()}", file=sys.stderr)
        return 2

    jobs = plan_attempts(run_dir, configs, cases, runs_per_case, alternate=bool(arms))
    # Freeze the same bytes for hashing and staging, including linked files and directories.
    paths = {skill_path, *(f for paths, _ in companions.values() for f in paths)}
    if variant_path:
        paths.add(variant_path)
    try:
        staged = {path: stage_skill(path, scratch, f"subjects/{i}") for i, path in enumerate(sorted(paths))}
        subjects = {str(path): digest(inventory(copy)) for path, copy in staged.items()}
    except (OSError, ValueError) as exc:
        p.error(f"cannot stage skill inputs: {exc}")
    pairs = {
        id(c): digest(
            [
                c,
                inspection,
                [(dst, file_digest(src)) for src, dst in fixtures[id(c)]],
                [(f.name, subjects[str(f)]) for f in companions[id(c)][0]],
                harness,
                c.get("timeout", args.timeout),
                read_only,
            ]
        )
        for c in cases
    }
    plan = [
        {
            "path": folder.relative_to(run_dir).as_posix(),
            "config": name,
            "case_id": str(c["id"]),
            "pair_id": pairs[id(c)],
        }
        for name, c, folder, _ in jobs
    ]
    run_record.update(
        attempts=plan,
        project_root=str(project_root) if project_root else None,
        harness_file=str(args.harness.resolve()) if args.harness else None,
        timeout=args.timeout,
        subjects=subjects,
        runner=digest(
            [
                file_digest(Path(__file__)),
                file_digest(SCRIPT_DIR / "eval_common.py"),
                file_digest(SCRIPT_DIR / "customization.py") if arms else None,
            ]
        ),
    )
    if resume_dir:
        changed = [
            key
            for key in ("attempts", "mode", "project_root", "subjects", "runner", "cases_file", "runs_per_case")
            if run_meta.get(key) != run_record.get(key)
        ]
        if changed:
            p.error("resume inputs differ or were never recorded (" + ", ".join(changed) + "). Start a new run.")
    write_json(run_dir / "run.json", run_record)
    preserved_results, pending_jobs = resume_attempts(run_dir, jobs, pairs, args.quiet) if resume_dir else ([], jobs)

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
                    staged[config_skill] if config_skill else None,
                    fixtures[id(c)],
                    [staged[path] for path in companions[id(c)][0]],
                    pool=pool,
                    arm=arms.get(config_name),
                    allow_outputs=tuple(custom.get("allow_outputs", [])),
                    subject_name=skill_path.name,
                    pair_id=pairs[id(c)],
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
    if inspection:
        summary["inspection"] = inspection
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
