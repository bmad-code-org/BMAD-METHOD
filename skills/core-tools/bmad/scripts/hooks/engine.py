#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Consumer lifecycle hook runtime engine: session baselines, bounded stop loops, telemetry, and plugins.

Writes all runtime state and telemetry under `.git/bmad-hooks/` (per-worktree git metadata dir,
with OS cache fallback when outside git) so working trees stay clean.
Discovers optional module-provided hook plugins dynamically from `_bmad/*/scripts/hooks/hook_checks_*.py`.
100% stdlib-only and module-agnostic.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from adapter import HookDecision, HookEvent  # noqa: E402

_MAX_EXTRA_UNTRACKED_HASH_FILES = 64
_MAX_HASH_FILE_BYTES = 256 * 1024

_NON_NORMAL_REASONS = frozenset(
    {
        "USER_CANCELED",
        "ERROR",
        "MAX_INVOCATIONS",
        "MAX_FORCED_INVOCATIONS",
        "MAX_TOKEN_BUDGET_EXCEEDED",
        "TERMINAL_CUSTOM_HOOK",
        "aborted",
        "error",
    }
)
_PLAN_DOC_EXTENSIONS = frozenset({".md", ".markdown", ".txt", ".rst", ".adoc"})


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


def _safe_session_key(session_id: str, harness: str) -> str:
    seed = f"{harness}:{session_id.strip()}" if session_id and session_id.strip() else f"{harness}-default"
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:16]


def session_state_path(repo_root: Path, session_id: str, harness: str) -> Path:
    return runtime_dir(repo_root) / "sessions" / f"{_safe_session_key(session_id, harness)}.json"


def session_baseline_path(repo_root: Path, session_id: str, harness: str) -> Path:
    base = session_state_path(repo_root, session_id, harness)
    return base.with_name(f"{base.stem}.baseline.json")


def load_session_state(repo_root: Path, session_id: str, harness: str) -> dict[str, Any]:
    return read_json_safe(session_state_path(repo_root, session_id, harness))


def save_session_state(repo_root: Path, session_id: str, harness: str, state: dict[str, Any]) -> bool:
    return atomic_write_json(session_state_path(repo_root, session_id, harness), state)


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
        if res.get("check_id") and not merged["check_id"]:
            merged["check_id"] = str(res["check_id"])
    return merged


def _is_skipped(check_id: str, config: dict[str, Any]) -> bool:
    skip = config.get("skip")
    return isinstance(skip, list) and check_id in skip


def _is_plan_or_doc_only(rel_paths: list[str]) -> bool:
    if not rel_paths:
        return False
    return all(Path(rel).suffix.lower() in _PLAN_DOC_EXTENSIONS for rel in rel_paths)


def run_session_start(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    ensure_session_baseline(repo_root, event.session_id, event.harness, force_refresh=True)
    if config.get("profile") == "off" or _is_skipped("session-start", config):
        return HookDecision(action="allow")

    ctx = {"repo_root": repo_root, "config": config}
    plug = invoke_plugins(plugins, "on_session_start", event, ctx)
    if plug["context"]:
        return HookDecision(
            action="advise",
            check_id=plug["check_id"] or "session-start",
            additional_context="\n".join(plug["context"]),
        )
    return HookDecision(action="allow")


def run_pre_compact(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off" or _is_skipped("pre-compact", config):
        return HookDecision(action="allow")

    baseline = load_session_baseline(repo_root, event.session_id, event.harness)
    changed = detect_changed_since_baseline(repo_root, baseline)
    if not changed:
        _porcelain, dirty_paths, _untracked = git_porcelain_z(repo_root)
        changed = dirty_paths

    ctx = {
        "repo_root": repo_root,
        "config": config,
        "session_edits": changed,
    }
    plug = invoke_plugins(plugins, "on_pre_compact", event, ctx)
    if plug["context"]:
        text = "\n".join(plug["context"])
        return HookDecision(
            action="advise",
            check_id=plug["check_id"] or "pre-compact",
            additional_context=text,
            plain_stdout=text,
        )
    return HookDecision(action="allow")


def run_stop_gate(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off" or _is_skipped("stop-gate", config) or not plugins:
        return HookDecision(action="allow")

    stop_cfg = config.get("stop", {})
    max_loops = int(stop_cfg.get("max_loops", 2))
    if max_loops <= 0:
        return HookDecision(action="allow")

    # Layer 1: fast bypasses (subagent, active-subagent yield, non-normal termination, plan mode).
    if event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")

    state = load_session_state(repo_root, event.session_id, event.harness)
    bypass_sub = str(stop_cfg.get("bypass_when_subagent_active", "auto"))
    if bypass_sub in ("auto", "always") and event.has_active_subagents:
        return HookDecision(action="allow", check_id="subagent-active-bypass")

    plan_behavior = str(stop_cfg.get("plan_only_behavior", "skip"))
    if event.permission_mode.lower() == "plan" and plan_behavior == "skip":
        return HookDecision(action="allow", check_id="plan-mode-bypass")

    porcelain, dirty_paths, untracked_paths = git_porcelain_z(repo_root)
    if not porcelain.strip():
        return HookDecision(action="allow")

    baseline = load_session_baseline(repo_root, event.session_id, event.harness)
    changed = detect_changed_since_baseline(repo_root, baseline)
    dirty_set = set(dirty_paths)
    scoped_paths = [p for p in changed if p in dirty_set] if changed else list(dirty_paths)
    if not scoped_paths:
        return HookDecision(action="allow")

    plan_or_doc_only = _is_plan_or_doc_only(scoped_paths)

    # Layer 2: unchanged-tree zero-progress circuit breaker & pass cache.
    tree_hash = compute_tree_hash(repo_root, porcelain, untracked_paths, scoped_paths)
    if tree_hash in (state.get("last_passed_hash"), state.get("last_blocked_hash")):
        return HookDecision(action="allow", check_id="unchanged-tree-bypass")

    ctx = {
        "repo_root": repo_root,
        "config": config,
        "scoped_paths": scoped_paths,
        "plan_only": plan_or_doc_only or event.permission_mode.lower() == "plan",
    }
    plug = invoke_plugins(plugins, "on_stop", event, ctx)
    failures = plug["failures"]
    advisories = plug["advisories"]

    # Layer 3: bounded retry counter (`max_loops`), resilient to harnesses with `continuationActive: false`.
    if failures:
        prior_blocks = int(state.get("consecutive_blocks", 0) or 0)
        effective_blocks = max(prior_blocks, event.loop_count, 1 if event.stop_hook_active else 0)
        state["last_blocked_hash"] = tree_hash
        if effective_blocks >= max_loops:
            state["consecutive_blocks"] = 0
            save_session_state(repo_root, event.session_id, event.harness, state)
            msg = (
                f"Stop gate reached max_loops ({max_loops}); allowing stop with remaining failures:\n\n"
                + "\n\n".join(failures)
            )
            return HookDecision(action="advise", check_id="stop-max-loops", system_message=msg)

        state["consecutive_blocks"] = effective_blocks + 1
        save_session_state(repo_root, event.session_id, event.harness, state)
        reason = "Stop gate found verification failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAdvisories:\n- " + "\n- ".join(advisories[:5])
        return HookDecision(action="block", check_id=plug["check_id"] or "stop-gate", reason=reason)

    state["consecutive_blocks"] = 0
    state["last_passed_hash"] = tree_hash
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        summary = "BMAD hook advisories:\n- " + "\n- ".join(advisories[:5])
        return HookDecision(action="advise", check_id="stop-advisory", system_message=summary)
    return HookDecision(action="allow")
