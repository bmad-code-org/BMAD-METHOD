# Lifecycle Hooks (`hooks.toml` / `hooks.user.toml`)

Use this reference when the user wants to set up, tune, inspect, or disable offline repository lifecycle hooks under `{project-root}/_bmad/custom/` and sync static platform shims.

Keep platform hook JSON files static pointing at `{project-root}/_bmad/scripts/hooks/cli.py` for lifecycle events only (`SessionStart`, `PreCompact` where supported, and `Stop` — zero `PreToolUse` or `PostToolUse` shims) so tuning TOML settings never invalidates Codex `trusted_hash` approvals. Runtime state and telemetry write inside `.git/bmad-hooks/` to keep the working tree clean.

## 1. Detect active harnesses

Detect active harness folders (`.claude/`, `.gemini/` or `.agent/` for Antigravity, `.codex/`, `.cursor/`) or use `harnesses = "auto"` (which ignores shared `.agents/skills/` and falls back to the running harness env var instead of creating missing folders):

- Claude Code (`.claude/settings.json`): `SessionStart`, `PreCompact`, `Stop`
- Antigravity (`.agents/hooks.json`): `SessionStart`, `Stop`
- Codex (`.codex/hooks.json`): `SessionStart`, `Stop`
- Cursor (`.cursor/hooks.json`): `sessionStart`, `stop`

## 2. Choose a profile and placement

Pick a profile under `[hooks]` (`profile = "off" | "advisory" | "block"`):

- `off`: disables all plugin checks (`max_loops = 0`) while keeping static shims installed.
- `advisory` (default): reports stop-check findings as non-blocking advisories with compaction context survival active.
- `block`: blocks stop on plugin check failures up to `max_loops` with compaction context survival active (downgrading mid-build `in-progress` stops to advisories in interactive sessions so user pauses and clarifying questions are not overridden).

Write shared team defaults to `{project-root}/_bmad/custom/hooks.toml` (committed) and personal overrides (such as switching `profile = "advisory"` or `profile = "off"`) to `{project-root}/_bmad/custom/hooks.user.toml` (gitignored, with read-only main-checkout fallback inside linked worktrees).

## 3. Author sparse TOML (strict enums only)

Every mode uses explicit strings (`"block"`, `"advisory"`, `"off"`, or named string options); boolean toggles are rejected by validation. `[hooks]` takes three top-level keys plus optional `[hooks.<module>]` plugin tables:

```toml
[hooks]
profile = "advisory"
harnesses = "auto"
max_loops = 2
```

Optional module plugins discovered under `_bmad/*/scripts/hooks/hook_checks_*.py` read their own `[hooks.<module>]` table when installed.

## 4. Confirm, write, validate, and sync

Preview the proposed `hooks.toml` (or `hooks.user.toml`) diff and get confirmation from the user first. Once written, validate the merged configuration and sync static platform shims:

```
uv run "{project-root}/_bmad/scripts/hooks/config.py" --project-root "{project-root}" --check
uv run "{project-root}/_bmad/scripts/hooks/sync_hooks.py" --project-root "{project-root}" --write
```

Fix any reported `errors[]` before concluding. Remind Codex users to run `/hooks` once after initial shim creation so Codex trusts the static commands; subsequent edits to `hooks.toml` need no re-sync unless `harnesses` or Cursor's `max_loops` changed.

To inspect local latency and trigger counts when troubleshooting, run:

```
uv run "{project-root}/_bmad/scripts/hooks/cli.py" --stats --project-root "{project-root}"
```
