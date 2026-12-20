#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Offline-clean eval grader: Tier-0 deterministic checks, Tier-1/Tier-2 CLI LLM-as-judge,
blind position-swapped pairwise A/B comparison, and human-label judge calibration.

All LLM judging runs through `bmad-eval` CLI harnesses configured in customization
(`[workflow.harnesses.<name>]`) or `--judge-harness <json>` — zero network calls and zero
hardcoded model IDs.

Modes:
  Mode A — Grade a run folder:
    uv run grade_evals.py <run-dir> [--cases CASES.json]
      [--judge NAME | --judge-harness JSON]
      [--tier2-judge NAME | --tier2-judge-harness JSON]
      [--judge-guidance FILE] [--confidence-threshold 0.85]
      [--workers N] [--tier0-only] [--force]

  Validate `checks[]` schema only (no run dir):
    uv run grade_evals.py --cases CASES.json --tier0-only

  Mode B — Blind position-swapped pairwise A/B comparison:
    uv run grade_evals.py --compare <config-a-dir> <config-b-dir>
      [--cases CASES.json] (--judge NAME | --judge-harness JSON)
      [--judge-guidance FILE] [--output comparison.json] [--workers N]

  Mode C — Judge calibration against human-labeled golden verdicts:
    uv run grade_evals.py --calibrate <run-dir> --labels <human-labels.json>

Output is one JSON object on stdout. Exit 0 on success, 1 on grading/comparison errors,
2 on usage or schema validation errors, 3 on judge backend/preflight abort.
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

sys.dont_write_bytecode = True

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from eval_common import (  # noqa: E402
    SKILL_ROOT,
    build_argv,
    build_case_env,
    contained,
    digest,
    evidence_id,
    execution_id,
    extract_transcript_summary,
    extract_transcript_text,
    file_digest,
    find_project_root,
    git_clean_env,
    has_parent_escape,
    install_browser_blocker_shims,
    inventory,
    is_inside_cwd_subdir,
    is_machine_path,
    judge_source,
    make_home,
    planned_attempts,
    read_json,
    resolve_harness,
    safe_name,
    unexpected_changes,
    utc_now_iso,
    validate_harness,
    validate_ids,
    write_json,
)

GRADER_CONTRACT_PATH = SKILL_ROOT / "references" / "grader.md"
COMPARATOR_CONTRACT_PATH = SKILL_ROOT / "references" / "comparator.md"
DEFAULT_JUDGE_GUIDANCE_FILENAME = "judge.md"
MAX_JUDGE_GUIDANCE_CHARS = 32000
IGNORE_PREFIXES = (".git/", ".agents/", ".claude/", ".codex/", ".cursor/", ".gemini/", "_bmad/scripts/")
WORKSPACE_HARNESS_PREFIXES = (".git/", ".agents/", ".claude/", ".codex/", ".cursor/", ".gemini/")
MAX_ARTIFACT_PREVIEW_CHARS = 16000
MAX_WORKSPACE_PREVIEW_CHARS = 64000
MAX_ARTIFACT_FILES = 60
MAX_TEXT_READ_BYTES = 2 * 1024 * 1024
PRIMARY_DELIVERABLE_EXTS = frozenset(
    {
        ".md",
        ".markdown",
        ".mdx",
        ".toml",
        ".yaml",
        ".yml",
        ".json",
        ".jsonl",
        ".txt",
        ".rst",
        ".csv",
        ".tsv",
        ".xml",
        ".html",
        ".htm",
        ".css",
        ".sql",
        ".ini",
        ".cfg",
        ".conf",
        ".env",
        ".jinja",
        ".j2",
        ".tmpl",
        ".py",
        ".sh",
        ".bash",
        ".zsh",
        ".ps1",
        ".bat",
        ".js",
        ".mjs",
        ".cjs",
        ".jsx",
        ".ts",
        ".tsx",
        ".go",
        ".rs",
        ".rb",
        ".java",
        ".kt",
        ".c",
        ".h",
        ".cpp",
        ".hpp",
        ".cs",
        ".php",
        ".swift",
        ".lua",
    }
)
BINARY_ARTIFACT_EXTS = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".bmp",
        ".tiff",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".7z",
        ".rar",
        ".whl",
        ".jar",
        ".so",
        ".dylib",
        ".dll",
        ".exe",
        ".bin",
        ".wasm",
        ".pyc",
        ".pyo",
        ".class",
        ".o",
        ".a",
        ".ttf",
        ".otf",
        ".woff",
        ".woff2",
        ".mp3",
        ".mp4",
        ".wav",
        ".mov",
        ".avi",
        ".sqlite",
        ".sqlite3",
        ".db",
    }
)
NOISE_DIR_PARTS = frozenset(
    {
        "__pycache__",
        "node_modules",
        ".venv",
        "venv",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        ".tox",
        ".nox",
    }
)
NOISE_FILENAMES = frozenset(
    {
        ".DS_Store",
        "Thumbs.db",
        "package-lock.json",
        "pnpm-lock.yaml",
        "yarn.lock",
        "uv.lock",
        "Cargo.lock",
        "poetry.lock",
        "Gemfile.lock",
        "composer.lock",
    }
)
NOISE_SUFFIXES = (".min.js", ".min.css", ".map", ".log", ".lock")
JSON_FENCE_RE = re.compile(r"^```(?:json)?\s*\n(.*?)\n```\s*$", re.DOTALL)
CMD_PLACEHOLDER_RE = re.compile(r"\{(?:cwd|project_root|case_dir)\}")
RUN_DIR_RE = re.compile(r"^run-\d+$")
SUPPORTED_CHECK_TYPES = (
    "file_exists",
    "file_not_exists",
    "glob_not_exists",
    "file_contains",
    "file_not_contains",
    "file_unchanged",
    "no_workspace_mutations",
    "command",
)

FALLBACK_GRADER_CONTRACT = (
    "Grade each rubric expectation independently using concrete evidence from the transcript and workspace files. "
    "Cite specific evidence (quotes, file paths, or tool-call indices) BEFORE deciding `passed`. "
    "No partial credit, no verbosity bias, no self-preference; burden of proof is on passing."
)
FALLBACK_COMPARATOR_CONTRACT = (
    "Compare Output A and Output B strictly on merit against the task prompt and rubric criteria. "
    "Ignore output length alone, formatting polish without substance, and presentation order. "
    "Cite specific evidence for Output A and Output B BEFORE choosing a winner: 'A', 'B', or 'tie'."
)


# --- path & cases helpers ----------------------------------------------------


def _safe_read_json_dict(path: Path) -> dict:
    if not path.is_file():
        return {}
    try:
        data = read_json(path)
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _load_run_metadata(target_dir: Path | None) -> dict:
    if target_dir is None:
        return {}
    resolved = target_dir.resolve()
    for candidate in (resolved / "run.json", resolved.parent / "run.json"):
        data = _safe_read_json_dict(candidate)
        if data:
            return data
    return {}


def _normalize_ignore_prefix(raw_dir: object) -> str | None:
    if not isinstance(raw_dir, str) or not raw_dir.strip():
        return None
    stripped = raw_dir.strip()
    if is_machine_path(stripped) or has_parent_escape(stripped):
        return None
    posix = Path(stripped).as_posix().strip("/")
    if not posix or posix == ".":
        return None
    return posix + "/"


def _extra_ignore_prefixes_from_meta(*metas: dict) -> tuple[str, ...]:
    prefixes: list[str] = []
    for meta in metas:
        pref = _normalize_ignore_prefix(meta.get("skill_dir"))
        if pref and pref not in prefixes:
            prefixes.append(pref)
    return tuple(prefixes)


def load_cases_file(cases_path: Path) -> list[dict]:
    data = read_json(cases_path)
    if isinstance(data, dict) and "cases" in data:
        cases = data["cases"]
    elif isinstance(data, list):
        cases = data
    else:
        raise ValueError("cases file must be a list or {'cases': [...]}")
    if not isinstance(cases, list):
        raise ValueError("'cases' must be a list")
    return [c for c in cases if isinstance(c, dict)]


def _check_label(check: dict) -> str:
    explicit = check.get("text")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    ctype = str(check.get("type") or "")
    if ctype == "file_exists":
        return f"File exists: {check.get('path')}"
    if ctype == "file_not_exists":
        return f"File does not exist: {check.get('path')}"
    if ctype == "glob_not_exists":
        return f"No paths match glob: {check.get('pattern')}"
    if ctype == "file_contains":
        kind = "regex " if check.get("regex") else ""
        return f"{check.get('path')} contains {kind}{check.get('pattern')!r}"
    if ctype == "file_not_contains":
        kind = "regex " if check.get("regex") else ""
        return f"{check.get('path')} does not contain {kind}{check.get('pattern')!r}"
    if ctype == "file_unchanged":
        return f"File unchanged from fixture: {check.get('path')}"
    if ctype == "no_workspace_mutations":
        return "Only declared outputs were added" if check.get("allow_outputs") else "No workspace mutations occurred"
    if ctype == "command":
        cmd = check.get("cmd") if isinstance(check.get("cmd"), list) else []
        expect_exit = check.get("expect_exit", 0)
        return f"Command exits {expect_exit}: {' '.join(map(str, cmd))}"
    return f"Tier-0 check ({ctype})"


def validate_check_spec(check: object, *, case_id: str = "", index: int = 0) -> list[str]:
    """Validate one `checks[]` entry against the supported Tier-0 schema."""
    prefix = f"case {case_id or '?'} checks[{index}]"
    if not isinstance(check, dict):
        return [f"{prefix}: check entry must be a JSON object"]
    ctype = check.get("type")
    if not isinstance(ctype, str) or ctype not in SUPPORTED_CHECK_TYPES:
        return [f"{prefix}: unsupported check type {ctype!r} (expected one of {', '.join(SUPPORTED_CHECK_TYPES)})"]
    errors: list[str] = []
    if "text" in check and (not isinstance(check["text"], str) or not check["text"].strip()):
        errors.append(f"{prefix}: 'text' must be a non-empty string when provided")

    def require_rel_path(key: str) -> None:
        val = check.get(key)
        if not isinstance(val, str) or not val.strip():
            errors.append(f"{prefix} ({ctype}): requires non-empty string {key!r}")
        elif is_machine_path(val) or has_parent_escape(val):
            errors.append(f"{prefix} ({ctype}): {key!r} must be a relative workspace path without '..': {val!r}")

    if ctype in ("file_exists", "file_not_exists"):
        require_rel_path("path")
    elif ctype == "glob_not_exists":
        pat = check.get("pattern")
        if not isinstance(pat, str) or not pat.strip():
            errors.append(f"{prefix} ({ctype}): requires non-empty string 'pattern'")
        elif is_machine_path(pat) or has_parent_escape(pat):
            errors.append(f"{prefix} ({ctype}): 'pattern' must be relative without '..': {pat!r}")
    elif ctype in ("file_contains", "file_not_contains"):
        require_rel_path("path")
        pat = check.get("pattern")
        if not isinstance(pat, str) or not pat:
            errors.append(f"{prefix} ({ctype}): requires non-empty string 'pattern'")
        regex_flag = check.get("regex", False)
        if not isinstance(regex_flag, bool):
            errors.append(f"{prefix} ({ctype}): 'regex' must be a boolean")
        elif regex_flag and isinstance(pat, str) and pat:
            try:
                re.compile(pat)
            except re.error as err:
                errors.append(f"{prefix} ({ctype}): invalid regex {pat!r}: {err}")
        ignore_case = check.get("ignore_case", False)
        if not isinstance(ignore_case, bool):
            errors.append(f"{prefix} ({ctype}): 'ignore_case' must be a boolean")
    elif ctype == "file_unchanged":
        require_rel_path("path")
        if "fixture" in check and check["fixture"] is not None:
            fix = check["fixture"]
            if not isinstance(fix, str) or not fix.strip():
                errors.append(f"{prefix} ({ctype}): 'fixture' must be a non-empty string when provided")
            elif is_machine_path(fix) or has_parent_escape(fix):
                errors.append(f"{prefix} ({ctype}): 'fixture' must be a relative path without '..': {fix!r}")
    elif ctype == "no_workspace_mutations":
        outputs = check.get("allow_outputs", [])
        if not isinstance(outputs, list) or any(
            not isinstance(v, str) or not v.strip() or is_machine_path(v) or has_parent_escape(v) or "\\" in v
            for v in outputs
        ):
            errors.append(f"{prefix} ({ctype}): allow_outputs must be a list of relative output patterns")
    elif ctype == "command":
        cmd = check.get("cmd")
        if not isinstance(cmd, list) or not cmd or not all(isinstance(tok, str) and tok for tok in cmd):
            errors.append(f"{prefix} (command): 'cmd' must be a non-empty list of non-empty strings (shell=False)")
        expect_exit = check.get("expect_exit", 0)
        if isinstance(expect_exit, bool) or not isinstance(expect_exit, int):
            errors.append(f"{prefix} (command): 'expect_exit' must be an integer")
        if "timeout" in check:
            tval = check["timeout"]
            if isinstance(tval, bool) or not isinstance(tval, (int, float)) or tval <= 0:
                errors.append(f"{prefix} (command): 'timeout' must be a positive number")
        for opt_key in ("stdout_contains", "stdout_not_contains"):
            if opt_key in check and check[opt_key] is not None and not isinstance(check[opt_key], str):
                errors.append(f"{prefix} (command): {opt_key!r} must be a string")
    return errors


