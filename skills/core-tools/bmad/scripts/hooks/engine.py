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
import tomllib
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from adapter import HookDecision, HookEvent  # noqa: E402
from config import (  # noqa: E402
    PROFILES,
    _json_scalar,
    find_bmad_roots_for_hooks,
    load_hook_plugins,
)

_CONFIG_UTILS_CACHE: dict[Path, Any] = {}

_MAX_EXTRA_UNTRACKED_HASH_FILES = 64
_MAX_HASH_FILE_BYTES = 256 * 1024
WALL_BUDGET_SECS = 30
PLAN_ONLY_BEHAVIOR = "skip"
BYPASS_WHEN_SUBAGENT_ACTIVE = "auto"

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
    """Resolve the active project/worktree root: nearest `_bmad/` within git repo, else git top-level, else cwd."""
    probe = start if start is not None else Path.cwd()
    try:
        resolved = probe.resolve()
    except OSError:
        resolved = probe
    if resolved.is_file():
        resolved = resolved.parent
    git_top = find_git_toplevel(resolved)
    git_top_resolved: Path | None = None
    if git_top is not None:
        try:
            git_top_resolved = git_top.resolve()
        except OSError:
            git_top_resolved = git_top
    for candidate in (resolved, *resolved.parents):
        if (candidate / "_bmad").is_dir():
            return candidate
        if git_top_resolved is not None and candidate == git_top_resolved:
            return git_top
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


def _git_prefix(repo_root: Path) -> str:
    """Return the Git top-level relative prefix for `repo_root` (empty at repo root, `sub/` in a subdir)."""
    res = run_git(["rev-parse", "--show-prefix"], repo_root)
    if res is None or res.returncode != 0:
        return ""
    prefix = res.stdout.strip().replace("\\", "/")
    if prefix and not prefix.endswith("/"):
        prefix += "/"
    return prefix


def _to_project_rel(git_path: str, prefix: str) -> str | None:
    """Convert a Git top-level path into a `repo_root`-relative POSIX path, or None if outside `repo_root`."""
    norm = git_path.replace("\\", "/").strip()
    if not norm:
        return None
    if not prefix:
        return norm
    if not norm.startswith(prefix):
        return None
    rel = norm[len(prefix) :]
    return rel or None


def git_porcelain_z(repo_root: Path) -> tuple[str, list[str], list[str]]:
    res = run_git(["status", "--porcelain=v1", "-z", "-uall"], repo_root)
    if res is None or res.returncode != 0:
        return "", [], []
    prefix = _git_prefix(repo_root)
    raw = res.stdout
    filtered_entries: list[str] = []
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
        orig_entry: str | None = None
        if code[0] in ("R", "C") or code[1] in ("R", "C"):
            if i < len(entries):
                orig_entry = entries[i]
            i += 1
        rel = _to_project_rel(entry[3:], prefix)
        if rel is None:
            continue
        filtered_entries.append(f"{code} {rel}")
        if orig_entry is not None:
            filtered_entries.append(orig_entry)
        if rel not in dirty_seen:
            dirty_seen.add(rel)
            dirty.append(rel)
        if code == "??" and rel not in untracked_seen:
            untracked_seen.add(rel)
            untracked.append(rel)
    return "\0".join(filtered_entries), dirty, untracked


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


def git_head_sha(repo_root: Path) -> str:
    res = run_git(["rev-parse", "--verify", "HEAD"], repo_root)
    if res is not None and res.returncode == 0:
        return res.stdout.strip()
    return ""


def git_committed_since(repo_root: Path, baseline_head: str | None, current_head: str) -> list[str]:
    """Return POSIX repo-relative paths modified by commits between `baseline_head` and `current_head`."""
    if not current_head or baseline_head is None or baseline_head == current_head:
        return []
    if baseline_head == "":
        res = run_git(["ls-tree", "-r", "--name-only", "-z", current_head], repo_root)
    else:
        res = run_git(["diff", "--name-only", "-z", baseline_head, current_head], repo_root)
    if res is None or res.returncode != 0 or not res.stdout:
        return []
    prefix = _git_prefix(repo_root)
    out: list[str] = []
    seen: set[str] = set()
    for raw_path in res.stdout.split("\0"):
        rel = _to_project_rel(raw_path, prefix)
        if rel and rel not in seen:
            seen.add(rel)
            out.append(rel)
    return out


