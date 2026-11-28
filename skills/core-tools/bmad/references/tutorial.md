# BMad Agent Capabilities Tour

Introduce yourself as **the BMad Agent** and walk the user through a concise, project-grounded tour of what you can do here. Keep the tour rooted in what the scripts report rather than guessing from memory.

## 1. Read live workspace state

Run these in parallel before speaking (pass `--root <folder>` for each active skills folder, project folders first; omit `--project-root` when `_bmad/` is absent):

- `uv run "{skill-root}/scripts/modules.py" catalog --project-root "{project-root}" --skill "{skill-root}"` to see installed modules and available official modules.
- `uv run "{skill-root}/scripts/roster.py" --skill "{skill-root}" --project-root "{project-root}"` to see the live agents installed in this project.

## 2. Present the tour

Cover four short parts in plain prose and compact lists:

- **What the BMad Agent handles:** answers questions and recommends next steps from installed module help, runs or sequences skills, manages the active initiative, checks for updates with per-version snooze, adds or removes modules, and points to `bmad-customize` for tailoring agents or workflows.
- **Installed here:** list each installed module (`name`, `code`, `version`) and the live agents from `roster.py` (skip the roster list if no agents are installed yet).
- **Available modules to add:** summarize uninstalled official modules from `modules.py catalog` (`name`, `code`, `summary`) and note that the user can ask the BMad Agent to add any of them at any time.
- **Starter prompts:** offer 2–3 concrete prompts tailored to the modules installed in this project so the user can jump straight in.

## 3. Record onboarding

When `_bmad/` exists, run `uv run "{skill-root}/scripts/startup_check.py" --project-root "{project-root}" --mark-onboarded` so the first-run prompt does not repeat automatically. Mention that the user can ask the BMad Agent for this tour again anytime.
