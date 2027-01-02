---
title: 'How Facilitation Templates Work'
description: Learn how a template guides your coach in BMad and how to choose or customize one for your goal.
sidebar:
  order: 5
---

`bmad-facilitate` coaches you toward what you want to accomplish. A template guides the coach on what to listen for, how to help when you get stuck and how to tell whether the experience has served its purpose.

BMad's specialist agents ([Mary](../agents/mary-analyst.md), [John](../agents/john-pm.md), [Sally](../agents/sally-ux-designer.md), [Winston](../agents/winston-architect.md), [Nadia](../founder/founder.md), and [Clio](../creative/creative.md)) use the same facilitator with their own Markdown templates.

:::note[Which Template Guide Should You Read?]
This page explains how the facilitation engine and templates fit together. For a hands-on walkthrough tailoring John's PRD coaching for a team, follow [Customize Facilitation for Your Team](./customize-a-document-for-your-team.md). When you are ready to author or hand-edit a template file, see [Write a Facilitation Template](./write-a-document-template.md). To browse every shipped template, see [Facilitation Templates](../reference/document-templates.md).
:::

## Start with the conversation

Start with what you need. Ask for a recommendation, talk through a problem or hand over a decision. If no template fits, the agent keeps helping in the same conversation. After an exercise your coach remembers your corrections and respects your limits on saving for the rest of the conversation. It gives no permission to start another task.

