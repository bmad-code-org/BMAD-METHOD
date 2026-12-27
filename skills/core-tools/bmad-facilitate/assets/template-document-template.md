---
title: ""
template: document-template
version: 1.2.0
description: "Design a reusable template for a document people work through together."
not_for: "Changing a template that exists (`bmad-customize`); one document, written once (run the closest template, or none)."
facilitation_order: [purpose-and-reader, sections, inputs, stance, done-when, writing, identity, rubric, companions, view, next]
rubric: rubric-document-template.md
output: "{project-root}/_bmad/custom/facilitate-templates/template-{slug}.md"
view: never
status: draft
created: ""
updated: ""
---

<!-- purpose: Design a reusable template that coaches someone through this kind of document. -->

<!-- stance:
  - Learn how an expert guides this work. Where do people go wrong? When should the coach press for evidence or leave room for judgment?
  - Use a real case or an existing form when available. Keep the sections a reader needs to act.
  - The template is read in full on every run, so every line must change what the coach does.
-->

<!-- inputs: Start with the document, its reader and any example or form the person supplied. Determine who will offer the template and where it should go. Ask only about gaps that matter. -->

<!-- writing:
  - The document is the template file itself, laid out as it will ship: frontmatter, the top comments, `# {title}`, then a `##` heading with one comment for each section the documents need. The parts below are what you settle, not headings in the file. Its frontmatter keys and comments are its content: write them in; they do not steer this run.
  - The frontmatter's `title: ""`, `status: draft`, `created: ""` and `updated: ""` belong to the documents it makes and stay as they are; write no `sources`. Use the named open markers in the file-saving instructions for unresolved parts. Keep drafts outside the library. Publish a separate template only when authorized.
  - A guess the user has not confirmed is tagged inside the comment it lands in. At polish, standing tags and open questions move into one comment above `purpose`, headed as notes for the template's owner, never into a `##` section.
  - Each comment says what goes in and how to coach it, never how to write well, and holds no example content, which the coach would copy. `{title}` is the only placeholder.
-->

<!-- companions: When the rubric part calls for one, also write `rubric-{slug}.md` beside the template. Nothing else goes beside it. -->

<!-- done when: The template lists with no `order_problems` (`uv run "{project-root}/_bmad/scripts/list_templates.py" "<its folder>" --template <id> --resolve`), every heading has a comment saying what goes in, and a coach reading it alone would ask what an expert in the document asks. -->

<!-- next: Offer to try it: a run of the new template on a real case, then a change to the template from what the run showed. When an agent should offer it, name the agent in `agents:` and say the agent's owner wires it in. -->

# {title}

## Identity
<!-- The frontmatter that names the template:
  - `template`: kebab-case id; `version: 1.0.0`.
  - `label`: optional human display name for menus and help when title-casing the id is awkward.
  - `description`: one quoted line under ~80 characters for help listings.
  - `not_for`: quoted line naming what it is not for and the template to use instead.
  - `agents`: skills that offer it, when any; `output`: only when documents always land in one place.
  - `guidance`: optional relative path to shared family rules; `rubric`: optional relative path or `rubric-general`.
  - `companions`: optional one-line list of extra files beside `{doc}`; `forbid_id_prefixes`: optional list of disallowed id prefixes; `lint`: optional relative script path or command hook.
  Use the agreed details. Confirm an undecided id or description with the user when available. -->

## Purpose and reader
<!-- The `purpose` comment: the job or decision the document serves, and the reader who acts on it without the conversation. Separate outputs when readers need materially different things. Done when one sentence says what the reader can do with it. -->

## Inputs
<!-- The `inputs` comment: what the coach must ask, records to check before reconstructing from memory, and facts only the user knows. Use supplied evidence first. Ask only for missing inputs that change the work.
Then the `opening` comment: how an expert opens the conversation — routing questions that steer the session, records to request first, brain-dump cues, or a cold start. Omit `opening` when the activity needs no special introduction. -->

## Sections
<!-- The document's `##` headings, in reader order, each with one coaching comment:
  - What goes in, when to press or ease off, and any `diagram:` kind or allowed-value list (`The user must pick...` or a source file).
  - Prefix optional or conditional comments with `optional.` or `include when: <condition>.`, and assembled summary/glossary sections with `built:` (assemble them after the source material is settled, wherever they appear in the document).
  - Identify headings and fields a downstream reader parses literally. Leave other display text open to localization.
  - Set `facilitation_order` in frontmatter using lowercased hyphenated heading ids (punctuation dropped), and `order: fixed` when sequence matters. State prerequisites beside the step that needs them.
  - Give long documents a bare `## Table of Contents` heading after `# {title}`, and keep any section-level stance/method instructions in that section's comment.
  Done when the user agrees each section is needed by the reader and the coaching matches an expert. -->

## Stance
<!-- The `stance` comment: how the coach behaves across the document, from where the expert says people go wrong. One to three lines. -->

## Done when
<!-- The `done when` comment: the test that ends the questioning for the whole document, written as what a reader who was not there can do. A section whose own end is not obvious gets a `Done when ...` sentence in its comment. -->

## Writing
<!-- The `writing` comment: rules specific to this document, such as shape cues, voice, required terms, and what never belongs. Leave out what any good document does. -->

## Rubric
<!-- optional. The shipped `rubric-general` fits most documents; add a `rubric-{slug}.md` beside the template only when quality turns on domain checks it misses.
Write 3 to 5 numbered dimensions rated strong, adequate, thin, or broken against purpose and stakes, followed by "Then check the template's `Done when` lines." Ask for a brief verdict and actionable findings in the response. Name the file in `rubric:`. -->

## Companions
<!-- optional. Frontmatter `companions: [...]` declares expected sibling files tracked at Resume, Progress, and Finalize; add a `companions` comment explaining when each file is written and what it holds. -->

## View
<!-- optional. Offer a self-contained HTML view when useful. Honor the user's limits, view settings, `{design_system}` and `{workflow.style}`. Omit `layout` unless this document type has a structural or reading-flow invariant (such as ordered standalone parts, a slide deck, or a one-page grid); when adding one, state the reading-flow goal rather than dictating visual widgets or colors. Set `view: always` when the projection is the primary deliverable. -->

## Next
<!-- optional. The `next` comment: a useful next step to suggest when asked after the document is done. -->
