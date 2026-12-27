#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""What run_evals.py and run_triggers.py share: the harness, the clean room, containment, run folders.

The harness is the agent CLI the evals run through, described by four keys the model that first
runs an eval records in this skill's customization (`[workflow.harness]`):

  command     argv for one non-interactive run; "{prompt}" is the input, "{cwd}" the workspace.
  skill_dir   the folder under the workspace the CLI reads skills from.
  env         env vars for the run: a value is set as given, with "~" meaning the fresh HOME;
              an empty value forwards the host's value when it has one.
  home_files  files or folders under the host home brought into the fresh HOME at the same
              path, so a CLI logged in through a file or keychain stays logged in.

Further harnesses, one per tool or model, are named tables under `[workflow.harnesses.<name>]`
with the same keys; `--harness-name <name>` picks one, and repeated runs the command once per
name. The runners read them through the project's customization resolver, or from
`--harness <json>` for a project without BMad. A run happens in a clean room: a temporary folder outside the
project holding the workspace and the fresh HOME, so the project's instruction files and
installed skills are not ancestors of the run. The workspace is copied back afterwards.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import hashlib
import io
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

SKILL_ROOT = Path(__file__).resolve().parents[1]
HARNESS_KEY = "workflow.harness"
HARNESSES_KEY = "workflow.harnesses"
DEFAULT_SKILL_DIR = ".agents/skills"
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._-]+")
PLACEHOLDER_RE = re.compile(r"\{(?:prompt|query|cwd)\}")
# A subprocess on Windows cannot start without these; nothing else crosses uninvited.
PLATFORM_ENV = ("SYSTEMROOT", "COMSPEC", "PATHEXT", "TEMP", "TMP") if sys.platform == "win32" else ()


# A skill's eval output folder; never staged into a clean room, never committed.
RESULTS_DIR = ".eval-results"
ATTEMPT_MARKERS = ("timing.json", "grading.json", "case.json", "transcript.jsonl")


def utc_now_iso() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def read_json(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def digest(value: object) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()


def file_digest(path: Path) -> str:
    """Include executable bits in staged identity. Plain files keep their original digest format."""
    with path.open("rb") as stream:
        bits = os.fstat(stream.fileno()).st_mode & 0o111
        content = hashlib.file_digest(stream, "sha256").hexdigest()
    return f"{content}:x{bits:o}" if bits else content


def judge_source(entry: object) -> str | None:
    """Only explicitly shared fixtures can supply source previews to judges."""
    if not isinstance(entry, dict) or entry.get("judge_source") is not True:
        return None
    for field in ("from", "to"):
        name = entry.get(field)
        if not isinstance(name, str) or not name:
            return None
        if any(p.startswith(".") or p.casefold() == "_bmad" for p in Path(name).parts):
            return None
    return Path(entry["to"]).as_posix()


def source_receipt(entry: dict, fingerprint: str) -> str:
    """Bind a preview to the approved mapping and the exact frozen input."""
    return digest([entry, fingerprint])


def inventory(root: Path) -> dict[str, str]:
    """Snapshot regular files and link targets in a workspace or a materialized skill."""
    entries = {}
    for current, dirs, files in os.walk(root):
        parent = Path(current)
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in [*dirs, *files]:
            path = parent / name
            key = path.relative_to(root).as_posix()
            if path.is_symlink():
                entries[key] = "link:" + os.readlink(path)
            elif path.is_file():
                entries[key] = file_digest(path)
    return entries


def match_glob_parts(path_parts: tuple[str, ...], pat_parts: tuple[str, ...]) -> bool:
    if not pat_parts:
        return not path_parts
    head, rest = pat_parts[0], pat_parts[1:]
    if head == "**":
        return match_glob_parts(path_parts, rest) or (bool(path_parts) and match_glob_parts(path_parts[1:], pat_parts))
    if not path_parts:
        return False
    return fnmatch.fnmatchcase(path_parts[0], head) and match_glob_parts(path_parts[1:], rest)


def unexpected_changes(before: dict, after: dict, allowed=()) -> list[str]:
    """Only new regular files matching a complete, root-relative output pattern are allowed."""

    def approved(name: str) -> bool:
        if name in before or after[name].startswith("link:"):
            return False
        parts = name.split("/")
        for pattern in allowed:
            globs = pattern.split("/")
            # A wildcard cannot opt into the runtime or hidden harness folders.
            if (parts[0] == "_bmad" or parts[0].startswith(".")) and parts[0] != globs[0]:
                continue
            if globs[-1] == "**" and len(parts) < len(globs):
                continue
            if match_glob_parts(tuple(parts), tuple(globs)):
                return True
        return False

    return sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k) and not approved(k))


def execution_id(folder: Path) -> str:
    """Fingerprint the captured response and workspace before grading."""
    files = {
        f: file_digest(folder / f)
        for f in (
            "case.json",
            "prompt.txt",
            "transcript.jsonl",
            "turns.json",
            "before.json",
            "sources.json",
            "after.json",
        )
        if (folder / f).is_file()
    }
    return digest([files, inventory(folder / "cwd") if (folder / "cwd").is_dir() else None])


def evidence_id(folder: Path) -> str:
    timing = folder / "timing.json"
    return digest([execution_id(folder), file_digest(timing) if timing.is_file() else None])


def reference_digest(name: str, roots: list[Path]) -> str | None:
    """Resolve an external expected file in the same order at grading and report time."""
    if is_machine_path(name) or has_parent_escape(name):
        return None
    for root in roots:
        try:
            candidate = contained(root, name)
        except ValueError:
            continue
        if candidate.is_file():
            return file_digest(candidate)
    return None


def grade_complete(grade: dict, criteria_count: int = 0) -> bool:
    """Older grades may lack the partial flag, so check the verdicts themselves."""
    items = grade.get("expectations")
    return (
        not grade.get("partial")
        and isinstance(items, list)
        and bool(items)
        and len(items) == grade.get("expected_count", criteria_count or len(items))
        and all(isinstance(item, dict) and isinstance(item.get("passed"), bool) for item in items)
    )


def grade_evidence_current(folder: Path, grade: dict) -> bool:
    if grade.get("evidence_id") and grade["evidence_id"] != evidence_id(folder):
        return False
    if "reference_digests" not in grade:
        return True
    try:
        roots = [Path(r) for r in grade["reference_roots"]]
        return all(reference_digest(k, roots) == v for k, v in grade["reference_digests"].items())
    except (KeyError, TypeError, AttributeError, OSError, ValueError):
        return False


@contextlib.contextmanager
def run_writer(root: Path):
    """Hold the same OS lock across creation, resume or grading. Close releases it even after a crash."""
    with (root / ".run.lock").open("a+b") as stream:
        try:
            if os.name == "nt":
                import msvcrt

                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise ValueError(f"cannot lock run {root}, another writer may be active: {exc}") from exc
        yield


def planned_attempts(root: Path) -> dict[Path, dict] | None:
    """Scope discovery to the immutable job list, including missing attempts."""
    root = root.resolve()
    for base in (root, root.parent):
        if not (base / "run.json").is_file():
            continue
        meta = read_json(base / "run.json")
        if not isinstance(meta, dict) or "attempts" not in meta:
            continue
        return {
            contained(base, row["path"]): row for row in meta["attempts"] if base == root or row["config"] == root.name
        }
    return None


