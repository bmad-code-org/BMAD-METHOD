# Step 2: Plan

## RULES

{{ conversation_language_guidance }}

Keep plan headings and contract markers exact.

- No intermediate approvals.
- **EARLY EXIT** means: stop this step immediately — do not read or execute anything further here. Read and fully follow the target file instead. Return here ONLY if a later step explicitly says to loop back.

## INSTRUCTIONS

1. Draft resume check. If `{plan_file}` exists with `status: draft`, read it and capture the verbatim `<frozen-after-approval>...</frozen-after-approval>` block as `preserved_intent`. Otherwise `preserved_intent` is empty.
2. Investigate the codebase. When you can, send deep searches to subagents and wait for them in this turn. Tell them to return short summaries only, so this session does not fill up with their notes. Keep only what the work needs: the specific files, symbols or lines, what to reuse, and what not to change. Write that into the Code Map. Do not retell the investigation when implementation starts — the plan already has it.

   Treat a codebase research document as evidence for this investigation, read at its `commit`. Before the plan uses a claim from it, re-check it against the current code when the plan rests on it or its cited file changed since that commit (`git diff --stat <commit> -- <path>`). Investigate afresh any claim that no longer holds.

   Do not ask the human during investigation. When something is unclear, look in the ticket and the companions it names, or the planning documents loaded without one, then the repository or history. Keep looking until you know, or until those sources have nothing more to say. Leave any remaining choice for the next step.

   Then score the change's `risk` for `{plan_file}` frontmatter: `low`, `medium`, or `high`, the business impact if this change is wrong. For a ticket from the tree, start from `risk` in `tickets.py find`'s output and raise it when the investigation shows more; go below it only when the user says so. Write `risk` wherever this step writes `{plan_file}`.
{% if workflow.route == "oneshot" %}
3. Read `{{ rendered("plan-template.md") }}` fully and write `{plan_file}`, copying story `covers` (`REQ`/`CAP`/`FR`/`R<n>`), `invariants` (`INV-N`), and `okrs` (`OKR-N`) IDs verbatim into `**Traces:**` and story `context:` paths into frontmatter `context:`.
   Set `route: oneshot`, `route_source: pinned`, and `status: in-progress`, resolving `date` to the current system date.
   If `preserved_intent` is non-empty, use it as the frozen block.
   **EARLY EXIT** → `{{ rendered("step-oneshot.md") }}`.
{% elif workflow.route == "full" %}
3. Set `route: full` and `route_source: pinned`, then continue.
{% else %}
3. {{ workflow.route_selection }}

   For oneshot: read `{{ rendered("plan-template.md") }}` fully and write `{plan_file}`, copying story `covers` (`REQ`/`CAP`/`FR`/`R<n>`), `invariants` (`INV-N`), and `okrs` (`OKR-N`) IDs verbatim into `**Traces:**` and story `context:` paths into frontmatter `context:`.
   Set `route: oneshot`, `route_source: auto`, and `status: in-progress`, resolving `date` to the current system date.
   If `preserved_intent` is non-empty, use it as the frozen block.
   **EARLY EXIT** → `{{ rendered("step-oneshot.md") }}`.

   For full, set `route: full` and `route_source: auto`, then continue.
{% endif %}
{% if workflow.route != "oneshot" %}
4. {{ document_language_guidance }}

   Read `{{ rendered("plan-template.md") }}` fully and fill it out from the intent and investigation, resolving `date` to the current system date. Write the result to `{plan_file}`:
   - Put the investigation into `## Code Map`: paths, symbols or lines, what to reuse, and what not to change so implementation works from the plan without re-investigating.
   - For a ticket from the tree, copy its `covers` (`REQ`/`CAP`/`FR`/`R<n>`), `invariants` (`INV-N`), and `okrs` (`OKR-N`) IDs verbatim into `<frozen-after-approval>` (`**Traces:**`, `**Always:**`, and the I/O & Edge-Case Matrix `ID` column) and copy its `context:` paths plus any governing UX or architecture contracts (`DESIGN.md`, `EXPERIENCE.md`, mockups, `contract.yaml`) into frontmatter `context:`.
   - Keep every requirement, invariant, and measurement check from a refined story covered in atomic EARS clauses (reading legacy Given/When/Then stories cleanly without rewriting the ticket).
   - When starting from free text with no ticket, state a one-line success signal (what proves this worked) in `## Intent`, or add an `## Open Questions` entry if unclear.
   - Choose the simplest design that does this change's job; add no speculative structure. When adding to code that already repeats, say in Design Notes whether to keep repeating or consolidate, and why. When a later ticket in the epic covers work this change could reach into, name it with its ref under **Never**.
   - Add an `## Open Questions` entry for each intent gap (the choice, options, and what each means) — never write an intent gap into the frozen block as an assumption. If `preserved_intent` is non-empty, replace `<frozen-after-approval>` with it before writing.
5. Self-review against READY FOR DEVELOPMENT standard. For anything important that's missing: if the repository can tell you, go look and fix the plan; if a human has to decide, add an `## Open Questions` entry. Do not invent the answer.
6. **Open Questions.** Present every entry as a numbered question with its options and what each option means, and HALT for the human's answers. Write each answer into the `<frozen-after-approval>` block as a decision and delete the entry. An answer may expose a new intent gap — add it and ask again. When the last entry is gone, delete the section.

### CHECKPOINT 1

Only when Open Questions is empty.

{{ conversation_language_guidance }} Preserve each action. Summarize the plan, its `risk` and the reason for it. Display the plan file path in whatever form is clickable where you are presenting it (e.g. code citation in chat, CWD-relative path with no leading `/` in terminal). If unsure, use CWD-relative path.

If the plan exceeds 1600 tokens, include the token count.

After presenting the summary, display this note:

---

Before approving, you can open the plan file in an editor or ask me questions and tell me what to change. You can also use `bmad-advanced-elicitation` or `bmad-party-mode`, ideally in another session to avoid context bloat.

---

HALT and give the user a choice:

- **Approve and continue** — approve the plan and proceed to implementation in this session.
- **Approve and stop** — approve the plan, leave it `ready-for-dev`, and stop so a fresh `bmad-build` session can resume at implementation.
- **Review plan** — review the plan, use a subagent if available, and discuss the findings and revisions with the user until the user is ready to approve, then either stop or continue.

Before acting on approval, re-read `{plan_file}` from disk. If it is missing, HALT without recreating it, changing status, or proceeding. If it changed, acknowledge the external edits and continue with the updated version. Set status `ready-for-dev`; everything inside `<frozen-after-approval>` is then locked and only the human can change it.

## NEXT

Read fully and follow `{{ rendered("step-03-implement.md") }}`
{% endif %}
