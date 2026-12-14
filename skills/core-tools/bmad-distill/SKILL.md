---
name: bmad-distill
description: 'Distills transcripts, threads, memos, or long documents into concise notes. Use when the user says "distill this", "make notes from this", or "ingest this".'
---

Determine the distill mode from the user's input first (if they have not given any input yet, ask what to distill before rendering):

- `--set workflow.mode=single` — one source.
- `--set workflow.mode=multi` — two or more sources, or a folder of sources.

Then run the following command exactly once without changing the current working directory.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2 --set workflow.mode=<single|multi>
```

- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
