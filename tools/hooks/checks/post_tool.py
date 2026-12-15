"""PostToolUse check: silent session edit tracking plus non-mutating JIT advisories and fast linters."""

from __future__ import annotations

from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.checks._lint import (
    CANONICAL_FRONTMATTER,
    check_custom_toml,
    check_skill_script_hygiene,
)
from tools.hooks.engine import (
    is_check_skipped,
    lexical_relpath,
    mark_reminded_once,
    record_session_edits,
)


def _skill_dir_for_rel(rel: str) -> str | None:
    parts = rel.split("/")
    if len(parts) >= 3 and parts[0] == "skills":
        return "/".join(parts[:3])
    return None


def run_post_tool_use(event: HookEvent, repo_root: Path) -> HookDecision:
    notes: list[str] = []

    rel_paths: list[str] = []
    for raw in event.file_paths:
        rel = lexical_relpath(raw, repo_root, event.cwd or None)
        if rel is not None and rel not in rel_paths:
            rel_paths.append(rel)

    if rel_paths:
        record_session_edits(repo_root, event.session_id, event.harness, rel_paths)

    # Antigravity PostToolUse only supports overwriteResult (replacing tool output), so stay silent there.
    if event.harness == "antigravity":
        return HookDecision(action="allow")

    if rel_paths:
        if not is_check_skipped("custom-toml-lint"):
            custom_errors = check_custom_toml(repo_root, rel_paths)
            if custom_errors:
                notes.append("Custom TOML lint issues:\n- " + "\n- ".join(custom_errors[:5]))

        if not is_check_skipped("file-io-hygiene"):
            hygiene_errors = check_skill_script_hygiene(repo_root, rel_paths)
            if hygiene_errors:
                notes.append("Cross-platform Python I/O hygiene issues:\n- " + "\n- ".join(hygiene_errors[:5]))

        if not is_check_skipped("frontmatter-sync-hint") and CANONICAL_FRONTMATTER in rel_paths:
            notes.append(
                f"Canonical `{CANONICAL_FRONTMATTER}` edited: sync all 11 vendored copies before committing "
                "(verified by `tools/tests/test_vendored_frontmatter.py`)."
            )

        if not is_check_skipped("skill-authoring-jit"):
            for rel in rel_paths:
                skill_dir = _skill_dir_for_rel(rel)
                if skill_dir is None:
                    continue
                if mark_reminded_once(repo_root, event.session_id, event.harness, f"skill-jit:{skill_dir}"):
                    eval_dir = "evals/" + skill_dir.removeprefix("skills/")
                    notes.append(
                        f"Skill authoring reminder (`{skill_dir}`): follow `tools/skill-authoring.md` "
                        f"(`canon.md`, `standards.md`); run `uv run skills/toolsmith/bmad-toolsmith/scripts/prepass.py {skill_dir}` "
                        f"and inspect `{eval_dir}/` for evals before finishing."
                    )

    if event.canonical_tool == "shell" and event.command and not is_check_skipped("pr-view-hint"):
        if "gh pr create" in event.command:
            notes.append("Verify the created PR (base `dev`, body, no AI attribution) with `gh pr view`.")

    if notes:
        return HookDecision(
            action="advise",
            check_id="post-tool-jit",
            additional_context="\n".join(notes),
        )
    return HookDecision(action="allow")
