"""Repo-agnostic hook runtime engine: path normalization, session state, caching, telemetry, and env controls."""

from __future__ import annotations

import hashlib
import json
import os
import posixpath
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any


def reconfigure_stdio() -> None:
    """Ensure UTF-8 stdio on Windows pipes while preserving each stream's error handler."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def hooks_disabled() -> bool:
    return os.environ.get("BMAD_HOOKS_DISABLE", "").strip().lower() in {"1", "true", "yes"}


def skipped_checks() -> frozenset[str]:
    raw = os.environ.get("BMAD_HOOKS_SKIP", "")
    return frozenset(part.strip() for part in raw.split(",") if part.strip())


def is_check_skipped(check_id: str) -> bool:
    return check_id in skipped_checks()


def debug_enabled() -> bool:
    return os.environ.get("BMAD_HOOKS_DEBUG", "").strip().lower() in {"1", "true", "yes"}


def telemetry_enabled() -> bool:
    return os.environ.get("BMAD_HOOKS_TELEMETRY", "1").strip().lower() not in {"0", "false", "no", "off"}


def stop_max_loops(default: int = 2) -> int:
    raw = os.environ.get("BMAD_HOOKS_MAX_LOOPS", "").strip()
    if not raw:
        return max(1, default)
    try:
        return max(1, int(raw))
    except ValueError:
        return max(1, default)


def bypass_when_subagent_active(default: str = "auto") -> str:
    raw = os.environ.get("BMAD_HOOKS_BYPASS_SUBAGENT", "").strip().lower()
    if raw in {"auto", "always", "off"}:
        return raw
    return default


_REPO_SOURCE_PREFIXES = ("skills/", "tools/", "tests/", "docs/", "docs-site/", "evals/")


def _is_plan_artifact_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    if norm.startswith("_bmad-output/") and norm.endswith(".md"):
        return True
    if norm.startswith(_REPO_SOURCE_PREFIXES):
        return False
    name = posixpath.basename(norm)
    return (name.endswith("-plan.md") and len(name) > len("-plan.md")) or (
        name.startswith("plan-") and name.endswith(".md") and len(name) > len("plan-.md")
    )


def is_plan_only_paths(rel_paths: list[str]) -> bool:
    """Return True when every edited path is a plan artifact (so Plan Mode can halt cleanly)."""
    if not rel_paths:
        return False
    return all(_is_plan_artifact_path(path) for path in rel_paths)


def run_git(args: list[str], cwd: Path, *, timeout: float = 5.0) -> subprocess.CompletedProcess[str] | None:
    git = shutil.which("git") or "git"
    try:
        return subprocess.run(
            [git, *args],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def is_bmad_repo(path: Path) -> bool:
    """Return True when `path` is a BMAD-METHOD repository checkout/worktree."""
    try:
        return (path / "tools" / "hooks" / "cli.py").is_file()
    except OSError:
        return False


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve the active git checkout/worktree root, falling back to this package's repository root."""
    if start is not None and start.exists():
        probe = start if start.is_dir() else start.parent
        res = run_git(["rev-parse", "--show-toplevel"], probe)
        if res is not None and res.returncode == 0 and res.stdout.strip():
            return Path(res.stdout.strip())
    return Path(__file__).resolve().parents[2]


def find_git_toplevel(start: Path) -> Path | None:
    """Return git's `--show-toplevel` for `start`, or None if outside a git repo."""
    if not start.exists():
        return None
    probe = start if start.is_dir() else start.parent
    res = run_git(["rev-parse", "--show-toplevel"], probe)
    if res is not None and res.returncode == 0 and res.stdout.strip():
        return Path(res.stdout.strip())
    return None


