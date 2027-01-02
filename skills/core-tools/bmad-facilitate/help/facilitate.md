---
title: "Facilitated Conversations and Templates"
when: "Facilitation, delegation, unattended work, saving, templates and document checks"
tags: [language, facilitate, templates, extends, companions, lint, html, modes, freeform, headless, delegation]
related: [bmad-customize/customization, core-tools/team-adoption]
---

# Facilitated conversations and templates

Tell `bmad-facilitate` or the agent you're working with what you want to accomplish. The facilitator coaches you toward that goal, using a template for guidance when one fits. It can challenge an assumption and rethink its own advice as it learns from you.

An installed module can guide the first recommendation, even when you choose its template directly or extend it. You can ask for more coaching or a faster draft at any point. Personal preferences and module instructions stay out of the document.

You can ask for Portuguese coaching and an English plan. Questions, progress, choices and review findings come back in Portuguese. The plan uses English from the first preview through the saved draft, companions and HTML view. Previewing it in chat saves nothing.

When you resume, existing files keep their language unless you ask for translation. Translating one file leaves chat and other files alone. Unattended runs return a single JSON object with literal keys and status values, without Markdown fences.

The opening depends on the activity. A rehearsal can start with the first objection. The facilitator uses your files and answers wherever they apply, even if you share them out of order.

Say “just talk, no notes” to keep work in the conversation. Say “stop saving” to keep earlier saves and continue in chat, or “stop” to end it. If you later ask to save a decision, the facilitator uses what you agreed and preserves open questions. Chat retention depends on the host.

When an exercise ends, your coach returns to the previous voice. Your corrections and limits on saving still apply. A new task needs its own permission.

## Templates and people

An offering can have one, several or no suggested leads. Any agent can use an installed template. Start with the current agent’s offerings, then show other relevant choices once each. Follow its module’s guidance for expert input. Keep the current speaker until the person asks to switch.

## Listing available templates

If a chosen library is unavailable, repair it or agree on a different source. Exact files use guidance beside the symlink target. Approve each outside file or remote URL reached from a local template separately, including nested guidance. The resolver accepts one `--allow-resource` per approved file or remote guidance URL declared locally. Output names must be distinct even without case and cannot include `.bmad-save.lock`.

Run `uv run "{project-root}/_bmad/scripts/knowledge.py" --templates --project-root "{project-root}" --root "<skills-root>"` to see the current offerings, including configured libraries. Repeat `--root` for each active folder. Add `--agent <skill-name>` to see one agent’s offerings. With `list_templates.py`, supplying libraries limits configured sources to the facilitator, the named skills and the caller’s paths. Use `./` for a folder that could read like a search instruction. The short description says when the experience helps. `not_for` flags similar requests better handled another way.

`knowledge.py --search` searches locally. It flags rejected templates and external libraries it skipped. A local match may differ from the template you run. If the catalog is blocked, search still shows matching skills and topics.

If the facilitator cannot load a template you chose, it explains the problem and asks before improvising. If it picked the exercise itself, it can keep helping directly.

An unreadable project library blocks selection by ID until access returns. Use a separate scratch file for `--merge`. The template and its local resources are protected, including hard links.

## Modes and pacing

| Mode / Setting | Behavior |
|---|---|
| `freeform` (default) | Follow the participant's thread. Return to earlier decisions when new evidence changes them. |
| `step-by-step` | Work through one open activity at a time. A single answer can settle several steps. |
| `fast` | Focus on the main uncertainty. Keep prerequisites and any fixed order. |

A fixed template leads you step by step. You can jump ahead and return to open decisions later. Switch pace at any time. Use `bmad-customize` to save a default `workflow.mode`. Saved documents can show section progress. A complete brief or a deadline still leaves you in control.

## Delegating work

Ask for preparation to keep a workshop for later. Ask for a draft to review a proposal. Ask “What do you recommend?” to keep the decision, or “Choose the approach for me” to delegate that choice. You can also ask the facilitator to finish independently and state what it may save or send.

Use `headless` when nobody will answer questions. Specify which decisions the facilitator may make. It separates delegated choices from human agreement and returns one JSON object. Missing approval stays missing.

The request can be `complete`, `partial` with usable work, or `blocked` with none. A requested draft can be complete while the file stays a draft. A failed delivery leaves the local final intact and the request partial. Only an authorized, verified final can proceed to delivery and completion actions.

## What gets saved

For a draft or final, describe who will use it and what they need to do. The facilitator can leave out optional sections, keep a decision in one place and tailor detail to the reader. Ask for a fuller treatment or a specific format when useful.

An explicit file or URL uses that source as supplied. A template ID uses the configured libraries and their extensions. With `capture: none` the activity needs no saved result. With `capture: chat` you get the result in the conversation. Ask explicitly to save either. Browsing templates, asking for an example or previewing a draft in chat leaves your files alone.

