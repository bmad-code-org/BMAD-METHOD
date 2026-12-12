#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Consumer offline hook runtime engine: git diff extraction, session state, caching, telemetry, and plugins.

Writes all runtime state, telemetry, and `<300`-token static advisories under `.git/bmad-hooks/`
(per-worktree git metadata dir, with OS cache fallback when outside git) so working trees stay clean.
Discovers optional module-provided hook plugins dynamically from `_bmad/*/scripts/hooks/hook_checks_*.py`.
100% stdlib-only and module-agnostic.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import posixpath
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HUNK_HEADER_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
_MAX_EXTRA_UNTRACKED_HASH_FILES = 64
_MAX_HASH_FILE_BYTES = 256 * 1024
_ADVISORY_MAX_LINES = 8
_ADVISORY_MAX_CHARS = 1100  # Keeps advisory strictly <300 tokens across tokenizers.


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


def find_git_toplevel(start: Path) -> Path | None:
    if not start.exists():
        return None
    probe = start if start.is_dir() else start.parent
    res = run_git(["rev-parse", "--show-toplevel"], probe)
    if res is not None and res.returncode == 0 and res.stdout.strip():
        return Path(res.stdout.strip())
    return None


def find_project_root(start: Path | None = None) -> Path:
    """Resolve the active project root: nearest `_bmad/`, else git top-level, else cwd."""
    probe = start if start is not None else Path.cwd()
    try:
        resolved = probe.resolve()
    except OSError:
        resolved = probe
    if resolved.is_file():
        resolved = resolved.parent
    for candidate in (resolved, *resolved.parents):
        if (candidate / "_bmad").is_dir():
            return candidate
    git_top = find_git_toplevel(resolved)
    if git_top is not None:
        return git_top
    return resolved


def find_git_dir(repo_root: Path) -> Path | None:
    res = run_git(["rev-parse", "--git-dir"], repo_root)
    if res is None or res.returncode != 0 or not res.stdout.strip():
        return None
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (repo_root / raw)


def find_git_common_dir(repo_root: Path) -> Path | None:
    res = run_git(["rev-parse", "--git-common-dir"], repo_root)
    if res is None or res.returncode != 0 or not res.stdout.strip():
        return None
    raw = Path(res.stdout.strip())
    return raw if raw.is_absolute() else (repo_root / raw)


def os_cache_dir() -> Path:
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


def runtime_dir(repo_root: Path) -> Path:
    """Return `.git/bmad-hooks` for the active worktree (or OS cache fallback outside git)."""
    git_dir = find_git_dir(repo_root)
    if git_dir is not None:
        return git_dir / "bmad-hooks"
    return os_cache_dir() / "projects" / project_hash(repo_root)


def advisory_path(repo_root: Path) -> Path:
    return runtime_dir(repo_root) / "advisory.md"


def telemetry_path(repo_root: Path) -> Path:
    return runtime_dir(repo_root) / "telemetry.jsonl"