def git_porcelain_z(repo_root: Path) -> tuple[str, list[str], list[str]]:
    """Parse `git status --porcelain=v1 -z -uall` safely (no C-quoting corruption of UTF-8 or ` -> ` names).

    Returns `(raw_output, dirty_paths, untracked_paths)`.
    """
    res = run_git(["status", "--porcelain=v1", "-z", "-uall"], repo_root)
    if res is None or res.returncode != 0:
        return "", [], []
    raw = res.stdout
    dirty: list[str] = []
    dirty_seen: set[str] = set()
    untracked: list[str] = []
    untracked_seen: set[str] = set()
    entries = raw.split("\0")
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        code = entry[:2]
        path = entry[3:].replace("\\", "/")
        if path and path not in dirty_seen:
            dirty_seen.add(path)
            dirty.append(path)
        if code == "??" and path and path not in untracked_seen:
            untracked_seen.add(path)
            untracked.append(path)
        # Rename/copy entries emit a second NUL-terminated original-path field.
        if code[0] in ("R", "C") or code[1] in ("R", "C"):
            i += 1
    return raw, dirty, untracked


def has_origin_dev(repo_root: Path) -> bool:
    """Return True when `origin/dev` shares a local merge-base with `HEAD`."""
    res = run_git(["merge-base", "origin/dev", "HEAD"], repo_root)
    return res is not None and res.returncode == 0


def find_git_dir(repo_root: Path) -> Path | None:
    """Return the per-worktree git metadata directory (`git rev-parse --git-dir`)."""
    res = run_git(["rev-parse", "--git-dir"], repo_root)
    if res is None or res.returncode != 0 or not res.stdout.strip():
        return None
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (repo_root / raw)


def find_git_common_dir(repo_root: Path) -> Path | None:
    """Return the shared git directory where hooks live (`git rev-parse --git-common-dir`)."""
    res = run_git(["rev-parse", "--git-common-dir"], repo_root)
    if res is None or res.returncode != 0 or not res.stdout.strip():
        return None
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (repo_root / raw)


def os_cache_dir() -> Path:
    """Return a user-local OS cache directory for hook telemetry and fallback state (never in git)."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
        root = Path(base) if base else Path(tempfile.gettempdir())
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Caches"
    else:
        xdg = os.environ.get("XDG_CACHE_HOME")
        root = Path(xdg) if xdg else (Path.home() / ".cache")
    return root / "bmad-hooks"


def project_hash(repo_root: Path) -> str:
    return hashlib.sha256(str(repo_root).encode("utf-8")).hexdigest()[:12]


def read_json_safe(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def atomic_write_json(path: Path, data: Any) -> bool:
    """Write JSON atomically with LF line endings and a random temp suffix, cleaning up on failure."""
    payload = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    tmp: Path | None = None
    replaced = False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".{path.name}.{secrets.token_hex(6)}.tmp"
        tmp.write_text(payload, encoding="utf-8", newline="\n")
        os.replace(tmp, path)
        replaced = True
        return True
    except OSError:
        return False
    finally:
        if tmp is not None and not replaced:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def _safe_session_key(session_id: str, harness: str) -> str:
    seed = session_id.strip() if session_id else f"{harness}-default"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def session_state_path(repo_root: Path, session_id: str, harness: str) -> Path:
    key = _safe_session_key(session_id, harness)
    git_dir = find_git_dir(repo_root)
    if git_dir is not None:
        return git_dir / "bmad-hooks" / "sessions" / f"{key}.json"
    return os_cache_dir() / "sessions" / project_hash(repo_root) / f"{key}.json"


def session_edits_dir(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.edits")


def session_reminded_dir(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.reminded")


def session_baseline_path(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.baseline.json")


def load_session_state(repo_root: Path, session_id: str, harness: str) -> dict[str, Any]:
    return read_json_safe(session_state_path(repo_root, session_id, harness))


def save_session_state(repo_root: Path, session_id: str, harness: str, state: dict[str, Any]) -> bool:
    return atomic_write_json(session_state_path(repo_root, session_id, harness), state)


def record_session_edits(repo_root: Path, session_id: str, harness: str, rel_paths: list[str]) -> list[str]:
    """Write edited paths to a unique per-event file so parallel PostToolUse calls never collide (including on Windows)."""
    if not rel_paths:
        return []
    edits_dir = session_edits_dir(repo_root, session_id, harness)
    try:
        edits_dir.mkdir(parents=True, exist_ok=True)
        entry_path = edits_dir / f"{time.time_ns()}-{secrets.token_hex(6)}.json"
        payload = {"ts": int(time.time()), "paths": list(dict.fromkeys(rel_paths))}
        entry_path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    except OSError:
        return []
    return get_session_edits(repo_root, session_id, harness)


def get_session_edits(repo_root: Path, session_id: str, harness: str) -> list[str]:
    """Return deduplicated file paths recorded in this session's per-event edit directory."""
    seen: list[str] = []
    edits_dir = session_edits_dir(repo_root, session_id, harness)
    if not edits_dir.is_dir():
        return seen
    try:
        files = sorted(edits_dir.glob("*.json"))
    except OSError:
        return seen
    for path in files:
        record = read_json_safe(path)
        paths = record.get("paths")
        if isinstance(paths, list):
            for rel in paths:
                if isinstance(rel, str) and rel not in seen:
                    seen.append(rel)
    return seen