def validate_cases_checks(cases: list[dict]) -> tuple[list[str], dict[str, int]]:
    """Validate `checks[]` on every case; return (errors, check_type_counts)."""
    errors: list[str] = []
    counts: dict[str, int] = {}
    for case in cases:
        cid = str(case.get("id") or "unnamed")
        checks = case.get("checks")
        if checks is None:
            continue
        if not isinstance(checks, list):
            errors.append(f"case {cid}: 'checks' must be a list")
            continue
        for idx, chk in enumerate(checks):
            chk_errors = validate_check_spec(chk, case_id=cid, index=idx)
            errors.extend(chk_errors)
            if not chk_errors and isinstance(chk, dict):
                ctype = str(chk["type"])
                counts[ctype] = counts.get(ctype, 0) + 1
    return errors, counts


# --- Tier-0 deterministic check runner --------------------------------------


def _resolve_fixture_path(
    fixture_rel: str,
    *,
    project_root: Path | None,
    cases_dir: Path | None,
) -> Path | None:
    if is_machine_path(fixture_rel) or has_parent_escape(fixture_rel):
        return None
    roots = [r for r in (project_root, cases_dir) if r is not None]
    for root in roots:
        try:
            candidate = contained(root, fixture_rel)
        except ValueError:
            continue
        if candidate.is_file():
            return candidate
    return None


def _staged_fixture_destinations(case_data: dict) -> dict[str, str]:
    """Map workspace-relative posix paths of staged `files[]` to their source path strings."""
    out: dict[str, str] = {}
    for entry in case_data.get("files") or []:
        if isinstance(entry, dict):
            src = str(entry.get("from") or "")
            dest = str(entry.get("to") or "")
            if src:
                if not dest:
                    dest = Path(unquote(src)).name if src.startswith("https://github.com/") else src
                out[Path(dest).as_posix()] = src
        elif isinstance(entry, str) and entry:
            if entry.startswith("https://github.com/"):
                out[Path(unquote(entry)).name] = entry
            else:
                out[Path(entry).as_posix()] = entry
    return out


def _fixture_baseline(check, case_data, case_dir, project_root, cases_dir) -> tuple[str, str | None]:
    """Bind both the verdict and grade cache to the same reference bytes."""
    rel = Path(check["path"]).as_posix()
    staged = _staged_fixture_destinations(case_data).get(rel)
    reference = check.get("fixture") or staged
    if not reference:
        return "", None
    if staged and Path(reference) == Path(staged):
        before = case_dir / "before.json"
        if before.exists() or not (case_dir / "cwd").is_dir():
            return staged, _safe_read_json_dict(before).get(rel)
    # A separate expected file, or an older attempt without a snapshot.
    path = _resolve_fixture_path(reference, project_root=project_root, cases_dir=cases_dir)
    return reference, file_digest(path) if path else None


def _match_glob_parts(path_parts: tuple[str, ...], pat_parts: tuple[str, ...]) -> bool:
    if not pat_parts:
        return not path_parts
    head, rest = pat_parts[0], pat_parts[1:]
    if head == "**":
        return _match_glob_parts(path_parts, rest) or (
            bool(path_parts) and _match_glob_parts(path_parts[1:], pat_parts)
        )
    if not path_parts:
        return False
    return fnmatch.fnmatchcase(path_parts[0], head) and _match_glob_parts(path_parts[1:], rest)


def _staged_glob_matches(staged: dict[str, str], pattern: str) -> list[str]:
    all_paths: set[str] = set()
    for rel_posix in staged:
        p = PurePosixPath(rel_posix)
        all_paths.add(p.as_posix())
        for anc in p.parents:
            if anc != PurePosixPath("."):
                all_paths.add(anc.as_posix())
    pat_parts = PurePosixPath(pattern).parts
    return sorted(p for p in all_paths if _match_glob_parts(PurePosixPath(p).parts, pat_parts))


def _tier0_result(text: str, evidence: str, passed: bool) -> dict[str, object]:
    return {
        "text": text,
        "tier": "tier0",
        "evidence": evidence,
        "confidence": 1.0,
        "passed": passed,
    }


def run_tier0_check(
    check: dict,
    *,
    case_dir: Path,
    case_data: dict,
    timing: dict,
    project_root: Path | None,
    cases_dir: Path | None,
    default_timeout: int = 60,
    extra_ignore_prefixes: tuple[str, ...] = (),
    verification_copy: bool = False,
    fixture_baseline: tuple[str, str | None] | None = None,
) -> dict[str, object]:
    """Execute one validated Tier-0 deterministic check and return an evidence-first expectation."""
    label = _check_label(check)
    ctype = str(check["type"])
    cwd_dir = case_dir / "cwd"
    harness_prefixes = (*WORKSPACE_HARNESS_PREFIXES, *extra_ignore_prefixes)

    if (
        ctype in ("file_not_exists", "glob_not_exists")
        and not cwd_dir.is_dir()
        and timing.get("workspace_mutations") != []
    ):
        return _tier0_result(label, "Missing workspace or mutation receipt", False)
    if ctype == "file_exists":
        rel = str(check["path"])
        try:
            target = contained(cwd_dir, rel)
        except ValueError as err:
            return _tier0_result(label, str(err), False)
        if cwd_dir.is_dir() and target.is_file():
            return _tier0_result(label, f"{rel} exists in cwd/ ({target.stat().st_size} bytes)", True)
        staged = _staged_fixture_destinations(case_data)
        if (
            not cwd_dir.is_dir()
            and timing.get("status") == "ok"
            and timing.get("workspace_mutations") == []
            and Path(rel).as_posix() in staged
        ):
            return _tier0_result(
                label, f"Read-only run reported status=ok with zero mutations; staged file {rel} remained present", True
            )
        return _tier0_result(label, f"{rel} not found in cwd/", False)

    if ctype == "file_not_exists":
        rel = str(check["path"])
        try:
            target = contained(cwd_dir, rel)
        except ValueError as err:
            return _tier0_result(label, str(err), False)
        if cwd_dir.is_dir() and (target.exists() or target.is_symlink()):
            return _tier0_result(label, f"Unexpected path exists in cwd/: {rel}", False)
        if not cwd_dir.is_dir() and timing.get("status") == "ok" and timing.get("workspace_mutations") == []:
            staged = _staged_fixture_destinations(case_data)
            rel_posix = Path(rel).as_posix()
            if rel_posix in staged or any(p.startswith(rel_posix.rstrip("/") + "/") for p in staged):
                return _tier0_result(
                    label,
                    f"Read-only run reported status=ok with zero mutations; staged path {rel_posix} remained present",
                    False,
                )
        return _tier0_result(label, f"{rel} does not exist in cwd/", True)

    if ctype == "glob_not_exists":
        pattern = str(check["pattern"])
        if not cwd_dir.is_dir():
            if timing.get("status") == "ok" and timing.get("workspace_mutations") == []:
                staged = _staged_fixture_destinations(case_data)
                staged_matches = _staged_glob_matches(staged, pattern)
                if staged_matches:
                    sample = ", ".join(staged_matches[:5])
                    more = f" (+{len(staged_matches) - 5} more)" if len(staged_matches) > 5 else ""
                    return _tier0_result(
                        label,
                        f"Read-only run reported status=ok with zero mutations; glob {pattern!r} matched {len(staged_matches)} staged path(s): {sample}{more}",
                        False,
                    )
            return _tier0_result(label, f"No paths matched glob {pattern!r} (no cwd/ directory)", True)
        matches = sorted(
            p.relative_to(cwd_dir).as_posix()
            for p in cwd_dir.glob(pattern)
            if ".git" not in p.relative_to(cwd_dir).parts
        )
        if matches:
            sample = ", ".join(matches[:5])
            more = f" (+{len(matches) - 5} more)" if len(matches) > 5 else ""
            return _tier0_result(label, f"Glob {pattern!r} matched {len(matches)} path(s): {sample}{more}", False)
        return _tier0_result(label, f"No paths matched glob {pattern!r} in cwd/", True)

    if ctype in ("file_contains", "file_not_contains"):
        rel = str(check["path"])
        pattern = str(check["pattern"])
        use_regex = bool(check.get("regex", False))
        ignore_case = bool(check.get("ignore_case", False))
        try:
            target = contained(cwd_dir, rel)
        except ValueError as err:
            return _tier0_result(label, str(err), False)
        if not cwd_dir.is_dir() or not target.is_file():
            return _tier0_result(label, f"File {rel!r} not found in cwd/", False)
        content = target.read_text(encoding="utf-8-sig", errors="replace")
        lines = content.splitlines()
        matched = False
        match_evidence = ""
        if use_regex:
            flags = re.IGNORECASE if ignore_case else 0
            m = re.search(pattern, content, flags=flags)
            if m is not None:
                matched = True
                line_no = content.count("\n", 0, m.start()) + 1
                snippet = m.group(0).replace("\n", "\\n")[:160]
                match_evidence = f"{rel}:{line_no} matched regex {pattern!r}: {snippet!r}"
        else:
            haystack = content.lower() if ignore_case else content
            needle = pattern.lower() if ignore_case else pattern
            idx = haystack.find(needle)
            if idx != -1:
                matched = True
                line_no = content.count("\n", 0, idx) + 1
                line_text = lines[line_no - 1].strip()[:160] if line_no <= len(lines) else pattern[:160]
                match_evidence = f"{rel}:{line_no} contains {pattern!r}: {line_text!r}"
        if ctype == "file_contains":
            if matched:
                return _tier0_result(label, match_evidence, True)
            return _tier0_result(label, f"{rel} did not match {pattern!r}", False)
        if matched:
            return _tier0_result(label, f"Forbidden match in {match_evidence}", False)
        return _tier0_result(label, f"{rel} does not contain {pattern!r}", True)

    if ctype == "file_unchanged":
        rel = Path(check["path"]).as_posix()
        fixture_rel, expected = fixture_baseline or _fixture_baseline(
            check, case_data, case_dir, project_root, cases_dir
        )
        if not fixture_rel:
            return _tier0_result(
                label, f"No 'fixture' specified and {rel!r} not found in case files[] to compare against", False
            )
        if not cwd_dir.is_dir():
            muts = timing.get("workspace_mutations")
            if (
                timing.get("status") == "ok"
                and isinstance(muts, list)
                and not any(isinstance(m, str) and m.startswith("<") for m in muts)
                and rel not in muts
                and _staged_fixture_destinations(case_data).get(rel) == fixture_rel
            ):
                return _tier0_result(label, f"Read-only run reported no mutation of staged {rel}", True)
            return _tier0_result(label, f"No captured file to compare with {fixture_rel}", False)
        if not expected:
            return _tier0_result(label, f"Missing reference digest for {fixture_rel}", False)
        try:
            target = contained(cwd_dir, rel)
        except ValueError as err:
            return _tier0_result(label, str(err), False)
        if not target.is_file() or target != cwd_dir.resolve() / rel:
            return _tier0_result(label, f"{rel} is missing or linked in cwd/", False)
        if file_digest(target) == expected:
            return _tier0_result(label, f"{rel} is byte-identical to {fixture_rel}", True)
        return _tier0_result(label, f"{rel} was modified compared to {fixture_rel}", False)

    if ctype == "no_workspace_mutations":
        if not timing:
            return _tier0_result(label, "timing.json not found for attempt", False)
        status = timing.get("status")
        if status != "ok":
            return _tier0_result(label, f"timing.json status is {status!r} (expected 'ok')", False)
        if "workspace_mutations" in timing:
            muts = timing.get("workspace_mutations")
            if isinstance(muts, list) and not muts:
                return _tier0_result(label, "timing.json status=ok with empty workspace_mutations", True)
            return _tier0_result(label, f"timing.json recorded workspace_mutations: {muts}", False)
        # Non---read-only run: verify cwd/ matches staged fixtures outside harness skill folders.
        if not cwd_dir.is_dir():
            return _tier0_result(label, "Missing workspace and mutation receipt", False)
        if (case_dir / "before.json").exists():
            before = read_json(case_dir / "before.json")
            after = inventory(cwd_dir)
            changes = unexpected_changes(before, after, check.get("allow_outputs", []))
            return _tier0_result(label, f"Unexpected paths: {changes[:10]}", not changes)
        expected = _staged_fixture_destinations(case_data)
        actual_files: set[str] = set()
        for path in sorted(cwd_dir.rglob("*")):
            if not (path.is_file() or path.is_symlink()):
                continue
            rel_posix = path.relative_to(cwd_dir).as_posix()
            if any(rel_posix == p.rstrip("/") or rel_posix.startswith(p) for p in harness_prefixes):
                continue
            actual_files.add(rel_posix)
        extra = sorted(actual_files - set(expected))
        missing = sorted(set(expected) - actual_files)
        modified: list[str] = []
        for rel_posix in sorted(actual_files & set(expected)):
            actual_path = cwd_dir / rel_posix
            if actual_path.is_symlink():
                modified.append(rel_posix)
                continue
            fix_src = expected[rel_posix]
            if fix_src.startswith("https://"):
                return _tier0_result(label, "Missing original fixture snapshot", False)
            fix_path = _resolve_fixture_path(fix_src, project_root=project_root, cases_dir=cases_dir)
            if fix_path is None or actual_path.read_bytes() != fix_path.read_bytes():
                modified.append(rel_posix)
        issues: list[str] = []
        if extra:
            issues.append(f"added: {', '.join(extra[:5])}")
        if missing:
            issues.append(f"deleted: {', '.join(missing[:5])}")
        if modified:
            issues.append(f"modified: {', '.join(modified[:5])}")
        if issues:
            return _tier0_result(label, "Workspace mutations detected in cwd/ (" + "; ".join(issues) + ")", False)
        return _tier0_result(
            label,
            f"timing.json status=ok; all {len(expected)} staged fixture(s) untouched and zero extra files in cwd/",
            True,
        )

    if ctype == "command":
        if not cwd_dir.is_dir():
            return _tier0_result(label, "cwd/ directory not found for command check", False)
        if not verification_copy:
            with tempfile.TemporaryDirectory(prefix="bmad-check-") as tmp:
                copy = Path(tmp)
                shutil.copytree(cwd_dir, copy / "cwd", symlinks=True)
                for name in (
                    "transcript.jsonl",
                    "timing.json",
                    "prompt.txt",
                    "case.json",
                    "turns.json",
                    "before.json",
                    "after.json",
                ):
                    if (case_dir / name).is_file():
                        shutil.copy2(case_dir / name, copy / name)
                return run_tier0_check(
                    check,
                    case_dir=copy,
                    case_data=case_data,
                    timing=timing,
                    project_root=project_root,
                    cases_dir=cases_dir,
                    default_timeout=default_timeout,
                    verification_copy=True,
                )
        raw_cmd = [str(tok) for tok in check["cmd"]]
        expect_exit = int(check.get("expect_exit", 0))
        cmd_timeout = float(check.get("timeout", default_timeout))
        values = {
            "{cwd}": str(cwd_dir.resolve()),
            "{project_root}": str((project_root or cwd_dir).resolve()),
            "{case_dir}": str(case_dir.resolve()),
        }
        argv = [CMD_PLACEHOLDER_RE.sub(lambda m: values[m.group(0)], tok) for tok in raw_cmd]
        try:
            proc = subprocess.run(
                argv,
                cwd=str(cwd_dir),
                env=git_clean_env(),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                shell=False,
                timeout=cmd_timeout,
            )
        except FileNotFoundError as err:
            return _tier0_result(label, f"command executable not found: {err}", False)
        except subprocess.TimeoutExpired:
            return _tier0_result(label, f"command timed out after {cmd_timeout}s: {' '.join(argv[:4])}", False)

        out_tail = (proc.stdout or "").strip()[-400:]
        err_tail = (proc.stderr or "").strip()[-400:]
        detail = out_tail or err_tail
        if proc.returncode != expect_exit:
            msg = f"exited {proc.returncode} (expected {expect_exit})"
            if detail:
                msg += f"; output: {detail}"
            return _tier0_result(label, msg, False)
        stdout_contains = check.get("stdout_contains")
        if isinstance(stdout_contains, str) and stdout_contains not in (proc.stdout or ""):
            return _tier0_result(
                label,
                f"exited {proc.returncode}, but stdout did not contain {stdout_contains!r}; stdout: {out_tail}",
                False,
            )
        stdout_not_contains = check.get("stdout_not_contains")
        if isinstance(stdout_not_contains, str) and stdout_not_contains in (proc.stdout or ""):
            return _tier0_result(
                label,
                f"exited {proc.returncode}, but stdout contained forbidden text {stdout_not_contains!r}",
                False,
            )
        msg = f"exited {proc.returncode} (expected {expect_exit})"
        if out_tail:
            msg += f"; stdout: {out_tail[:200]}"
        return _tier0_result(label, msg, True)

    return _tier0_result(label, f"Unsupported check type: {ctype}", False)


