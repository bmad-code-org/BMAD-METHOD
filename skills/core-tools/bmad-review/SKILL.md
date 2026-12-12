---
name: bmad-review
description: 'Runs one or more installed review lenses — adversarial critique, edge cases, verification gaps, structure, prose — and reports triaged findings. Use when, and only when, the user asks you to review a diff, a pull request, or an artifact — code or documents, one or many — and actually says "review"; an explicit skill:bmad-review directive from another skill counts as that ask. A request to act on feedback from an earlier review is a change, not a review. Never invoke this uninvited, including on edits you just made.'
---

# BMad Review

Review content through lenses — each a distinct method and stance — and report findings in one canonical shape. Report what is real and never pad to look thorough: every lens allows an empty result when an artifact is adequate, and the editorial lenses hold content sacrosanct and critique only how it is organized and expressed.

The lens set is whatever `{workflow.lenses}` resolves to, not a fixed list — overrides add lenses and replace shipped ones. Read the resolved lenses and work from those rather than claiming a fixed capability list.

## Inputs

- **content** — what to review: a diff, branch, uncommitted changes, file, specification, plan, or any document. Args: `[path]`.
- **lenses** (optional) — one or more lens codes or names, either spoken or as `skill:bmad-review lenses=<code>[,<code>...]` (as used by calling skills' `doc_standards`). Default: every applicable lens.
- **also_consider** (optional) — areas to keep in mind alongside each lens's normal analysis.
- **claims** (optional) — the change's own narrative: commit messages or caller-supplied description. Goes to the edge-case lens alone.
- **pre-resolved customization** (optional) — `[workflow]` field values supplied by a forwarding caller. See Execution step 1.

## Conventions

- Bare paths (e.g. `references/lens-edge-case-hunter.md`) resolve from `{skill-root}` — this skill's installed directory, where `customize.toml` lives. `{project-root}` is the nearest folder containing `_bmad/` walking upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`).
- `{workflow.<name>}` resolves to fields in `customize.toml`'s `[workflow]` table (overrides win per BMad merge rules).
- In `style_guide`, `review_guidance`, and `persistent_facts`, a `file:`-prefixed value is a path or glob to load. If unreadable, name the failed file in the output header and continue with the shipped baseline for `style_guide` or the remaining entries otherwise.

## Execution

1. **Resolve customization:** `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --key workflow`.
   - Script not found: offer to invoke the `bmad` skill to set up BMad (installing `bmad` first if absent, matching `{skill-root}/bmod.toml`), then re-run.
   - Any other failure: read `{skill-root}/customize.toml` directly and use defaults.
   - **Forwarded activation:** when a caller passes pre-resolved customization fields, honor those named fields verbatim and resolve only the remaining fields from `customize.toml`. Run `{workflow.activation_steps_prepend}` in order, hold `{workflow.persistent_facts}` as standing context, and pass `{workflow.review_guidance}` as standing directives to every lens.

2. **Load and classify content:**
   - Stage content once as a uniquely named temp file: for a branch, diff from the merge-base against its base branch; for uncommitted work, include untracked files. Stage `claims` to a separate temp file so only the edge-case lens sees it.
   - If the content is empty or undecodable: when the caller expects a raw findings JSON array, return `[{"location":"N/A","trigger_condition":"Input empty or undecodable","guard_snippet":"Provide valid content to review","potential_consequence":"Review skipped — no analysis performed"}]` (no `lens` field) and stop; otherwise explain the problem and ask for reviewable content.
   - Classify the artifact (`diff`, `source file`, `function`, or `document`) and class (`code` or `docs`). Documents that define behavior (specifications, plans, requirements) are `docs` that behavioral lenses may still cover per `when`.

3. **Select lenses** from `{workflow.lenses}`. A lens with an empty `instruction` is disabled. If the caller named specific lenses, run exactly those (`applies_to` and `when` do not filter an explicit request); otherwise run every enabled lens whose `applies_to` covers the content class (`any` always covers) and whose `when` applies.

4. **Announce the plan** in one line before running: content class, selected lenses, and any `after` dependency. Skip the announcement when the caller pinned an exact output contract covering the entire response. Then execute `{workflow.activation_steps_append}` in order.

5. **Run independent lenses** — every selected lens without `after`. Each sees the content and `also_consider`, never another lens's findings; load each shipped lens reference file just-in-time.
   - When subagents are available, launch all independent lenses simultaneously before reading any result. Give each subagent its lens `instruction` with absolute `{skill-root}`, the absolute staged content path (inline content only when never staged), `also_consider`, standing review directives, and the `claims` path for the edge-case lens alone (marked unread until its instructions call for it).
   - Include this reviewer constraint for every subagent: "Return ONLY your findings — no other output. Do not invoke any skill, and do not spawn subagents of your own — you are the reviewer. Return your findings as text in your final message; do not route them through any findings-reporting tool the host may offer."
   - Without subagents, run the selected lenses sequentially one at a time.

6. **Run dependent lenses** — every selected lens with `after`, once its named target completes, passing that target's findings in (if the target was unselected or empty, run with no prior findings). Launch ready dependent lenses with distinct targets simultaneously when subagents are available, using the reviewer constraint from step 5.

7. **Assemble and present** per Output below. Keep every lens's findings — overlap between lenses is signal, not duplication; note overlap in the markdown report rather than deduping. Execute `{workflow.on_complete}` if set.

## Output

One JSON array holding every finding from every lens. Each finding carries:

- `lens` — the code of the lens that produced it
- `location` — where in the content (file:line-range for code, section for documents)
- `trigger_condition` — the problem, or the condition that exposes it, in one line
- `guard_snippet` — the concrete fix, guard, or missing check
- `potential_consequence` — what goes wrong if it ships as-is

Each lens file refines these semantics for its findings and may add lens-specific fields (e.g. `kind`/`confidence` on deletion findings, `gap_shape`/`consumer`/`evidence` on verification-gap findings). A lens file may instead declare its own findings shape and rendering — the editorial lenses render a findings table — and that shape wins for that lens's findings. `[]` is valid when nothing is found. No severity, priority, or ranking anywhere.

Present per `{workflow.output_format}` — `"json"` (the raw array in a fenced json block), `"markdown"`, or `"both"` — unless the caller pinned an exact output contract, which governs the entire response. The markdown report groups findings by lens, rendering each in its declared shape, one line for a clean lens, and a plain clean statement when the whole review is clean, shaped per `{workflow.output_preferences}`.

When `{workflow.report_path}` is set, write the report there; otherwise present it in chat.