def _fingerprint_file(target: Path, *, max_bytes: int = 256 * 1024) -> str:
    try:
        st = target.stat()
    except OSError:
        return "missing"
    if not target.is_file():
        return f"dir:{st.st_mtime_ns}"
    if st.st_size <= max_bytes:
        try:
            digest = hashlib.sha256(target.read_bytes()).hexdigest()[:16]
            return f"f:{st.st_size}:{digest}"
        except OSError:
            return f"f:{st.st_size}:{st.st_mtime_ns}"
    return f"big:{st.st_size}:{st.st_mtime_ns}"


def snapshot_dirty_fingerprints(repo_root: Path) -> dict[str, str]:
    """Snapshot content fingerprints of currently dirty git files and `_bmad/custom/**/*.toml` files."""
    fingerprints: dict[str, str] = {}
    _raw, dirty_paths, _untracked = git_porcelain_z(repo_root)
    for rel in dirty_paths:
        # Fingerprint content only (not git index status code) so `git add` never looks like an agent edit.
        fingerprints[rel] = _fingerprint_file(repo_root / rel)

    custom_dir = repo_root / "_bmad" / "custom"
    if custom_dir.is_dir():
        try:
            for path in sorted(custom_dir.rglob("*.toml")):
                if path.is_file():
                    rel = path.relative_to(repo_root).as_posix()
                    fingerprints[rel] = _fingerprint_file(path)
        except OSError:
            pass
    return fingerprints


def ensure_session_baseline(repo_root: Path, session_id: str, harness: str, *, force_refresh: bool = False) -> None:
    """Capture a baseline dirty-file snapshot for this session (overwrite atomically when `force_refresh=True`)."""
    baseline_path = session_baseline_path(repo_root, session_id, harness)
    if not force_refresh and baseline_path.is_file():
        return
    snap = snapshot_dirty_fingerprints(repo_root)
    payload = {"ts": int(time.time()), "files": snap}
    if force_refresh:
        atomic_write_json(baseline_path, payload)
        if not session_id:
            # Avoid inheriting stale edits/reminders across anonymous sessions sharing `<harness>-default`.
            for stale_dir in (
                session_edits_dir(repo_root, session_id, harness),
                session_reminded_dir(repo_root, session_id, harness),
            ):
                if stale_dir.is_dir():
                    shutil.rmtree(stale_dir, ignore_errors=True)
        return
    try:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        with baseline_path.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
    except (FileExistsError, OSError):
        return


def load_session_baseline(repo_root: Path, session_id: str, harness: str) -> dict[str, str] | None:
    baseline_path = session_baseline_path(repo_root, session_id, harness)
    if not baseline_path.is_file():
        return None
    data = read_json_safe(baseline_path)
    files = data.get("files")
    if not isinstance(files, dict):
        return None
    return {str(k): str(v) for k, v in files.items()}


def detect_changed_since_baseline(repo_root: Path, baseline: dict[str, str] | None) -> list[str]:
    """Return paths newly dirtied or modified since the session baseline (including shell-made edits)."""
    if baseline is None:
        return []
    current = snapshot_dirty_fingerprints(repo_root)
    changed: list[str] = []
    for rel, fp in current.items():
        if baseline.get(rel) != fp:
            changed.append(rel)
    return changed


