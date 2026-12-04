"""SessionStart check: 100% silent when healthy; emits 1-2 lines only for actionable repo setup issues."""

from __future__ import annotations

from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.engine import find_git_common_dir, is_check_skipped, run_git, venv_python


def run_session_start(event: HookEvent, repo_root: Path) -> HookDecision:
    if is_check_skipped("session-health"):
        return HookDecision(action="allow")

    warnings: list[str] = []

    branch_res = run_git(["symbolic-ref", "--short", "HEAD"], repo_root)
    if branch_res is not None and branch_res.returncode == 0:
        branch = branch_res.stdout.strip()
        if branch == "main":
            warnings.append(
                "Repo warning: checked out on `main` (release-only). Branch from `dev` (`git switch -c <branch> origin/dev`)."
            )
        elif branch == "V6.12":
            warnings.append("Repo note: checked out on legacy `V6.12` branch (v7 development targets `dev`).")

    common_dir = find_git_common_dir(repo_root)
    if common_dir is not None and not (common_dir / "hooks" / "pre-commit").is_file():
        warnings.append(
            "Repo setup: git pre-commit hook not installed. Run `uv run pre-commit install --hook-type pre-commit --hook-type commit-msg --hook-type pre-push`."
        )

    if venv_python(repo_root) is None:
        warnings.append("Repo setup: `.venv` not found. Run `uv sync --frozen` for fast local checks.")

    if not warnings:
        return HookDecision(action="allow")
    return HookDecision(
        action="advise",
        check_id="session-health",
        additional_context="\n".join(warnings),
    )
