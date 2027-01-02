# Set up once

In a configured project with local access, use `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow.workspace`. Repeat `--key` for the settings needed below. Leave legacy launcher tables private.

On first use, work out practical defaults with the user. Take supplied choices as answers. Check available capabilities. Ask only about gaps affecting the run. Revisit stale choices as needed.

- Use `{workflow.session_harnesses}`, `{workflow.workspace}` and `{workflow.isolation}` to open, drive and revisit sessions in the intended context.
- Match `{workflow.subject_models}`, `{workflow.driver}` and `{workflow.evaluator}` to `{workflow.profiles}` by harness, model and effort. Respect `{workflow.concurrency}`.
- Use `{workflow.selection}`, `{workflow.retention}` and `{workflow.reporting}` for coverage and evidence.

Offer to invoke `bmad-customize` to save reusable choices in `_bmad/custom/bmad-eval.toml` or the personal `bmad-eval.user.toml` beside it. Outside BMad use an agreed private location. Keep one-off changes local to the run. Use only authorized accounts and inputs. Never inspect, copy or display login files or secret values. Keep authentication in the host.

Before upgrading, advise users to finish interrupted CLI runs with the original runner and inputs and copy reports and evidence to a private folder outside the installation. Saved reports support review only. Offer to invoke `bmad-customize` to migrate profiles and report paths, preserving unrelated overrides. Never run saved launcher commands.
