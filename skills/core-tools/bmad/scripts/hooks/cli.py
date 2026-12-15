#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Unified CLI entrypoint invoked by all 4 consumer platform lifecycle hook shims.

Usage:
  uv run --no-project _bmad/scripts/hooks/cli.py --harness <claude|antigravity|codex|cursor> --event <session_start|pre_compact|stop>
  uv run --no-project _bmad/scripts/hooks/cli.py --stats [--project-root <path>]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)


def _venv_abi_matches(venv: Path) -> bool | None:
    cfg = venv / "pyvenv.cfg"
    if not cfg.is_file():
        return None
    try:
        text = cfg.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return False
    values: dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip().lower()] = v.strip()
    impl = values.get("implementation")
    if impl and impl.lower() != sys.implementation.name.lower():
        return False
    raw_ver = values.get("version_info") or values.get("version") or ""
    parts = raw_ver.split(".")
    if len(parts) < 2:
        return False
    try:
        return (int(parts[0]), int(parts[1])) == (sys.version_info.major, sys.version_info.minor)
    except ValueError:
        return False


def _attach_venv_site_packages(project_root: Path) -> None:
    """Attach ABI-matched `.venv` site-packages so optional module plugins can import PyYAML in-process."""
    venv = project_root / ".venv"
    if not venv.is_dir():
        return
    abi_match = _venv_abi_matches(venv)
    if abi_match is False:
        return
    py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    candidates = [venv / "lib" / py_ver / "site-packages"]
    if abi_match is True:
        candidates.append(venv / "Lib" / "site-packages")
    for candidate in candidates:
        if candidate.is_dir():
            s = str(candidate)
            if s not in sys.path:
                sys.path.append(s)


from adapter import (  # noqa: E402
    EVENTS,
    HARNESSES,
    HookDecision,
    format_response,
    parse_event,
    should_dedup_cursor_claude,
)
from config import find_bmad_root, load_hooks_config  # noqa: E402
from engine import (  # noqa: E402
    debug_enabled,
    discover_plugins,
    find_project_root,
    hooks_disabled,
    log_telemetry,
    run_pre_compact,
    run_session_start,
    run_stop_gate,
    telemetry_path,
)


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def _print_stats(project_root: Path) -> int:
    target = telemetry_path(project_root)
    if not target.is_file():
        sys.stdout.write(f"No hook telemetry recorded yet at {target}\n")
        return 0
    rows: list[dict[str, Any]] = []
    for line in target.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    if not rows:
        sys.stdout.write(f"No telemetry records in {target}\n")
        return 0
    by_event = Counter((r.get("harness"), r.get("event"), r.get("action")) for r in rows)
    durations = sorted(float(r.get("duration_ms", 0.0)) for r in rows)
    p50 = durations[len(durations) // 2]
    p95 = durations[min(len(durations) - 1, int(len(durations) * 0.95))]
    sys.stdout.write(f"Telemetry file: {target}\n")
    sys.stdout.write(f"Total invocations: {len(rows)} | p50: {p50:.1f}ms | p95: {p95:.1f}ms\n")
    for (harness, event, action), count in sorted(by_event.items()):
        sys.stdout.write(f"  {str(harness):12s} {str(event):14s} {str(action):8s} : {count}\n")
    return 0


def _dispatch(event_obj: Any, project_root: Path, config: dict[str, Any], plugins: list[Any]) -> HookDecision:
    if event_obj.event == "session_start":
        return run_session_start(event_obj, project_root, config, plugins)
    if event_obj.event == "pre_compact":
        return run_pre_compact(event_obj, project_root, config, plugins)
    if event_obj.event == "stop":
        return run_stop_gate(event_obj, project_root, config, plugins)
    return HookDecision(action="allow")


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdio()
    parser = argparse.ArgumentParser(description="BMAD cross-platform offline consumer lifecycle hook runner.")
    parser.add_argument("--harness", choices=sorted(HARNESSES), help="Calling agent harness")
    parser.add_argument("--event", choices=sorted(EVENTS), help="Canonical lifecycle event")
    parser.add_argument("--project-root", type=Path, default=None, help="Override project root")
    parser.add_argument("--stats", action="store_true", help="Print local hook telemetry summary")
    args = parser.parse_args(argv)

    default_root = args.project_root.expanduser().resolve() if args.project_root else find_project_root()

    if args.stats:
        return _print_stats(default_root)
    if not args.harness or not args.event:
        parser.error("--harness and --event are required unless --stats is given")

    if hooks_disabled():
        code, stdout_str, stderr_str = format_response(args.harness, args.event, HookDecision(action="allow"))
        if stdout_str:
            sys.stdout.write(stdout_str)
        if stderr_str:
            sys.stderr.write(stderr_str)
        return code

    started = time.perf_counter()
    raw_stdin = "" if sys.stdin.isatty() else sys.stdin.read()
    try:
        payload = json.loads(raw_stdin) if raw_stdin.strip() else {}
        if not isinstance(payload, dict):
            payload = {}
    except ValueError:
        payload = {}

    project_root = default_root
    error_text = ""
    try:
        event_obj = parse_event(args.harness, args.event, payload)
        if event_obj.cwd and args.project_root is None:
            project_root = find_project_root(Path(event_obj.cwd))
        if should_dedup_cursor_claude(args.harness, project_root, event=args.event):
            decision = HookDecision(action="allow", check_id="cursor-dedup")
        else:
            _attach_venv_site_packages(project_root)
            bmad_root = find_bmad_root(project_root)
            if bmad_root is not None and bmad_root != project_root:
                _attach_venv_site_packages(bmad_root)
            cfg_res = load_hooks_config(project_root)
            cfg = dict(cfg_res["config"])
            if not cfg_res["ok"]:
                cfg["_config_errors"] = list(cfg_res["errors"])
                cfg["profile"] = "advisory"
            plugins = discover_plugins(project_root)
            decision = _dispatch(event_obj, project_root, cfg, plugins)
    except Exception as exc:  # noqa: BLE001 — fail open so a hook bug never bricks an editor session
        error_text = f"{type(exc).__name__}: {exc}"
        decision = HookDecision(action="allow")
        if debug_enabled():
            sys.stderr.write(f"[bmad-hooks] fail-open error: {error_text}\n")

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    log_telemetry(
        project_root,
        {
            "harness": args.harness,
            "event": args.event,
            "action": decision.action,
            "check_id": decision.check_id,
            "duration_ms": duration_ms,
            "error": error_text,
        },
    )

    code, stdout_str, stderr_str = format_response(args.harness, args.event, decision)
    if stdout_str:
        sys.stdout.write(stdout_str)
    if stderr_str:
        sys.stderr.write(stderr_str)
    return code


if __name__ == "__main__":
    sys.exit(main())
