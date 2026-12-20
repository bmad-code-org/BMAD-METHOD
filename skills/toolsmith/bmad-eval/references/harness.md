# The harness

The harness is the agent CLI the evals run through: yours, the one you are running in. The runner starts it once per turn in the case workspace, with a new HOME at session boundaries, with the skill under test copied where the CLI reads skills, stdin closed and output captured. It needs four facts, recorded once per project in this skill's customization under `[workflow.harness]` through the `bmad-customize` skill:

| Key | What to work out |
|---|---|
| `command` | argv for one non-interactive run, `{prompt}` standing for the input, with your flag that turns off permission prompts. `--help` has it. |
| `skill_dir` | the folder under the workspace you read skills from. |
| `env` | env vars the run needs: a value is set as given, `~` meaning the fresh HOME; an empty value forwards the host's. Your config-folder variable, if you have one, and whatever the login needs. |
| `home_files` | files or folders under your home that must come along for you to stay logged in, placed at the same path in the fresh HOME. Look in your config folder; on a Mac it may be the keychain. |

Two shapes that have run, as evidence of the form rather than a catalog:

```toml
command = ["codex", "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox", "{prompt}"]
skill_dir = ".agents/skills"
env = { CODEX_HOME = "~/.codex" }
home_files = [".codex/auth.json"]
```

```toml
command = ["claude", "-p", "{prompt}", "--output-format", "stream-json", "--verbose", "--dangerously-skip-permissions"]
skill_dir = ".claude/skills"
env = { USER = "" }
home_files = ["Library/Keychains"]
```

Prove the facts on one case before the set; a wrong flag, folder or login shows there. A run bypasses your permission prompts and is not contained unless the command wraps it in a sandbox, so say that when confirming a run. When nobody is at the keyboard and nothing is recorded, stop and show the table to record. In a project without BMad, write the same keys as JSON and pass `--harness <file>`.

To run through another tool or model the user has, such as a second CLI or the same CLI with another model, work out the same keys for it from its `--help`, prove them on one case by writing them as JSON to a temporary file passed with `--harness <file>`, then record them as `[workflow.harnesses.<name>]` through `bmad-customize`. Name each for what it runs (`codex`, `claude-sonnet`). Repeating `--harness-name` runs once per name, so one request compares tools.

Generic stability practices for recorded harnesses:
- Clean-room runners and `grade_evals.py` automatically set `BROWSER = "/usr/bin/false"` and `NO_BROWSER = "1"` and prepend no-op `open`/`xdg-open` blocker shims on POSIX `PATH`, while `grade_evals.py` runs a serial 1-call preflight and trips a circuit breaker on backend/timeout errors before fanning out workers. Still, OS-native keychain dialogs or launcher APIs can bypass `PATH` and `BROWSER`, so never run a CLI that falls back to interactive browser OAuth or OS keychain dialogs inside isolated temp `HOME`s.
- Prefer CLIs with file- or token-based auth (copied via `home_files` or forwarded via `env`) for clean-room runners and judges. When no second non-interactive CLI is available or within quota for cross-family judging, grade through fresh-context subagents in the active session (`references/grader.md`, `references/comparator.md`) rather than improvising an interactive-auth CLI harness.
- Forward or set a shared `UV_CACHE_DIR` in `env` so trials avoid cold dependency resolves across clean rooms.
- Pass `--read-only` to `run_evals.py` separately for non-mutating Q&A suites so pooled workers reuse warm `HOME` and sandbox checkouts (without `--read-only`, each trial gets a fresh `HOME` and workspace).
- Keep `workers` modest (3–4) for CLIs backed by an OS keychain to avoid concurrent keychain read contention, and record a separate no-tools judge harness (`[workflow.harnesses.<judge>]`) with tool execution disabled when the CLI supports it.

Trigger mode detects a load with a canary: the staged skill's body asks for a token at the start of the reply, and the token in the output is the load, on any CLI. Token counts are read when the output is line-delimited JSON with usage blocks; otherwise elapsed time is the measure.

Inspect the actual command, forwarded environment and home files before launch. Clean rooms isolate ordinary workspace state. They do not confine a CLI's filesystem, services or network access. Warm pooled runs share home state. Use separate fresh homes for customization and conversation comparisons. Pin versions, effort, limits and inputs for each comparison.