def read_json_safe(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def atomic_write_text(path: Path, text: str) -> bool:
    tmp: Path | None = None
    replaced = False
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.parent / f".{path.name}.{secrets.token_hex(6)}.tmp"
        tmp.write_text(text, encoding="utf-8", newline="\n")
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


def atomic_write_json(path: Path, data: Any) -> bool:
    return atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def write_advisory(repo_root: Path, lines: list[str]) -> Path | None:
    """Write `<300`-token structured advisories to `.git/bmad-hooks/advisory.md` (removes stale file if empty)."""
    target = advisory_path(repo_root)
    cleaned = [line.strip() for line in lines if line and line.strip()]
    if not cleaned:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass
        return None
    header = "# BMAD Quality Advisories (diff-scoped, non-blocking)\n\n"
    selected: list[str] = []
    budget = _ADVISORY_MAX_CHARS - len(header)
    for item in cleaned[:_ADVISORY_MAX_LINES]:
        bullet = item if item.startswith("- ") else f"- {item}"
        if len(bullet) > 220:
            bullet = bullet[:217].rstrip() + "..."
        if budget - (len(bullet) + 1) < 0:
            break
        selected.append(bullet)
        budget -= len(bullet) + 1
    body = header + "\n".join(selected) + "\n"
    if atomic_write_text(target, body):
        return target
    return None


def _safe_session_key(session_id: str, harness: str) -> str:
    seed = f"{harness}:{session_id.strip()}" if session_id and session_id.strip() else f"{harness}-default"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def session_state_path(repo_root: Path, session_id: str, harness: str) -> Path:
    return runtime_dir(repo_root) / "sessions" / f"{_safe_session_key(session_id, harness)}.json"


def session_edits_dir(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.edits")


def session_baseline_path(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.baseline.json")


def session_reminded_dir(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.reminded")


def load_session_state(repo_root: Path, session_id: str, harness: str) -> dict[str, Any]:
    return read_json_safe(session_state_path(repo_root, session_id, harness))


def save_session_state(repo_root: Path, session_id: str, harness: str, state: dict[str, Any]) -> bool:
    return atomic_write_json(session_state_path(repo_root, session_id, harness), state)


def record_session_edits(repo_root: Path, session_id: str, harness: str, rel_paths: list[str]) -> list[str]:
    """Append edited paths via collision-free per-event JSON file (<5ms, safe under parallel PostToolUse)."""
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
    return list(dict.fromkeys(rel_paths))


def get_session_edits(repo_root: Path, session_id: str, harness: str) -> list[str]:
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


def git_porcelain_z(repo_root: Path) -> tuple[str, list[str], list[str]]:
    res = run_git(["status", "--porcelain=v1", "-z", "-uall"], repo_root)
    if res is None or res.returncode != 0:
        return "", [], []
    raw = res.stdout
    dirty: list[str] = []
    untracked: list[str] = []
    entries = raw.split("\0")
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if len(entry) < 4:
            continue
        code = entry[:2]
        path = entry[3:].replace("\\", "/")
        if path and path not in dirty:
            dirty.append(path)
        if code == "??" and path and path not in untracked:
            untracked.append(path)
        if code[0] in ("R", "C") or code[1] in ("R", "C"):
            i += 1
    return raw, dirty, untracked


def _fingerprint_file(target: Path, *, max_bytes: int = _MAX_HASH_FILE_BYTES) -> str:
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
    fingerprints: dict[str, str] = {}
    _raw, dirty_paths, _untracked = git_porcelain_z(repo_root)
    for rel in dirty_paths:
        fingerprints[rel] = _fingerprint_file(repo_root / rel)
    return fingerprints


def ensure_session_baseline(repo_root: Path, session_id: str, harness: str, *, force_refresh: bool = False) -> None:
    baseline_path = session_baseline_path(repo_root, session_id, harness)
    if not force_refresh and baseline_path.is_file():
        return
    snap = snapshot_dirty_fingerprints(repo_root)
    payload = {"ts": int(time.time()), "files": snap}
    if force_refresh:
        atomic_write_json(baseline_path, payload)
        if not session_id:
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
    if baseline is None:
        return []
    current = snapshot_dirty_fingerprints(repo_root)
    return [rel for rel, fp in current.items() if baseline.get(rel) != fp]


def _hash_file_into(h: hashlib._Hash, label: str, target: Path) -> None:
    try:
        st = target.stat()
    except OSError:
        h.update(f"\0{label}:missing".encode())
        return
    h.update(f"\0{label}:{st.st_size}:{st.st_mtime_ns}:".encode())
    if target.is_file() and st.st_size <= _MAX_HASH_FILE_BYTES:
        try:
            h.update(hashlib.sha256(target.read_bytes()).digest())
        except OSError:
            pass


def compute_tree_hash(
    repo_root: Path,
    porcelain: str,
    untracked: list[str],
    scoped_paths: list[str],
) -> str:
    h = hashlib.sha256()
    h.update(porcelain.encode("utf-8", errors="replace"))
    for diff_args in (["diff", "--cached"], ["diff"]):
        res = run_git(diff_args, repo_root)
        if res is not None and res.returncode == 0:
            h.update(b"\0")
            h.update(res.stdout.encode("utf-8", errors="replace"))
    scoped_set = set(scoped_paths)
    for rel in sorted(scoped_set):
        _hash_file_into(h, f"scoped:{rel}", repo_root / rel)
    extra = [rel for rel in sorted(untracked) if rel not in scoped_set]
    for rel in extra[:_MAX_EXTRA_UNTRACKED_HASH_FILES]:
        _hash_file_into(h, f"untracked:{rel}", repo_root / rel)
    return h.hexdigest()[:16]


def _resolve_diff_base(repo_root: Path, base_ref: str) -> str:
    if base_ref == "merge-base":
        for candidate in ("origin/main", "origin/dev", "main", "dev"):
            mb = run_git(["merge-base", candidate, "HEAD"], repo_root)
            if mb is not None and mb.returncode == 0 and mb.stdout.strip():
                return mb.stdout.strip()
    head_ok = run_git(["rev-parse", "--verify", "HEAD"], repo_root)
    if head_ok is not None and head_ok.returncode == 0:
        return "HEAD"
    return ""


def git_diff_hunks(
    repo_root: Path,
    *,
    base_ref: str = "HEAD",
    untracked_paths: list[str] | None = None,
) -> tuple[dict[str, set[int]], list[tuple[str, int, str]]]:
    """Return `(changed_lines_by_rel, added_lines)` across working tree + staged diff + untracked files."""
    changed_lines: dict[str, set[int]] = {}
    added_lines: list[tuple[str, int, str]] = []

    resolved_base = _resolve_diff_base(repo_root, base_ref)
    if resolved_base:
        diff_cmds = [["diff", "-U0", "--no-color", resolved_base]]
    else:
        diff_cmds = [["diff", "--cached", "-U0", "--no-color"], ["diff", "-U0", "--no-color"]]

    for cmd in diff_cmds:
        res = run_git(cmd, repo_root, timeout=8.0)
        if res is None or res.returncode != 0 or not res.stdout:
            continue
        cur_file = ""
        cur_line = 0
        for raw_line in res.stdout.splitlines():
            if raw_line.startswith("+++ b/"):
                cur_file = raw_line[6:].strip()
                continue
            if raw_line.startswith("+++ /dev/null"):
                cur_file = ""
                continue
            if raw_line.startswith("@@ "):
                m = _HUNK_HEADER_RE.match(raw_line)
                if m:
                    cur_line = int(m.group(1))
                continue
            if not cur_file:
                continue
            if raw_line.startswith("+") and not raw_line.startswith("+++"):
                changed_lines.setdefault(cur_file, set()).add(cur_line)
                added_lines.append((cur_file, cur_line, raw_line[1:]))
                cur_line += 1
            elif not raw_line.startswith("-"):
                cur_line += 1

    if untracked_paths is None:
        _, _, untracked_paths = git_porcelain_z(repo_root)
    for rel in untracked_paths:
        target = repo_root / rel
        if not target.is_file():
            continue
        try:
            if target.stat().st_size > _MAX_HASH_FILE_BYTES:
                continue
            text = target.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        if lines:
            line_set = changed_lines.setdefault(rel, set())
            for lineno, content in enumerate(lines, start=1):
                line_set.add(lineno)
                added_lines.append((rel, lineno, content))

    return changed_lines, added_lines


def git_show_file(repo_root: Path, rel_path: str, ref: str = "HEAD") -> str | None:
    res = run_git(["show", f"{ref}:{rel_path}"], repo_root, timeout=5.0)
    if res is None or res.returncode != 0:
        return None
    return res.stdout


def _normalize_slash(raw: str) -> str:
    norm = raw.replace("\\", "/")
    if norm.startswith("//?/UNC/"):
        return "//" + norm[len("//?/UNC/") :]
    if norm.startswith("//?/"):
        return norm[len("//?/") :]
    return norm


def _is_windows_abs(path_str: str) -> bool:
    return (len(path_str) >= 3 and path_str[1] == ":" and path_str[2] == "/") or path_str.startswith("//")


def lexical_relpath(raw_path: str, repo_root: Path, cwd: str | None = None) -> str | None:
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
    if cmp_abs.startswith(cmp_root + "/"):
        return abs_norm[len(norm_root) + 1 :]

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


def log_telemetry(repo_root: Path, record: dict[str, Any]) -> None:
    if not telemetry_enabled():
        return
    try:
        target = telemetry_path(repo_root)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ts": int(time.time()), **record}
        with target.open("a", encoding="utf-8", newline="\n") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        return


def discover_plugins(project_root: Path, *, extra_plugin_dirs: list[Path] | None = None) -> list[Any]:
    """Dynamically load optional module hook plugins from `_bmad/*/scripts/hooks/hook_checks_*.py`."""
    plugin_files: list[Path] = []
    bmad_dir = project_root / "_bmad"
    if bmad_dir.is_dir():
        try:
            for candidate in sorted(bmad_dir.glob("*/scripts/hooks/hook_checks_*.py")):
                if candidate.is_file():
                    plugin_files.append(candidate)
        except OSError:
            pass
    for extra in extra_plugin_dirs or []:
        if extra.is_dir():
            for candidate in sorted(extra.glob("hook_checks_*.py")):
                if candidate.is_file() and candidate not in plugin_files:
                    plugin_files.append(candidate)
        elif extra.is_file() and extra not in plugin_files:
            plugin_files.append(extra)

    loaded: list[Any] = []
    for path in plugin_files:
        mod_name = f"bmad_hook_plugin_{hashlib.sha256(str(path).encode('utf-8')).hexdigest()[:10]}"
        try:
            spec = importlib.util.spec_from_file_location(mod_name, path)
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            loaded.append(mod)
        except Exception as exc:  # noqa: BLE001 — fail open so a broken plugin never bricks a session
            if debug_enabled():
                sys.stderr.write(f"[bmad-hooks] plugin load skipped ({path}): {type(exc).__name__}: {exc}\n")
    return loaded


def invoke_plugins(plugins: list[Any], hook_fn_name: str, event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    """Invoke `hook_fn_name(event, ctx)` across all loaded plugins with fail-open isolation."""
    merged: dict[str, Any] = {
        "failures": [],
        "advisories": [],
        "context": [],
        "skip_code_checks": False,
        "check_id": "",
    }
    for plugin in plugins:
        fn = getattr(plugin, hook_fn_name, None)
        if not callable(fn):
            continue
        try:
            res = fn(event, ctx)
        except Exception as exc:  # noqa: BLE001 — fail open per plugin
            if debug_enabled():
                name = getattr(plugin, "PLUGIN_NAME", getattr(plugin, "__name__", "plugin"))
                sys.stderr.write(f"[bmad-hooks] plugin {name}.{hook_fn_name} error: {type(exc).__name__}: {exc}\n")
            continue
        if not isinstance(res, dict):
            continue
        for key in ("failures", "advisories", "context"):
            vals = res.get(key)
            if isinstance(vals, list):
                merged[key].extend(str(v) for v in vals if v)
        if res.get("skip_code_checks"):
            merged["skip_code_checks"] = True
        if res.get("check_id") and not merged["check_id"]:
            merged["check_id"] = str(res["check_id"])
    return merged
