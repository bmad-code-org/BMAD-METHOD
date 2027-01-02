---
name: bmad-distill
description: 'Condenses supplied documents, PDFs, reports, transcripts, threads and memos into concise notes linked to the original passages. Use when asked to distill material, ingest a transcript, summarize a report, capture meeting decisions and actions, or combine sources into an overview of what they say. Skip codebase investigations, independent fact-checking, decision briefs and lossless splitting.'
---

If no input was supplied, follow the guidance from `uv run "{project-root}/_bmad/scripts/resolve_config.py" --project-root "{project-root}" --resolve-languages` when available before responding.

- In an interactive session, ask what to distill.
- In a headless or unattended run, report the missing input and stop.

With input, run this command before speaking. Add `--in-memory` for no-save requests. If local access is prohibited, use only the conversation.

If the user or caller specifies a purpose, append the matching option to the command.

- **Decisions and action items** (e.g., call transcripts or meeting minutes) — `--set workflow.purpose=coordination`.
- **The main ideas and what supports them** (e.g., deep research outputs or raw brainstorming logs) — `--set workflow.purpose=understanding`.

Replace `{project-root}` with the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
Replace `{skill-root}` with the absolute path to this skill's directory.

```bash
uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 5 --root "<each active skills folder, project first>"
```

- Follow the printed workflow and guidance. `HALT: <reason>`: report the reason and stop.
- If the script does not exist, or it reports an unsupported version or startup flag (including `--in-memory` or `--known-guidance`), BMad is missing or out of date in this project. Offer to set it up using the `bmad` skill, then run the command again. If you do not have the `bmad` skill, offer to install it first.
- On any other output or failure, including `uv` being unavailable, report the command output and stop. Do not run any workflow source directly.
