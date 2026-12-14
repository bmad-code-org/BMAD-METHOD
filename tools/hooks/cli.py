#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Unified stdlib-only CLI entrypoint invoked by all 4 platform hook shims.

Usage:
  uv run --no-cache --no-project tools/hooks/cli.py --harness <claude|antigravity|codex|cursor> --event <event>
  uv run --no-cache --no-project tools/hooks/cli.py --stats
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _venv_abi_matches(venv: Path) -> bool | None:
    """Check whether `.venv/pyvenv.cfg` matches the running Python major.minor ABI.

    Returns True on confirmed match, False on mismatch or unreadable/malformed `pyvenv.cfg`,
    and None when `pyvenv.cfg` is absent.
    """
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
        key, val = line.split("=", 1)
        values[key.strip().lower()] = val.strip()
    impl = values.get("implementation")
    if impl and impl.lower() != sys.implementation.name.lower():
        return False
    raw_ver = values.get("version_info") or values.get("version") or ""
    parts = raw_ver.split(".")
    if len(parts) < 2:
        return False
    try:
        venv_minor = (int(parts[0]), int(parts[1]))
    except ValueError:
        return False
    return venv_minor == (sys.version_info.major, sys.version_info.minor)


def _attach_venv_site_packages(repo_root: Path) -> None:
    """Make synced `.venv` packages (e.g. `tree-sitter-bash`) importable when Python ABI matches."""
    venv = repo_root / ".venv"
    if not venv.is_dir():
        return
    abi_match = _venv_abi_matches(venv)
    if abi_match is False:
        return
    py_ver = f"python{sys.version_info.major}.{sys.version_info.minor}"
    candidates = [venv / "lib" / py_ver / "site-packages"]
    # Windows `.venv/Lib/site-packages` has no version segment in its path, so require a confirmed `pyvenv.cfg` match.
    if abi_match is True:
        candidates.append(venv / "Lib" / "site-packages")
    for candidate in candidates:
        if candidate.is_dir():
            s = str(candidate)
            if s not in sys.path:
                sys.path.append(s)


_attach_venv_site_packages(REPO_ROOT)

from tools.hooks.adapter import (  # noqa: E402
    EVENTS,
    HARNESSES,
    HookDecision,
    format_response,
    parse_event,
    should_dedup_cursor_claude,
)
from tools.hooks.checks.post_tool import run_post_tool_use  # noqa: E402
from tools.hooks.checks.pre_tool import run_pre_tool_use  # noqa: E402
from tools.hooks.checks.session import run_session_start  # noqa: E402
from tools.hooks.checks.stop_gate import run_stop_gate  # noqa: E402
from tools.hooks.engine import (  # noqa: E402
    debug_enabled,
    find_repo_root,
    hooks_disabled,
    is_bmad_repo,
    log_telemetry,
    os_cache_dir,
    project_hash,
    reconfigure_stdio,
)


def _print_stats(repo_root: Path) -> int:
    target = os_cache_dir() / f"telemetry-{project_hash(repo_root)}.jsonl"
    if not target.is_file():
        print(f"No hook telemetry recorded yet at {target}")
        return 0
    rows: list[dict] = []
    for line in target.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    if not rows:
        print(f"No telemetry records in {target}")
        return 0
    by_event = Counter((r.get("harness"), r.get("event"), r.get("action")) for r in rows)
    durations = sorted(float(r.get("duration_ms", 0.0)) for r in rows)
    p50 = durations[len(durations) // 2]
    p95 = durations[min(len(durations) - 1, int(len(durations) * 0.95))]
    print(f"Telemetry file: {target}")
    print(f"Total invocations: {len(rows)} | p50: {p50:.1f}ms | p95: {p95:.1f}ms")
    for (harness, event, action), count in sorted(by_event.items()):
        print(f"  {harness:12s} {event:14s} {action:8s} : {count}")
    return 0


def _dispatch(event_obj, repo_root: Path) -> HookDecision:
    if event_obj.event == "pre_tool_use":
        return run_pre_tool_use(event_obj, repo_root)
    if event_obj.event == "post_tool_use":
        return run_post_tool_use(event_obj, repo_root)
    if event_obj.event == "session_start":
        return run_session_start(event_obj, repo_root)
    if event_obj.event == "stop":
        return run_stop_gate(event_obj, repo_root)
    return HookDecision(action="allow")


def main(argv: list[str] | None = None) -> int:
    reconfigure_stdio()
    parser = argparse.ArgumentParser(description="BMAD-METHOD cross-platform agent hook runner.")
    parser.add_argument("--harness", choices=sorted(HARNESSES), help="Calling agent harness")
    parser.add_argument("--event", choices=sorted(EVENTS), help="Canonical lifecycle event")
    parser.add_argument("--stats", action="store_true", help="Print local hook telemetry summary")
    args = parser.parse_args(argv)

    if args.stats:
        return _print_stats(REPO_ROOT)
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

    repo_root = REPO_ROOT
    error_text = ""
    try:
        event_obj = parse_event(args.harness, args.event, payload)
        if event_obj.cwd:
            candidate_root = find_repo_root(Path(event_obj.cwd))
            # Only re-root into another BMAD-METHOD worktree; never write hook state into foreign repos.
            if is_bmad_repo(candidate_root):
                repo_root = candidate_root
        if should_dedup_cursor_claude(args.harness, repo_root, event=args.event):
            decision = HookDecision(action="allow", check_id="cursor-dedup")
        else:
            decision = _dispatch(event_obj, repo_root)
    except Exception as exc:  # noqa: BLE001 — fail open so a hook bug never bricks an editor session
        error_text = f"{type(exc).__name__}: {exc}"
        decision = HookDecision(action="allow")
        if debug_enabled():
            sys.stderr.write(f"[bmad-hooks] fail-open error: {error_text}\n")

    duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
    log_telemetry(
        repo_root,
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
