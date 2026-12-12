# Verification Hooks (`hooks.toml` / `hooks.user.toml`)

Use this reference when the user wants to set up, tune, inspect, or disable offline repository verification hooks under `{project-root}/_bmad/custom/` and sync static platform shims.

Keep platform hook JSON files static pointing at `{project-root}/_bmad/scripts/hooks/cli.py` so tuning TOML settings never invalidates Codex `trusted_hash` approvals. Runtime state, telemetry, and `<300`-token static advisories write inside `.git/bmad-hooks/` to keep the working tree clean.

## 1. Detect stack and active harnesses

Before proposing hook commands, inspect the repository's manifests (`pyproject.toml`, `package.json`, `Cargo.toml`, `go.mod`, `pom.xml`, `build.gradle*`, linter configs) and `AGENTS.md`, and scan local CLIs:

```
uv run "{project-root}/_bmad/scripts/detect_env.py" scan --project-root "{project-root}"
```

Derive language-appropriate lint, typecheck, and scoped/full test commands from what the repository actually uses rather than assuming a single stack. Detect active harness folders (`.claude/`, `.agents/`, `.codex/`, `.cursor/`) or use `harnesses = "auto"`.

## 2. Choose a profile and placement

Pick a profile preset under `[hooks]` (`profile = "off" | "light" | "standard" | "strict"`):

- `off`: disables all checks while keeping static shims installed.
- `light`: blocks `--no-verify` and `_bmad/` runtime edits, runs diff-scoped lint at Stop (`max_loops = 1`), and keeps tests and advisories off.
- `standard` (default): blocks safety bypasses, linter-config tampering, unexplained inline suppressions, skipped/stubbed tests, diff-scoped lint, and configured unit tests (`max_loops = 2`), while keeping typecheck, god-file, and anti-shredding checks advisory.
- `strict`: raises `max_loops = 3`, escalates `typecheck_mode = "block"`, and tightens duplication thresholds for unattended runs.

Write shared team defaults to `{project-root}/_bmad/custom/hooks.toml` (committed) and personal overrides (such as switching `profile = "light"` or adding entries to `skip`) to `{project-root}/_bmad/custom/hooks.user.toml` (gitignored, with read-only main-checkout fallback inside linked worktrees).

## 3. Author sparse TOML (strict enums only)

Every check mode uses explicit strings (`"block"`, `"advisory"`, or `"off"`); boolean toggles are rejected by validation. Write only fields that differ from the chosen profile:

```toml
[hooks]
profile = "standard"
harnesses = "auto"
skip = []

[hooks.stop]
max_loops = 2
wall_budget_secs = 30
plan_only_behavior = "skip"
bypass_when_subagent_active = "auto"
scope = "hunk"
base_ref = "HEAD"
affected_test_cmd = ""
full_test_cmd = ""
test_mode = "block"

[hooks.safety]
no_verify = "block"
bmad_runtime = "block"
linter_configs = "block"
protected_branches = ["main"]
protected_branches_mode = "block"
extra_protected_paths = []

[[hooks.checks]]
id = "lint"
kind = "lint"
scope = "hunk"
mode = "block"
filter = "diff_hunks"
extensions = [".py"]
cmd = ["ruff", "check", "--output-format", "json", "{files}"]
timeout_secs = 10
```

- `[[hooks.checks]]` merges by `id` across `hooks.toml` and `hooks.user.toml`; missing external binaries skip fail-open as advisories instead of crashing turns.
- Supported argv placeholders: `{files}`, `{modules}`, `{test_targets}`, `{focus_regex}`, `{root}`.
- `[hooks.quality]` controls universal built-in guards (`suppression_guard`, `suppression_justification`, `stub_skip_scan`, `god_file_mode`, `fragmentation_mode`, `fragmentation_scope`).
- Optional module plugins discovered under `_bmad/*/scripts/hooks/hook_checks_*.py` read their own `[hooks.<module>]` table when installed.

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