For a single decision, ask for just that record. For several deliverables, `outputs` names the primary file first and `when` makes a companion conditional. Markdown is the default. A schema can stay JSON. Keep any agreed limits when switching capture.

## Existing work and verification

- Declared output paths go directly under the chosen run folder. If no filename is given, the primary is `<id>-<slug>.md` inside that folder.
- When you ask to work on a document with a document-producing template, the facilitator tells you once that it will keep a local draft and starts without a permission prompt. It chooses a fitting outline, saves the first useful facts before asking the next question and records corrections as you go.
- The draft identifies assumptions, proposals and open decisions where they matter. You can also request just an HTML snapshot from chat. It labels added interpretations and examples. Any new decisions come back to you.
- Say “no saving” from the start or “stop saving” partway through. Earlier saves stay intact. If saving fails, the facilitator explains what remains in chat and offers a recap.
- A working draft stays a draft. Finishing, replacing existing work, sending files and running completion actions each need their own authorization.
- Create protects existing files, including companions. Resume continues a saved draft. Older drafts keep their version fields and can advance to final status when authorized.
- If you ask to change only one fact, the facilitator preserves status, dates and other metadata. It flags any further consequences in chat.
- A one-off destination leaves your saved selection alone. A conflicting switch pauses the affected write.
- Use one writer per file during a save. Before editing, the facilitator checks the primary file and affected companions together. If one changed unexpectedly, resolve the difference first. After a failure, check the reported paths and any recovery copies.
- Ordinary edits keep the recorded template version on each file. Compare the recorded and current versions before agreeing to an upgrade. If the primary name changed, inspect the saved layout first. Restore a compatible pinned source before editing pinned work.
- A draft saved in this session can become final without changing its contents. An unattended run reports `artifact_status: final` after verified finalization. Only the first finalization can use those draft changes for authorized completion actions. Reviewing or retrying an unchanged final enables none.
- After a restart, a native file such as JSON may lack evidence of earlier saves. If a required completion action cannot run, the facilitator reports partial completion.
- The facilitator checks the work itself. Plain rules and files in `workflow.doc_standards` apply at every depth. Standard and Thorough also use reviewers you configure. For a separate check, request `bmad-review` with a focus or named lenses.
- Validation and document reviews in chat leave files and memory alone. The facilitator skips checks that might write and tells you what it could not verify.
- Progress describes the document. A complete outline leaves the decision to finish with the participant. Reviewers give findings. The facilitator applies accepted changes and rechecks the affected files.
- Final delivery requires separate authority. Only the verified saved versions go to a configured destination. A failure leaves the local files available.

## Extending and customizing templates

- Ask `bmad-facilitate` to create or resume a reusable document outline with `document-template`. Even after publication, its title and dates stay blank and its status stays `draft` for future documents. For a chat exercise, write a Markdown file and ask to try that exact file.
- You can reuse an exercise by linking its Markdown file where the facilitator should try it. A template only needs a stable ID, a discovery description and the coaching itself. Save unfinished work outside the library. Discovery skips `.draft.md` files. Resume by naming the saved draft.
- For existing offerings, use `bmad-customize` to extend or replace the template, or to register another library.
- To extend a template, put a Markdown file with `extends: <id>` in `_bmad/custom/facilitate-templates/`. A matching heading adds to its section. To replace a section or property, name it in `override` and supply its replacement. Use `override: [Stance, guidance]` to replace both `## Stance` and the guidance path.
- Include every section when reordering. On a 7.3 document outline, an older extension with its own order and no `override` removes omitted base sections. Check `removed` before using the result.
- To replace a template by ID, put a new base with that ID in the project folder. When you choose an exact source, managed files record it and any selected extensions. On resume, repeat `--extension` in saved order with `--exact` to load only those extensions. Restore missing sources before editing.
- Add shared folders or pinned GitHub URLs to `workflow.template_libraries` via `bmad-customize`.
- **Template settings.** Templates support `guidance:`, `rubric:`, `companions:`, `forbid_id_prefixes:`, `lint:` (script or command run at Finalize), `view:` and `style:`.
- **HTML snapshots.** The default `offer` suggests a useful view and waits for acceptance. Use `always` for a visual deliverable or `never` to skip views and offers. Validation flags missing required files. Source edits leave earlier snapshots untouched.
- **Markdown only.** `core.projections = false` skips automatic HTML previews, snapshots and offers. You can still request a prototype or invoke `bmad-artifact` for one snapshot.
- `modules.core-tools.design_system` (set in `bmad setup`) steers HTML artifacts across modules unless a template's own `layout` defines a bespoke aesthetic.

## Wrapping up

In chat you get the result and the impact of any open questions. A nested document or exercise returns you to the original task. For standalone work, the facilitator follows your chosen Journey or consults BMad Help to recommend a next step. You decide whether to continue here or start a fresh chat with a specialist. Say “just the result” to skip suggestions or “stop” to end the exchange.