def case_rows(data: object) -> list[dict]:
    """Validate the common case envelope before indexing, selecting or exporting rows."""
    cases = data.get("cases") if isinstance(data, dict) else data
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty list of cases or {'cases': [...]}")
    seen = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"cases[{index}] must be a JSON object")
        cid = case.get("id")
        if isinstance(cid, bool) or not isinstance(cid, (str, int)) or not str(cid).strip():
            raise ValueError(f"cases[{index}] needs a nonempty string or integer id")
        key = safe_name(cid).casefold()
        if key in seen:
            raise ValueError(f"colliding case id: {cid!r}")
        seen.add(key)
    return cases


def read_json_dict(path: Path) -> dict:
    """Treat unreadable optional run records as absent. Never use for required inputs."""
    try:
        data = read_json(path)
    except (OSError, json.JSONDecodeError, UnicodeError):
        return {}
    return data if isinstance(data, dict) else {}


def attempt_identity(folder: Path, *ids: object) -> tuple[str, str, Path]:
    """Resolve case ID, repetition and case folder, including single-run legacy layouts."""
    repeated = re.fullmatch(r"run-\d+", folder.name)
    case_folder = folder.parent if repeated else folder
    cid = next((value for value in ids if value is not None and value != ""), case_folder.name)
    return str(cid), folder.name if repeated else "run-1", case_folder


def legacy_attempt_dirs(root: Path, markers: tuple[str, ...]) -> list[Path]:
    """Discover attempts without a manifest, excluding fixtures copied into cwd/."""
    folders = {}
    for directory, dirs, files in os.walk(root):
        path = Path(directory)
        if "cwd" in dirs and any(name in files for name in ATTEMPT_MARKERS):
            dirs.remove("cwd")
        if any(marker in files for marker in markers):
            folders.setdefault(path.resolve(), path)
    return sorted(folders.values(), key=Path.as_posix)


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _safe_resolve(path: Path) -> Path | None:
    try:
        return path.resolve()
    except OSError:
        return None


