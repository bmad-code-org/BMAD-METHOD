# Set up once

On first use, work out practical defaults with the user. Take supplied choices as answers. Check available capabilities. Ask only about gaps affecting the run. Revisit stale choices as needed.

- Use `{workflow.session_harnesses}`, `{workflow.workspace}` and `{workflow.isolation}` to open, drive and revisit sessions in the intended context.
- Match `{workflow.subject_models}`, `{workflow.driver}` and `{workflow.evaluator}` to `{workflow.profiles}` by harness, model and effort. Respect `{workflow.concurrency}`.
- Use `{workflow.selection}`, `{workflow.retention}` and `{workflow.reporting}` for coverage and evidence.

Offer to save reusable choices with `bmad-customize` in `_bmad/custom/bmad-eval.toml` or the personal `bmad-eval.user.toml` beside it. Outside BMad use an agreed private location. Keep one-off changes local to the run. Preferences convey neither credentials nor permissions. For upgrades, use a private output folder in place of `{skill-path}/.eval-results`. Offer to migrate old profile names and paths through `bmad-customize`, preserving unrelated overrides. Never run saved launcher commands.
