"""Session-scoped Stop hook: fast clean/Q&A exit, loop-broken deterministic gate, and advisory checklist."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.checks._lint import (
    CANONICAL_FRONTMATTER,
    check_custom_toml,
    check_skill_script_hygiene,
    check_vendored_frontmatter_sync,
)
from tools.hooks.engine import (
    is_check_skipped,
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
_MAX_UNTRACKED_HASH_FILES = 64
_MAX_UNTRACKED_FILE_BYTES = 256 * 1024


def _git_status_paths(repo_root: Path) -> tuple[str, list[str], list[str]]:
    """Return `(raw_porcelain, all_dirty_paths, untracked_paths)`."""
    res = run_git(["status", "--porcelain", "-uall"], repo_root)
    if res is None or res.returncode != 0:
        return "", [], []
    raw = res.stdout
    dirty: list[str] = []
    untracked: list[str] = []
    for line in raw.splitlines():
        if len(line) < 4:
            continue
        code = line[:2]
        path_part = line[3:].strip()
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1].strip()
        path_part = path_part.strip('"').replace("\\", "/")
        if not path_part:
            continue
        if path_part not in dirty:
            dirty.append(path_part)
        if code == "??" and path_part not in untracked:
            untracked.append(path_part)
    return raw, dirty, untracked


def _compute_tree_hash(repo_root: Path, porcelain: str, untracked: list[str]) -> str:
    h = hashlib.sha256()
    h.update(porcelain.encode("utf-8"))
    for diff_args in (["diff", "--cached"], ["diff"]):
        res = run_git(diff_args, repo_root)
        if res is not None and res.returncode == 0:
            h.update(b"\0")
            h.update(res.stdout.encode("utf-8", errors="replace"))
    for rel in sorted(untracked)[:_MAX_UNTRACKED_HASH_FILES]:
        target = repo_root / rel
        try:
            st = target.stat()
            h.update(f"\0{rel}:{st.st_size}:".encode())
            if st.st_size <= _MAX_UNTRACKED_FILE_BYTES:
                h.update(target.read_bytes())
        except OSError:
            continue
    return h.hexdigest()[:16]


def _run_cmd(cmd: list[str], cwd: Path, *, timeout: float = 15.0) -> subprocess.CompletedProcess[str] | None:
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


def _python_exe(repo_root: Path) -> str:
    return venv_python(repo_root) or sys.executable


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
                _add(f"tests/{parts[1]}/{parts[2]}")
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

    # 1. Immediate loop-breaker & non-normal / subagent bypasses.
    if event.stop_hook_active or event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")

    # 2. Load per-session state; skip Q&A / read-only turns that edited no files in this session.
    state = load_session_state(repo_root, event.session_id, event.harness)
    session_edits = state.get("edited_files") if isinstance(state.get("edited_files"), list) else []
    custom_edits = [p for p in session_edits if isinstance(p, str) and p.startswith("_bmad/custom/")]

    # Fast clean-tree exit (<20ms) unless the session touched gitignored `_bmad/custom/` TOMLs.
    porcelain, dirty_paths, untracked_paths = _git_status_paths(repo_root)
    if not porcelain.strip() and not custom_edits:
        return HookDecision(action="allow")

    # If session recorded zero edits (pure Q&A / planning turn on an already-dirty tree), do not nag.
    if not session_edits:
        return HookDecision(action="allow")

    # Scope checks to files edited in this session that are still dirty (plus gitignored `_bmad/custom/` edits).
    dirty_set = set(dirty_paths)
    scoped_paths = [
        p for p in session_edits if isinstance(p, str) and (p in dirty_set or p.startswith("_bmad/custom/"))
    ]
    if not scoped_paths:
        return HookDecision(action="allow")

    # 3. Diff-hash cache + strict max-1-block cap per session until checks pass.
    tree_hash = _compute_tree_hash(repo_root, porcelain, untracked_paths)
    if state.get("last_passed_hash") == tree_hash or state.get("last_blocked_hash") == tree_hash:
        return HookDecision(action="allow")
    if int(state.get("consecutive_blocks", 0)) >= 1:
        return HookDecision(action="allow")

    failures: list[str] = []
    advisories: list[str] = []
    py_exe = _python_exe(repo_root)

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
        if ruff_cmd is not None:
            res = _run_cmd([*ruff_cmd, "check", *touched_py], repo_root, timeout=10.0)
            if res is not None and res.returncode != 0:
                summary = (res.stdout or res.stderr).strip().splitlines()[:8]
                failures.append("ruff check failed:\n  " + "\n  ".join(summary))

    # 4e. Strict skill validation when skills/ touched (~0.2s via .venv python).
    touched_skills = _touched_skills(scoped_paths)
    if touched_skills and not is_check_skipped("validate-skills"):
        res = _run_cmd(
            [py_exe, "-B", str(repo_root / "tools" / "validate_skills.py"), "--strict"], repo_root, timeout=10.0
        )
        if res is not None and res.returncode != 0:
            summary = (res.stdout or res.stderr).strip().splitlines()[:8]
            failures.append("validate_skills.py --strict failed:\n  " + "\n  ".join(summary))

    # 4f. Fast targeted pytest (-n 0 avoids xdist startup overhead; exit code 5 = no tests collected = pass).
    test_targets = _mapped_test_targets(repo_root, scoped_paths)
    if test_targets and not is_check_skipped("pytest"):
        res = _run_cmd(
            [
                py_exe,
                "-B",
                "-m",
                "pytest",
                "-o",
                "addopts=-q -ra --tb=short -p no:cacheprovider",
                *test_targets,
            ],
            repo_root,
            timeout=18.0,
        )
        if res is not None and res.returncode not in (0, 5):
            summary = (res.stdout or res.stderr).strip().splitlines()[-10:]
            failures.append("targeted pytest failed:\n  " + "\n  ".join(summary))

    # 5. Non-blocking advisories (never force a Stop loop on their own).
    if touched_skills:
        if _has_origin_dev(repo_root) and not is_check_skipped("help-freshness"):
            fresh = _run_cmd(
                [
                    py_exe,
                    "-B",
                    str(repo_root / "tools" / "check_help_freshness.py"),
                    "--base-ref",
                    "origin/dev",
                    "--working-tree",
                ],
                repo_root,
                timeout=8.0,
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
        state["consecutive_blocks"] = int(state.get("consecutive_blocks", 0)) + 1
        save_session_state(repo_root, event.session_id, event.harness, state)
        reason = "Stop gate found deterministic check failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAlso note:\n- " + "\n- ".join(advisories)
        return HookDecision(action="block", check_id="stop-gate", reason=reason)

    state["last_passed_hash"] = tree_hash
    state["consecutive_blocks"] = 0
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        return HookDecision(
            action="advise",
            check_id="stop-advisory",
            system_message="BMAD hook notes:\n- " + "\n- ".join(advisories),
        )
    return HookDecision(action="allow")