# --- workspace artifact & judge harness helpers -----------------------------


def _has_nul_byte(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            return b"\x00" in fh.read(4096)
    except OSError:
        return False


def _artifact_priority(rel: str, path: Path, *, is_binary: bool) -> int:
    """Rank workspace files so primary deliverables claim preview budget before noise/binaries."""
    if is_binary:
        return 3
    parts = Path(rel).parts
    name = path.name
    lower_name = name.lower()
    if (
        any(part in NOISE_DIR_PARTS for part in parts[:-1])
        or name in NOISE_FILENAMES
        or any(lower_name.endswith(sfx) for sfx in NOISE_SUFFIXES)
    ):
        return 2
    if path.suffix.lower() in PRIMARY_DELIVERABLE_EXTS:
        return 0
    return 1


def _truncate_head_tail(text: str, max_chars: int) -> str:
    """Return `text` intact within `max_chars`; otherwise preserve 70% head + marker + 30% tail."""
    if len(text) <= max_chars:
        return text
    if max_chars <= 0:
        return f"[... truncated {len(text)} chars (workspace preview budget exhausted) ...]"
    est_marker = f"\n[... truncated {len(text)} chars ...]\n"
    if max_chars <= len(est_marker) + 4:
        return f"[... truncated {len(text)} chars ...]"
    content_budget = max_chars - len(est_marker)
    head_len = max(1, int(content_budget * 0.7))
    tail_len = max(1, content_budget - head_len)
    if head_len + tail_len >= len(text):
        return text
    omitted = len(text) - head_len - tail_len
    marker = f"\n[... truncated {omitted} chars ...]\n"
    return text[:head_len] + marker + text[-tail_len:]


def _preview_large_text_file(path: Path, size: int, max_chars: int) -> str:
    """Head+tail preview for oversized text files (> MAX_TEXT_READ_BYTES) without reading whole file."""
    if max_chars <= 0:
        return f"[... truncated ~{size} bytes (workspace preview budget exhausted) ...]"
    est_marker = f"\n[... truncated ~{size} bytes ...]\n"
    if max_chars <= len(est_marker) + 4:
        return f"[... truncated ~{size} bytes ...]"
    content_budget = max_chars - len(est_marker)
    head_len = max(1, int(content_budget * 0.7))
    tail_len = max(1, content_budget - head_len)
    sample_bytes = max(4096, max_chars * 4)
    try:
        with path.open("rb") as fh:
            head_raw = fh.read(sample_bytes)
            fh.seek(max(0, size - sample_bytes))
            tail_raw = fh.read(sample_bytes)
    except OSError:
        return "<unreadable>"
    if b"\x00" in head_raw[:4096]:
        return f"<binary file, {size} bytes>"
    # Match read_text's universal newlines before applying the character budgets.
    head_text = head_raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")[:head_len]
    tail_text = tail_raw.decode("utf-8", errors="replace").replace("\r\n", "\n").replace("\r", "\n")[-tail_len:]
    omitted_bytes = max(0, size - len(head_text.encode("utf-8")) - len(tail_text.encode("utf-8")))
    marker = f"\n[... truncated ~{omitted_bytes} bytes ...]\n"
    return head_text + marker + tail_text


def _allocate_tier_caps(lengths: list[int], budget: int, per_file_cap: int) -> list[int]:
    """Allocate char caps across one priority tier using water-filling so small deliverables aren't starved."""
    n = len(lengths)
    if n == 0 or budget <= 0 or per_file_cap <= 0:
        return [0] * n
    desired = [min(length, per_file_cap) for length in lengths]
    if sum(desired) <= budget:
        return desired
    caps = [0] * n
    order = sorted(range(n), key=lambda i: (desired[i], i))
    remaining = budget
    for pos, idx in enumerate(order):
        left = n - pos
        fair_share = remaining // left
        alloc = min(desired[idx], fair_share)
        caps[idx] = alloc
        remaining -= alloc
    return caps


def collect_workspace_artifacts(
    case_dir: Path,
    *,
    max_file_chars: int = MAX_ARTIFACT_PREVIEW_CHARS,
    max_total_chars: int = MAX_WORKSPACE_PREVIEW_CHARS,
    max_files: int = MAX_ARTIFACT_FILES,
    extra_ignore_prefixes: tuple[str, ...] = (),
) -> list[dict[str, object]]:
    """Collect workspace files outside harness/staged-skill directories with prioritized budgeting."""
    cwd_dir = case_dir / "cwd"
    if not cwd_dir.is_dir():
        return []

    ignore_prefixes = (*IGNORE_PREFIXES, *extra_ignore_prefixes)
    before = _safe_read_json_dict(case_dir / "before.json")
    entries = _safe_read_json_dict(case_dir / "case.json").get("files") or []
    approved = {dest for entry in entries if (dest := judge_source(entry))}
    sources = set()
    candidates: list[tuple[int, str, Path, int, bool]] = []
    for path in cwd_dir.rglob("*"):
        if path.is_symlink():
            continue
        rel = path.relative_to(cwd_dir).as_posix()
        if any(rel == p.rstrip("/") or rel.startswith(p) for p in ignore_prefixes):
            continue
        try:
            resolved_path = contained(cwd_dir, rel)
        except ValueError:
            continue
        if not resolved_path.is_file():
            continue
        try:
            size = resolved_path.stat().st_size
        except OSError:
            continue
        if rel in before and before[rel] == file_digest(resolved_path):
            if rel not in approved:
                continue
            sources.add(rel)
        in_noise_dir = any(part in NOISE_DIR_PARTS for part in Path(rel).parts[:-1])
        is_binary = resolved_path.suffix.lower() in BINARY_ARTIFACT_EXTS or (
            not in_noise_dir and _has_nul_byte(resolved_path)
        )
        prio = 0 if rel in sources and not is_binary else _artifact_priority(rel, resolved_path, is_binary=is_binary)
        candidates.append((prio, rel, resolved_path, size, is_binary))

    candidates.sort(key=lambda item: (item[0], item[1]))
    selected = candidates[:max_files]

    # Load text contents for selected non-binary files up to MAX_TEXT_READ_BYTES; track exact char lengths.
    unreadable_sentinel = object()
    loaded: list[tuple[int, str, Path, int, bool, object, int]] = []
    for prio, rel, path, size, is_binary in selected:
        if not is_binary and _has_nul_byte(path):
            is_binary = True
            prio = 3
        if is_binary:
            loaded.append((prio, rel, path, size, True, None, 0))
        elif size > MAX_TEXT_READ_BYTES:
            loaded.append((prio, rel, path, size, False, None, size))
        else:
            try:
                text = path.read_text(encoding="utf-8-sig", errors="replace")
            except OSError:
                loaded.append((prio, rel, path, size, False, unreadable_sentinel, 0))
            else:
                loaded.append((prio, rel, path, size, False, text, len(text)))

    # Re-sort in case any noise-dir file was newly detected as binary, then allocate budget tier by tier.
    loaded.sort(key=lambda item: (item[0], item[1]))
    caps = [0] * len(loaded)
    remaining_budget = max(0, max_total_chars)
    for tier in (0, 1, 2):
        tier_indices = [
            idx
            for idx, entry in enumerate(loaded)
            if entry[0] == tier and not entry[4] and entry[5] is not unreadable_sentinel
        ]
        if not tier_indices:
            continue
        tier_lengths = [loaded[idx][6] for idx in tier_indices]
        tier_caps = _allocate_tier_caps(tier_lengths, remaining_budget, max_file_chars)
        for idx, cap in zip(tier_indices, tier_caps, strict=True):
            caps[idx] = cap
            remaining_budget = max(0, remaining_budget - cap)

    artifacts: list[dict[str, object]] = []
    for idx, (_prio, rel, path, size, is_binary, text, _char_len) in enumerate(loaded):
        if is_binary:
            preview = f"<binary file, {size} bytes>"
        elif text is unreadable_sentinel:
            preview = "<unreadable>"
        elif text is None:
            preview = _preview_large_text_file(path, size, caps[idx])
        else:
            preview = _truncate_head_tail(str(text), caps[idx])
        artifacts.append({"path": rel, "bytes": size, "preview": preview})
        if rel in sources:
            artifacts[-1]["source"] = True
    return artifacts


def _judge_files(artifacts: list[dict]) -> dict:
    """Separate source evidence from work products after sharing the preview budget."""
    return {
        "source_files": [f for f in artifacts if f.get("source")],
        "workspace_files": [f for f in artifacts if not f.get("source")],
    }


def _load_contract(path: Path, fallback: str) -> str:
    if path.is_file():
        try:
            return path.read_text(encoding="utf-8-sig")
        except OSError:
            pass
    return fallback


def load_judge_guidance(guidance_path: Path | None, cases_dir: Path | None) -> tuple[str | None, Path | None]:
    """Load optional skill-specific judge guidance (explicit path or `judge.md` beside `--cases`)."""
    explicit = guidance_path is not None
    candidate = guidance_path.resolve() if guidance_path is not None else None
    if candidate is None and cases_dir is not None:
        auto = (cases_dir / DEFAULT_JUDGE_GUIDANCE_FILENAME).resolve()
        if auto.is_file():
            candidate = auto
    if candidate is None:
        return None, None
    if not candidate.is_file():
        raise FileNotFoundError(f"judge guidance file not found: {candidate}")
    text = candidate.read_text(encoding="utf-8-sig", errors="replace").strip()
    if not text:
        return None, (candidate if explicit else None)
    if len(text) > MAX_JUDGE_GUIDANCE_CHARS:
        text = text[:MAX_JUDGE_GUIDANCE_CHARS].rstrip() + "\n[... truncated judge guidance ...]"
    return text, candidate


class JudgeBackendError(RuntimeError):
    """Fatal judge CLI backend failure (timeout, missing executable, non-zero exit, or auth error).

    Never retried blindly; trips the batch circuit-breaker so remaining queued workers abort cleanly.
    """


def _invoke_judge_harness(prompt: str, *, harness: dict, timeout: int) -> str:
    """Invoke a configured `bmad-eval` CLI harness in a clean temporary workspace."""
    validate_harness(harness)
    with tempfile.TemporaryDirectory(prefix="bmad-judge-", ignore_cleanup_errors=True) as tmp:
        room = Path(tmp)
        cwd = room / "cwd"
        cwd.mkdir()
        subprocess.run(
            ["git", "init", "-q", str(cwd)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=git_clean_env(),
            timeout=min(30, max(1, timeout)),
        )
        home = make_home(harness, room)
        blocker_bin = install_browser_blocker_shims(room / ".no-browser-bin")
        env = build_case_env(harness, home, os.environ, blocker_bin=blocker_bin)
        env.setdefault("BROWSER", "/usr/bin/false")
        env.setdefault("NO_BROWSER", "1")
        argv = build_argv(harness, prompt, str(cwd))
        try:
            proc = subprocess.run(
                argv,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                stdin=subprocess.DEVNULL,
                cwd=str(cwd),
                env=env,
                timeout=timeout,
            )
        except FileNotFoundError as err:
            raise JudgeBackendError(f"judge CLI executable not found: {err}") from err
        except subprocess.TimeoutExpired as err:
            raise JudgeBackendError(f"judge CLI timed out after {timeout}s") from err
        if proc.returncode != 0:
            detail = (proc.stderr.strip() or proc.stdout.strip())[-400:]
            raise JudgeBackendError(f"judge CLI exited {proc.returncode}: {detail}")
        return proc.stdout


def _decode_json_dict(text: str, expected_keys: tuple[str, ...]) -> dict | None:
    """Scan `text` for the first valid JSON object matching `expected_keys` (or first valid object)."""
    decoder = json.JSONDecoder()
    fallback: dict | None = None
    pos = 0
    n = len(text)
    while pos < n:
        idx = text.find("{", pos)
        if idx == -1:
            break
        try:
            obj, end = decoder.raw_decode(text, idx)
        except json.JSONDecodeError:
            pos = idx + 1
            continue
        if isinstance(obj, dict):
            if any(k in obj for k in expected_keys):
                return obj
            if fallback is None:
                fallback = obj
        pos = end
    return fallback


def _extract_json_object(raw_output: str, expected_keys: tuple[str, ...]) -> dict:
    """Parse a JSON object from raw judge stdout (plain JSON, fenced JSON, trailing prose, or JSONL stream)."""
    stripped = raw_output.strip()
    if stripped.startswith("{"):
        try:
            direct = json.loads(stripped)
            if isinstance(direct, dict) and any(k in direct for k in expected_keys):
                return direct
        except json.JSONDecodeError:
            pass

    extracted = str(extract_transcript_text(raw_output).get("final_response") or "").strip()
    candidate = extracted or stripped
    m = JSON_FENCE_RE.match(candidate)
    if m:
        candidate = m.group(1).strip()

    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        decoded = _decode_json_dict(candidate, expected_keys)
        if decoded is not None:
            return decoded
        raise
    if not isinstance(data, dict):
        raise ValueError("judge output must be a JSON object")
    return data


# --- Mode A: LLM-as-judge grading + Tier-1 -> Tier-2 escalation -------------


def build_judge_prompt(
    *,
    case_id: str,
    run_status: str,
    prompt_input: str,
    rubric: list[str],
    summary: dict[str, object],
    artifacts: list[dict[str, object]],
    grader_contract: str,
    judge_guidance: str | None = None,
    retry_error: str | None = None,
) -> str:
    rubric_lines = "\n".join(f"{i}. {item}" for i, item in enumerate(rubric, start=1))
    retry_note = (
        f"\nPREVIOUS RESPONSE WAS INVALID ({retry_error}). Return ONLY a valid JSON object matching the schema.\n"
        if retry_error
        else ""
    )
    guidance_section = (
        f"## Skill-Specific Judge Guidance & Calibration Exemplars\n{judge_guidance}\n\n" if judge_guidance else ""
    )
    payload = {
        "case_id": case_id,
        "run_status": run_status,
        "input": prompt_input,
        "rubric": rubric,
        "tool_calls": summary.get("tool_calls", []),
        **_judge_files(artifacts),
        "turns": summary.get("turns", []),
        "final_response": summary.get("final_response", ""),
    }
    schema_hint = json.dumps(
        {
            "case_id": case_id,
            "expectations": [
                {
                    "text": "<verbatim expectation from rubric>",
                    "evidence": "<cite specific quote, file path, or tool call index BEFORE verdict>",
                    "confidence": 0.95,
                    "passed": True,
                }
            ],
            "rubric_feedback": {
                "weak": [],
                "uncovered": [],
                "overall": "No suggestions; the rubric looks discriminating.",
            },
        },
        indent=2,
    )
    return (
        "You are an independent strict eval grader. Apply the grader contract (and any skill-specific judge guidance "
        "and calibration exemplars below) to grade one eval attempt.\n"
        "Return ONLY raw JSON (no markdown fences, no prose outside the JSON object).\n"
        "Preserve each rubric expectation string verbatim and in exact order. "
        "Cite concrete `evidence` and `confidence` (float 0.0..1.0) BEFORE deciding boolean `passed`.\n"
        "If truncation or unavailable evidence prevents a verdict, set passed to null, insufficient_evidence to true and identify the missing evidence.\n"
        f"{retry_note}\n"
        "## Required Output Schema (evidence-first)\n"
        f"{schema_hint}\n\n"
        "## Grader Contract\n"
        f"{grader_contract}\n\n"
        f"{guidance_section}"
        "## Rubric Expectations to Grade (in exact order)\n"
        f"{rubric_lines}\n\n"
        "## Case Evidence\n"
        f"{json.dumps(payload, indent=2)}\n"
    )


def parse_judge_json(
    raw_output: str,
    rubric: list[str],
    *,
    tier: str,
    require_confidence: bool = False,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    """Extract, validate, and normalize evidence-first judge expectations + rubric feedback."""
    data = _extract_json_object(raw_output, ("expectations",))
    exps = data.get("expectations")
    if not isinstance(exps, list) or len(exps) != len(rubric):
        raise ValueError(
            f"expected {len(rubric)} expectations, got {len(exps) if isinstance(exps, list) else type(exps).__name__}"
        )

    normalized: list[dict[str, object]] = []
    for idx, expected_text in enumerate(rubric):
        item = exps[idx]
        if not isinstance(item, dict):
            raise ValueError(f"expectation {idx} must be a JSON object")
        item_text = item.get("text")
        if isinstance(item_text, str) and item_text.strip() and item_text.strip() != expected_text.strip():
            raise ValueError(f"expectation {idx} text mismatch: got {item_text!r}, expected {expected_text!r}")
        evidence = str(item.get("evidence") or "").strip()
        if not evidence:
            raise ValueError(f"expectation {idx} missing non-empty 'evidence'")
        if not isinstance(item.get("passed"), bool) and not (
            "passed" in item and item["passed"] is None and item.get("insufficient_evidence") is True
        ):
            raise ValueError(f"expectation {idx} missing boolean 'passed'")
        if "confidence" not in item:
            if require_confidence:
                raise ValueError(f"expectation {idx} missing 'confidence'")
            conf = 1.0
        else:
            raw_conf = item["confidence"]
            if isinstance(raw_conf, bool) or not isinstance(raw_conf, (int, float)):
                raise ValueError(f"expectation {idx} has non-numeric confidence {raw_conf!r}")
            conf = float(raw_conf)
            if not math.isfinite(conf) or not (0.0 <= conf <= 1.0):
                raise ValueError(f"expectation {idx} confidence {conf!r} outside [0.0, 1.0]")
        normalized.append(
            {
                "text": expected_text,
                "tier": tier,
                "evidence": evidence,
                "confidence": round(conf, 3),
                "passed": item["passed"],
            }
        )

    raw_fb = data.get("rubric_feedback")
    fb = raw_fb if isinstance(raw_fb, dict) else {}
    feedback = {
        "weak": fb.get("weak") if isinstance(fb.get("weak"), list) else [],
        "uncovered": fb.get("uncovered") if isinstance(fb.get("uncovered"), list) else [],
        "overall": str(fb.get("overall") or "No suggestions; the rubric looks discriminating."),
    }
    return normalized, feedback


def _run_llm_judge(
    *,
    case_id: str,
    run_status: str,
    prompt_input: str,
    rubric: list[str],
    summary: dict[str, object],
    artifacts: list[dict[str, object]],
    grader_contract: str,
    judge_guidance: str | None = None,
    backend: dict[str, object],
    tier: str,
    timeout: int,
    require_confidence: bool,
    abort_event: threading.Event | None = None,
) -> tuple[list[dict[str, object]], dict[str, object]]:
    last_err: str | None = None
    for attempt in range(2):
        if abort_event is not None and abort_event.is_set():
            raise JudgeBackendError("aborted after earlier judge backend failure")
        prompt = build_judge_prompt(
            case_id=case_id,
            run_status=run_status,
            prompt_input=prompt_input,
            rubric=rubric,
            summary=summary,
            artifacts=artifacts,
            grader_contract=grader_contract,
            judge_guidance=judge_guidance,
            retry_error=last_err if attempt > 0 else None,
        )
        raw = _invoke_judge_harness(prompt, harness=backend["harness"], timeout=timeout)  # type: ignore[arg-type]
        try:
            return parse_judge_json(raw, rubric, tier=tier, require_confidence=require_confidence)
        except (json.JSONDecodeError, ValueError, KeyError, IndexError) as err:
            last_err = str(err)
    raise ValueError(f"judge returned unparseable JSON after retry: {last_err}")


def _build_grading_payload(
    *,
    case_id: str,
    judge: str,
    expectations: list[dict[str, object]],
    rubric_feedback: dict[str, object] | None = None,
    escalated: bool = False,
    escalation_reason: str | None = None,
    judge_guidance: str | None = None,
) -> dict[str, object]:
    passed_count = sum(1 for e in expectations if e.get("passed"))
    total_count = len(expectations)
    unknown = sum(e.get("passed") is None for e in expectations)
    fb = rubric_feedback or {
        "weak": [],
        "uncovered": [],
        "overall": "No suggestions; the rubric looks discriminating.",
    }
    payload: dict[str, object] = {
        "case_id": case_id,
        "judge": judge,
        "expectations": expectations,
        "summary": {
            "passed": passed_count,
            "failed": total_count - passed_count - unknown,
            **({"unknown": unknown} if unknown else {}),
            "total": total_count,
            "pass_rate": round(passed_count / total_count, 4) if total_count else 0.0,
        },
        "rubric_feedback": fb,
    }
    if judge_guidance:
        payload["judge_guidance"] = judge_guidance
    if escalated:
        payload["escalated"] = True
        if escalation_reason:
            payload["escalation_reason"] = escalation_reason
    return payload


def discover_attempt_dirs(run_dir: Path) -> list[Path]:
    """Find every unique attempt folder under `run_dir`, never descending into a run's `cwd/`."""
    planned = planned_attempts(run_dir)
    if planned is not None:
        return list(planned)
    found: list[Path] = []
    seen: set[Path] = set()
    markers = ("timing.json", "case.json", "transcript.jsonl")
    for marker in markers:
        for file_path in sorted(run_dir.rglob(marker)):
            if is_inside_cwd_subdir(file_path, run_dir):
                continue
            parent = file_path.parent
            resolved = parent.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            found.append(parent)
    return sorted(found, key=lambda p: p.as_posix())


def _attempt_identity(attempt_dir: Path, root: Path, case_data: dict, timing: dict) -> tuple[str, str]:
    run_label = attempt_dir.name if RUN_DIR_RE.match(attempt_dir.name) else "run-1"
    fallback_id = attempt_dir.parent.name if RUN_DIR_RE.match(attempt_dir.name) else attempt_dir.name
    case_id = str(case_data.get("id") or timing.get("case_id") or fallback_id)
    return case_id, run_label


def grade_attempt_dir(
    attempt_dir: Path,
    *,
    run_root: Path,
    cases_by_id: dict[str, dict],
    cases_by_safe: dict[str, dict],
    tier1_backend: dict[str, object] | None,
    tier2_backend: dict[str, object] | None,
    confidence_threshold: float,
    tier0_only: bool,
    force: bool,
    project_root: Path | None,
    cases_dir: Path | None,
    timeout: int,
    grader_contract: str,
    judge_guidance: str | None = None,
    judge_guidance_path: Path | None = None,
    abort_event: threading.Event | None = None,
    extra_ignore_prefixes: tuple[str, ...] = (),
) -> dict[str, object]:
    """Grade one attempt folder (Tier-0 -> optional Tier-1 -> optional Tier-2 escalation) and write `grading.json`."""
    grading_path = attempt_dir / "grading.json"
    rel_dir = str(attempt_dir.relative_to(run_root)) if attempt_dir != run_root else "."

    if abort_event is not None and abort_event.is_set():
        return {"case_dir": rel_dir, "status": "aborted", "error": "aborted after judge backend failure"}

    local_case = _safe_read_json_dict(attempt_dir / "case.json")
    timing = _safe_read_json_dict(attempt_dir / "timing.json")

    case_id, run_label = _attempt_identity(attempt_dir, run_root, local_case, timing)
    matched_case = cases_by_id.get(case_id) or cases_by_safe.get(safe_name(case_id)) or {}
    merged_case = {**local_case, **matched_case}

    checks = merged_case.get("checks") or []
    rubric = [str(r) for r in (merged_case.get("rubric") or [])]
    if not timing.get("status"):
        raise ValueError("missing execution record")
    if timing.get("execution_id") and timing["execution_id"] != execution_id(attempt_dir):
        raise ValueError("captured evidence changed. Resume to replace this attempt.")
    if timing.get("pair_id") and any(
        local_case.get(key) != merged_case.get(key) for key in ("input", "files", "skills", "state_prefix", "turns")
    ):
        raise ValueError("execution inputs changed. Start a new run.")
    evidence = evidence_id(attempt_dir)
    baselines = {
        i: _fixture_baseline(chk, merged_case, attempt_dir, project_root, cases_dir)
        for i, chk in enumerate(checks)
        if chk.get("type") == "file_unchanged"
    }
    policy = digest(
        [
            grader_contract,
            judge_guidance,
            tier1_backend,
            tier2_backend,
            confidence_threshold,
            timeout,
            baselines,
            file_digest(Path(__file__)),
            file_digest(SCRIPT_DIR / "eval_common.py"),
        ]
    )
    partial = bool(tier0_only and rubric)
    expected = [_check_label(chk) for chk in checks] + ([] if partial else rubric)
    key = digest([merged_case, evidence, policy, partial, project_root, cases_dir])
    existing = _safe_read_json_dict(grading_path)
    if (
        not force
        and not existing.get("summary", {}).get("unknown")
        and existing.get("grade_id") == key
        and [item.get("text") for item in existing.get("expectations", [])] == expected
    ):
        return {
            "case_id": case_id,
            "run": run_label,
            "case_dir": rel_dir,
            "status": "skipped",
            "pass_rate": existing["summary"]["pass_rate"],
            "escalated": existing.get("escalated", False),
        }
    if tier0_only and not checks:
        return {
            "case_id": case_id,
            "run": run_label,
            "case_dir": rel_dir,
            "status": "skipped_no_checks",
            "pass_rate": None,
            "escalated": False,
        }

    tier0_exps = [
        run_tier0_check(
            chk,
            case_dir=attempt_dir,
            case_data=merged_case,
            timing=timing,
            project_root=project_root,
            cases_dir=cases_dir,
            default_timeout=min(timeout, 60),
            extra_ignore_prefixes=extra_ignore_prefixes,
            fixture_baseline=baselines.get(i),
        )
        for i, chk in enumerate(checks)
    ]

    llm_exps: list[dict[str, object]] = []
    rubric_feedback: dict[str, object] | None = None
    judge_label = "tier0"
    escalated = False
    escalation_reason: str | None = None
    primary = None

    if rubric and not tier0_only:
        if tier1_backend is None:
            raise ValueError(f"case {case_id} has rubric assertions but no --judge or --judge-harness was provided")
        prompt_path = attempt_dir / "prompt.txt"
        prompt_input = (
            prompt_path.read_text(encoding="utf-8-sig", errors="replace")
            if prompt_path.is_file()
            else str(merged_case.get("input", ""))
        )
        tx_summary = extract_transcript_summary(attempt_dir / "transcript.jsonl")
        artifacts = collect_workspace_artifacts(attempt_dir, extra_ignore_prefixes=extra_ignore_prefixes)
        run_status = str(timing.get("status") or "ok")

        judge_label = str(tier1_backend["label"])
        try:
            llm_exps, rubric_feedback = _run_llm_judge(
                case_id=case_id,
                run_status=run_status,
                prompt_input=prompt_input,
                rubric=rubric,
                summary=tx_summary,
                artifacts=artifacts,
                grader_contract=grader_contract,
                judge_guidance=judge_guidance,
                backend=tier1_backend,
                tier="tier1",
                timeout=timeout,
                require_confidence=(tier2_backend is not None),
                abort_event=abort_event,
            )
        except ValueError as err:
            if tier2_backend is None:
                raise
            escalated = True
            escalation_reason = f"tier1_malformed_json: {err}"
            judge_label = str(tier2_backend["label"])
            llm_exps, rubric_feedback = _run_llm_judge(
                case_id=case_id,
                run_status=run_status,
                prompt_input=prompt_input,
                rubric=rubric,
                summary=tx_summary,
                artifacts=artifacts,
                grader_contract=grader_contract,
                judge_guidance=judge_guidance,
                backend=tier2_backend,
                tier="tier2",
                timeout=timeout,
                require_confidence=False,
                abort_event=abort_event,
            )
        else:
            if tier2_backend is not None:
                esc_indices = [
                    idx
                    for idx, exp in enumerate(llm_exps)
                    if (not exp["passed"]) or (float(exp["confidence"]) < confidence_threshold)
                ]
                if esc_indices:
                    primary = {"expectations": list(llm_exps), "feedback": rubric_feedback}
                    escalated = True
                    reasons: list[str] = []
                    if any(not llm_exps[i]["passed"] for i in esc_indices):
                        reasons.append("tier1_fail")
                    if any(float(llm_exps[i]["confidence"]) < confidence_threshold for i in esc_indices):
                        reasons.append("low_confidence")
                    escalation_reason = ",".join(reasons)
                    esc_rubric = [rubric[i] for i in esc_indices]
                    tier2_exps, tier2_fb = _run_llm_judge(
                        case_id=case_id,
                        run_status=run_status,
                        prompt_input=prompt_input,
                        rubric=esc_rubric,
                        summary=tx_summary,
                        artifacts=artifacts,
                        grader_contract=grader_contract,
                        judge_guidance=judge_guidance,
                        backend=tier2_backend,
                        tier="tier2",
                        timeout=timeout,
                        require_confidence=False,
                        abort_event=abort_event,
                    )
                    for pos, orig_idx in enumerate(esc_indices):
                        llm_exps[orig_idx] = tier2_exps[pos]
                    judge_label = str(tier2_backend["label"])
                    if tier2_fb.get("weak") or tier2_fb.get("uncovered"):
                        rubric_feedback = tier2_fb

    all_exps = [*tier0_exps, *llm_exps]
    verdict = _build_grading_payload(
        case_id=case_id,
        judge=judge_label,
        expectations=all_exps,
        rubric_feedback=rubric_feedback,
        escalated=escalated,
        escalation_reason=escalation_reason,
        judge_guidance=(str(judge_guidance_path) if (judge_guidance and judge_guidance_path and llm_exps) else None),
    )
    verdict.update(
        grade_id=key,
        evidence_id=evidence,
        policy_id=policy,
        criteria_id=digest([checks, rubric]),
        partial=partial or any(i["passed"] is None for i in all_exps),
        expected_count=len(checks) + len(rubric),
        primary=primary,
        rescore=any(local_case.get(k, []) != merged_case.get(k, []) for k in ("checks", "rubric")),
    )
    if grading_path.exists():
        archive = attempt_dir / "grades"
        archive.mkdir(exist_ok=True)
        shutil.copy2(grading_path, archive / (uuid.uuid4().hex + ".json"))
    tmp_path = attempt_dir / "grading.json.tmp"
    write_json(tmp_path, verdict)
    tmp_path.replace(grading_path)
    return {
        "case_id": case_id,
        "run": run_label,
        "case_dir": rel_dir,
        "status": "graded",
        "judge": judge_label,
        "escalated": escalated,
        "escalation_reason": escalation_reason,
        "passed": verdict["summary"]["passed"],  # type: ignore[index]
        "failed": verdict["summary"]["failed"],  # type: ignore[index]
        "total": verdict["summary"]["total"],  # type: ignore[index]
        "pass_rate": verdict["summary"]["pass_rate"],  # type: ignore[index]
    }


# --- Mode B: Blind position-swapped pairwise A/B -----------------------------


def _build_compare_prompt(
    *,
    case_id: str,
    prompt_input: str,
    rubric: list[str],
    output_a: dict[str, object],
    output_b: dict[str, object],
    comparator_contract: str,
    judge_guidance: str | None = None,
    retry_error: str | None = None,
) -> str:
    retry_note = (
        f"\nPREVIOUS RESPONSE WAS INVALID ({retry_error}). Return ONLY a valid JSON object matching the schema.\n"
        if retry_error
        else ""
    )
    guidance_section = (
        f"## Skill-Specific Judge Guidance & Calibration Exemplars\n{judge_guidance}\n\n" if judge_guidance else ""
    )
    schema_hint = json.dumps(
        {
            "evidence_a": "<specific strengths/defects observed in Output A>",
            "evidence_b": "<specific strengths/defects observed in Output B>",
            "reasoning": "<direct comparison explaining why one wins or why they tie>",
            "winner": "A | B | tie",
        },
        indent=2,
    )
    payload = {
        "case_id": case_id,
        "input": prompt_input,
        "rubric_criteria": rubric,
        "output_a": output_a,
        "output_b": output_b,
    }
    return (
        "You are an independent blind A/B evaluator comparing two anonymized outputs (Output A vs Output B).\n"
        "Return ONLY raw JSON (no markdown fences, no commentary). "
        "Apply the comparator contract (and any skill-specific judge guidance and calibration exemplars below), "
        "and cite concrete evidence for Output A and Output B BEFORE choosing `winner` ('A', 'B', or 'tie').\n"
        f"{retry_note}\n"
        "## Required Output Schema (evidence-first)\n"
        f"{schema_hint}\n\n"
        "## Comparator Contract\n"
        f"{comparator_contract}\n\n"
        f"{guidance_section}"
        "## Blind Comparison Payload\n"
        f"{json.dumps(payload, indent=2)}\n"
    )


def _parse_compare_json(raw_output: str) -> dict[str, str]:
    data = _extract_json_object(raw_output, ("winner",))
    raw_winner = str(data.get("winner") or "").strip().upper()
    if raw_winner not in ("A", "B", "TIE"):
        raise ValueError(f"invalid comparator winner {data.get('winner')!r}; expected 'A', 'B', or 'tie'")
    evidence_a = str(data.get("evidence_a") or "").strip()
    evidence_b = str(data.get("evidence_b") or "").strip()
    reasoning = str(data.get("reasoning") or "").strip()
    if not (evidence_a and evidence_b):
        raise ValueError("comparator must cite evidence for both outputs")
    return {
        "raw_winner": "tie" if raw_winner == "TIE" else raw_winner,
        "evidence_a": evidence_a,
        "evidence_b": evidence_b,
        "reasoning": reasoning,
    }


def _run_compare_pass(
    *,
    case_id: str,
    prompt_input: str,
    rubric: list[str],
    first_out: dict[str, object],
    second_out: dict[str, object],
    comparator_contract: str,
    judge_guidance: str | None = None,
    backend: dict[str, object],
    timeout: int,
    abort_event: threading.Event | None = None,
) -> dict[str, str]:
    last_err: str | None = None
    for attempt in range(2):
        if abort_event is not None and abort_event.is_set():
            raise JudgeBackendError("aborted after earlier judge backend failure")
        prompt = _build_compare_prompt(
            case_id=case_id,
            prompt_input=prompt_input,
            rubric=rubric,
            output_a=first_out,
            output_b=second_out,
            comparator_contract=comparator_contract,
            judge_guidance=judge_guidance,
            retry_error=last_err if attempt > 0 else None,
        )
        raw = _invoke_judge_harness(prompt, harness=backend["harness"], timeout=timeout)  # type: ignore[arg-type]
        try:
            return _parse_compare_json(raw)
        except (json.JSONDecodeError, ValueError, KeyError) as err:
            last_err = str(err)
    raise ValueError(f"comparator returned unparseable JSON after retry: {last_err}")


def reconcile_swapped_verdicts(ab_winner: str, ba_winner: str) -> tuple[str, bool]:
    """Map (A/B order winner, B/A order winner) to canonical ('a'|'b'|'tie'|'inconsistent', consistent)."""
    ab_map = {"A": "a", "B": "b", "tie": "tie"}
    ba_map = {"A": "b", "B": "a", "tie": "tie"}
    c1 = ab_map[ab_winner]
    c2 = ba_map[ba_winner]
    if c1 == c2:
        return c1, True
    return "inconsistent", False


def _index_config_attempts(config_dir: Path) -> dict[tuple[str, str], Path]:
    indexed: dict[tuple[str, str], Path] = {}
    for attempt_dir in discover_attempt_dirs(config_dir):
        local_case = _safe_read_json_dict(attempt_dir / "case.json")
        timing = _safe_read_json_dict(attempt_dir / "timing.json")
        cid, run_label = _attempt_identity(attempt_dir, config_dir, local_case, timing)
        indexed[(cid, run_label)] = attempt_dir
    return indexed


def _anonymized_output(attempt_dir: Path, *, extra_ignore_prefixes: tuple[str, ...] = ()) -> dict[str, object]:
    tx = extract_transcript_summary(attempt_dir / "transcript.jsonl")

    def scrub(value):
        return value.replace(str(attempt_dir.resolve()), "<attempt>")

    files = collect_workspace_artifacts(
        attempt_dir, extra_ignore_prefixes=(*extra_ignore_prefixes, "_bmad/custom/", "_bmad/memory/", "_bmad/render/")
    )
    staged = _staged_fixture_destinations(_safe_read_json_dict(attempt_dir / "case.json"))
    captured = (attempt_dir / "before.json").is_file()
    previews = [{**f, "preview": scrub(f["preview"])} for f in files if captured or f["path"] not in staged]
    return {
        "final_response": scrub(tx.get("final_response", "")),
        "turns": [{"user": t["user"], "assistant": scrub(t["assistant"])} for t in tx.get("turns", [])],
        **_judge_files(previews),
    }


def run_compare_mode(
    config_a_dir: Path,
    config_b_dir: Path,
    *,
    cases_by_id: dict[str, dict],
    cases_by_safe: dict[str, dict],
    judge_backend: dict[str, object],
    output_path: Path | None,
    case_ids_filter: set[str] | None,
    workers: int,
    timeout: int,
    quiet: bool,
    judge_guidance: str | None = None,
    judge_guidance_path: Path | None = None,
    extra_ignore_prefixes: tuple[str, ...] = (),
) -> tuple[dict[str, object], int]:
    if not config_a_dir.is_dir():
        print(f"comparison dir A not found: {config_a_dir}", file=sys.stderr)
        return {}, 2
    if not config_b_dir.is_dir():
        print(f"comparison dir B not found: {config_b_dir}", file=sys.stderr)
        return {}, 2

    idx_a = _index_config_attempts(config_a_dir)
    idx_b = _index_config_attempts(config_b_dir)
    shared = sorted(set(idx_a) & set(idx_b))
    if case_ids_filter:
        shared = [pair for pair in shared if pair[0] in case_ids_filter]
    if not shared:
        print(f"no shared cases found between {config_a_dir} and {config_b_dir}", file=sys.stderr)
        return {}, 2

    contract = _load_contract(COMPARATOR_CONTRACT_PATH, FALLBACK_COMPARATOR_CONTRACT)
    abort_event = threading.Event()
    abort_reason: list[str] = []
    abort_lock = threading.Lock()

    def _record_abort(err: JudgeBackendError) -> None:
        with abort_lock:
            if not abort_reason:
                abort_reason.append(str(err))
        abort_event.set()

    def compare_one(pair: tuple[str, str]) -> dict[str, object]:
        case_id, run_label = pair
        if abort_event.is_set():
            return {
                "case_id": case_id,
                "run": run_label,
                "verdict": "aborted",
                "consistent": False,
                "error": "aborted after judge backend failure",
            }
        dir_a, dir_b = idx_a[pair], idx_b[pair]
        ta, tb = (_safe_read_json_dict(d / "timing.json") for d in (dir_a, dir_b))
        prompts = [(d / "prompt.txt").read_bytes() if (d / "prompt.txt").is_file() else None for d in (dir_a, dir_b)]
        local_case = _safe_read_json_dict(dir_a / "case.json")
        other = _safe_read_json_dict(dir_b / "case.json")
        if (
            ta.get("status") != "ok"
            or tb.get("status") != "ok"
            or prompts[0] is None
            or prompts[0] != prompts[1]
            or ta.get("pair_id") != tb.get("pair_id")
            or any(
                t.get("execution_id") and t["execution_id"] != execution_id(d) for t, d in ((ta, dir_a), (tb, dir_b))
            )
            or any(local_case.get(k) != other.get(k) for k in ("files", "rubric", "checks", "skills", "turns"))
        ):
            return {
                "case_id": case_id,
                "run": run_label,
                "verdict": "error",
                "consistent": False,
                "error": "Unmatched inputs or incomplete execution",
            }

        matched = cases_by_id.get(case_id) or cases_by_safe.get(safe_name(case_id)) or {}
        merged = {**local_case, **matched}
        prompt_input = (
            (dir_a / "prompt.txt").read_text(encoding="utf-8-sig", errors="replace")
            if (dir_a / "prompt.txt").is_file()
            else str(merged.get("input", ""))
        )
        rubric = [str(r) for r in (merged.get("rubric") or [])]
        out_a = _anonymized_output(dir_a, extra_ignore_prefixes=extra_ignore_prefixes)
        out_b = _anonymized_output(dir_b, extra_ignore_prefixes=extra_ignore_prefixes)
        try:
            pass_ab = _run_compare_pass(
                case_id=case_id,
                prompt_input=prompt_input,
                rubric=rubric,
                first_out=out_a,
                second_out=out_b,
                comparator_contract=contract,
                judge_guidance=judge_guidance,
                backend=judge_backend,
                timeout=timeout,
                abort_event=abort_event,
            )
            pass_ba = _run_compare_pass(
                case_id=case_id,
                prompt_input=prompt_input,
                rubric=rubric,
                first_out=out_b,
                second_out=out_a,
                comparator_contract=contract,
                judge_guidance=judge_guidance,
                backend=judge_backend,
                timeout=timeout,
                abort_event=abort_event,
            )
            verdict, consistent = reconcile_swapped_verdicts(pass_ab["raw_winner"], pass_ba["raw_winner"])
            ab_canonical = {"A": "a", "B": "b", "tie": "tie"}[pass_ab["raw_winner"]]
            ba_canonical = {"A": "b", "B": "a", "tie": "tie"}[pass_ba["raw_winner"]]
            return {
                "case_id": case_id,
                "run": run_label,
                "verdict": verdict,
                "consistent": consistent,
                "pass_ab": {**pass_ab, "canonical": ab_canonical},
                "pass_ba": {**pass_ba, "canonical": ba_canonical},
            }
        except JudgeBackendError as err:
            _record_abort(err)
            return {
                "case_id": case_id,
                "run": run_label,
                "verdict": "aborted",
                "consistent": False,
                "error": str(err),
            }
        except Exception as err:
            return {
                "case_id": case_id,
                "run": run_label,
                "verdict": "error",
                "consistent": False,
                "error": str(err),
            }

    case_results: list[dict[str, object]] = []
    # Serial 1-case preflight before parallel fan-out so broken auth/CLI fails on 1 call, not N workers.
    first_res = compare_one(shared[0])
    case_results.append(first_res)
    if not quiet:
        print(f"  [compare:{first_res['verdict']}] {first_res['case_id']} ({first_res['run']})", file=sys.stderr)

    remaining = shared[1:]
    if abort_event.is_set():
        for cid, rlabel in remaining:
            case_results.append(
                {
                    "case_id": cid,
                    "run": rlabel,
                    "verdict": "aborted",
                    "consistent": False,
                    "error": f"skipped after preflight judge backend failure: {abort_reason[0]}",
                }
            )
    elif remaining:
        with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
            futs = {pool.submit(compare_one, pair): pair for pair in remaining}
            for fut in as_completed(futs):
                if fut.cancelled():
                    cid, rlabel = futs[fut]
                    reason = abort_reason[0] if abort_reason else "judge backend failure"
                    case_results.append(
                        {
                            "case_id": cid,
                            "run": rlabel,
                            "verdict": "aborted",
                            "consistent": False,
                            "error": f"cancelled after judge backend failure: {reason}",
                        }
                    )
                    continue
                res = fut.result()
                case_results.append(res)
                if not quiet:
                    print(f"  [compare:{res['verdict']}] {res['case_id']} ({res['run']})", file=sys.stderr)
                if abort_event.is_set():
                    for pending in futs:
                        pending.cancel()

    case_results.sort(key=lambda r: (str(r["case_id"]), str(r["run"])))
    wins_a = sum(1 for r in case_results if r["verdict"] == "a")
    wins_b = sum(1 for r in case_results if r["verdict"] == "b")
    ties = sum(1 for r in case_results if r["verdict"] == "tie")
    inconsistent = sum(1 for r in case_results if r["verdict"] == "inconsistent")
    aborted = sum(1 for r in case_results if r["verdict"] == "aborted")
    errors = sum(1 for r in case_results if r["verdict"] == "error")
    compared = len(case_results) - errors - aborted
    consistency_rate = round((wins_a + wins_b + ties) / compared, 4) if compared > 0 else 0.0

    dest = output_path.resolve() if output_path else (config_a_dir.resolve().parent / "comparison.json")
    report: dict[str, object] = {
        "mode": "compare",
        "config_a": config_a_dir.resolve().name,
        "config_b": config_b_dir.resolve().name,
        "config_a_dir": str(config_a_dir.resolve()),
        "config_b_dir": str(config_b_dir.resolve()),
        "judge": str(judge_backend["label"]),
        "compared_at": utc_now_iso(),
        "unmatched": sorted(set(idx_a) ^ set(idx_b)),
        "output_path": str(dest),
        "summary": {
            "total": len(case_results),
            "wins_a": wins_a,
            "wins_b": wins_b,
            "ties": ties,
            "inconsistent": inconsistent,
            "aborted": aborted,
            "errors": errors,
            "consistency_rate": consistency_rate,
        },
        "cases": case_results,
    }
    if abort_reason:
        report["backend_aborted"] = True
        report["abort_reason"] = abort_reason[0]
    if judge_guidance and judge_guidance_path:
        report["judge_guidance"] = str(judge_guidance_path)
    if dest.exists():
        shutil.copy2(dest, dest.with_name(f"{dest.stem}-{uuid.uuid4().hex}.json"))
    write_json(dest, report)
    if abort_reason:
        return report, 3
    return report, (1 if errors else 0)


# --- Mode C: Judge calibration against human labels -------------------------


def run_calibrate_mode(run_dir: Path, labels_path: Path) -> tuple[dict[str, object], int]:
    if not run_dir.is_dir():
        print(f"calibration run directory not found: {run_dir}", file=sys.stderr)
        return {}, 2
    if not labels_path.is_file():
        print(f"human labels file not found: {labels_path}", file=sys.stderr)
        return {}, 2

    try:
        raw_labels = read_json(labels_path)
    except (OSError, json.JSONDecodeError) as err:
        print(f"invalid labels JSON {labels_path}: {err}", file=sys.stderr)
        return {}, 2
    if isinstance(raw_labels, dict) and isinstance(raw_labels.get("labels"), list):
        labels = raw_labels["labels"]
    elif isinstance(raw_labels, list):
        labels = raw_labels
    else:
        print("labels file must be a JSON list or {'labels': [...]}", file=sys.stderr)
        return {}, 2

    # Index all grading.json files under run_dir (skipping cwd/), tracking config subdir and timing status.
    run_dir_resolved = run_dir.resolve()
    entries_by_case: dict[str, list[dict[str, object]]] = {}
    indexed_count = 0
    plan = planned_attempts(run_dir_resolved)
    for gpath in sorted(run_dir_resolved.rglob("grading.json")):
        if plan is not None and gpath.parent not in plan:
            continue
        if is_inside_cwd_subdir(gpath, run_dir_resolved):
            continue
        try:
            gdata = read_json(gpath)
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(gdata, dict) or not isinstance(gdata.get("expectations"), list):
            continue
        parent = gpath.parent
        if gdata.get("partial") or (gdata.get("evidence_id") and gdata["evidence_id"] != evidence_id(parent)):
            continue
        is_multi = bool(RUN_DIR_RE.match(parent.name))
        run_label = parent.name if is_multi else "run-1"
        case_folder = parent.parent if is_multi else parent
        fallback_id = case_folder.name
        cid = str(gdata.get("case_id") or fallback_id)
        if case_folder == run_dir_resolved or case_folder.parent == run_dir_resolved:
            config_rel = ""
        else:
            config_rel = case_folder.parent.relative_to(run_dir_resolved).as_posix()
        timing = _safe_read_json_dict(parent / "timing.json")
        timing_status = str(timing.get("status", "ok")) if timing else "ok"
        timing_config = str(timing.get("config") or "").strip().strip("/")
        entries_by_case.setdefault(cid, []).append(
            {
                "case_id": cid,
                "run": run_label,
                "config": config_rel,
                "timing_config": timing_config,
                "timing_status": timing_status,
                "grading": gdata,
            }
        )
        indexed_count += 1

    if not indexed_count:
        print(f"no grading.json files found under {run_dir}", file=sys.stderr)
        return {}, 2

    tp = fp = tn = fn = 0
    mismatches: list[dict[str, object]] = []
    unmatched: list[dict[str, object]] = []

    for idx, item in enumerate(labels):
        if not isinstance(item, dict) or "case_id" not in item or not isinstance(item.get("passed"), bool):
            print(f"labels[{idx}] must have string 'case_id' and boolean 'passed'", file=sys.stderr)
            return {}, 2
        cid = str(item["case_id"])
        human_passed = bool(item["passed"])
        want_run = str(item["run"]) if item.get("run") else None
        raw_cfg = item.get("config")
        if raw_cfg is not None and not isinstance(raw_cfg, str):
            print(f"labels[{idx}].config must be a string when provided", file=sys.stderr)
            return {}, 2
        want_config = raw_cfg.strip().strip("/") if isinstance(raw_cfg, str) and raw_cfg.strip() else None

        candidates = list(entries_by_case.get(cid, []))
        if want_config is not None:
            candidates = [
                e
                for e in candidates
                if e["config"] == want_config or (not e["config"] and e["timing_config"] == want_config)
            ]
        if want_run is not None:
            candidates = [e for e in candidates if e["run"] == want_run]

        if not candidates:
            unmatched.append({"label_index": idx, "case_id": cid, "reason": "no grading.json found for case_id"})
            continue

        distinct_configs = sorted({str(e["config"] or e["timing_config"] or "<root>") for e in candidates})
        if len(candidates) > 1:
            run_part = f" run {want_run!r}" if want_run else ""
            print(
                f"ambiguous label at index {idx} for case_id {cid!r}{run_part}: "
                f"matches multiple configs ({', '.join(distinct_configs)}); "
                "specify both config and run on the label",
                file=sys.stderr,
            )
            return {}, 2

        matched_entry = candidates[0]
        matched_run = str(matched_entry["run"])
        gdata = matched_entry["grading"]
        assert isinstance(gdata, dict)

        exps = [e for e in gdata.get("expectations", []) if isinstance(e, dict)]
        exp_obj: dict | None = None
        exp_text = ""

        if isinstance(item.get("text"), str) and item["text"].strip():
            target_text = item["text"].strip()
            exp_obj = next((e for e in exps if str(e.get("text") or "").strip() == target_text), None)
            if exp_obj is None:
                unmatched.append(
                    {"label_index": idx, "case_id": cid, "text": target_text, "reason": "expectation text not found"}
                )
                continue
            exp_text = target_text
            judge_passed = bool(exp_obj.get("passed"))
        elif isinstance(item.get("index"), int) and not isinstance(item.get("index"), bool):
            exp_idx = int(item["index"])
            if not (0 <= exp_idx < len(exps)):
                unmatched.append(
                    {"label_index": idx, "case_id": cid, "index": exp_idx, "reason": "expectation index out of range"}
                )
                continue
            exp_obj = exps[exp_idx]
            exp_text = str(exp_obj.get("text") or f"index:{exp_idx}")
            judge_passed = bool(exp_obj.get("passed"))
        else:
            # Case-level golden verdict when neither text nor index is specified.
            exp_text = "<case-level>"
            judge_passed = (
                matched_entry["timing_status"] == "ok" and bool(exps) and all(bool(e.get("passed")) for e in exps)
            )

        if human_passed and judge_passed:
            tp += 1
        elif (not human_passed) and (not judge_passed):
            tn += 1
        elif (not human_passed) and judge_passed:
            fp += 1
            mismatches.append(
                {
                    "case_id": cid,
                    "run": matched_run,
                    "text": exp_text,
                    "human_passed": human_passed,
                    "judge_passed": judge_passed,
                    "kind": "fp",
                    "judge_evidence": str((exp_obj or {}).get("evidence") or ""),
                    "judge_tier": str((exp_obj or {}).get("tier") or ""),
                    "judge_confidence": (exp_obj or {}).get("confidence"),
                }
            )
        else:
            fn += 1
            mismatches.append(
                {
                    "case_id": cid,
                    "run": matched_run,
                    "text": exp_text,
                    "human_passed": human_passed,
                    "judge_passed": judge_passed,
                    "kind": "fn",
                    "judge_evidence": str((exp_obj or {}).get("evidence") or ""),
                    "judge_tier": str((exp_obj or {}).get("tier") or ""),
                    "judge_confidence": (exp_obj or {}).get("confidence"),
                }
            )

    matched_total = tp + fp + tn + fn
    tpr = round(tp / (tp + fn), 4) if (tp + fn) > 0 else None
    tnr = round(tn / (tn + fp), 4) if (tn + fp) > 0 else None
    accuracy = round((tp + tn) / matched_total, 4) if matched_total > 0 else None
    report: dict[str, object] = {
        "mode": "calibrate",
        "run_dir": str(run_dir.resolve()),
        "labels_file": str(labels_path.resolve()),
        "total_labels": len(labels),
        "coverage_complete": not unmatched,
        "both_classes": bool(tp + fn and tn + fp),
        "matched": matched_total,
        "unmatched": unmatched,
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "tpr": tpr,
        "tnr": tnr,
        "accuracy": accuracy,
        "mismatches": mismatches,
    }
    return report, (0 if matched_total > 0 and not unmatched else 1)


# --- CLI backend resolution & main ------------------------------------------


def _resolve_judge_backend(
    project_root: Path | None,
    *,
    harness_name: str | None,
    harness_file: Path | None,
    flag_label: str,
) -> dict[str, object] | None:
    if harness_name and harness_file:
        raise ValueError(f"pass --{flag_label} or --{flag_label}-harness, not both")
    if not harness_name and not harness_file:
        return None
    harness, note = resolve_harness(project_root, harness_file, harness_name)
    if harness is None:
        raise ValueError(f"could not resolve {flag_label} harness: {note}")
    label = harness_name or (harness_file.stem if harness_file is not None else note)
    return {"label": label, "source": note, "harness": harness}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, allow_abbrev=False
    )
    p.add_argument("run_dir", nargs="?", type=Path, default=None, help="Mode A: run directory to grade")
    p.add_argument("--cases", type=Path, default=None, help="cases.json providing checks[] and rubric[] definitions")
    p.add_argument("--judge", default=None, help="judge harness name under [workflow.harnesses.<name>]")
    p.add_argument("--judge-harness", type=Path, default=None, help="explicit judge harness JSON file")
    p.add_argument("--tier2-judge", default=None, help="Tier-2 escalation judge harness name")
    p.add_argument("--tier2-judge-harness", type=Path, default=None, help="explicit Tier-2 judge harness JSON file")
    p.add_argument(
        "--judge-guidance",
        type=Path,
        default=None,
        help="optional skill-specific judge guidance / calibration exemplars file (auto-discovers judge.md beside --cases)",
    )
    p.add_argument(
        "--confidence-threshold",
        type=float,
        default=0.85,
        help="escalate Tier-1 expectations with confidence below this threshold to Tier-2 (default: 0.85)",
    )
    p.add_argument("--project-root", type=Path, default=None, help="project root for harnesses and fixture lookup")
    p.add_argument("--workers", type=int, default=4, help="parallel grading workers")
    p.add_argument("--timeout", type=int, default=180, help="per-judge CLI timeout in seconds")
    p.add_argument("--tier0-only", action="store_true", help="run only Tier-0 deterministic checks (no LLM calls)")
    p.add_argument("--force", action="store_true", help="re-grade attempts even if grading.json already exists")
    p.add_argument("--case-ids", default=None, help="comma-separated subset of case IDs")
    p.add_argument(
        "--compare",
        nargs=2,
        metavar=("CONFIG_A_DIR", "CONFIG_B_DIR"),
        type=Path,
        default=None,
        help="Mode B: blind position-swapped pairwise A/B comparison",
    )
    p.add_argument("--output", type=Path, default=None, help="Mode B: output path for comparison.json")
    p.add_argument("--calibrate", type=Path, default=None, help="Mode C: run directory to calibrate against labels")
    p.add_argument("--labels", type=Path, default=None, help="Mode C: human-labeled golden verdicts JSON file")
    p.add_argument("--quiet", action="store_true")
    args = p.parse_args(argv)

    if not (0.0 <= args.confidence_threshold <= 1.0):
        print("--confidence-threshold must be between 0.0 and 1.0", file=sys.stderr)
        return 2

    # Mode C: Calibration
    if args.calibrate is not None:
        if args.labels is None:
            print("--calibrate requires --labels <human-labels.json>", file=sys.stderr)
            return 2
        report, code = run_calibrate_mode(args.calibrate, args.labels)
        if report:
            print(json.dumps(report, indent=2))
        return code

    # Load and validate --cases when supplied; fall back to run.json for cases_dir and custom skill_dir.
    cases_by_id: dict[str, dict] = {}
    cases_by_safe: dict[str, dict] = {}
    cases_dir: Path | None = None
    cases_list: list[dict] = []
    check_counts: dict[str, int] = {}
    if args.cases is not None:
        cases_path = args.cases.resolve()
        if not cases_path.is_file():
            print(f"cases file not found: {cases_path}", file=sys.stderr)
            return 2
        cases_dir = cases_path.parent
        try:
            cases_list = load_cases_file(cases_path)
            validate_ids(cases_list)
        except (OSError, json.JSONDecodeError, ValueError) as err:
            print(f"invalid cases file {cases_path}: {err}", file=sys.stderr)
            return 2
        schema_errors, check_counts = validate_cases_checks(cases_list)
        if schema_errors:
            print("invalid checks[] schema:\n  " + "\n  ".join(schema_errors), file=sys.stderr)
            return 2
        for c in cases_list:
            cid = str(c.get("id") or "")
            if cid:
                cases_by_id[cid] = c
                cases_by_safe[safe_name(cid)] = c

    run_metas: list[dict] = []
    if args.compare is not None:
        run_metas.append(_load_run_metadata(args.compare[0]))
        run_metas.append(_load_run_metadata(args.compare[1]))
    elif args.run_dir is not None:
        run_metas.append(_load_run_metadata(args.run_dir))

    if cases_dir is None:
        for meta in run_metas:
            raw_cases_file = meta.get("cases_file")
            if isinstance(raw_cases_file, str) and raw_cases_file.strip():
                meta_cases_path = Path(raw_cases_file).resolve()
                if meta_cases_path.is_file() or meta_cases_path.parent.is_dir():
                    cases_dir = meta_cases_path.parent
                    break

    extra_ignore_prefixes = _extra_ignore_prefixes_from_meta(*run_metas)

    case_ids_filter = {x.strip() for x in args.case_ids.split(",") if x.strip()} if args.case_ids else None

    try:
        judge_guidance, judge_guidance_path = load_judge_guidance(args.judge_guidance, cases_dir)
    except (FileNotFoundError, OSError) as err:
        print(str(err), file=sys.stderr)
        return 2

    anchor = args.project_root or args.cases or (args.compare[0] if args.compare else args.run_dir) or Path.cwd()
    project_root = args.project_root.resolve() if args.project_root else find_project_root(anchor)
    if project_root is None and cases_dir is not None:
        project_root = find_project_root(cases_dir)

    # Schema-only validation shortcut: `grade_evals.py --cases CASES.json --tier0-only` without a run_dir
    if args.compare is None and args.run_dir is None:
        if args.tier0_only and args.cases is not None:
            out_obj: dict[str, object] = {
                "mode": "validate_checks",
                "valid": True,
                "cases_file": str(args.cases.resolve()),
                "cases_count": len(cases_list),
                "checks_count": sum(check_counts.values()),
                "check_types": check_counts,
            }
            if judge_guidance and judge_guidance_path:
                out_obj["judge_guidance"] = str(judge_guidance_path)
            print(json.dumps(out_obj, indent=2))
            return 0
        print("provide <run-dir>, --compare <dir-a> <dir-b>, or --calibrate <run-dir> --labels <file>", file=sys.stderr)
        return 2

    try:
        tier1_backend = _resolve_judge_backend(
            project_root, harness_name=args.judge, harness_file=args.judge_harness, flag_label="judge"
        )
        tier2_backend = _resolve_judge_backend(
            project_root,
            harness_name=args.tier2_judge,
            harness_file=args.tier2_judge_harness,
            flag_label="tier2-judge",
        )
    except (ValueError, json.JSONDecodeError) as err:
        print(f"judge harness invalid: {err}", file=sys.stderr)
        return 2

    if tier2_backend is not None and tier1_backend is None:
        print("--tier2-judge requires a Tier-1 judge (--judge or --judge-harness)", file=sys.stderr)
        return 2

    # Mode B: Blind position-swapped pairwise A/B
    if args.compare is not None:
        if tier1_backend is None:
            print("--compare requires --judge <harness-name> or --judge-harness <json>", file=sys.stderr)
            return 2
        report, code = run_compare_mode(
            args.compare[0],
            args.compare[1],
            cases_by_id=cases_by_id,
            cases_by_safe=cases_by_safe,
            judge_backend=tier1_backend,
            output_path=args.output,
            case_ids_filter=case_ids_filter,
            workers=args.workers,
            timeout=args.timeout,
            quiet=args.quiet,
            judge_guidance=judge_guidance,
            judge_guidance_path=judge_guidance_path,
            extra_ignore_prefixes=extra_ignore_prefixes,
        )
        if report:
            print(json.dumps(report, indent=2))
        return code

    # Mode A: Grade run folder
    assert args.run_dir is not None
    run_dir = args.run_dir.resolve()
    if not run_dir.is_dir():
        print(f"run directory not found: {run_dir}", file=sys.stderr)
        return 2

    attempt_dirs = discover_attempt_dirs(run_dir)
    if case_ids_filter:
        filtered: list[Path] = []
        for ad in attempt_dirs:
            lc = _safe_read_json_dict(ad / "case.json")
            lt = _safe_read_json_dict(ad / "timing.json")
            cid, _ = _attempt_identity(ad, run_dir, lc, lt)
            if cid in case_ids_filter:
                filtered.append(ad)
        attempt_dirs = filtered

    if not attempt_dirs:
        print(f"no eval attempt folders found under {run_dir}", file=sys.stderr)
        return 2

    # Validate any local case.json checks[] and check whether any target case needs an LLM judge.
    needs_judge: list[str] = []
    local_schema_errors: list[str] = []
    for ad in attempt_dirs:
        lc_dict = _safe_read_json_dict(ad / "case.json")
        lt_dict = _safe_read_json_dict(ad / "timing.json")
        cid, _ = _attempt_identity(ad, run_dir, lc_dict, lt_dict)
        matched = cases_by_id.get(cid) or cases_by_safe.get(safe_name(cid)) or {}
        merged = {**lc_dict, **matched}
        if isinstance(merged.get("checks"), list) and cid not in cases_by_id:
            for idx, chk in enumerate(merged["checks"]):
                local_schema_errors.extend(validate_check_spec(chk, case_id=cid, index=idx))
        if merged.get("rubric") and not args.tier0_only:
            needs_judge.append(cid)

    if local_schema_errors:
        print("invalid checks[] schema:\n  " + "\n  ".join(local_schema_errors), file=sys.stderr)
        return 2

    if needs_judge and tier1_backend is None:
        print(
            f"{len(needs_judge)} attempt(s) have rubric expectations that require --judge <harness-name> "
            "or --judge-harness <json> (or pass --tier0-only to run deterministic checks only)",
            file=sys.stderr,
        )
        return 2

    grader_contract = _load_contract(GRADER_CONTRACT_PATH, FALLBACK_GRADER_CONTRACT)
    abort_event = threading.Event()
    abort_reason: list[str] = []
    abort_lock = threading.Lock()

    def _record_abort(err: JudgeBackendError) -> None:
        with abort_lock:
            if not abort_reason:
                abort_reason.append(str(err))
        abort_event.set()

    def _run_one_attempt(ad: Path) -> dict[str, object]:
        rel_dir = str(ad.relative_to(run_dir)) if ad != run_dir else "."
        try:
            res = grade_attempt_dir(
                ad,
                run_root=run_dir,
                cases_by_id=cases_by_id,
                cases_by_safe=cases_by_safe,
                tier1_backend=tier1_backend,
                tier2_backend=tier2_backend,
                confidence_threshold=args.confidence_threshold,
                tier0_only=args.tier0_only,
                force=args.force,
                project_root=project_root,
                cases_dir=cases_dir,
                timeout=args.timeout,
                grader_contract=grader_contract,
                judge_guidance=judge_guidance,
                judge_guidance_path=judge_guidance_path,
                abort_event=abort_event,
                extra_ignore_prefixes=extra_ignore_prefixes,
            )
        except JudgeBackendError as err:
            _record_abort(err)
            res = {"case_dir": rel_dir, "status": "aborted", "error": str(err)}
            if not args.quiet:
                print(f"  [aborted] {rel_dir}: {err}", file=sys.stderr)
        except Exception as err:
            res = {"case_dir": rel_dir, "status": "grading_error", "error": str(err)}
            if not args.quiet:
                print(f"  [grading_error] {rel_dir}: {err}", file=sys.stderr)
        else:
            if not args.quiet:
                esc_tag = " [escalated]" if res.get("escalated") else ""
                print(
                    f"  [{res['status']}] {res.get('case_id', rel_dir)} pass_rate={res.get('pass_rate')}{esc_tag}",
                    file=sys.stderr,
                )
        return res

    # Verify the first uncached judge call serially, including after a partial grade.
    results: list[dict[str, object]] = []
    remaining_dirs = list(attempt_dirs)
    if needs_judge:
        for ad in attempt_dirs:
            case = _safe_read_json_dict(ad / "case.json")
            cid, _ = _attempt_identity(ad, run_dir, case, _safe_read_json_dict(ad / "timing.json"))
            if cid in needs_judge:
                remaining_dirs.remove(ad)
                result = _run_one_attempt(ad)
                results.append(result)
                if result["status"] != "skipped":
                    break

    if abort_event.is_set():
        for ad in remaining_dirs:
            rel_dir = str(ad.relative_to(run_dir)) if ad != run_dir else "."
            results.append(
                {
                    "case_dir": rel_dir,
                    "status": "aborted",
                    "error": f"skipped after preflight judge backend failure: {abort_reason[0]}",
                }
            )
    elif remaining_dirs:
        with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
            futs = {pool.submit(_run_one_attempt, ad): ad for ad in remaining_dirs}
            for fut in as_completed(futs):
                if fut.cancelled():
                    ad = futs[fut]
                    rel_dir = str(ad.relative_to(run_dir)) if ad != run_dir else "."
                    reason = abort_reason[0] if abort_reason else "judge backend failure"
                    results.append(
                        {
                            "case_dir": rel_dir,
                            "status": "aborted",
                            "error": f"cancelled after judge backend failure: {reason}",
                        }
                    )
                    continue
                results.append(fut.result())
                if abort_event.is_set():
                    for pending in futs:
                        pending.cancel()

    results.sort(key=lambda r: str(r.get("case_dir") or ""))
    graded = sum(1 for r in results if r.get("status") == "graded")
    skipped = sum(1 for r in results if r.get("status") in ("skipped", "skipped_no_checks"))
    aborted = sum(1 for r in results if r.get("status") == "aborted")
    errors = sum(1 for r in results if r.get("status") == "grading_error")
    escalated_count = sum(1 for r in results if r.get("escalated"))
    pass_rates = [float(r["pass_rate"]) for r in results if isinstance(r.get("pass_rate"), (int, float))]
    mean_pass_rate = round(sum(pass_rates) / len(pass_rates), 4) if pass_rates else None

    summary: dict[str, object] = {
        "mode": "grade",
        "run_dir": str(run_dir),
        "tier0_only": args.tier0_only,
        "judge": str(tier1_backend["label"]) if tier1_backend else "tier0",
        "tier2_judge": str(tier2_backend["label"]) if tier2_backend else None,
        "confidence_threshold": args.confidence_threshold,
        "total": len(results),
        "graded": graded,
        "skipped": skipped,
        "aborted": aborted,
        "escalated": escalated_count,
        "errors": errors,
        "mean_pass_rate": mean_pass_rate,
        "results": results,
    }
    if abort_reason:
        summary["backend_aborted"] = True
        summary["abort_reason"] = abort_reason[0]
    if judge_guidance and judge_guidance_path:
        summary["judge_guidance"] = str(judge_guidance_path)
    print(json.dumps(summary, indent=2))
    if abort_reason:
        return 3
    return 1 if errors else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