def mark_reminded_once(repo_root: Path, session_id: str, harness: str, key: str) -> bool:
    """Return True if `key` has not yet been shown in this session, using atomic exclusive flag creation."""
    reminded_dir = session_reminded_dir(repo_root, session_id, harness)
    flag = reminded_dir / f"{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}.flag"
    try:
        reminded_dir.mkdir(parents=True, exist_ok=True)
        with flag.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(key + "\n")
        return True
    except FileExistsError:
        return False
    except OSError:
        return False


def _normalize_slash(raw: str) -> str:
    norm = raw.replace("\\", "/")
    # Strip Windows extended-length path prefixes (`\\?\C:\...` -> `C:/...`, `\\?\UNC\srv\...` -> `//srv/...`).
    if norm.startswith("//?/UNC/"):
        return "//" + norm[len("//?/UNC/") :]
    if norm.startswith("//?/"):
        return norm[len("//?/") :]
    return norm


def _is_windows_abs(path_str: str) -> bool:
    return (len(path_str) >= 3 and path_str[1] == ":" and path_str[2] == "/") or path_str.startswith("//")


def lexical_relpath(raw_path: str, repo_root: Path, cwd: str | None = None) -> str | None:
    """Normalize `raw_path` lexically relative to `repo_root` WITHOUT dereferencing in-repo symlinks.

    Handles symlinked parent directories (e.g. macOS `/tmp` -> `/private/tmp`) by resolving only
    ancestor prefixes outside the repo and returning the untouched lexical suffix inside the repo.
    """
    if not raw_path or not raw_path.strip():
        return None
    norm_raw = _normalize_slash(raw_path.strip())
    norm_root = posixpath.normpath(_normalize_slash(str(repo_root))).rstrip("/")

    if norm_raw.startswith("/") or _is_windows_abs(norm_raw):
        abs_norm = posixpath.normpath(norm_raw)
    else:
        if cwd and cwd.strip():
            norm_cwd = _normalize_slash(cwd.strip())
            if norm_cwd.startswith("/") or _is_windows_abs(norm_cwd):
                base_str = posixpath.normpath(norm_cwd)
            else:
                base_str = posixpath.normpath(f"{norm_root}/{norm_cwd}")
        else:
            base_str = norm_root
        abs_norm = posixpath.normpath(f"{base_str.rstrip('/')}/{norm_raw}")

    case_fold = sys.platform == "win32" or _is_windows_abs(abs_norm) or _is_windows_abs(norm_root)
    cmp_abs = abs_norm.lower() if case_fold else abs_norm
    cmp_root = norm_root.lower() if case_fold else norm_root

    if cmp_abs == cmp_root:
        return "."
    prefix = cmp_root + "/"
    if cmp_abs.startswith(prefix):
        return abs_norm[len(norm_root) + 1 :]

    # Fallback for symlinked workspace parents (e.g. `/tmp/repo/...` vs `/private/tmp/repo`):
    # walk top-down so in-repo symlinks like `.claude/skills/bmad` are NEVER dereferenced.
    try:
        if not repo_root.exists():
            return None
        resolved_root = repo_root.resolve()
    except OSError:
        return None

    parts = abs_norm.split("/")
    for idx in range(1, len(parts) + 1):
        cand_str = "/".join(parts[:idx]) or "/"
        try:
            cand = Path(cand_str)
            if cand.exists() and cand.resolve() == resolved_root:
                suffix = "/".join(parts[idx:])
                return suffix or "."
        except OSError:
            continue
    return None


def venv_python(repo_root: Path) -> str | None:
    """Return the repo's `.venv` Python executable if installed, avoiding uv cache locks."""
    candidates = (
        repo_root / ".venv" / "Scripts" / "python.exe",
        repo_root / ".venv" / "bin" / "python",
        repo_root / ".venv" / "bin" / "python3",
    )
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def log_telemetry(repo_root: Path, record: dict[str, Any]) -> None:
    """Append a lightweight JSONL telemetry entry to the OS cache dir; fail silently if unwritable."""
    if not telemetry_enabled():
        return
    try:
        target = os_cache_dir() / f"telemetry-{project_hash(repo_root)}.jsonl"
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ts": int(time.time()), **record}
        with target.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        return
