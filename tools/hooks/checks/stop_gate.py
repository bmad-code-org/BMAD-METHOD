"""Session-scoped Stop hook: fast clean/Q&A exit, loop-broken deterministic gate, and advisory checklist."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import time
from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.checks._lint import (
    CANONICAL_FRONTMATTER,
    check_custom_toml,
    check_skill_script_hygiene,
    check_vendored_frontmatter_sync,
)
from tools.hooks.engine import (
    bypass_when_subagent_active,
    detect_changed_since_baseline,
    get_session_edits,
    git_porcelain_z,
    has_origin_dev,
    is_check_skipped,
    is_plan_only_paths,
    load_session_baseline,
    load_session_state,
    run_git,
    save_session_state,
    stop_max_loops,
    venv_python,
)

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
_MAX_EXTRA_UNTRACKED_HASH_FILES = 64
_MAX_HASH_FILE_BYTES = 256 * 1024
_STOP_WALL_BUDGET_SECS = 10.0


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


def _compute_tree_hash(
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

    # Always hash EVERY scoped path uncapped (including untracked files >64 and gitignored `_bmad/custom/`).
    scoped_set = set(scoped_paths)
    for rel in sorted(scoped_set):
        _hash_file_into(h, f"scoped:{rel}", repo_root / rel)

    extra_untracked = [rel for rel in sorted(untracked) if rel not in scoped_set]
    for rel in extra_untracked[:_MAX_EXTRA_UNTRACKED_HASH_FILES]:
        _hash_file_into(h, f"untracked:{rel}", repo_root / rel)

    return h.hexdigest()[:16]


def _run_cmd(cmd: list[str], cwd: Path, *, timeout: float) -> subprocess.CompletedProcess[str] | None:
    if timeout < 1.0:
        return None
    exe = shutil.which(cmd[0]) or cmd[0]
    try:
        return subprocess.run(
            [exe, *cmd[1:]],
            cwd=cwd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return None


def _ruff_exe(repo_root: Path) -> list[str] | None:
    for candidate in (repo_root / ".venv" / "Scripts" / "ruff.exe", repo_root / ".venv" / "bin" / "ruff"):
        if candidate.is_file():
            return [str(candidate)]
    found = shutil.which("ruff")
    return [found] if found else None


def _touched_skills(rel_paths: list[str]) -> list[str]:
    skills: list[str] = []
    for rel in rel_paths:
        parts = rel.split("/")
        if len(parts) >= 3 and parts[0] == "skills":
            skill_dir = "/".join(parts[:3])
            if skill_dir not in skills:
                skills.append(skill_dir)
    return skills


def run_stop_gate(event: HookEvent, repo_root: Path) -> HookDecision:
    if is_check_skipped("stop-gate"):
        return HookDecision(action="allow")

    # 1. Layer 1 fast bypasses: subagent, active-subagent yield, non-normal termination, and plan mode.
    if event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")
    if event.permission_mode.lower() == "plan":
        return HookDecision(action="allow")

    state = load_session_state(repo_root, event.session_id, event.harness)
    subagent_bypass = bypass_when_subagent_active()
    if subagent_bypass in ("auto", "always") and event.has_active_subagents:
        return HookDecision(action="allow")
    if subagent_bypass == "always" and state.get("subagent_active"):
        return HookDecision(action="allow")

    # 2. Merge append-only edit logs + files modified since session baseline (catches shell-made edits).
    session_edits = get_session_edits(repo_root, event.session_id, event.harness)
    baseline = load_session_baseline(repo_root, event.session_id, event.harness)
    baseline_changed = set(detect_changed_since_baseline(repo_root, baseline))
    for rel in baseline_changed:
        if rel not in session_edits:
            session_edits.append(rel)

    # Filter `_bmad/custom/` edits to files that still exist or differ from baseline (avoid stale deleted entries).
    custom_edits = [
        p
        for p in session_edits
        if p.startswith("_bmad/custom/") and ((repo_root / p).is_file() or p in baseline_changed)
    ]

    def _reset_blocks_if_needed() -> None:
        if int(state.get("consecutive_blocks", 0) or 0) > 0:
            state["consecutive_blocks"] = 0
            save_session_state(repo_root, event.session_id, event.harness, state)

    porcelain, dirty_paths, untracked_paths = git_porcelain_z(repo_root)
    if not porcelain.strip() and not custom_edits:
        _reset_blocks_if_needed()
        return HookDecision(action="allow")

    if not session_edits:
        _reset_blocks_if_needed()
        return HookDecision(action="allow")

    dirty_set = set(dirty_paths)
    scoped_paths = [p for p in session_edits if p in dirty_set or p in custom_edits]
    if not scoped_paths or is_plan_only_paths(scoped_paths):
        _reset_blocks_if_needed()
        return HookDecision(action="allow")

    # 3. Diff-hash cache (uncapped for scoped paths + gitignored `_bmad/custom/` contents).
    # Rely on native harness loop flags + cached hashes so unchanged turns never re-run slow/incomplete checks.
    tree_hash = _compute_tree_hash(repo_root, porcelain, untracked_paths, scoped_paths)
    if tree_hash in (
        state.get("last_passed_hash"),
        state.get("last_blocked_hash"),
        state.get("last_incomplete_hash"),
    ):
        return HookDecision(action="allow")

    deadline = time.monotonic() + _STOP_WALL_BUDGET_SECS

    def _remaining(cap: float) -> float:
        return min(cap, max(0.0, deadline - time.monotonic()))

    failures: list[str] = []
    advisories: list[str] = []
    incomplete_checks: list[str] = []
    venv_py = venv_python(repo_root)

    # 4a. Custom `_bmad/custom/**/*.toml` syntax & schema check.
    if not is_check_skipped("custom-toml-lint"):
        custom_errors = check_custom_toml(repo_root, scoped_paths)
        if custom_errors:
            failures.append("Custom TOML validation failed:\n  " + "\n  ".join(custom_errors[:5]))

    # 4b. Instant AST I/O hygiene & PEP 723 check on touched scripts.
    if not is_check_skipped("file-io-hygiene"):
        hygiene_errors = check_skill_script_hygiene(repo_root, scoped_paths)
        if hygiene_errors:
            failures.append("File I/O hygiene failed:\n  " + "\n  ".join(hygiene_errors[:5]))

    # 4c. Vendored frontmatter.py byte-sync check (<10ms).
    if not is_check_skipped("frontmatter-sync") and CANONICAL_FRONTMATTER in scoped_paths:
        stale = check_vendored_frontmatter_sync(repo_root)
        if stale:
            failures.append("Vendored frontmatter.py drift:\n  " + "\n  ".join(stale[:5]))

    # 4d. Fast ruff check on touched .py files (never ruff format --check).
    touched_py = [p for p in scoped_paths if p.endswith(".py") and (repo_root / p).is_file()]
    if touched_py and not is_check_skipped("ruff"):
        ruff_cmd = _ruff_exe(repo_root)
        if ruff_cmd is None:
            incomplete_checks.append("ruff (not installed)")
        else:
            res = _run_cmd([*ruff_cmd, "check", *touched_py], repo_root, timeout=_remaining(8.0))
            if res is None:
                incomplete_checks.append("ruff check")
            elif res.returncode != 0:
                summary = (res.stdout or res.stderr).strip().splitlines()[:8]
                failures.append("ruff check failed:\n  " + "\n  ".join(summary))

    # 4e. Strict skill validation when skills/ touched (requires `.venv` for PyYAML).
    touched_skills = _touched_skills(scoped_paths)
    if touched_skills and not is_check_skipped("validate-skills"):
        if venv_py is None:
            incomplete_checks.append("validate_skills.py (.venv missing; run `uv sync --frozen`)")
        else:
            res = _run_cmd(
                [venv_py, "-B", str(repo_root / "tools" / "validate_skills.py"), "--strict"],
                repo_root,
                timeout=_remaining(8.0),
            )
            if res is None:
                incomplete_checks.append("validate_skills.py --strict")
            elif res.returncode != 0:
                summary = (res.stdout or res.stderr).strip().splitlines()[:8]
                failures.append("validate_skills.py --strict failed:\n  " + "\n  ".join(summary))

    if incomplete_checks:
        advisories.append(
            "Stop gate checks did not complete (timeout or missing `.venv`): "
            + ", ".join(incomplete_checks)
            + ". Run `uv run --frozen tools/quality.py` manually."
        )

    # 5. Non-blocking advisories (never force a Stop loop on their own).
    if touched_skills:
        if venv_py is not None and has_origin_dev(repo_root) and not is_check_skipped("help-freshness"):
            fresh = _run_cmd(
                [
                    venv_py,
                    "-B",
                    str(repo_root / "tools" / "check_help_freshness.py"),
                    "--base-ref",
                    "origin/dev",
                    "--working-tree",
                ],
                repo_root,
                timeout=_remaining(6.0),
            )
            if fresh is not None and fresh.returncode != 0:
                advisories.append("Help freshness flagged stale module help (`tools/check_help_freshness.py`).")
        prepass_cmds = ", ".join(f"`{s}`" for s in touched_skills[:3])
        eval_dirs = ", ".join(f"`evals/{s.removeprefix('skills/')}/`" for s in touched_skills[:3])
        advisories.append(f"Edited skills ({prepass_cmds}): run `prepass.py` and consider evals in {eval_dirs}.")

    if any(p.startswith(("docs/", "docs-site/")) for p in scoped_paths):
        advisories.append(
            "Docs changed: `pre-commit` skips `docs-site/`; run `uv run --frozen tools/quality.py` before PR."
        )

    if failures:
        max_loops = stop_max_loops(default=2)
        prior_blocks = int(state.get("consecutive_blocks", 0) or 0)
        effective_blocks = max(prior_blocks, event.loop_count, 1 if event.stop_hook_active else 0)
        state["last_blocked_hash"] = tree_hash
        if effective_blocks >= max_loops:
            # Layer 3 bounded loop cap reached (works even when agy emits continuationActive: false).
            state["consecutive_blocks"] = 0
            save_session_state(repo_root, event.session_id, event.harness, state)
            summary = (
                f"Stop gate reached max_loops ({max_loops}); allowing stop with remaining failures:\n\n"
                + "\n\n".join(failures)
            )
            return HookDecision(action="advise", check_id="stop-max-loops", system_message=summary)
        state["consecutive_blocks"] = effective_blocks + 1
        if not save_session_state(repo_root, event.session_id, event.harness, state):
            summary = (
                "Stop gate could not persist session loop state; allowing stop with deterministic check failures:\n\n"
                + "\n\n".join(failures)
            )
            if advisories:
                summary += "\n\nAlso note:\n- " + "\n- ".join(advisories)
            return HookDecision(action="advise", check_id="stop-state-unwritable", system_message=summary)
        reason = "Stop gate found deterministic check failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAlso note:\n- " + "\n- ".join(advisories)
        return HookDecision(action="block", check_id="stop-gate", reason=reason)

    # Only cache a pass when every applicable check actually completed; cache incomplete separately so
    # an unchanged diff never re-runs and times out on every subsequent turn.
    state["consecutive_blocks"] = 0
    if incomplete_checks:
        state["last_incomplete_hash"] = tree_hash
    else:
        state["last_passed_hash"] = tree_hash
        state.pop("last_incomplete_hash", None)
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        return HookDecision(
            action="advise",
            check_id="stop-advisory",
            system_message="BMAD hook notes:\n- " + "\n- ".join(advisories),
        )
    return HookDecision(action="allow")