def _dedupe_paths(*groups: list[str]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for group in groups:
        for rel in group:
            norm = rel.replace("\\", "/")
            if norm and norm not in seen:
                seen.add(norm)
                out.append(norm)
    return out


def _resolve_target_path(repo_root: Path, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else (repo_root / p)


def _write_baseline_handle(handle: Any, head_sha: str, snap: dict[str, str]) -> None:
    try:
        fs_now = os.fstat(handle.fileno()).st_mtime
    except OSError:
        fs_now = time.time()
    payload = {
        "ts": int(fs_now),
        "created_at": fs_now,
        "head_sha": head_sha,
        "files": snap,
    }
    handle.write(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def ensure_session_baseline(repo_root: Path, session_id: str, harness: str, *, force_refresh: bool = False) -> None:
    baseline_path = session_baseline_path(repo_root, session_id, harness)
    if not force_refresh and baseline_path.is_file():
        return
    snap = snapshot_dirty_fingerprints(repo_root)
    head_sha = git_head_sha(repo_root)
    if force_refresh:
        tmp: Path | None = None
        replaced = False
        try:
            baseline_path.parent.mkdir(parents=True, exist_ok=True)
            tmp = baseline_path.parent / f".{baseline_path.name}.{secrets.token_hex(6)}.tmp"
            with tmp.open("w", encoding="utf-8", newline="\n") as handle:
                _write_baseline_handle(handle, head_sha, snap)
            os.replace(tmp, baseline_path)
            replaced = True
        except OSError:
            return
        finally:
            if tmp is not None and not replaced:
                try:
                    tmp.unlink(missing_ok=True)
                except OSError:
                    pass
        return
    try:
        baseline_path.parent.mkdir(parents=True, exist_ok=True)
        with baseline_path.open("x", encoding="utf-8", newline="\n") as handle:
            _write_baseline_handle(handle, head_sha, snap)
    except (FileExistsError, OSError):
        return


def load_session_baseline_record(repo_root: Path, session_id: str, harness: str) -> dict[str, Any] | None:
    baseline_path = session_baseline_path(repo_root, session_id, harness)
    if not baseline_path.is_file():
        return None
    data = read_json_safe(baseline_path)
    files = data.get("files")
    if not isinstance(files, dict):
        return None
    raw_created = data.get("created_at")
    if isinstance(raw_created, (int, float)) and not isinstance(raw_created, bool):
        created_at: float | None = float(raw_created)
    else:
        raw_ts = data.get("ts")
        created_at = float(raw_ts) if isinstance(raw_ts, (int, float)) and not isinstance(raw_ts, bool) else None
    raw_head = data.get("head_sha")
    head_sha = str(raw_head) if isinstance(raw_head, str) else None
    return {
        "files": {str(k): str(v) for k, v in files.items()},
        "head_sha": head_sha,
        "created_at": created_at,
        "ts": data.get("ts"),
    }


def load_session_baseline(repo_root: Path, session_id: str, harness: str) -> dict[str, str] | None:
    record = load_session_baseline_record(repo_root, session_id, harness)
    return record["files"] if record is not None else None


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


def _policy_fingerprint(config: dict[str, Any]) -> str:
    subset: dict[str, Any] = {"profile": str(config.get("profile", "block")).strip()}
    for key, val in config.items():
        if key in ("profile", "harnesses", "max_loops", "_config_errors"):
            continue
        if isinstance(val, dict):
            subset[key] = val
    return json.dumps(subset, sort_keys=True, ensure_ascii=False, default=_json_scalar)


def compute_tree_hash(
    repo_root: Path,
    porcelain: str,
    untracked: list[str],
    scoped_paths: list[str],
    *,
    head_sha: str = "",
    policy: dict[str, Any] | None = None,
    plugin_keys: dict[str, Any] | None = None,
) -> str:
    h = hashlib.sha256()
    if head_sha:
        h.update(f"head:{head_sha}\0".encode("utf-8", errors="replace"))
    if policy is not None:
        h.update(f"policy:{_policy_fingerprint(policy)}\0".encode("utf-8", errors="replace"))
    if plugin_keys:
        serialized = json.dumps(plugin_keys, sort_keys=True, separators=(",", ":"), default=str)
        h.update(f"plugins:{serialized}\0".encode("utf-8", errors="replace"))
    h.update(porcelain.encode("utf-8", errors="replace"))
    for diff_args in (["diff", "--cached"], ["diff"]):
        res = run_git(diff_args, repo_root)
        if res is not None and res.returncode == 0:
            h.update(b"\0")
            h.update(res.stdout.encode("utf-8", errors="replace"))
    scoped_set = set(scoped_paths)
    for rel in sorted(scoped_set):
        _hash_file_into(h, f"scoped:{rel}", _resolve_target_path(repo_root, rel))
    extra = [rel for rel in sorted(untracked) if rel not in scoped_set]
    for rel in extra[:_MAX_EXTRA_UNTRACKED_HASH_FILES]:
        _hash_file_into(h, f"untracked:{rel}", _resolve_target_path(repo_root, rel))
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
    return load_hook_plugins(project_root, extra_plugin_dirs=extra_plugin_dirs, debug=debug_enabled())


def invoke_plugins(plugins: list[Any], hook_fn_name: str, event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    """Invoke `hook_fn_name(event, ctx)` across all loaded plugins with fail-open isolation."""
    merged: dict[str, Any] = {
        "failures": [],
        "advisories": [],
        "context": [],
        "check_id": "",
        "errored": False,
        "cacheable": True,
    }
    for plugin in plugins:
        fn = getattr(plugin, hook_fn_name, None)
        if not callable(fn):
            continue
        try:
            res = fn(event, ctx)
        except Exception as exc:  # noqa: BLE001 — fail open per plugin
            merged["errored"] = True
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
        if res.get("cacheable") is False:
            merged["cacheable"] = False
    return merged


def collect_plugin_cache_keys(plugins: list[Any], event: Any, ctx: dict[str, Any]) -> tuple[dict[str, Any], bool]:
    """Collect optional cache-key inputs from plugins so external mode changes bust Stop pass caches."""
    keys: dict[str, Any] = {}
    errored = False
    for idx, plugin in enumerate(plugins):
        fn = getattr(plugin, "cache_key", None)
        if not callable(fn):
            continue
        name = str(getattr(plugin, "PLUGIN_NAME", getattr(plugin, "__name__", f"plugin-{idx}")))
        try:
            val = fn(event, ctx)
        except Exception as exc:  # noqa: BLE001 — fail open and skip caching on plugin key failure
            errored = True
            if debug_enabled():
                sys.stderr.write(f"[bmad-hooks] plugin {name}.cache_key error: {type(exc).__name__}: {exc}\n")
            continue
        if val is not None:
            keys[name] = val
    return keys, errored


def discover_plugin_scoped_paths(plugins: list[Any], event: Any, ctx: dict[str, Any]) -> list[str]:
    """Collect optional extra scoped paths (e.g. gitignored artifacts) from plugins with fail-open isolation."""
    extra: list[str] = []
    seen: set[str] = set()
    for plugin in plugins:
        fn = getattr(plugin, "discover_scoped_paths", None)
        if not callable(fn):
            continue
        try:
            res = fn(event, ctx)
        except Exception as exc:  # noqa: BLE001 — fail open per plugin
            if debug_enabled():
                name = getattr(plugin, "PLUGIN_NAME", getattr(plugin, "__name__", "plugin"))
                sys.stderr.write(
                    f"[bmad-hooks] plugin {name}.discover_scoped_paths error: {type(exc).__name__}: {exc}\n"
                )
            continue
        if isinstance(res, list):
            for item in res:
                if isinstance(item, str) and item.strip():
                    norm = item.replace("\\", "/")
                    if norm not in seen:
                        seen.add(norm)
                        extra.append(norm)
    return extra


def _plugin_accepts_metadata_path(plugins: list[Any], rel_path: str, ctx: dict[str, Any]) -> bool:
    for plugin in plugins:
        fn = getattr(plugin, "is_metadata_path", None)
        if not callable(fn):
            continue
        try:
            if fn(rel_path, ctx):
                return True
        except Exception as exc:  # noqa: BLE001 — fail open per plugin
            if debug_enabled():
                name = getattr(plugin, "PLUGIN_NAME", getattr(plugin, "__name__", "plugin"))
                sys.stderr.write(f"[bmad-hooks] plugin {name}.is_metadata_path error: {type(exc).__name__}: {exc}\n")
            continue
    return False


def _load_config_utils(repo_root: Path) -> Any | None:
    candidates: list[Path] = [Path(__file__).resolve().parent.parent / "config_utils.py"]
    for root in find_bmad_roots_for_hooks(repo_root):
        candidates.append(root / "_bmad" / "scripts" / "config_utils.py")
    for cand in candidates:
        if not cand.is_file():
            continue
        try:
            key = cand.resolve()
        except OSError:
            key = cand
        if key in _CONFIG_UTILS_CACHE:
            return _CONFIG_UTILS_CACHE[key]
        try:
            spec = importlib.util.spec_from_file_location("bmad_hooks_config_utils", cand)
            if spec is None or spec.loader is None:
                continue
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            _CONFIG_UTILS_CACHE[key] = mod
            return mod
        except Exception:  # noqa: BLE001 — fall back to local TOML reader
            continue
    return None


def _resolve_core_output_dir(repo_root: Path) -> Path:
    """Resolve `core.output_folder` across local, linked-worktree, and `bmad.workspace` config layers."""
    cu = _load_config_utils(repo_root)
    if cu is not None:
        try:
            roots = cu.find_bmad_roots(repo_root, include_workspace=True)
            if roots:
                layers = cu.central_config_layers_for_roots(roots, require_project=False, include_module_defaults=False)
                merged = cu.merge_layers(layers)
                core = merged.get("core") if isinstance(merged.get("core"), dict) else {}
                raw_output = str(core.get("output_folder") or "_bmad-output").strip()
                anchor_root = roots[-1]
                try:
                    resolved_repo = repo_root.resolve()
                except OSError:
                    resolved_repo = repo_root
                fallback = cu.resolve_worktree_path_fallback(raw_output, resolved_repo)
                if fallback is not None:
                    return fallback
                raw_path = Path(raw_output).expanduser()
                if raw_path.is_absolute():
                    return raw_path
                wt_counterpart = cu._worktree_counterpart_root(resolved_repo)
                if wt_counterpart is not None and anchor_root == wt_counterpart:
                    local_expanded = Path(raw_output.replace("{project-root}", str(resolved_repo))).expanduser()
                    local_cand = local_expanded if local_expanded.is_absolute() else (resolved_repo / local_expanded)
                    if local_cand.is_dir():
                        return local_cand
                expanded = Path(raw_output.replace("{project-root}", str(anchor_root))).expanduser()
                return expanded if expanded.is_absolute() else (anchor_root / expanded)
        except Exception:  # noqa: BLE001 — fail open to local TOML fallback
            pass

    merged_core: dict[str, Any] = {}
    search_roots = find_bmad_roots_for_hooks(repo_root)
    team_root = search_roots[0] if search_roots else repo_root
    user_cfg: Path | None = None
    for root in (repo_root, *search_roots):
        cand = root / "_bmad" / "custom" / "config.user.toml"
        if cand.is_file():
            user_cfg = cand
            break
    for cfg_file in (
        team_root / "_bmad" / "config.toml",
        team_root / "_bmad" / "custom" / "config.toml",
        user_cfg,
    ):
        if cfg_file is None or not cfg_file.is_file():
            continue
        try:
            data = tomllib.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            continue
        core = data.get("core")
        if isinstance(core, dict):
            merged_core.update(core)
    raw_output = str(merged_core.get("output_folder") or "_bmad-output").strip()
    expanded = raw_output.replace("{project-root}", str(repo_root))
    out = Path(expanded).expanduser()
    if not out.is_absolute():
        out = repo_root / out
    return out


def _is_under_dir(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def _is_plan_or_doc_only(
    rel_paths: list[str],
    *,
    repo_root: Path | None = None,
    output_dir: Path | None = None,
    plugins: list[Any] | None = None,
    ctx: dict[str, Any] | None = None,
) -> bool:
    if not rel_paths:
        return False
    effective_output = output_dir
    if effective_output is None and repo_root is not None:
        effective_output = _resolve_core_output_dir(repo_root)
    bmad_dir = (repo_root / "_bmad") if repo_root is not None else None

    for rel in rel_paths:
        p = Path(rel)
        suffix = p.suffix.lower()
        if suffix in _PLAN_DOC_EXTENSIONS:
            continue
        if suffix == ".toml":
            parts = p.as_posix().lstrip("./").split("/")
            if parts and parts[0] in ("_bmad-output", "_bmad"):
                continue
            if repo_root is not None:
                full = _resolve_target_path(repo_root, rel)
                if (effective_output is not None and _is_under_dir(full, effective_output)) or (
                    bmad_dir is not None and _is_under_dir(full, bmad_dir)
                ):
                    continue
        if plugins and _plugin_accepts_metadata_path(plugins, rel, ctx or {}):
            continue
        return False
    return True


def harness_enabled(harness: str, config: dict[str, Any]) -> bool:
    """Return False when `config['harnesses']` is an explicit allowlist excluding `harness`."""
    errors = config.get("_config_errors") or []
    if any("hooks.harnesses" in str(err) for err in errors):
        return True
    harnesses = config.get("harnesses", "auto")
    if harnesses == "auto" or harnesses is None:
        return True
    if isinstance(harnesses, list):
        return harness in harnesses
    return True


def _resolve_profile_and_errors(config: dict[str, Any]) -> tuple[str, list[str]]:
    raw_profile = str(config.get("profile", "advisory")).strip()
    errors = [str(e) for e in (config.get("_config_errors") or []) if e]
    if raw_profile not in PROFILES:
        err = (
            f"hooks.profile: invalid value {raw_profile!r}; "
            f"expected one of {', '.join(PROFILES)} (falling back to advisory)"
        )
        if err not in errors:
            errors.append(err)
        return "advisory", errors
    if errors:
        return "advisory", errors
    return raw_profile, errors


def _collect_session_edits(
    repo_root: Path,
    event: HookEvent,
    config: dict[str, Any],
    plugins: list[Any],
    baseline_rec: dict[str, Any] | None,
    *,
    fallback_dirty: bool = False,
) -> list[str]:
    _porcelain, dirty_paths, _untracked = git_porcelain_z(repo_root)
    baseline_files = baseline_rec["files"] if baseline_rec is not None else None
    baseline_head = baseline_rec["head_sha"] if baseline_rec is not None else None
    baseline_created_at = baseline_rec["created_at"] if baseline_rec is not None else None
    current_head = git_head_sha(repo_root)
    committed_paths = git_committed_since(repo_root, baseline_head, current_head)
    changed_dirty = detect_changed_since_baseline(repo_root, baseline_files)
    dirty_set = set(dirty_paths)
    if baseline_files is not None:
        git_scoped = _dedupe_paths([p for p in changed_dirty if p in dirty_set], committed_paths)
    else:
        git_scoped = list(dirty_paths)
    if not git_scoped and fallback_dirty:
        git_scoped = list(dirty_paths)
    discover_ctx = {
        "repo_root": repo_root,
        "config": config,
        "scoped_paths": list(git_scoped),
        "baseline_created_at": baseline_created_at,
    }
    extra_scoped = discover_plugin_scoped_paths(plugins, event, discover_ctx)
    return _dedupe_paths(git_scoped, extra_scoped)


def run_session_start(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if not harness_enabled(event.harness, config):
        return HookDecision(action="allow", check_id="harness-deselected")
    source = event.source.strip().lower()
    # Only refresh baseline on a fresh session; never clobber an existing baseline on compact/resume.
    force_refresh = source in ("", "startup")
    ensure_session_baseline(repo_root, event.session_id, event.harness, force_refresh=force_refresh)

    profile, config_errors = _resolve_profile_and_errors(config)
    if profile == "off":
        return HookDecision(action="allow")

    effective_config = {**config, "profile": profile}
    baseline_rec = load_session_baseline_record(repo_root, event.session_id, event.harness)
    baseline_created_at = baseline_rec["created_at"] if baseline_rec is not None else None
    session_edits: list[str] = []
    if source in ("compact", "resume"):
        session_edits = _collect_session_edits(
            repo_root, event, effective_config, plugins, baseline_rec, fallback_dirty=True
        )

    ctx = {
        "repo_root": repo_root,
        "config": effective_config,
        "session_edits": session_edits,
        "baseline_created_at": baseline_created_at,
    }
    plug = invoke_plugins(plugins, "on_session_start", event, ctx)
    context_parts = list(plug["context"])
    if config_errors:
        err_note = "BMAD hooks config error (failing safe to advisory): " + "; ".join(config_errors[:3])
        context_parts.insert(0, err_note)
    if context_parts:
        return HookDecision(
            action="advise",
            check_id=(
                "config-error" if config_errors and not plug["check_id"] else plug["check_id"] or "session-start"
            ),
            additional_context="\n".join(context_parts),
        )
    return HookDecision(action="allow")


def run_pre_compact(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if not harness_enabled(event.harness, config):
        return HookDecision(action="allow", check_id="harness-deselected")
    profile, _config_errors = _resolve_profile_and_errors(config)
    if profile == "off":
        return HookDecision(action="allow")

    effective_config = {**config, "profile": profile}
    baseline_rec = load_session_baseline_record(repo_root, event.session_id, event.harness)
    baseline_created_at = baseline_rec["created_at"] if baseline_rec is not None else None
    changed = _collect_session_edits(repo_root, event, effective_config, plugins, baseline_rec, fallback_dirty=True)

    ctx = {
        "repo_root": repo_root,
        "config": effective_config,
        "session_edits": changed,
        "baseline_created_at": baseline_created_at,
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
    if not harness_enabled(event.harness, config):
        return HookDecision(action="allow", check_id="harness-deselected")
    profile, config_errors = _resolve_profile_and_errors(config)
    if profile == "off":
        return HookDecision(action="allow")

    try:
        max_loops = int(config.get("max_loops", 2))
    except (TypeError, ValueError):
        max_loops = 2
    if max_loops <= 0 and not config_errors:
        return HookDecision(action="allow")

    # Layer 1: fast bypasses (subagent, active-subagent yield, non-normal termination, plan mode).
    if event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")

    state = load_session_state(repo_root, event.session_id, event.harness)
    if BYPASS_WHEN_SUBAGENT_ACTIVE in ("auto", "always") and event.has_active_subagents:
        return HookDecision(action="allow", check_id="subagent-active-bypass")

    if event.permission_mode.lower() == "plan" and PLAN_ONLY_BEHAVIOR == "skip":
        return HookDecision(action="allow", check_id="plan-mode-bypass")

    def _config_error_decision(extra_advisories: list[str] | None = None) -> HookDecision:
        lines = ["BMAD hooks config error (failing safe to advisory):"]
        lines.extend(f"- {err}" for err in config_errors[:5])
        if extra_advisories:
            lines.append("")
            lines.append("BMAD hook advisories:")
            lines.extend(f"- {adv}" for adv in extra_advisories[:5])
        return HookDecision(action="advise", check_id="config-error", system_message="\n".join(lines))

    if not plugins:
        return _config_error_decision() if config_errors else HookDecision(action="allow")

    porcelain, dirty_paths, untracked_paths = git_porcelain_z(repo_root)
    current_head = git_head_sha(repo_root)
    baseline_rec = load_session_baseline_record(repo_root, event.session_id, event.harness)
    baseline_files = baseline_rec["files"] if baseline_rec is not None else None
    baseline_head = baseline_rec["head_sha"] if baseline_rec is not None else None
    baseline_created_at = baseline_rec["created_at"] if baseline_rec is not None else None

    committed_paths = git_committed_since(repo_root, baseline_head, current_head)
    changed_dirty = detect_changed_since_baseline(repo_root, baseline_files)
    dirty_set = set(dirty_paths)
    if baseline_files is not None:
        git_scoped = _dedupe_paths([p for p in changed_dirty if p in dirty_set], committed_paths)
    else:
        git_scoped = list(dirty_paths)

    effective_config = {**config, "profile": profile}
    discover_ctx = {
        "repo_root": repo_root,
        "config": effective_config,
        "scoped_paths": list(git_scoped),
        "baseline_created_at": baseline_created_at,
    }
    extra_scoped = discover_plugin_scoped_paths(plugins, event, discover_ctx)
    scoped_paths = _dedupe_paths(git_scoped, extra_scoped)
    if not scoped_paths:
        if int(state.get("consecutive_blocks", 0) or 0) > 0:
            state["consecutive_blocks"] = 0
            save_session_state(repo_root, event.session_id, event.harness, state)
        return _config_error_decision() if config_errors else HookDecision(action="allow")

    meta_ctx = {"repo_root": repo_root, "config": effective_config}
    plan_or_doc_only = _is_plan_or_doc_only(
        scoped_paths,
        repo_root=repo_root,
        plugins=plugins,
        ctx=meta_ctx,
    )

    # Layer 2: unchanged-tree zero-progress circuit breaker & pass cache.
    plugin_keys, key_errored = collect_plugin_cache_keys(plugins, event, meta_ctx)
    tree_hash = compute_tree_hash(
        repo_root,
        porcelain,
        untracked_paths,
        scoped_paths,
        head_sha=current_head,
        policy=effective_config,
        plugin_keys=plugin_keys,
    )
    if (
        not config_errors
        and not key_errored
        and tree_hash in (state.get("last_passed_hash"), state.get("last_blocked_hash"))
    ):
        return HookDecision(action="allow", check_id="unchanged-tree-bypass")

    ctx = {
        "repo_root": repo_root,
        "config": effective_config,
        "scoped_paths": scoped_paths,
        "plan_only": plan_or_doc_only or event.permission_mode.lower() == "plan",
        "baseline_created_at": baseline_created_at,
    }
    plug = invoke_plugins(plugins, "on_stop", event, ctx)
    failures = plug["failures"]
    advisories = plug["advisories"]

    if profile == "advisory" and failures:
        advisories = [*failures, *advisories]
        failures = []

    if config_errors:
        return _config_error_decision(advisories)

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
        if not save_session_state(repo_root, event.session_id, event.harness, state):
            msg = (
                "Stop gate could not persist session loop state; allowing stop with verification failures:\n\n"
                + "\n\n".join(failures)
            )
            if advisories:
                msg += "\n\nAdvisories:\n- " + "\n- ".join(advisories[:5])
            return HookDecision(action="advise", check_id="stop-state-unwritable", system_message=msg)
        reason = "Stop gate found verification failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAdvisories:\n- " + "\n- ".join(advisories[:5])
        return HookDecision(action="block", check_id=plug["check_id"] or "stop-gate", reason=reason)

    state["consecutive_blocks"] = 0
    if not plug.get("errored") and not key_errored and plug.get("cacheable", True):
        state["last_passed_hash"] = tree_hash
    else:
        state.pop("last_passed_hash", None)
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        summary = "BMAD hook advisories:\n- " + "\n- ".join(advisories[:5])
        return HookDecision(action="advise", check_id="stop-advisory", system_message=summary)
    return HookDecision(action="allow")
