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
    detect_changed_since_baseline,
    get_session_edits,
    git_porcelain_z,
    is_check_skipped,
    load_session_baseline,
    load_session_state,
    run_git,
    save_session_state,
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
_STOP_WALL_BUDGET_SECS = 22.0
_MAX_AUTO_TEST_FILES_PER_SKILL = 3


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


def _mapped_test_targets(repo_root: Path, rel_paths: list[str]) -> list[str]:
    targets: list[str] = []

    def _add(rel: str) -> None:
        if (repo_root / rel).exists() and rel not in targets:
            targets.append(rel)

    for rel in rel_paths:
        if not rel.endswith(".py"):
            continue
        if rel.startswith("tools/tests/") or rel.startswith("tests/"):
            _add(rel)
            continue
        if rel.startswith("tools/hooks/"):
            _add("tools/tests/test_hooks_engine.py")
            _add("tools/tests/test_hooks_wiring.py")
            continue
        if rel.startswith("tools/"):
            stem = Path(rel).stem
            _add(f"tools/tests/test_{stem}.py")
            continue
        if rel.startswith("skills/"):
            parts = rel.split("/")
            if len(parts) >= 3:
                skill_test_dir = repo_root / "tests" / parts[1] / parts[2]
                specific = skill_test_dir / f"test_{Path(rel).stem}.py"
                if specific.is_file():
                    _add(specific.relative_to(repo_root).as_posix())
                elif skill_test_dir.is_dir():
                    test_files = sorted(skill_test_dir.glob("test_*.py"))
                    # Only auto-run small skill test dirs in Stop; large modules (e.g. core-tools/bmad) belong to quality.py.
                    if 0 < len(test_files) <= _MAX_AUTO_TEST_FILES_PER_SKILL:
                        _add(skill_test_dir.relative_to(repo_root).as_posix())
            _add("tools/tests/test_file_io_hygiene.py")
            _add("tools/tests/test_python_floor.py")
    return targets


def _touched_skills(rel_paths: list[str]) -> list[str]:
    skills: list[str] = []
    for rel in rel_paths:
        parts = rel.split("/")
        if len(parts) >= 3 and parts[0] == "skills":
            skill_dir = "/".join(parts[:3])
            if skill_dir not in skills:
                skills.append(skill_dir)
    return skills


def _has_origin_dev(repo_root: Path) -> bool:
    res = run_git(["merge-base", "origin/dev", "HEAD"], repo_root)
    return res is not None and res.returncode == 0


def run_stop_gate(event: HookEvent, repo_root: Path) -> HookDecision:
    if is_check_skipped("stop-gate"):
        return HookDecision(action="allow")

    # 1. Native harness loop-breaker & non-normal / subagent bypasses.
    if event.stop_hook_active or event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")

    # 2. Merge append-only edit logs + files modified since session baseline (catches shell-made edits).
    state = load_session_state(repo_root, event.session_id, event.harness)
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

    porcelain, dirty_paths, untracked_paths = git_porcelain_z(repo_root)
    if not porcelain.strip() and not custom_edits:
        return HookDecision(action="allow")

    if not session_edits:
        return HookDecision(action="allow")

    dirty_set = set(dirty_paths)
    scoped_paths = [p for p in session_edits if p in dirty_set or p in custom_edits]
    if not scoped_paths:
        return HookDecision(action="allow")

    # 3. Diff-hash cache (uncapped for scoped paths + gitignored `_bmad/custom/` contents).
    # Rely on native harness loop flags + `last_blocked_hash` so later turns after fixing remain gated.
    tree_hash = _compute_tree_hash(repo_root, porcelain, untracked_paths, scoped_paths)
    if state.get("last_passed_hash") == tree_hash or state.get("last_blocked_hash") == tree_hash:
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

    # 4f. Fast targeted pytest (requires `.venv`; `-n 0` avoids xdist startup; exit code 5 = no tests collected = pass).
    test_targets = _mapped_test_targets(repo_root, scoped_paths)
    if test_targets and not is_check_skipped("pytest"):
        if venv_py is None:
            incomplete_checks.append("targeted pytest (.venv missing; run `uv sync --frozen`)")
        else:
            res = _run_cmd(
                [
                    venv_py,
                    "-B",
                    "-m",
                    "pytest",
                    "-o",
                    "addopts=-q -ra --tb=short -p no:cacheprovider",
                    *test_targets,
                ],
                repo_root,
                timeout=_remaining(14.0),
            )
            if res is None:
                incomplete_checks.append("targeted pytest")
            elif res.returncode not in (0, 5):
                summary = (res.stdout or res.stderr).strip().splitlines()[-10:]
                failures.append("targeted pytest failed:\n  " + "\n  ".join(summary))

    if incomplete_checks:
        advisories.append(
            "Stop gate checks did not complete (timeout or missing `.venv`): "
            + ", ".join(incomplete_checks)
            + ". Run `uv run --frozen tools/quality.py` manually."
        )

    # 5. Non-blocking advisories (never force a Stop loop on their own).
    if touched_skills:
        if venv_py is not None and _has_origin_dev(repo_root) and not is_check_skipped("help-freshness"):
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
        state["last_blocked_hash"] = tree_hash
        save_session_state(repo_root, event.session_id, event.harness, state)
        reason = "Stop gate found deterministic check failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAlso note:\n- " + "\n- ".join(advisories)
        return HookDecision(action="block", check_id="stop-gate", reason=reason)

    # Only cache a pass when every applicable check actually completed.
    if not incomplete_checks:
        state["last_passed_hash"] = tree_hash
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        return HookDecision(
            action="advise",
            check_id="stop-advisory",
            system_message="BMAD hook notes:\n- " + "\n- ".join(advisories),
        )
    return HookDecision(action="allow")
