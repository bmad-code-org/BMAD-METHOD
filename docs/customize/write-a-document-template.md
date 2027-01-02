---
title: 'Write a Facilitation Template'
description: Teach the BMad Facilitation Engine a new coaching capability or deliverable format, extend a shipped template, and configure voice, visuals, and HTML views.
sidebar:
  order: 7
---

A facilitation template teaches BMad how to help someone through a recurring situation. You can turn a practitioner's judgment into a rehearsal, interview, workshop or guided document. A short conversation that helps someone change their mind can be the whole experience.

## Add a template to the library

For a reusable document outline, ask `bmad-facilitate` to guide you with `document-template`. Describe what the reader needs to learn.

```text
Help me create a template for a short event report in Markdown.
Before suggesting a different time, ask how many people knew about
the event and how many confirmed they would come.
```

Ask to try it before publishing. For a project template, the facilitator can save the new file in `_bmad/custom/facilitate-templates/` when authorized. If you pause, ask to save `template-<id>.draft.md` outside the library. Discovery skips `.draft.md` files. Name your draft to resume it. Unfinished work records the next authoring decision separately from the sections a future participant will see.

For an existing experience, ask `bmad-customize` to [extend or replace it](#extend-a-template) or register another library. To run one, ask the facilitator or its offering agent. See [How Facilitation Templates Work](./how-document-templates-work.md).

## Write the template file

For a chat exercise, write the coaching directly in Markdown. Save this example as `template-explore-turnout.md` and ask the facilitator to try that exact file. Only the two frontmatter fields and the coaching are needed.

```markdown
---
template: explore-turnout
description: Find out what kept people away before rescheduling an event.
---

Start with the last event. If the organizer blames timing, find out
how they know people heard about it. If invitations went unread,
explore how news travels. When people confirmed and stayed home,
find out what changed after they replied.

Stop when the organizer knows which belief to test next.
```

### Check when the agent should use it

Try two requests against the short listing. “Nobody came. Should we reschedule?” fits the turnout exercise. “We picked Thursday. Can you word the announcement?” deserves a direct answer. If the agent might confuse them, add `not_for: Announcing a date already chosen.` to the frontmatter.

An explicit request for a particular template still takes priority. When someone asks for guidance without naming one, the agent judges fit before opening the instructions.

### Draw out professional judgment

Recall a real exchange. What was the participant trying to do? What technique helped? Identify the signal that made you intervene and describe your next move. Change one fact and see how the intervention should adapt. Explain what counts as enough and how a beginner might need more help than a peer. Use these considerations when they matter. They need no prescribed headings.

For a longer template, use `## Facilitation` for activities, `## Success` for the change the person should notice and `## Completion` for special stopping conditions. Name prerequisites beside the move that depends on them. Use `## Stance` to shape the caller's approach or `## Character` to take on an identity for the whole experience. A local role can end at a cue such as “cut.”

### Reuse an exercise

Put a technique in a separate file when it helps several experiences. Save this as `exercises/change-one-fact.md` beside the template in its own subfolder.

```markdown
Keep the goal fixed. Change one observation that might alter the
decision and invite a response. Return to the original case with
the distinction you found. Keep the imagined event hypothetical.
```

Link the file in the instruction where it earns its place. A second template can link the same file. The exercise needs no listing or extra skill. During review, check the linked exercise in place and leave it unchanged.

```markdown
If the organizer is sure a new time will fix attendance,
[change one fact](exercises/change-one-fact.md) about who saw
the invitation. Return to the explanation they want to test.
```

### Keep an output optional

For a committee note on request, add `capture: none` to the frontmatter and the following section to the body. Without a capture setting, a request to work on the note starts a local draft. Exploring the topic or previewing an example stays in chat. Explicit recording limits always take precedence.

```markdown
## Output

Write a short committee note. Separate observations from the
organizer's explanation. Name the next check.

### Ready when

The committee knows what evidence could change the proposed date.
```

For an existing outline, check the [upgrade rules](./how-document-templates-work.md#upgrade-an-existing-project) before changing the file. Legacy document extensions can set steering fields directly. A tool instruction in a library list should name the tool explicitly, for example `Search team:catalog for templates`. Use a path for a local library.

## Choose properties

| Field | What it holds |
| --- | --- |
| `template` | Kebab-case id used to name the run folder and match updates back to the template. |
| `version` | Optional template version copied into generated documents so later updates know if the template changed. |
| `description` | Name the situation and the result the participant wants in one line. Quote it if it contains a colon. |
| `not_for` | Name a similar request that deserves different help, including a direct answer. Omit when there is no realistic confusion. |
| `mode` | Optional starting mode: `freeform` (default), `step-by-step`, or `fast`. A team or user `mode` setting overrides it. |
| `order` | Optional. Set `fixed` when section order matters as much as the result; freeform then runs step-by-step, and fast preserves order. |
| `facilitation_order` | Optional explicit ordering of top-level section IDs. Include all sections except the table of contents. Use plain language for local prerequisites. |
| `guidance` | Optional path relative to the template pointing to shared family rules (such as `guidance-method.md` in Method or `guidance-planning.md` in Founder). |
| `agents` | Optional list of agent skill names that offer this template (such as `[bmad-agent-pm]`). Any agent the user asks directly can still run it. |
| `rubric` | Optional path to a review rubric relative to the template. Omit for general review. |
| `methods` | Optional path to a CSV method catalog relative to the template supplying structured coaching questions. |
| `companions` | Optional list of sibling filenames expected beside the main document (for example, `[DESIGN.md, EXPERIENCE.md]`), tracked across Resume, Progress, Review, and Finalize. |
| `forbid_id_prefixes` | Optional list of disallowed id prefixes (for example, `[FR]`) checked during Finalize. |
| `lint` | Optional custom script or command supporting `{doc}`, `{run}` and `{project-root}`. Run it on the selected files during review and again after relevant edits. |
| `capture` | Choose an unrecorded experience (`none`), a reply (`chat`) or a local working draft for document work (`artifact`, which needs a definition). |
| `output` | Destination folder or filename. Supports `{project-root}`, `{output_folder}`, `{active_initiative}`, `{id}` and `{slug}`. |
| `outputs` | Ordered deliverables with relative paths, optional definitions and optional conditions for companions. |
| `style` | Optional visual style guidance for this template's HTML artifact: a CSS file, design-system doc, starter HTML file, reference screenshot path, or verbal aesthetic preference relative to the template. |
| `layout` | Optional layout guide or reference file for the HTML artifact. Guides appearance and emphasis, never whether HTML is generated. |
| `view` | Optional HTML view setting of `offer` (default), `always` or `never`. [Markdown only](../reference/configuration.md#markdown-only) skips offers and automatic views. |

Managed Markdown can carry template identity, version, sources, status and the selected file list in `artifacts`. Keep native formats free of Markdown frontmatter.

A method catalog can use these columns with `|` between questions.

```csv
category,name,key_questions
release,Rollback,"How is this change undone?|Who can run the rollback?"
```

### Replace a Shipped Template

`bmad-facilitate` searches `_bmad/custom/facilitate-templates/` and configured libraries before installed modules, and the first match for an id wins. To replace a shipped template outright, copy it (plus any rubric or catalog it references) from the module's `doc-templates/` folder into `_bmad/custom/facilitate-templates/`, keep the same `template:` id, and edit the copy.

## Use More Than One Library

`template_libraries` lists template sources in search order, defaulting to `{project-root}/_bmad/custom/facilitate-templates`. Ask `bmad-customize` to append extra sources (or add them to `_bmad/custom/bmad-facilitate.toml`):

```toml
# _bmad/custom/bmad-facilitate.toml

[workflow]
template_libraries = ["https://github.com/fernhollow/doc-templates@v1.2.0"]
```

| Source type | Example |
| --- | --- |
| Local folder or single `.md` file | `{project-root}/docs/templates` or `~/templates` |
| GitHub repository, folder, or file (via `gh`) | `https://github.com/fernhollow/doc-templates/tree/v1.2.0/planning` |
| Direct URL to one `.md` file | `https://example.com/templates/runbook.md` |
| Plain sentence naming an MCP tool | `Search corp:confluence_search in the DOCS space for templates` |

Private libraries that teammates cannot access belong in `bmad-facilitate.user.toml`. If your template library is unavailable, selection by ID pauses. Restore access or choose another source explicitly.

:::caution[Trust Only Sources You Control]
A template directs the agent during facilitation, so point `template_libraries` only at sources your organization controls. Pin remote GitHub references to a commit SHA or immutable tag with `@ref` when reproducibility matters.
:::

### Ship Templates in a Module

Modules ship templates inside a `doc-templates/` folder beside their `bmod.toml` along with any companion rubrics or catalogs. Installed module templates appear automatically with no extra configuration and update alongside the module (as in `bmod-method`, `bmad-founder-agent-advisor`, and `bmad-creative-agent-director`). Prefer adding new ids or `extends:` files inside shared modules, reserving full replacements for project-level `_bmad/custom/facilitate-templates/`.

## Use a format you already have

Use the original heading text when extending a section, even when your conversation uses another language. For example, an extension of `## Risks` must still say `## Risks`. The reader can see “Riscos” in a Portuguese plan. Identify any headings that scripts require literally. Keep section IDs, keys and output paths stable.

Provide an exact file for a one-time session. For a reusable experience, explain what to elicit and put the reader's outline in a fenced block under `## Output`. This keeps the order of the conversation independent from the order of the result.

````markdown
---
template: design-note
description: Decide how to change a system and record the reasoning.
---

Agree on the constraint first. Ask for the strongest reason to leave
the system alone. If the proposed fix would leave that constraint
untouched, reconsider the change.

## Output

Write for the person implementing the decision. Lead with the proposal.

```markdown
# Design note

## Proposal

## Constraint and evidence

## Rollout
<!-- Include who can stop the rollout and why. -->
```

### Ready when

A colleague can explain why the change is worth making and when to stop.
````

Use a block comment for a local writing cue. Keep coaching and the decision to proceed in the main prose. Set `order: fixed` when the sequence itself matters. Use `mode: fast` to focus the conversation while preserving prerequisites. Asking to work on a document leaves you in control of its decisions unless you [delegate them](./how-document-templates-work.md#choose-who-decides).

## Extend a Template

An extension adds to a template while keeping future updates to the original. Save a Markdown file with `extends: <id>` under `_bmad/custom/facilitate-templates/` or ask `bmad-customize` to write it. Selecting a template by ID applies matching extensions. Naming an exact file or URL skips them unless you ask for them.

```markdown
---
extends: proposal
---

## Approval Track
<!-- After Budget. The user must pick exactly one of: fast-track, standard, regulated. -->

## Review Comments
<!-- Last. Keep the line below as it is; reviewers fill this in later. -->

_Reviewer comments go here._
```

| In an extension | Effect |
| --- | --- |
| A `##` section | Adds a section or appends to the matching heading. Use a comment to describe placement in a document. |
| `facilitation_order` | Reorders discussion. Include every section ID. Only [legacy document extensions](./how-document-templates-work.md#upgrade-an-existing-project) without `override` can remove base sections by omission. Use a full copy for new removals. |
| A new frontmatter key | Adds a setting. Resolve file references relative to the extension that supplies them. |
| `override` | Replaces each named property or heading. Supply the complete replacement, including every file if you replace `outputs`. |

For example, if the original workshop defines both `## Stance` and `guidance`, this extension replaces both while keeping the rest of the workshop.

```markdown
---
extends: decision-workshop
override: [Stance, guidance]
guidance: team-guide.md
---

## Stance

Be a budget coach. Ask which other commitment would lose funding.
```

Both targets must already exist. If the workshop has no guidance yet, use `override: [Stance]` and keep `guidance: team-guide.md` to add it. Keep `team-guide.md` beside the extension. Missing required guidance stops the workshop. Link an optional exercise in the prose where people might need it instead.

To keep a normally saved experience in reserve, add `capture: none` to an extension. Use `override: [capture]` only if the base already declares that property.

The resolver applies extensions from lower to higher priority, in filename order within a folder. Two files in one library cannot both replace the same target. Put rules for every template in the facilitator's workflow settings.

To check a selection without saving a document, run this command from the project root. Substitute your active skills folder and repeat `--root` if you have several, project first.

```bash
uv run _bmad/scripts/list_templates.py --project-root . --root .agents/skills --template prd --resolve
```

Read `resolved.markdown` for the combined instructions, `resolved.guidance` for required reading and `resolved.links` for optional resources. The selected template's `origins` identify where changes came from. To inspect a particular file, replace `--template prd` with `--exact path/to/template.md`. Add `--with-extensions` to keep that base and include the team's extensions.

## Visuals and Voice Guide Settings

`bmad-facilitate` exposes two workflow-level content controls through `bmad-customize` (stored in `_bmad/custom/bmad-facilitate.toml` or `.user.toml`):

- `visuals` holds one instruction governing how aggressively documents use tables, Mermaid diagrams, inline SVGs, and generated images. By default, `bmad-facilitate` creates a visual whenever a diagram communicates faster than prose. Replace `visuals` (for example, `"Tables and Mermaid diagrams only. No image files."`) to restrict output forms; template-specific `diagram:` and `writing` comments still win on their own sections.
- `voice_guide` holds an optional path to a personal writing or speaking voice guide (such as `{project-root}/creative/voice-bible.md` or another explicit path), normally set in `_bmad/custom/bmad-facilitate.user.toml`. When set, first-person author-voiced documents across modules follow your voice rather than a neutral register (Creative module runs also support `modules.creative.voice_guide`).

## Define one or more deliverables

For a single record, describe its audience, structure and voice under `## Output`. Use `### Ready when` to explain what the reader must be able to do. A conversation without an output definition can stand alone. Set `capture: none` to keep an output available on request.

For several files, use a list like this in the template frontmatter.

```yaml
outputs:
  - path: contract.md
    definition: outputs/contract.md
  - path: event.schema.json
    definition: outputs/schema.md
  - path: rollout.md
    definition: outputs/rollout.md
    when: An existing reader must change to handle the new event.
```

Each `path` starts in the destination folder. Each `definition` points to writing instructions beside the template or extension that declares it. You can also put the requirements in the template itself. Use distinct paths. The first file is the primary agreement and always applies.

The contract and schema travel together. If every existing reader can handle the new event, the team needs only those two files. If a reader would break, the rollout becomes required. If nobody knows yet, the facilitator keeps that question open. The team can keep a draft until the uncertainty is resolved.

Keep the contract readable without the conversation. State which choices the team made, what evidence changed the decision and what would reopen it. Test the same examples against the schema. Keep JSON valid for its consumer.

### Control Self-Contained HTML Views

The facilitator can invoke `bmad-artifact` to make a self-contained HTML snapshot from the saved material. It embeds CSS, JavaScript and images so the file works offline. Links open only when the reader follows them.

Validation flags a missing required deliverable, such as a slide deck. Editing the source leaves earlier snapshots untouched. Ask for a new view for a different audience or name a specific snapshot to revise.

By default, the facilitator suggests a specific view when it would help the audience and explains why. It creates the view only when requested or accepted. For example, it could offer a timeline that lets reviewers see what happens when a cancellation and a retry overlap.

Choose `always` when the visual format is part of the requested result, such as a slide deck. A speaker script can stand alone, so a teleprompter is an optional view. Choose `never` to skip offers and generation.

| Control | Where to set it | What it does |
| --- | --- | --- |
| **Project brand or design system** (`modules.core-tools.design_system`) | `bmad setup` | Applies your organization's shared design system, palette, and typography across HTML outputs project-wide (a template's own domain-specific `layout` can still override it, such as for a fictional character sheet). |
| **Global or template `style` and `layout`** | `bmad-customize` on `bmad-facilitate` (`style`) or template frontmatter / `layout` comment | Accepts a CSS file, a design-system doc, a starter HTML file, a reference screenshot path, or a verbal aesthetic preference. The renderer treats references as visual inspiration or fixed brand elements (masthead, palette, footer) while composing creatively around the document's content. |
| **HTML view (`view`)** | Template frontmatter | Omit the field for `offer`. A facilitator preference can override the template. [Markdown only](../reference/configuration.md#markdown-only) suppresses both offers and automatic views. |

For example, adding a `layout` comment above the first heading shapes how a template renders:

```markdown
<!-- layout: The sheet is the deliverable. Keep to one printable page, give key stats visual callouts, and let this character's world set the palette and typography. -->
```

The facilitator checks that the view preserves the decisions, metrics, qualifications and commitments its reader needs. Internal review notes stay out of the presentation.

:::tip[Templates Bundled with an Agent]
An agent inside a module automatically offers templates in its module's `doc-templates/` folder that list the agent in `agents`. A standalone agent outside a module ships templates in its `assets/` folder and passes that folder to `bmad-facilitate` as a template library; `template_libraries` is only for templates kept elsewhere. Because project and configured libraries are searched first, your local overrides still take priority.
:::

Choose relative file paths that stay distinct when case is ignored. Keep files separate from directory names. The template resolver reserves `.bmad-save.lock`.

## Verify Your Template

Try the same situation twice. A notice buried in a newsletter and twenty confirmed guests stranded by a canceled bus should lead to different questions. Correct the organizer's initial account and check whether the next move changes. Try an unfamiliar case too.

Ask the facilitator to resolve the new ID and check each resource beside its declaring file. Ask the intended agent to list its offerings and try the experience by name. Check both “that was enough” and “can you write that up?” before distributing it. Add a version for publication. Keep sample conversations and private case details outside the template.
