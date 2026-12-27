# Cut

Remove words that do no work. Keep every decision, boundary and intentional voice. Apply `canon.md` and `lenses/lens-craft.md`. Bare paths resolve from `{skill-root}`.

The outcome: every prompt file of `{target}` rewritten or left as already lean, with every rule, convention, reference, protected passage and decision intact.

## Protected passages

Set `{target}` to the skill folder. Recover `{reports_folder}` from `SKILL.md` activation steps 1 and 5 when absent from context.

Protected by default: each file's frontmatter; an agent's `customize.toml`, which holds its persona; and what a shape template put there, a rendered skill's `SKILL.md` and the activation section of its `workflow.md`. `cut_check.py` reports a changed frontmatter itself; pass the rest to it as `--protect <file>` or `--protect <file>#<heading>`.

Ask once what else to protect, decisions included. When the work comes from a ticket, the `Decision:` lines in its Notes are decisions every cutter keeps.

When cutting an underperforming skill, ask in the same turn what broke or annoyed the user so cuts keep the rules that matter and inform any follow-up eval.

## The Smithy execution plan

Compute token counts read-only first via `uv run "{skill-root}/scripts/cut_check.py" "{target}" "{target}"` (or `prepass.py "{target}"`); `tokens` lists every prompt file with its count. Leave protected files and those under about 150 tokens uncut.

Show the execution plan in chat: each file with its tokens, the files not cut, the protected passages, and the decisions. Wait for the user's approval before copying or writing any file.

On approval, copy `{target}` to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-before/<skill>/` (the baseline copy every later step reads) and write any user-named protected passages, blank-line separated, to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-protected.txt` to pass as `--protect-text <file>`.

## Examples

Keep examples that distinguish two plausible actions. Before cutting, list decisions, exceptions, order, stop points, recovery, consumer format and negative cases. Afterward replay a representative case and a boundary case against both copies. Restore lost behavior even when the token and reference checks pass.

## Rewrite and check

Launch one subagent per file in parallel, giving each the absolute path to `roles/cutter.md` plus `<file>`, `{target}`, `{skill-root}`, its `<protected>` passages, and `<decisions>`.

Then run `uv run "{skill-root}/scripts/cut_check.py" <copy> "{target}" [--protect ...] [--protect-text <file>]` and restore, from the copy, every item listed under `lost` (Jinja, root paths, headings, backticked refs, frontmatter, protected passages) and every file under `missing` — skipping only items explicitly removed by agreed example edits above (keep the original copy intact for the final token diff).

Then launch one subagent per rewritten file with the absolute path to `roles/checker.md` plus `<file>`, `<old file>`, `{target}`, and `<decisions>`. Restore each loss and meaning change it lists as the shortest literal sentence that states it, and apply the shorter wordings you agree with.

Run `uv run "{skill-root}/scripts/check_skill.py" "{target}" --project-root "{project-root}"` (passing `--outside-bmad` for third-party source, even when its name starts with `bmad-`) and fix findings until clean. Use `--run-tests` only for trusted tests in a disposable environment without live project state. Report any skipped tests.

When `SKILL.md` calls `render_skill.py`, render the skill with `uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{target}" --require-version 4`, once as shipped and once per allowed value of each selector with `--set workflow.<key>=<value>`; each render finishes without error. Where that script does not exist, report the render as not run.

## Hand over

Run `cut_check.py` once more with the same flags and restore anything it lists. Print its `tokens` as a table in chat: file, before, after, percent, and the total. Under it list the Cutters' doubts and any loss you chose not to restore, with why.

Commit nothing; the user reads `diff -ru <copy> {target}` and commits what they accept.

Offer once — never run unasked or repeat if declined — to compare `<copy>` against `{target}` on what must survive. Use `bmad-eval` with Ghost Evals for live interaction or Single Evals for fixed cases.

## Without subagents

Run each role inline, one file at a time, and say so; read the old version again before checking your own rewrite, and name your judgment on test 8 as judgment.
