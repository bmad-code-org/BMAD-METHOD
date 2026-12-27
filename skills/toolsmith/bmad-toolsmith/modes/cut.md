# Cut

Set `{target}` to the skill folder. Bare paths resolve from `{skill-root}`. Recover `{reports_folder}` using the customization and reports folder instructions in `SKILL.md` if needed.

Shorten the prompts in `{target}` while preserving decisions, boundaries, examples that teach a distinction and intentional voice. Read `canon.md` and `lenses/lens-craft.md`. Use Edit for design changes.

## Before writing

Run `uv run "{skill-root}/scripts/prepass.py" "{target}"` for per-file token estimates. Protect frontmatter, agent persona and settings, rendered loaders and activation, ticket decisions and any passages the user names. Ask once about missing constraints or known failures. Honor an already approved plan.

Show what you would cut and protect. Once approved, save an untouched copy at `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-before/<skill>/`. Keep it outside the target. Leave already lean files alone.

## Check the result

Compare every changed file to the original with a diff. Verify protected text byte for byte with local tools. Check for missing files, headings, template expressions, paths and references. Restore unintended losses.

Review the original and rewrite independently where possible. Where would the model now act differently? Check exceptions, order, recovery and the consumer’s required format. Restore any missing instruction in its shortest useful form.

Run `uv run "{skill-root}/scripts/check_skill.py" "{target}" --project-root "{project-root}"` with `--outside-bmad` for third-party source. For rendered skills check the default and each selector value with the skill’s render command. Report skipped checks.

Repeat the prepass and report estimated tokens before and after per file and overall, the backup path and unresolved doubts. Leave the diff uncommitted. Offer to invoke the `bmad-eval` skill to compare a routine request and a boundary case on both copies. If requested, run that comparison and restore lost behavior.
