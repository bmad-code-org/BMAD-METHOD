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


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve the active git checkout/worktree root, falling back to this package's repository root."""
    if start is not None and start.exists():
        probe = start if start.is_dir() else start.parent
        res = run_git(["rev-parse", "--show-toplevel"], probe)
        if res is not None and res.returncode == 0 and res.stdout.strip():
            return Path(res.stdout.strip())
    return Path(__file__).resolve().parents[2]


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
    """Write JSON atomically with LF line endings and a random temp suffix."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".{path.name}.{secrets.token_hex(6)}.tmp"
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)
        return True
    except OSError:
        return False


def _safe_session_key(session_id: str, harness: str) -> str:
    seed = session_id.strip() if session_id else f"{harness}-default"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def session_state_path(repo_root: Path, session_id: str, harness: str) -> Path:
    key = _safe_session_key(session_id, harness)
    git_dir = find_git_dir(repo_root)
    if git_dir is not None:
        return git_dir / "bmad-hooks" / "sessions" / f"{key}.json"
    return os_cache_dir() / "sessions" / project_hash(repo_root) / f"{key}.json"


def load_session_state(repo_root: Path, session_id: str, harness: str) -> dict[str, Any]:
    return read_json_safe(session_state_path(repo_root, session_id, harness))


def save_session_state(repo_root: Path, session_id: str, harness: str, state: dict[str, Any]) -> bool:
    return atomic_write_json(session_state_path(repo_root, session_id, harness), state)


def record_session_edits(repo_root: Path, session_id: str, harness: str, rel_paths: list[str]) -> list[str]:
    if not rel_paths:
        return []
    state = load_session_state(repo_root, session_id, harness)
    existing = state.get("edited_files")
    edited = list(existing) if isinstance(existing, list) else []
    for rel in rel_paths:
        if rel not in edited:
            edited.append(rel)
    state["edited_files"] = edited
    state["updated_at"] = int(time.time())
    save_session_state(repo_root, session_id, harness, state)
    return edited


def mark_reminded_once(repo_root: Path, session_id: str, harness: str, key: str) -> bool:
    """Return True if `key` has not yet been shown in this session, and persist it."""
    state = load_session_state(repo_root, session_id, harness)
    raw = state.get("reminded")
    reminded = list(raw) if isinstance(raw, list) else []
    if key in reminded:
        return False
    reminded.append(key)
    state["reminded"] = reminded
    state["updated_at"] = int(time.time())
    save_session_state(repo_root, session_id, harness, state)
    return True


def _normalize_slash(raw: str) -> str:
    return raw.replace("\\", "/")


def _is_windows_abs(path_str: str) -> bool:
    return (len(path_str) >= 3 and path_str[1] == ":" and path_str[2] == "/") or path_str.startswith("//")


def lexical_relpath(raw_path: str, repo_root: Path, cwd: str | None = None) -> str | None:
    """Normalize `raw_path` lexically relative to `repo_root` WITHOUT dereferencing symlinks.

    Returns a POSIX relative path (e.g. `.claude/skills/bmad/SKILL.md`), or None if outside `repo_root`.
    """
    if not raw_path or not raw_path.strip():
        return None
    norm_raw = _normalize_slash(raw_path.strip())
    norm_root = posixpath.normpath(_normalize_slash(str(repo_root))).rstrip("/")

    if norm_raw.startswith("/") or _is_windows_abs(norm_raw):
        abs_norm = posixpath.normpath(norm_raw)
    else:
        base_str = _normalize_slash(cwd) if cwd else norm_root
        abs_norm = posixpath.normpath(f"{base_str.rstrip('/')}/{norm_raw}")

    cmp_abs = abs_norm.lower() if sys.platform == "win32" or _is_windows_abs(abs_norm) else abs_norm
    cmp_root = norm_root.lower() if sys.platform == "win32" or _is_windows_abs(norm_root) else norm_root

    if cmp_abs == cmp_root:
        return "."
    prefix = cmp_root + "/"
    if cmp_abs.startswith(prefix):
        return abs_norm[len(norm_root) + 1 :]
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