def _first_nonempty_line(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def _find_worktree_roots(start: Path) -> tuple[Path, Path] | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            return None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if not _safe_is_file(commondir_file):
            continue
        raw_common = _first_nonempty_line(commondir_file)
        if not raw_common:
            continue
        common_candidate = Path(raw_common)
        if not common_candidate.is_absolute():
            common_candidate = gitdir / common_candidate
        common = _safe_resolve(common_candidate)
        if common is None or not _safe_is_dir(common):
            continue
        return candidate, common.parent
    return None


def find_project_root(start: Path) -> Path | None:
    """Nearest ancestor holding `_bmad/` (bounded at a linked worktree root), else nearest `.git`."""
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    wt_roots = _find_worktree_roots(current)
    wt_root = wt_roots[0] if wt_roots is not None else None
    git_root: Path | None = None
    for candidate in (current, *current.parents):
        if _safe_is_dir(candidate / "_bmad"):
            return candidate
        if git_root is None and _safe_exists(candidate / ".git"):
            git_root = candidate
        if wt_root is not None and candidate == wt_root:
            break
    return git_root


def _logical_git_config_lines(text: str) -> list[str]:
    """Join backslash-continued git-config lines while keeping `#`/`;` comments unjoined."""
    logical: list[str] = []
    pending: list[str] = []
    in_quotes = False
    for raw_line in text.splitlines():
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        in_comment = False
        escaped_eol = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if in_quotes:
                if ch == "\\":
                    if i + 1 < n:
                        i += 2
                        continue
                    escaped_eol = True
                    break
                if ch == '"':
                    in_quotes = False
                i += 1
                continue
            if ch in ("#", ";"):
                in_comment = True
                break
            if ch == '"':
                in_quotes = True
                i += 1
                continue
            if ch == "\\":
                if i + 1 < n:
                    i += 2
                    continue
                escaped_eol = True
                break
            i += 1
        if escaped_eol and not in_comment:
            pending.append(line[:-1])
            continue
        pending.append(line)
        logical.append("".join(pending))
        pending.clear()
        in_quotes = False
    if pending:
        logical.append("".join(pending))
    return logical


def _strip_git_config_inline_comment_and_unquote(raw: str) -> str:
    """Decode a git-config value, preserving quoted spaces and escapes in/outside quotes."""
    out: list[str] = []
    escapes = {"n": "\n", "t": "\t", "b": "\b"}
    in_quotes = False
    seen_content = False
    last_significant = 0
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if in_quotes:
            if ch == "\\" and i + 1 < n:
                nxt = raw[i + 1]
                out.append(escapes.get(nxt, nxt))
                i += 2
            elif ch == '"':
                in_quotes = False
                i += 1
            else:
                out.append(ch)
                i += 1
            seen_content = True
            last_significant = len(out)
            continue
        if ch in ("#", ";"):
            break
        if ch == '"':
            in_quotes = True
            seen_content = True
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            out.append(escapes.get(nxt, nxt))
            seen_content = True
            last_significant = len(out)
            i += 2
            continue
        if ch in (" ", "\t"):
            if seen_content:
                out.append(ch)
            i += 1
            continue
        out.append(ch)
        seen_content = True
        last_significant = len(out)
        i += 1
    return "".join(out[:last_significant])


def _read_raw_git_config_bmad_workspace(config_path: Path) -> str | None:
    if not _safe_is_file(config_path):
        return None
    try:
        text = config_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    in_bmad = False
    found: str | None = None
    for raw_line in _logical_git_config_lines(text):
        stripped = raw_line.strip()
        if not stripped or stripped[0] in ("#", ";"):
            continue
        if stripped.startswith("["):
            end = stripped.find("]")
            if end == -1:
                in_bmad = False
                continue
            in_bmad = stripped[1:end].strip().lower() == "bmad"
            remainder = stripped[end + 1 :].strip()
            if not remainder or remainder[0] in ("#", ";"):
                continue
            stripped = remainder
        if not in_bmad:
            continue
        if "=" in stripped:
            key_part, val_part = stripped.split("=", 1)
            if key_part.strip().lower() != "workspace":
                continue
            found = _strip_git_config_inline_comment_and_unquote(val_part)
            continue
        bare_key = stripped.split("#", 1)[0].split(";", 1)[0].strip().lower()
        if bare_key == "workspace":
            found = ""
    return found


def _find_git_common_dir(start: Path) -> tuple[Path, Path] | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            resolved_git = _safe_resolve(git_entry)
            return (candidate, resolved_git) if resolved_git is not None else None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if _safe_is_file(commondir_file):
            raw_common = _first_nonempty_line(commondir_file)
            if not raw_common:
                continue
            common_candidate = Path(raw_common)
            if not common_candidate.is_absolute():
                common_candidate = gitdir / common_candidate
            common = _safe_resolve(common_candidate)
            if common is not None and _safe_is_dir(common):
                return candidate, common
            continue
        if _read_raw_git_config_bmad_workspace(gitdir / "config") is not None:
            return candidate, gitdir
    return None


def _find_linked_workspace_root(start: Path) -> Path | None:
    git_info = _find_git_common_dir(start)
    if git_info is None:
        return None
    _repo_root, common_git_dir = git_info
    raw = _read_raw_git_config_bmad_workspace(common_git_dir / "config")
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = common_git_dir.parent / candidate
    resolved = _safe_resolve(candidate)
    if resolved is None or not _safe_is_dir(resolved):
        return None
    if resolved.name == "_bmad":
        ws_root = resolved.parent
        bmad_dir = resolved
    else:
        ws_root = resolved
        bmad_dir = ws_root / "_bmad"
    if not _safe_is_dir(bmad_dir):
        return None
    return _safe_resolve(ws_root) or ws_root


def find_bmad_root(start: Path) -> Path | None:
    """Nearest ancestor holding `_bmad/`, walking linked-worktree `commondir` or `bmad.workspace` when absent."""
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        if _safe_is_dir(candidate / "_bmad"):
            return candidate
    roots = _find_worktree_roots(current)
    if roots is not None:
        wt_root, main_root = roots
        try:
            rel_sub = current.relative_to(wt_root)
        except ValueError:
            rel_sub = Path()
        search_start = (main_root / rel_sub) if rel_sub.parts else main_root
        for candidate in (search_start, *search_start.parents):
            if _safe_is_dir(candidate / "_bmad"):
                return candidate
    return _find_linked_workspace_root(current)


# --- harness -----------------------------------------------------------------


def validate_harness(harness: object) -> dict:
    if not isinstance(harness, dict):
        raise ValueError("harness must be a table")
    command = harness.get("command")
    if not isinstance(command, list) or not command or not all(isinstance(t, str) for t in command):
        raise ValueError("harness.command must be a non-empty list of strings")
    if not any("{prompt}" in t for t in command):
        raise ValueError("harness.command needs a {prompt} token")
    skill_dir = harness.get("skill_dir", DEFAULT_SKILL_DIR)
    if not isinstance(skill_dir, str) or not skill_dir.strip():
        raise ValueError("harness.skill_dir must be a non-empty relative path")
    if is_machine_path(skill_dir) or has_parent_escape(skill_dir):
        raise ValueError(f"harness.skill_dir must be a relative workspace path without '..': {skill_dir!r}")
    env = harness.get("env", {})
    if not isinstance(env, dict) or not all(isinstance(v, str) for v in env.values()):
        raise ValueError('harness.env is a table of var = "value" ("" forwards the host value, "~" is the fresh HOME)')
    if not isinstance(harness.get("home_files", []), list):
        raise ValueError("harness.home_files must be a list")
    return harness


def resolve_harness(
    project_root: Path | None, explicit: Path | None, name: str | None = None, *, core_scripts: Path | None = None
) -> tuple[dict | None, str]:
    """The harness table and where it came from; (None, why) when there is none.

    With a name, the table is `[workflow.harnesses.<name>]`; a name not recorded is a ValueError.
    The runner never reads the override files itself: the project's resolver merges the layers.
    """
    if explicit is not None:
        if not explicit.is_file():
            return None, f"harness file not found: {explicit}"
        return validate_harness(read_json(explicit)), str(explicit)
    if project_root is None:
        return None, "no project root"
    bmad_root = project_root
    resolver = (core_scripts or bmad_root / "_bmad" / "scripts") / "resolve_customization.py"
    if core_scripts is None and not _safe_is_file(resolver):
        fallback_root = find_bmad_root(project_root)
        if fallback_root is not None:
            candidate = fallback_root / "_bmad" / "scripts" / "resolve_customization.py"
            if _safe_is_file(candidate):
                bmad_root = fallback_root
                resolver = candidate
    if not _safe_is_file(resolver):
        return None, "BMad is not set up in this project; pass --harness"
    key = HARNESSES_KEY if name else HARNESS_KEY
    argv = [sys.executable, str(resolver), "--skill", str(SKILL_ROOT), "--project-root", str(bmad_root)]
    proc = subprocess.run([*argv, "--key", key], capture_output=True, text=True, encoding="utf-8")
    if proc.returncode != 0:
        return None, f"customization resolver failed: {proc.stderr.strip()[-300:]}"
    found = json.loads(proc.stdout or "{}").get(key)
    if name:
        named = found if isinstance(found, dict) else {}
        if name not in named:
            recorded = ", ".join(sorted(named)) or "none"
            raise ValueError(f"no harness named {name!r} in bmad-eval's customization; recorded: {recorded}")
        return validate_harness(named[name]), f"customization {HARNESSES_KEY}.{name}"
    if not isinstance(found, dict) or not found.get("command"):
        return None, "no harness recorded in bmad-eval's customization"
    return validate_harness(found), f"customization {HARNESS_KEY}"


def add_harness_args(p) -> None:
    """The two ways a runner is told its harness: a JSON file, or recorded names."""
    p.add_argument("--harness", type=Path, default=None, help="harness JSON for a project without BMad")
    p.add_argument(
        "--harness-name",
        action="append",
        default=[],
        help="a harness recorded under [workflow.harnesses.<name>]; repeat to run once per name",
    )


def run_each_harness(main: Callable[[list[str]], int], argv: list[str], names: list[str]) -> int:
    """Run a runner once per harness name and print one JSON object keyed by name.

    Each run keeps its own run folder. The exit code is the worst of the runs.
    """
    rest, skip = [], False
    for token in argv:
        if skip:
            skip = False
        elif token == "--harness-name":
            skip = True
        elif not token.startswith("--harness-name="):
            rest.append(token)
    results, codes = {}, []
    for name in dict.fromkeys(names):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            codes.append(main([*rest, "--harness-name", name]))
        text = out.getvalue().strip()
        try:
            results[name] = json.loads(text) if text else None
        except json.JSONDecodeError:
            results[name] = text
    print(json.dumps({"harnesses": results}, indent=2))
    order = (0, 1, 3, 2)  # a usage error outranks a missing harness, which outranks a failed attempt
    return max(codes, key=lambda c: order.index(c) if c in order else len(order))


def build_argv(harness: Mapping, prompt: str, cwd: str) -> list[str]:
    """The command with its placeholders filled in one pass, so a prompt that mentions `{cwd}` reaches the CLI as written."""
    values = {"{prompt}": prompt, "{query}": prompt, "{cwd}": cwd}
    return [PLACEHOLDER_RE.sub(lambda m: values[m.group(0)], str(t)) for t in harness["command"]]


def install_browser_blocker_shims(bin_dir: Path) -> Path | None:
    """Create POSIX `open`/`xdg-open` no-op shims so headless subprocesses cannot launch OS browsers."""
    if sys.platform == "win32":
        return None
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = '#!/bin/sh\necho "bmad-eval clean-room blocked browser launcher: $0 $*" >&2\nexit 1\n'
    for name in ("open", "xdg-open"):
        shim = bin_dir / name
        if not shim.exists():
            shim.write_text(script, encoding="utf-8", newline="\n")
            shim.chmod(0o755)
    return bin_dir


def build_case_env(
    harness: Mapping | None,
    home_dir: Path,
    host_env: Mapping[str, str],
    *,
    blocker_bin: Path | None = None,
) -> dict[str, str]:
    """The subprocess environment, built from scratch, never from os.environ.

    PATH, the fresh HOME (and USERPROFILE on Windows), then the harness's `env`: a value is set
    as given with "~" expanded to the fresh HOME; an empty value forwards the host's value when
    the host has one set non-empty, and is left out otherwise, since an empty credential would
    override the CLI's own login. When `blocker_bin` is supplied, it is prepended to PATH so OS
    browser launchers cannot fire from headless clean-room subprocesses.
    """
    env = {"PATH": host_env.get("PATH", ""), "HOME": str(home_dir)}
    if sys.platform == "win32":
        env["USERPROFILE"] = str(home_dir)
    for name in PLATFORM_ENV:
        if name in host_env:
            env[name] = host_env[name]
    for name, value in ((harness or {}).get("env") or {}).items():
        if value == "":
            if host_env.get(str(name)):
                env[str(name)] = host_env[str(name)]
        else:
            env[str(name)] = expand_home(str(value), home_dir)
    if blocker_bin is not None:
        existing_path = env.get("PATH", "")
        env["PATH"] = f"{blocker_bin}{os.pathsep}{existing_path}" if existing_path else str(blocker_bin)
    return env


def expand_home(value: str, home_dir: Path) -> str:
    if value == "~":
        return str(home_dir)
    if value.startswith("~/"):
        return str(home_dir / value[2:])
    return value


def make_home(harness: Mapping | None, room: Path) -> Path:
    """The fresh HOME for one run: folders named by `env` values made, `home_files` brought over.

    `home_files` are paths relative to the host home (`.codex/auth.json`, `Library/Keychains`),
    placed at the same path inside the fresh HOME: a file is copied, a folder is linked.
    """
    harness = harness or {}
    home = room / ".home"
    home.mkdir(parents=True, exist_ok=True)
    for value in (harness.get("env") or {}).values():
        if str(value).startswith("~/"):
            contained(home, str(value)[2:]).mkdir(parents=True, exist_ok=True)
    host_home = Path.home()
    for entry in harness.get("home_files") or []:
        rel = str(entry).removeprefix("~/").removeprefix("~")
        src = host_home / rel
        dest = contained(home, rel)
        if dest.exists() or dest.is_symlink():
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.is_dir():
            dest.symlink_to(src, target_is_directory=True)
        elif src.is_file():
            shutil.copy2(src, dest)
        else:
            print(f"Warning: home_files entry not found on this host: {src}", file=sys.stderr)
    return home


# --- the clean room ----------------------------------------------------------


def run_in_clean_room(
    harness: Mapping,
    case_dir: Path,
    prompt: str,
    timeout: int,
    stage: Callable[[Path], None],
    *,
    turns=(),
    prepare_turn=None,
) -> dict:
    """One harness run in a temporary room outside the project; the workspace comes back to case_dir/cwd.

    `stage(cwd)` fills the workspace before the run. The room holds the workspace, made a git
    root so harnesses that look for a project boundary stop there, and the fresh HOME beside it.
    Leaves prompt.txt, transcript.jsonl (stdout), stderr.txt and cwd/ in case_dir. Returns
    status ("ok", "error", "timeout", "harness-missing"), return_code, elapsed_s, stdout, stderr.
    """
    case_dir.mkdir(parents=True, exist_ok=True)
    (case_dir / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    with tempfile.TemporaryDirectory(prefix="bmad-eval-", ignore_cleanup_errors=True) as tmp:
        room = Path(tmp)
        cwd = room / "cwd"
        cwd.mkdir()
        stage(cwd)
        write_json(case_dir / "before.json", inventory(cwd))
        outer = inventory(room / "_bmad")
        # Drop GIT_DIR and host global/system git config: a git hook exports GIT_DIR and git init would rewrite it.
        subprocess.run(["git", "init", "-q", str(cwd)], capture_output=True, env=git_clean_env())
        blocker_bin = install_browser_blocker_shims(room / ".no-browser-bin")
        history = []
        receipts = []
        outputs = []
        errors = []
        start = time.monotonic()
        current_home = make_home(harness, room)
        for index, turn in enumerate([{"input": prompt}, *turns]):
            session = turn.get("session", "continue" if index else "initial")
            if session == "fresh":
                history.clear()
                current_home = make_home(harness, room / f"session-{index}")
            if prepare_turn and turn.get("install"):
                prepare_turn(cwd, turn)
            visible = turn["input"]
            if history:
                visible = (
                    "Conversation so far (visible messages only)\n"
                    + json.dumps(history, ensure_ascii=False)
                    + "\n\nCurrent user request\n"
                    + visible
                )
            env = build_case_env(harness, current_home, os.environ, blocker_bin=blocker_bin)
            env.setdefault("BROWSER", "/usr/bin/false")
            env.setdefault("NO_BROWSER", "1")
            argv = build_argv(harness, visible, str(cwd))
            status, return_code, stdout, stderr = "ok", 0, b"", b""
            prior = inventory(cwd) if turns else {}
            began = time.monotonic()
            remaining = timeout - (began - start)
            try:
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(argv, timeout)
                proc = subprocess.run(
                    argv, capture_output=True, stdin=subprocess.DEVNULL, cwd=str(cwd), env=env, timeout=remaining
                )
                stdout, stderr, return_code = proc.stdout or b"", proc.stderr or b"", proc.returncode
                if return_code != 0:
                    status = "error"
            except FileNotFoundError as exc:
                status, return_code, stderr = "harness-missing", -1, f"command not found: {exc}".encode()
            except subprocess.TimeoutExpired as exc:
                status, return_code = "timeout", -1
                stdout, stderr = exc.stdout or b"", (exc.stderr or b"") + f"\nTIMEOUT after {timeout}s".encode()
            outputs.append(stdout.decode("utf-8", errors="replace"))
            errors.append(stderr.decode("utf-8", errors="replace"))
            if turns:
                summary = extract_transcript_text(outputs[-1])
                after = inventory(cwd)
                exchange = {"user": turn["input"], "assistant": summary["final_response"]}
                history.append(exchange)
                receipts.append(
                    {
                        **exchange,
                        "session": session,
                        "status": status,
                        "elapsed_s": round(time.monotonic() - began, 3),
                        "installed": turn.get("install", []),
                        "changed": sorted(
                            name for name in set(prior) | set(after) if prior.get(name) != after.get(name)
                        ),
                    }
                )
                write_json(case_dir / "turns.json", receipts)
                (case_dir / f"turn-{index + 1}.jsonl").write_text(outputs[-1], encoding="utf-8", newline="\n")
            if status != "ok":
                break
        elapsed = time.monotonic() - start
        write_json(case_dir / "after.json", inventory(cwd))
        outer_changed = inventory(room / "_bmad") != outer
        shutil.copytree(cwd, case_dir / "cwd", symlinks=True, ignore=shutil.ignore_patterns(".git"), dirs_exist_ok=True)
    stdout_text = "\n".join(outputs)
    stderr_text = "\n".join(errors)
    (case_dir / "transcript.jsonl").write_text(stdout_text, encoding="utf-8", newline="\n")
    (case_dir / "stderr.txt").write_text(stderr_text, encoding="utf-8", newline="\n")
    return {
        "status": status,
        "return_code": return_code,
        "outer_changed": outer_changed,
        "outputs": outputs,
        "elapsed_s": round(elapsed, 3),
        "stdout": stdout_text,
        "stderr": stderr_text,
    }


def git_clean_env() -> dict[str, str]:
    """Environment for isolated git commands: drops inherited GIT_* and disables global/system git config."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    return env


def _git_cmd(cwd: Path, *args: str) -> list[str]:
    return ["git", "-C", str(cwd), "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args]


def _run_git(args: list[str], *, env: dict[str, str]) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(args, capture_output=True, env=env)
    if proc.returncode != 0:
        msg = (
            proc.stderr.decode("utf-8", errors="replace").strip()
            or proc.stdout.decode("utf-8", errors="replace").strip()
        )
        raise RuntimeError(f"git command failed ({' '.join(args)}): {msg or f'exit {proc.returncode}'}")
    return proc


# Track each affected path. A rename must report both the old path and the new file.
_STATUS_ARGS = ("status", "--porcelain=v1", "-uall", "-z", "--ignored", "--no-renames")


def _parse_git_status_z(raw: bytes) -> list[tuple[str, str]]:
    """Each NUL-delimited record from _STATUS_ARGS contains one status and one path."""
    return [
        (chunk[:2].decode("ascii", errors="replace"), chunk[3:].decode("utf-8", errors="replace"))
        for chunk in raw.split(b"\0")
        if len(chunk) >= 4
    ]


class CleanRoomPool:
    """Pooled clean rooms for read-only evals: one warm HOME + cached staged cwd per (worker, sandbox)."""

    def __init__(self, harness: Mapping, workers: int) -> None:
        self._harness = harness
        self._workers = max(1, workers)
        self._tmp: tempfile.TemporaryDirectory | None = None
        self._slots: queue.Queue[int] = queue.Queue()
        self._homes: dict[int, Path] = {}
        self._workspaces: dict[tuple[int, str], tuple[Path, str, frozenset[str]]] = {}
        self._uv_cache: Path | None = None
        self._blocker_bin: Path | None = None

    def __enter__(self) -> CleanRoomPool:
        self._tmp = tempfile.TemporaryDirectory(prefix="bmad-eval-pool-", ignore_cleanup_errors=True)
        root = Path(self._tmp.name)
        self._uv_cache = root / ".uv-cache"
        self._uv_cache.mkdir(parents=True, exist_ok=True)
        self._blocker_bin = install_browser_blocker_shims(root / ".no-browser-bin")
        for slot in range(self._workers):
            slot_root = root / f"slot-{slot}"
            slot_root.mkdir(parents=True, exist_ok=True)
            self._homes[slot] = make_home(self._harness, slot_root)
            self._slots.put(slot)
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None

    def _get_workspace(
        self, slot: int, fingerprint: str, stage: Callable[[Path], None]
    ) -> tuple[Path, str, frozenset[str]]:
        key = (slot, fingerprint)
        if key in self._workspaces:
            return self._workspaces[key]
        assert self._tmp is not None
        cwd = Path(self._tmp.name) / f"ws-{slot}-{fingerprint[:12]}"
        if cwd.exists():
            shutil.rmtree(cwd, ignore_errors=True)
        cwd.mkdir(parents=True, exist_ok=True)
        stage(cwd)
        g_env = git_clean_env()
        try:
            _run_git(["git", "init", "-q", str(cwd)], env=g_env)
            _run_git(_git_cmd(cwd, "config", "user.email", "eval@local"), env=g_env)
            _run_git(_git_cmd(cwd, "config", "user.name", "Eval"), env=g_env)
            _run_git(_git_cmd(cwd, "add", "-A"), env=g_env)
            _run_git(_git_cmd(cwd, "commit", "-qm", "baseline", "--allow-empty"), env=g_env)
            sha = _run_git(_git_cmd(cwd, "rev-parse", "HEAD"), env=g_env).stdout.decode("utf-8").strip()
            st = _run_git(_git_cmd(cwd, *_STATUS_ARGS), env=g_env)
            ignored = frozenset(p for xy, p in _parse_git_status_z(st.stdout) if xy == "!!")
        except Exception:
            shutil.rmtree(cwd, ignore_errors=True)
            raise
        info = (cwd, sha, ignored)
        self._workspaces[key] = info
        return info

    def run(
        self,
        fingerprint: str,
        case_dir: Path,
        prompt: str,
        timeout: int,
        stage: Callable[[Path], None],
    ) -> dict:
        """Run one prompt in a leased warm clean room, asserting read-only state via `git status` and `HEAD`."""
        case_dir.mkdir(parents=True, exist_ok=True)
        (case_dir / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
        slot = self._slots.get()
        try:
            cwd, baseline_sha, baseline_ignored = self._get_workspace(slot, fingerprint, stage)
            env = build_case_env(self._harness, self._homes[slot], os.environ, blocker_bin=self._blocker_bin)
            env.setdefault("BROWSER", "/usr/bin/false")
            env.setdefault("NO_BROWSER", "1")
            if self._uv_cache is not None:
                env.setdefault("UV_CACHE_DIR", str(self._uv_cache))
            argv = build_argv(self._harness, prompt, str(cwd))
            status, return_code, stdout, stderr = "ok", 0, b"", b""
            start = time.time()
            try:
                proc = subprocess.run(
                    argv, capture_output=True, stdin=subprocess.DEVNULL, cwd=str(cwd), env=env, timeout=timeout
                )
                stdout, stderr, return_code = proc.stdout or b"", proc.stderr or b"", proc.returncode
                if return_code != 0:
                    status = "error"
            except FileNotFoundError as e:
                status, return_code, stderr = "harness-missing", -1, f"command not found: {e}".encode()
            except subprocess.TimeoutExpired as e:
                status, return_code = "timeout", -1
                stdout, stderr = e.stdout or b"", (e.stderr or b"") + f"\nTIMEOUT after {timeout}s".encode()
            elapsed = time.time() - start

            g_env = git_clean_env()
            st = subprocess.run(
                _git_cmd(cwd, *_STATUS_ARGS),
                capture_output=True,
                env=g_env,
            )
            head_proc = subprocess.run(_git_cmd(cwd, "rev-parse", "HEAD"), capture_output=True, env=g_env)
            mutations: list[str] = []
            deletions: list[str] = []
            if st.returncode != 0 or head_proc.returncode != 0:
                self._workspaces.pop((slot, fingerprint), None)
                shutil.rmtree(cwd, ignore_errors=True)
                mutations = ["<git-check-failed>"]
            else:
                mutations = [
                    path_str
                    for xy, path_str in _parse_git_status_z(st.stdout)
                    if not (xy == "!!" and path_str in baseline_ignored)
                ]
                head_sha = head_proc.stdout.decode("utf-8", errors="replace").strip()
                head_drifted = head_sha != baseline_sha
                if mutations or head_drifted:
                    if head_drifted and "<git-head-moved>" not in mutations:
                        mutations.append("<git-head-moved>")
                    try:
                        dest_cwd = case_dir / "cwd"
                        for rel in mutations:
                            if rel.startswith("<"):
                                continue
                            raw_src = cwd / rel
                            if raw_src.is_symlink():
                                continue
                            try:
                                src = contained(cwd, rel)
                            except ValueError:
                                continue
                            if not src.exists():
                                deletions.append(rel)
                            elif src.is_file():
                                target = contained(dest_cwd, rel)
                                target.parent.mkdir(parents=True, exist_ok=True)
                                shutil.copy2(src, target)
                    finally:
                        if baseline_ignored:
                            self._workspaces.pop((slot, fingerprint), None)
                            shutil.rmtree(cwd, ignore_errors=True)
                        else:
                            r1 = subprocess.run(
                                _git_cmd(cwd, "reset", "--hard", baseline_sha), capture_output=True, env=g_env
                            )
                            r2 = subprocess.run(_git_cmd(cwd, "clean", "-fdx"), capture_output=True, env=g_env)
                            if r1.returncode != 0 or r2.returncode != 0:
                                self._workspaces.pop((slot, fingerprint), None)
                                shutil.rmtree(cwd, ignore_errors=True)
        finally:
            self._slots.put(slot)

        stdout_text = stdout.decode("utf-8", errors="replace")
        stderr_text = stderr.decode("utf-8", errors="replace")
        (case_dir / "transcript.jsonl").write_text(stdout_text, encoding="utf-8", newline="\n")
        (case_dir / "stderr.txt").write_text(stderr_text, encoding="utf-8", newline="\n")
        return {
            "status": status,
            "return_code": return_code,
            "elapsed_s": round(elapsed, 3),
            "stdout": stdout_text,
            "stderr": stderr_text,
            "workspace_mutations": mutations,
            "workspace_deletions": deletions,
        }


def account_transcript(transcript_text: str) -> dict:
    """Best-effort usage from what the harness printed.

    When the output is line-delimited JSON, per-message usage on assistant events is summed,
    a turn-level usage block on any event overrides the sum, and tool calls are counted;
    anything else degrades to zero counts with `tokens_reported` false, and elapsed time is
    the metric.
    """
    input_tokens = 0
    output_tokens = 0
    total_steps = 0
    tool_calls: dict[str, int] = {}
    cache = {}
    cache_keys = ("cache_creation_input_tokens", "cache_read_input_tokens", "cached_input_tokens")
    found_usage = False
    for evt in _parse_transcript_events(transcript_text):
        msg_usage = (evt.get("message") or {}).get("usage") if isinstance(evt.get("message"), dict) else None
        for key in cache_keys:
            if isinstance(msg_usage, dict) and key in msg_usage:
                cache[key] = cache.get(key, 0) + int(msg_usage[key] or 0)
            if isinstance(evt.get("usage"), dict) and key in evt["usage"]:
                cache[key] = int(evt["usage"][key] or 0)
        if evt.get("type") == "assistant":
            total_steps += 1
            msg = evt.get("message", {})
            usage = msg.get("usage") if isinstance(msg, dict) else None
            if isinstance(usage, dict):
                found_usage = True
                input_tokens += int(usage.get("input_tokens", 0) or 0)
                output_tokens += int(usage.get("output_tokens", 0) or 0)
            for item in msg.get("content", []) if isinstance(msg, dict) else []:
                if isinstance(item, dict) and item.get("type") == "tool_use":
                    name = item.get("name", "?")
                    tool_calls[name] = tool_calls.get(name, 0) + 1
        elif evt.get("event") == "step_update" and isinstance(evt.get("step_update"), dict):
            su = evt["step_update"]
            step_type, state = su.get("step_type"), su.get("state")
            if step_type == "agent_response" and state == "DONE":
                total_steps += 1
                usage = su.get("usage")
                if isinstance(usage, dict):
                    found_usage = True
                    input_tokens += int(usage.get("input_tokens", 0) or 0)
                    output_tokens += int(usage.get("output_tokens", 0) or 0)
            elif step_type in ("tool", "subagent") and state == "DONE":
                info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                name = su.get("tool_name") or info.get("name") or ("subagent" if step_type == "subagent" else "?")
                tool_calls[str(name)] = tool_calls.get(str(name), 0) + 1
        elif evt.get("type") == "item.completed" and isinstance(evt.get("item"), dict):
            item = evt["item"]
            item_type = item.get("type")
            if item_type == "collab_tool_call":
                name = item.get("tool") or "subagent"
                tool_calls[name] = tool_calls.get(name, 0) + 1
            elif item_type == "command_execution":
                tool_calls["command_execution"] = tool_calls.get("command_execution", 0) + 1
            elif item_type == "agent_message":
                total_steps += 1
        elif isinstance(evt.get("usage"), dict):
            # A turn-level usage block is authoritative over the running sum.
            usage = evt["usage"]
            found_usage = True
            input_tokens = int(usage.get("input_tokens", input_tokens) or input_tokens)
            output_tokens = int(usage.get("output_tokens", output_tokens) or output_tokens)
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": input_tokens + output_tokens,
        "tokens_reported": found_usage,
        "cache_usage": cache,
        "total_steps": total_steps,
        "tool_calls": tool_calls,
        "total_tool_calls": sum(tool_calls.values()),
    }


def account_turns(outputs: list[str]) -> dict:
    rows = [account_transcript(turn) for turn in outputs]
    totals = {
        k: sum(row[k] for row in rows)
        for k in ("input_tokens", "output_tokens", "total_tokens", "total_steps", "total_tool_calls")
    }
    totals["tokens_reported"] = all(row["tokens_reported"] for row in rows)
    for k in ("tool_calls", "cache_usage"):
        totals[k] = {name: sum(row[k].get(name, 0) for row in rows) for name in set().union(*(r[k] for r in rows))}
    return totals


def _parse_transcript_events(raw_text: str) -> list[dict]:
    """Parse line-delimited JSON objects (or a single JSON object/list of objects) from transcript text."""
    events: list[dict] = []
    for line in raw_text.splitlines():
        s = line.strip()
        if not s:
            continue
        try:
            evt = json.loads(s)
        except json.JSONDecodeError:
            continue
        if isinstance(evt, dict):
            events.append(evt)
    if events:
        return events
    stripped = raw_text.strip()
    if stripped.startswith(("{", "[")):
        try:
            whole = json.loads(stripped)
        except json.JSONDecodeError:
            return []
        if isinstance(whole, dict):
            return [whole]
        if isinstance(whole, list):
            return [item for item in whole if isinstance(item, dict)]
    return []


def _extract_content_text_blocks(content: object) -> list[str]:
    """Extract only text blocks from a message content payload (never tool_use, tool_result, or thinking)."""
    if isinstance(content, str):
        return [content] if content else []
    if not isinstance(content, list):
        return []
    texts: list[str] = []
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") in ("text", "output_text") and isinstance(item.get("text"), str):
            texts.append(item["text"])
    return texts


def extract_assistant_text(raw_text: str) -> str:
    """Return assistant-only output text for JSONL transcripts, or `raw_text` for plain text.

    When `raw_text` parses as JSONL events (at least one JSON object line) or a single JSON object,
    scans ONLY assistant output (assistant message text blocks, final result text, assistant text
    deltas, and Codex `agent_message` items) — never `tool_result`, `user`, `tool_use` inputs,
    thinking blocks, or raw file-read payloads. Falls back to `raw_text` only for plain text.
    """
    events = _parse_transcript_events(raw_text)
    if not events:
        return raw_text

    chunks: list[str] = []
    agy_step_deltas: dict[object, list[str]] = {}
    agy_anon_buf: list[str] = []
    gemini_delta_buf: list[str] = []
    stream_delta_buf: list[str] = []

    def _flush(buf: list[str]) -> None:
        if buf:
            chunks.append("".join(buf))
            buf.clear()

    for evt in events:
        evt_event = evt.get("event")
        evt_type = evt.get("type")

        # Agy stream-json (`{"event": "step_update", ...}` / `{"event": "result", ...}`)
        if evt_event == "step_update" and isinstance(evt.get("step_update"), dict):
            _flush(gemini_delta_buf)
            _flush(stream_delta_buf)
            su = evt["step_update"]
            if su.get("step_type") == "agent_response":
                delta = su.get("text_delta")
                if isinstance(delta, str):
                    si = su.get("step_index")
                    if si is not None:
                        agy_step_deltas.setdefault(si, []).append(delta)
                    else:
                        agy_anon_buf.append(delta)
                if isinstance(su.get("text"), str):
                    chunks.append(su["text"])
                if "content" in su:
                    chunks.extend(_extract_content_text_blocks(su.get("content")))
            else:
                _flush(agy_anon_buf)
            continue

        if evt_event == "result" and isinstance(evt.get("result"), dict):
            _flush(agy_anon_buf)
            _flush(gemini_delta_buf)
            _flush(stream_delta_buf)
            res_obj = evt["result"]
            for key in ("response", "text"):
                val = res_obj.get(key)
                if isinstance(val, str) and val:
                    chunks.append(val)
            continue

        _flush(agy_anon_buf)

        # Gemini CLI stream-json (`{"type": "message", "role": "assistant"|"model", ...}`)
        if evt_type == "message":
            _flush(stream_delta_buf)
            if evt.get("role") in ("assistant", "model"):
                if evt.get("delta") is True and isinstance(evt.get("content"), str):
                    gemini_delta_buf.append(evt["content"])
                else:
                    _flush(gemini_delta_buf)
                    chunks.extend(_extract_content_text_blocks(evt.get("content")))
                    if isinstance(evt.get("text"), str):
                        chunks.append(evt["text"])
            else:
                _flush(gemini_delta_buf)
            continue

        _flush(gemini_delta_buf)

        # Claude Code / Cursor stream-json (`{"type": "assistant", ...}`, `{"type": "result", ...}`)
        if evt_type == "assistant":
            _flush(stream_delta_buf)
            msg = evt.get("message")
            if isinstance(msg, dict):
                chunks.extend(_extract_content_text_blocks(msg.get("content")))
            elif "content" in evt:
                chunks.extend(_extract_content_text_blocks(evt.get("content")))
            elif isinstance(evt.get("text"), str):
                chunks.append(evt["text"])
            continue

        if evt_type == "result":
            _flush(stream_delta_buf)
            res = evt.get("result")
            if isinstance(res, str) and res:
                chunks.append(res)
            elif isinstance(res, dict):
                for key in ("response", "text"):
                    val = res.get(key)
                    if isinstance(val, str) and val:
                        chunks.append(val)
            elif isinstance(evt.get("response"), str) and evt["response"]:
                chunks.append(evt["response"])
            continue

        # Anthropic SSE partial streaming (`claude --include-partial-messages`)
        if evt_type == "stream_event" and isinstance(evt.get("event"), dict):
            inner = evt["event"]
            itype = inner.get("type")
            if itype == "content_block_delta":
                delta = inner.get("delta")
                if isinstance(delta, dict) and delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                    stream_delta_buf.append(delta["text"])
            elif itype == "content_block_start":
                cb = inner.get("content_block")
                if isinstance(cb, dict) and cb.get("type") == "text" and isinstance(cb.get("text"), str):
                    stream_delta_buf.append(cb["text"])
            elif itype in ("content_block_stop", "message_stop"):
                _flush(stream_delta_buf)
            continue

        # OpenAI Responses / Codex streaming deltas
        if evt_type == "response.output_text.delta" and isinstance(evt.get("delta"), str):
            stream_delta_buf.append(evt["delta"])
            continue

        if evt_type == "response.output_text.done" and isinstance(evt.get("text"), str):
            _flush(stream_delta_buf)
            chunks.append(evt["text"])
            continue

        _flush(stream_delta_buf)

        # Codex CLI (`codex exec --json`): `{"type": "item.completed", "item": {"type": "agent_message", ...}}`
        if evt_type in ("item.completed", "item.updated", "item.started") and isinstance(evt.get("item"), dict):
            item = evt["item"]
            item_type = item.get("type")
            if item_type == "agent_message" or (item_type == "message" and item.get("role") == "assistant"):
                if isinstance(item.get("text"), str):
                    chunks.append(item["text"])
                if "content" in item:
                    chunks.extend(_extract_content_text_blocks(item.get("content")))
            continue

        # Minimal generic JSONL object `{"text": "..."}` with no event/type/tool metadata
        if (
            evt_event is None
            and evt_type is None
            and evt.get("role") in (None, "assistant", "model")
            and not any(k in evt for k in ("tool_use_id", "tool_name", "tool_info", "tool_result"))
            and isinstance(evt.get("text"), str)
        ):
            chunks.append(evt["text"])

    _flush(agy_anon_buf)
    _flush(gemini_delta_buf)
    _flush(stream_delta_buf)
    for parts in agy_step_deltas.values():
        if parts:
            chunks.append("".join(parts))

    return "\n".join(chunks)


def detect_load(output: str, token: str) -> bool:
    """Did a synthetic skill load? Checks for its canary token in assistant output only."""
    if not token:
        return False
    return token in extract_assistant_text(output)


def extract_transcript_text(raw_text: str, max_tool_output_chars: int = 20000) -> dict[str, object]:
    """Distill raw transcript text (step_update JSONL, stream-json, Gemini, SSE, Codex, single JSON, or plain text)."""
    parsed_events = _parse_transcript_events(raw_text)
    if not parsed_events:
        return {
            "final_response": raw_text.strip(),
            "tool_calls": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        }

    tool_calls: list[dict[str, object]] = []
    text_deltas: list[str] = []
    claude_texts: list[str] = []
    codex_texts: list[str] = []
    codex_finals: list[str] = []
    saw_commentary = False
    gemini_texts: list[str] = []
    gemini_delta_buf: list[str] = []
    stream_texts: list[str] = []
    stream_delta_buf: list[str] = []
    openai_done_texts: list[str] = []
    result_response = ""
    input_tokens = 0
    output_tokens = 0
    tool_results: dict[str, str] = {}

    def _flush_into(buf: list[str], dest: list[str]) -> None:
        if buf:
            dest.append("".join(buf))
            buf.clear()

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
                        tool_results[tid] = joined

    def _preview(text: str) -> str:
        if len(text) <= max_tool_output_chars:
            return text
        return text[:max_tool_output_chars] + "\n... [truncated]"

    for evt in parsed_events:
        evt_event = evt.get("event")
        evt_type = evt.get("type")

        if evt_event == "step_update" and isinstance(evt.get("step_update"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
            su = evt["step_update"]
            step_type, state = su.get("step_type"), su.get("state")
            if step_type == "agent_response":
                if isinstance(su.get("text_delta"), str):
                    text_deltas.append(su["text_delta"])
                if isinstance(su.get("text"), str):
                    text_deltas.append(su["text"])
                if "content" in su:
                    text_deltas.extend(_extract_content_text_blocks(su.get("content")))
                if state == "DONE" and isinstance(su.get("usage"), dict):
                    input_tokens += int(su["usage"].get("input_tokens", 0) or 0)
                    output_tokens += int(su["usage"].get("output_tokens", 0) or 0)
            elif step_type in ("tool", "subagent") and state == "DONE":
                info = su.get("tool_info") if isinstance(su.get("tool_info"), dict) else {}
                name = str(su.get("tool_name") or info.get("name") or ("subagent" if step_type == "subagent" else "?"))
                params = info.get("parameters") if isinstance(info.get("parameters"), dict) else {}
                output = str(info.get("output") or "")
                tool_calls.append(
                    {
                        "index": len(tool_calls) + 1,
                        "name": name,
                        "parameters": params,
                        "output_preview": _preview(output),
                    }
                )
        elif evt_event == "result" and isinstance(evt.get("result"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
            res_obj = evt["result"]
            for key in ("response", "text"):
                val = res_obj.get(key)
                if isinstance(val, str) and val.strip():
                    result_response = val
                    break
            if isinstance(evt.get("usage"), dict):
                u = evt["usage"]
                input_tokens = int(u.get("input_tokens", input_tokens) or input_tokens)
                output_tokens = int(u.get("output_tokens", output_tokens) or output_tokens)
        elif evt_type == "message":
            _flush_into(stream_delta_buf, stream_texts)
            if evt.get("role") in ("assistant", "model"):
                if evt.get("delta") is True and isinstance(evt.get("content"), str):
                    gemini_delta_buf.append(evt["content"])
                else:
                    _flush_into(gemini_delta_buf, gemini_texts)
                    gemini_texts.extend(_extract_content_text_blocks(evt.get("content")))
                    if isinstance(evt.get("text"), str):
                        gemini_texts.append(evt["text"])
            else:
                _flush_into(gemini_delta_buf, gemini_texts)
        elif evt_type == "assistant" and isinstance(evt.get("message"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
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
                    output = tool_results.get(tid, "")
                    tool_calls.append(
                        {
                            "index": len(tool_calls) + 1,
                            "name": str(item.get("name") or "?"),
                            "parameters": item.get("input") if isinstance(item.get("input"), dict) else {},
                            "output_preview": _preview(output),
                        }
                    )
        elif evt_type == "result":
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
            res = evt.get("result")
            if isinstance(res, str) and res.strip():
                result_response = res
            elif isinstance(res, dict):
                for key in ("response", "text"):
                    val = res.get(key)
                    if isinstance(val, str) and val.strip():
                        result_response = val
                        break
            elif isinstance(evt.get("response"), str) and evt["response"].strip():
                result_response = evt["response"]
            if isinstance(evt.get("usage"), dict):
                u = evt["usage"]
                input_tokens = int(u.get("input_tokens", input_tokens) or input_tokens)
                output_tokens = int(u.get("output_tokens", output_tokens) or output_tokens)
        elif evt_type == "stream_event" and isinstance(evt.get("event"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            inner = evt["event"]
            itype = inner.get("type")
            if itype == "content_block_delta":
                delta = inner.get("delta")
                if isinstance(delta, dict) and delta.get("type") == "text_delta" and isinstance(delta.get("text"), str):
                    stream_delta_buf.append(delta["text"])
            elif itype == "content_block_start":
                cb = inner.get("content_block")
                if isinstance(cb, dict) and cb.get("type") == "text" and isinstance(cb.get("text"), str):
                    stream_delta_buf.append(cb["text"])
            elif itype in ("content_block_stop", "message_stop"):
                _flush_into(stream_delta_buf, stream_texts)
        elif evt_type == "response.output_text.delta" and isinstance(evt.get("delta"), str):
            _flush_into(gemini_delta_buf, gemini_texts)
            stream_delta_buf.append(evt["delta"])
        elif evt_type == "response.output_text.done" and isinstance(evt.get("text"), str):
            _flush_into(gemini_delta_buf, gemini_texts)
            stream_delta_buf.clear()
            openai_done_texts.append(evt["text"])
        elif evt_type == "item.completed" and isinstance(evt.get("item"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
            item = evt["item"]
            if item.get("type") == "agent_message":
                # Progress is visible in the raw log but is not the answer to grade or replay.
                if item.get("phase") == "commentary":
                    saw_commentary = True
                    continue
                dest = codex_finals if item.get("phase") == "final_answer" else codex_texts
                if isinstance(item.get("text"), str):
                    dest.append(item["text"])
                if "content" in item:
                    dest.extend(_extract_content_text_blocks(item.get("content")))
            elif item.get("type") == "collab_tool_call":
                tool_calls.append(
                    {
                        "index": len(tool_calls) + 1,
                        "name": item.get("tool") or "subagent",
                        "parameters": {},
                        "output_preview": _preview(str(item.get("status", ""))),
                    }
                )
            elif item.get("type") == "command_execution":
                tool_calls.append(
                    {
                        "index": len(tool_calls) + 1,
                        "name": "command_execution",
                        "parameters": {"command": str(item.get("command") or "")},
                        "output_preview": _preview(str(item.get("aggregated_output") or "")),
                    }
                )
        elif evt_type == "turn.completed" and isinstance(evt.get("usage"), dict):
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)
            u = evt["usage"]
            input_tokens = int(u.get("input_tokens", input_tokens) or input_tokens)
            output_tokens = int(u.get("output_tokens", output_tokens) or output_tokens)
        else:
            _flush_into(gemini_delta_buf, gemini_texts)
            _flush_into(stream_delta_buf, stream_texts)

    _flush_into(gemini_delta_buf, gemini_texts)
    _flush_into(stream_delta_buf, stream_texts)

    final_response = (
        result_response
        or "".join(text_deltas)
        or "\n\n".join(claude_texts)
        or "\n\n".join(codex_finals or codex_texts)
        or "\n\n".join(gemini_texts)
        or "\n\n".join(openai_done_texts)
        or "\n\n".join(stream_texts)
    ).strip()
    if not final_response and not saw_commentary:
        final_response = extract_assistant_text(raw_text).strip()
    if not final_response and not tool_calls and not any("type" in e or "event" in e for e in parsed_events):
        final_response = raw_text.strip()
    return {
        "final_response": final_response,
        "tool_calls": tool_calls,
        "usage": {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
        },
    }


def extract_transcript_summary(transcript_path: Path, max_tool_output_chars: int = 20000) -> dict[str, object]:
    """Read and distill a `transcript.jsonl` file."""
    if not transcript_path.is_file():
        return {
            "final_response": "",
            "tool_calls": [],
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0},
        }
    raw_text = transcript_path.read_text(encoding="utf-8-sig", errors="replace")
    summary = extract_transcript_text(raw_text, max_tool_output_chars=max_tool_output_chars)
    turns = transcript_path.parent / "turns.json"
    if turns.is_file():
        summary["turns"] = read_json(turns)
        summary["final_response"] = summary["turns"][-1]["assistant"]
    return summary


# --- containment and run folders ----------------------------------------------


def is_machine_path(path: str) -> bool:
    """True when `path` is absolute, home-relative, UNC, or drive-prefixed (machine-specific)."""
    return path.startswith(("~", "/", "\\")) or bool(Path(path).anchor) or bool(re.match(r"^[A-Za-z]:", path))


def has_parent_escape(path: str) -> bool:
    """True when `path` contains a `..` traversal component (under POSIX or Windows separators)."""
    return ".." in Path(path).parts or ".." in PurePosixPath(path).parts or ".." in PureWindowsPath(path).parts


def safe_name(value: object) -> str:
    """A folder name from a case id: no separators, no `..`, never empty."""
    name = SAFE_NAME_RE.sub("_", str(value)).strip(".")
    return name or "unnamed"


def contained(root: Path, rel: str) -> Path:
    """`root / rel` when it stays inside root; ValueError when it would escape."""
    root = root.resolve()
    target = (root / rel).resolve()
    if target != root and root not in target.parents:
        raise ValueError(f"path escapes the workspace: {rel}")
    return target


def results_dir_for(skill_path: Path) -> Path:
    """The default output folder of a skill's runs, inside the skill."""
    return skill_path / RESULTS_DIR


def ensure_results_gitignore(results_dir: Path) -> None:
    """Keep a `.eval-results/` folder out of git: it ignores itself, so a run never dirties `git status`."""
    results_dir.mkdir(parents=True, exist_ok=True)
    marker = results_dir / ".gitignore"
    if not marker.exists():
        marker.write_text("*\n", encoding="utf-8", newline="\n")


def make_run_dir(output_dir: Path, label: str) -> tuple[str, Path]:
    """A new run folder. A second run in the same second gets a suffix, never the same folder."""
    if output_dir.name == RESULTS_DIR:
        ensure_results_gitignore(output_dir)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    for n in range(1, 1000):
        run_id = f"{stamp}-{label}" if n == 1 else f"{stamp}-{label}-{n}"
        run_dir = (output_dir / run_id).resolve()
        try:
            run_dir.mkdir(parents=True, exist_ok=False)
        except FileExistsError:
            continue
        return run_id, run_dir
    raise RuntimeError(f"could not create a run folder under {output_dir}")


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors="strict")
        sys.stderr.reconfigure(encoding="utf-8", errors="strict")
    parser = argparse.ArgumentParser(description="Preview only the selected harness command without starting a run.")
    parser.add_argument("--project-root", type=Path, required=True)
    choice = parser.add_mutually_exclusive_group()
    choice.add_argument("--harness-name")
    choice.add_argument("--harness", type=Path)
    options = parser.parse_args()
    try:
        harness, note = resolve_harness(options.project_root.resolve(), options.harness, options.harness_name)
    except (OSError, ValueError):
        parser.error("Check the selected harness name and settings.")
    if not harness:
        parser.error("No command available. Check setup and the selected harness.")
    print(json.dumps(harness["command"]))
