---
name: bmad-distill
description: 'Condenses whole transcripts, threads, documents and collections into concise, cited notes while preserving originals. Use when the user says "distill this", "summarize this report", "make notes from this", "extract decisions and action items", "combine these documents into a summary", "ingest this", or "update the distillation". Not for turning research into decision advice, recommending a choice, investigating specific questions (bmad-deep-recon), or lossless splitting (bmad-shard-pro).'
---

For updates or resumes, use the collection state in the named note folder as input.

If no input was supplied:

- In an interactive session, ask what to distill.
- In a headless or unattended run, report the missing input and stop.

Once you have input, run the following command exactly once without changing the current working directory.

If the user or caller specifies a purpose, append the matching option to the command.

- **Decisions and action items** (e.g., call transcripts or meeting minutes) — `--set workflow.purpose=coordination`.
- **The main ideas and what supports them** (e.g., deep research outputs or raw brainstorming logs) — `--set workflow.purpose=understanding`.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2
```

- The command prints the skill's workflow: follow it. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it halts over `--require-version`, BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
