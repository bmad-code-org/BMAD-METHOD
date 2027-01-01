---
title: "Active work and the output folder"
when: "Start, switch or resume work, save a Journey or apply a working agreement"
tags: [output-folder, active-work, active-initiative, working-agreement, journeys]
related: [method/ticketing-setup, method/altitudes]
---

# Active work and the output folder

The configured output folder (`core.output_folder`) can be empty. Start from a supplied intent, spec, ticket or conversation. Saving or improving an idea can be enough. When taking it forward, suggest an epic for one cohesive delivery or an initiative for independently managed outcomes. Keep the link to the original and its history.

For new work recommend the smallest useful scope. A defect, bounded change or investigation can stand alone. Offer a Journey and explain the next choice, useful alternatives and consequential checkpoints. People can skip any suggestion. Leave tracking to Sofia when requested. Choosing an approach grants no permission to build, sync or publish.

## Establish work

Establish the approved item and approach together. Change the active folder only when asked. Prefer the named work to older notes or a saved default. For paused work, explain what would let it resume.

Use the named destination or a descriptive folder inside the configured output folder. Keep standalone documents in their chosen locations and existing root files in place. Follow ticket conventions for tracked work. An independent story, bug or spike can live in `backlog/`. Leave a delivery unrefined if an open decision changes its acceptance criteria.

When asked to create an empty container, use `<type>-<slug>/<type>-<slug>.md` with `type`, `title` and `parent` (parent folder name or `none`) in frontmatter. Place a top-level container in the output folder and a child in its parent’s `tickets/` folder. Offer to move dedicated seed folders inside and update their links. Leave shared inputs in place.

For a lasting folder switch invoke `bmad` with the approved folder. Verify the effective folder with `tickets.py context`. Naming a file never changes personal settings. For one board, including the backlog alone, pass its verified absolute path to `tickets.py status`. Omit the path for an overview only with an active folder or a sole top-level container.

For a named `spec-*.md`, check the adjacent result or plan reported by `context` before resuming. Keep results and requested deferrals with that work. If interrupted, report what saved and where.

## Keep the approach with the work

Use a guide to inform a recommendation. Save it with the item only after the person accepts it or asks you to choose. A request to save the work alone leaves the Journey undecided.

- For a folder, copy `knowledge.py --journey <module/slug> --source` to `journey.toml` there. Keep the source ID and history in TOML comments. Name phases with lowercase letters, digits and hyphens. Adjust the guidance to the agreement. Verify with `--journey-file "<path>"`.
- For a writable individual file or ticket, keep the ID, guidance and variations under `## Journey`. Leave read-only sources and completed tickets intact. For loose work with no durable item keep the choice in conversation. Never install a shared choice in the output root, `tickets/` or `backlog/`.
- When an idea becomes active work, keep the original. Link the plan and the idea. If the original must stay unchanged, give the new record’s path for pickup.
- Keep the current copy across updates. On a deliberate change retain prior decisions, links and reasons. A child override leaves the parent intact. Keep evidence, corrections and progress in their original records. Check the result’s identity and evidence before relying on it.
- Read citations in place. Resolve ticket sources, companions and context from the project root. Keep absolute paths and URLs. Other documents resolve companions beside the document unless marked `{project-root}/`.

## Finish a Journey

When the person confirms completion and allows saving, match the decision to an existing Journey before editing. Check the selected item first. If the target is unclear, ask which Journey they mean. Finishing a document or pausing work leaves the Journey open.

- In the work’s `journey.toml`, add one top-level line before the first phase, for example `confirmed_outcome = "Keep the existing booking service."` Verify with `--journey-file`.
- For an inline Journey, add a short completion note under `## Journey` in the document language.

Read back the change and tell the person. Leave parents, reusable guides and work status alone. When changing Journeys, keep the prior decision as history and clear the completion marker.

## One optional agreement

Read `working-agreement.toml` in the configured output folder if present. When setting up shared work, offer an agreement once. Read any existing initiative agreement before proposing changes. Honor applicable requirements. Resolve conflicts with the owner. A draft alone sets no requirements.

With recording authorized, an explicit decline needs only `status = "declined"`. Respect it on future visits. Silence records nothing. Ordinary work can proceed without an agreement. A change of pace for this conversation leaves team settings intact.
