"""SessionStart check: 100% silent when healthy; emits 1-2 lines only for actionable repo setup issues."""

from __future__ import annotations

from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.engine import ensure_session_baseline, find_git_common_dir, is_check_skipped, run_git, venv_python

_REQUIRED_GIT_HOOKS = ("pre-commit", "commit-msg", "pre-push")


def _resolved_hooks_dir(repo_root: Path) -> Path | None:
    cfg = run_git(["config", "--get", "core.hooksPath"], repo_root)
    if cfg is not None and cfg.returncode == 0 and cfg.stdout.strip():
        raw = Path(cfg.stdout.strip())
        return raw if raw.is_absolute() else (repo_root / raw)
    common_dir = find_git_common_dir(repo_root)
    return (common_dir / "hooks") if common_dir is not None else None


def run_session_start(event: HookEvent, repo_root: Path) -> HookDecision:
    # Refresh baseline at SessionStart so anonymous/reused sessions never inherit stale state.
    ensure_session_baseline(repo_root, event.session_id, event.harness, force_refresh=True)
    if is_check_skipped("session-health"):
        return HookDecision(action="allow")

    warnings: list[str] = []

    branch_res = run_git(["symbolic-ref", "--short", "HEAD"], repo_root)
    branch = branch_res.stdout.strip() if (branch_res is not None and branch_res.returncode == 0) else ""
    if branch == "main":
        warnings.append(
            "Repo warning: checked out on `main` (release-only). Branch from `dev` (`git switch -c <branch> origin/dev`)."
        )
    elif branch == "V6.12":
        warnings.append(
            "Repo note: checked out on legacy `V6.12` (v7 targets `dev`; set `PRE_COMMIT_ALLOW_NO_CONFIG=1` if pre-commit hooks are installed)."
        )

    hooks_dir = _resolved_hooks_dir(repo_root)
    if hooks_dir is not None:
        missing = [name for name in _REQUIRED_GIT_HOOKS if not (hooks_dir / name).is_file()]
        if missing:
            warnings.append(f"Repo setup: missing git hooks ({', '.join(missing)}). Run `uv run pre-commit install`.")

    if venv_python(repo_root) is None:
        warnings.append("Repo setup: `.venv` not found. Run `uv sync --frozen` for fast local checks.")

    if (repo_root / "docs-site" / "package.json").is_file() and not (repo_root / "docs-site" / "node_modules").is_dir():
        warnings.append(
            "Repo setup: `docs-site/node_modules` not found. Run `npm --prefix docs-site ci` before `tools/quality.py`."
        )

    if not warnings:
        return HookDecision(action="allow")
    return HookDecision(
        action="advise",
        check_id="session-health",
        additional_context="\n".join(warnings),
    )
