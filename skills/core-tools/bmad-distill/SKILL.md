---
name: bmad-distill
description: 'Condenses whole sources and collections into cited notes. Use when the user says "distill this", "ingest this transcript", "what came out of this meeting", "make notes from this thread or memo", "summarize this report end-to-end", or "combine these documents into a summary". Not for decision briefs, investigating specific questions (bmad-deep-recon), or lossless splitting (bmad-shard-pro).'
---

If no input was supplied, follow the guidance from `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --resolve-languages` when available before responding.

- In an interactive session, ask what to distill.
- In a headless or unattended run, report the missing input and stop.

With input, run this command once from the current working directory before speaking.

If the user or caller specifies a purpose, append the matching option to the command.

- **Decisions and action items** (e.g., call transcripts or meeting minutes) — `--set workflow.purpose=coordination`.
- **The main ideas and what supports them** (e.g., deep research outputs or raw brainstorming logs) — `--set workflow.purpose=understanding`.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 4
```

- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