You can choose separate [conversation and document languages](../reference/configuration.md#conversation-and-document-languages). For example, ask John to discuss a pilot in Portuguese and write the plan in English. The facilitator asks questions, presents choices and reports progress in Portuguese. Even a preview in chat shows the plan in English. The first saved draft, revisions, companion files and HTML view follow that choice.

When you resume in a new session, BMad checks your current preferences. Existing files keep their language unless you ask for translation. You can request a French copy of the plan and continue discussing it in Portuguese. The request leaves your saved preferences alone.

The template and its guidance shape the opening. A rehearsal can begin with a skeptical colleague’s first question. A Method planning session can invite rough notes, while a contracted specification starts with the governing documents. In every case, the facilitator uses what you’ve already supplied wherever it applies, even in step-by-step mode. You can jump ahead and return to open decisions later.

You can use the facilitator without choosing a template. Try “bmad-facilitate, our support team replies faster now, but customers still sound frustrated. Help me figure out what we missed. Just talk, no notes.”

The facilitator might ask what happened the last time someone had to contact support twice. If you say customers keep explaining the same problem to different people, it can help you test whether transfers are the problem. Questions about how to change transfers can wait until you know whether they cause the repetition. Ask what it recommends and it should give you a reasoned view. You can challenge that view, change direction or stop.

After a short exercise, the agent returns to its usual voice. “What should I say to the team?” can get a direct answer. “Play the team lead so I can practice” can start a new rehearsal using what you learned. Your recording limits still apply. Delegating one decision leaves the next one with you.

## Choose who decides

Suppose customers keep repeating the same problem every time support transfers a call. Keep the evidence the same and change what you ask the facilitator to do.

| Your request | What you get |
| --- | --- |
| “Prepare me to lead a discussion about handoffs.” | A way to test what information gets lost. The team still needs to have the discussion. |
| “Draft a new handoff process here for us to review.” | A proposal in chat. The team can challenge it before adopting it. |
| “Choose one change for our next shift. I'll decide how we measure it.” | A decision and its rationale. You retain the measure. |
| “Choose the change and the measure. Finish the plan independently and save it in trial.md.” | A checked file if the evidence supports it. The facilitator identifies its own choices and leaves the file local. |

Ask for a recommendation when you want advice and intend to choose yourself. You can take back a delegated decision, correct a premise or stop at any time.

### Run without a participant

Use `headless` for a caller that needs one raw JSON object without Markdown fences or follow-up questions. Say which decisions the facilitator can make. It can prepare an interview independently. It cannot supply a customer's actual testimony.

Explanations and findings use the conversation language. A draft returned inside `result` uses the document language. JSON keys and status values stay the same.

The response separates `status` for the request from `artifact_status` for files saved or finalized in this run. A useful draft can fulfill a draft request (`complete`, `draft`). If a required approval is missing and you authorized a fallback draft, the same file can be a partial result (`partial`, `draft`). Without usable work the request is `blocked`. A read-only check can succeed while reporting defects (`complete`, `none`).

When a JSON draft passes final review and you authorize finalization, `artifact_status` becomes `final` even if the contents stay identical. A pending delivery can still leave the request `partial`.

## Choose what to keep

Tell the facilitator what the reader needs to do. A handoff for the next shift might need just the change, who owns it and when to escalate. A training guide for a new colleague might also need worked examples. The facilitator keeps required content and chooses optional sections to fit that purpose, even in a draft.

You can leave the conversation there, ask for feedback in chat or say “Save just the decision and the question we still need to answer in follow-up.md.” The facilitator carries forward what you agreed. Your host controls chat history.

A template can guide a whole experience in a paragraph. For example, save this as `practice.md` and ask “bmad-facilitate, use practice.md. I need to explain a missed deadline.”

```markdown
---
template: practice
description: Rehearse a difficult reply and hear how it lands.
capture: chat
---

Play the person waiting for an answer. Say what the delay cost you and
give me time to reply. React to my words. When I say “cut”, return as
my coach and tell me which line changed the conversation.
```

New templates without output definitions default to conversation. Use `capture: chat` for feedback here or `capture: none` to keep a possible output in reserve. A top-level `## Output` section or `outputs` list defaults to `capture: artifact`. Headings in code examples have no effect. Browsing a template alone never starts a draft.

At the end of a conversation or document, the facilitator explains the result and what any open questions affect. It uses your [Journey](../start/journeys.md) or asks BMad Help for a useful next step. You can continue here, start a fresh chat with a specialist or stop. A short exercise inside a larger task returns you to that task. Ask for just the result to skip suggestions.

## Saving, resuming and checking work

“John, let's work on a PRD” is enough to start a local working draft. When you ask to work on a document using a document-producing template, the facilitator tells you once that it will save progress and gets started without asking permission. It saves the first useful facts immediately and updates the draft as you correct them. The draft identifies assumptions and open decisions where they affect the work. Proposals stay labeled until you accept them.

If you ask to change only one fact, the facilitator leaves status, dates and other metadata untouched. It flags conflicting passages in chat.

“What goes in a PRD?” and “Show me a draft in chat only” stay in chat. So do exploratory conversations and template previews. Say “no saving” to keep the whole session in chat. Say “stop saving” partway through to preserve earlier saves and prevent further writes. If you later ask to save just one decision, only that decision goes into the file.

A checkpoint leaves the document in draft. Finalizing, overwriting existing work, publishing and running completion actions each require separate authorization. If saving fails, the facilitator reports what made it to disk, identifies what remains in chat and offers a recap. Chat-only work can disappear on restart.

For several files, the template can specify a [primary result and conditional companions](./write-a-document-template.md#define-one-or-more-deliverables). The facilitator protects each destination, including any existing draft. Resume picks up unfinished work. Update revisits the agreed changes. A filled outline alone cannot settle a decision.

Give each file one writer during a save. Independent files can share a folder. If several tools update the same file, coordinate them in the calling workflow. Before editing, the facilitator checks the primary file and affected companions together. Resolve unexpected changes first. The facilitator reads back saved results, but permission errors or interruptions can leave partial work. Check the actual files before retrying.

The default run folder already includes the template ID and slug. For example, a new brief goes in `brief-spring/brief-spring.md` under the chosen container or output folder. If you select a folder named `reports` instead, the default path is `reports/brief-spring.md`.

Explicit filenames take priority. Declared output paths go directly under the chosen run folder. A sibling in `companions` belongs beside the primary, even in a subfolder. Existing work stays in place. Approve changes to existing companions separately.

Managed Markdown carries `title`, `template`, `status` (draft or final), `updated` (YYYY-MM-DD), `sources` (a list) and any declared `template_version`. A multi-file primary lists selected relative paths in order under `artifacts`. Exact selections record `template_source` and `template_extensions`. Restore missing sources before editing. Preserve each recorded version unless you agree to migrate.

A reusable outline created with `document-template` keeps `title`, `created` and `updated` blank, `status: draft` and no `sources`, even when published. These fields belong to future documents.

A template can specify additional checks. For example, require a score from 0 to 100, a decision from an allowed list and the same decision in the summary. The facilitator checks the saved values with tools appropriate to the format. Specify a required validator in the template when your team needs one.

A finished file alone cannot establish whether an external action already happened. After an interruption, check prior confirmations. Report uncertain actions as pending and avoid repeating them.

Ask “Validate these files” or paste a document for review in chat. Both use your configured standards and return findings without writing files. The specialist handing off the request also skips startup actions and record updates that would write files. The facilitator reports any checks it had to skip. A requested final version is checked again after edits. Sending it elsewhere requires separate authorization and uses the verified saved files.

## Upgrade an existing project

Update Core and the facilitator together and run `bmad setup` to refresh shared scripts. Check that `uv run _bmad/scripts/list_templates.py --help` lists `--resolve`. An old helper only supports disk merges. An old facilitator still assumes document creation and cannot enforce chat-only templates. Keep mixed installations out of private and validation sessions. Check caller activation hooks and record updates before delegating.

Stock 7.3 outlines keep their document defaults. The resolver reports `legacy_document: true` for a blank `title`, `created` and `updated`, `status: draft`, a `# {title}` line and document sections. Explicit `capture` wins. A destination alone cannot distinguish a conversation from a document.

For other custom document outlines, add `outputs: [{path: report.md}]` with your filename to preserve the section order. If you add a populated `## Output` heading instead, include `output` in any explicit `facilitation_order`. Review extension conflicts before upgrading. Earlier document extensions can still set steering fields directly. On a recognized 7.3 outline, a team extension that supplies `facilitation_order` without `override` still removes omitted base sections. Check `removed` in the listing. New replacements using `override` must include every section when reordering. Back up approved changes outside discovery and resolve the ID again for each caller.

Keep existing documents in place. Compare their original version, companions and source before editing. Automation should read `inspected_document` for validation. Ask for a progress summary to see open decisions and missing sections. Completing an outline leaves the decision to finalize with you.

## How document templates guide the work

In an experience, `## Facilitation` guides the conversation and `## Success` describes what the person should gain. `## Output` describes a result and `### Ready when` tells the facilitator how to check it. These headings belong to the instructions. You decide the structure readers need.

Earlier document outlines can use HTML comments for local coaching. When updating one, check that the template still calls for the file you want. Ask `bmad migrate` to review them. Review and approve the proposed edits before any files change.

| Comment | What it controls |
| --- | --- |
| `purpose`, `stance` | What the document is for and how the coach behaves (for example, "a challenge, not a write-up") |
| `inputs` | Facts needed for the work. The coach uses supplied evidence and asks about consequential gaps. |
| `writing`, `done when` | Writing rules and readiness checks for the document |
| Section comments | Where the section goes, what to ask, when to push back, and whether it is required |

Readers never see the template comments. They have a conversation, and the comments shape every question and review check.

## Where Templates Come From

For a guided request, the agent looks for your situation and desired result in the short descriptions. It skips experiences whose `not_for` matches your request. A quick question can stay a conversation.

Ask for “the practice template” to use your team's version. Ask for “this exact practice.md” to use that file and its required guidance, even when another template has the same ID. A specific URL works the same way. You can ask to apply extensions to that file too.

If the facilitator can't open an exercise you chose, it tells you what failed. You can restore access, supply the file or agree to improvise. If the facilitator suggested the exercise itself, it can keep helping you directly.

Discovery skips files ending in `.draft.md`, including URLs with a query, fragment or GitHub revision suffix. Name a draft exactly to try it.

`bmad-facilitate` searches these locations in order, and for each template id the first match wins:

1. Your project's `_bmad/custom/facilitate-templates/` folder, committed so the whole team inherits it.
2. Any extra library added to `workflow.template_libraries`, such as a shared folder or GitHub repository in `bmad-facilitate.toml` (team) or a gitignored project folder in `bmad-facilitate.user.toml` (personal).
3. Any library passed by the agent you invoked.
4. The facilitator's own assets and other installed skill assets.
5. Each installed module's `doc-templates/` folder, where the shipped templates live.

To browse all configured libraries with `list_templates.py`, supply active roots alone. Passing caller paths or `--libraries-of` limits configured libraries to the facilitator and the specified skills, including any named `--agent`. A lookup instruction such as `Search Confluence for team templates` is handled separately. Prefix a folder with `./` to make it unambiguous.

`knowledge.py --search` searches locally. It reports rejected templates and skips external libraries with a warning. A remote replacement or extension can change what runs even if a local template matches.

If BMad cannot read a project, configured or caller library or identify a broken rule, it pauses selection by ID. Search still returns matching skills and topics. Restore access, fix the file or choose an exact file without extensions.

When you choose an exact file through a symlink, BMad looks for guidance beside the target on both the first run and resume. Keep local resources inside the folder containing the template or extension that declares them. This includes nested guidance and symlink targets. For an outside file or a remote guidance URL declared in a local file, approve that exact resource before reading it. With `list_templates.py`, repeat `--allow-resource <file>` for each approved file. Approve each nested remote URL separately when starting from a local file.

Use direct HTTP or HTTPS Markdown URLs without redirects. Remote guidance must stay on the same origin and, for GitHub, in the same repository and revision. A GitHub `@revision` suffix selects the revision for the template and its guidance. Each remote response and each guidance file can be up to 1 MiB. A template can load up to 16 guidance files totaling at most 4 MiB.

When previewing a merge with `list_templates.py --merge`, choose a scratch file separate from the source, extensions and linked resources. A reference link can cross sections or files. A relative path starts beside the file defining the link.

## Three Ways to Change a Document

| What you want | Approach | Do updates to the original still arrive? |
| --- | --- | --- |
| Keep the shipped document and add your rules (extra sections, required questions, HTML by default) | **Extension:** a file with `extends: prd` containing only your additions or changes | Yes |
| Rebuild the same document structure for everyone in the project | **Replacement:** a copy keeping the same id (`template: prd`) | No |
| Offer a separate document beside the original (for example, a billing PRD) | **New template:** a copy or new file with its own id (`template: prd-billing`) | No |

Start with an extension. Switch to a copy only when your changes outgrow an extension, because a copy no longer receives improvements to the original template. If you want most of the original, extend it; if one team needs a different shape altogether, create a new template and leave the original untouched for everyone else.

## What a Run Reads

Ask by name or ID to use your configured libraries and extensions. Give an exact file or URL to use that source as supplied, with its own guidance. If you want your extensions applied too, say so.

The facilitator reads essential guidance up front and opens exercises or method catalogs when they help. A conversation can use the template without writing a merged file. For a saved document, you can ask `bmad-customize` to show the merged template.

Settings that apply across every document (editorial standards, reviewers, output folder pattern, default mode, visuals and an optional personal voice guide) are configured through `bmad-customize` on `bmad-facilitate` instead of inside individual templates. Use [Markdown only](../reference/configuration.md#markdown-only) to skip HTML views. A project's shared brand or design system for HTML outputs is configured during `bmad setup`.

You do not need to memorize this layout to make a change. Tell `bmad-customize` what you want (for example, "every PRD needs a support readiness section"), and it chooses between an extension, a replacement, or a workflow setting, writes the file, and shows you the merged result.
