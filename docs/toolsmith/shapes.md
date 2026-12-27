---
title: 'Shapes of a Skill'
description: 'The shapes Smithy builds: a plain skill, an agent with capabilities, a memory agent, a document template, and advanced rendered skills or agents.'
sidebar:
  order: 6
---

A shape is how a skill is structured on disk. Smithy chooses the shape during discovery from your goal, user, and output, and explains his choice in one line of the execution plan. You do not need to choose a shape ahead of time; if you name one up front, he weighs it and tells you if the requirements point somewhere simpler.

| Shape | What you get | Your need lands here when |
| --- | --- | --- |
| Plain skill | A `SKILL.md` with optional references, inline shell commands, or earned scripts | You want an agent to do one repeatable job well on request |
| Agent with capabilities | A named stance with conversation, routes or a menu | You want consistent judgment or voice. The delegated skill controls its own evidence, approvals and output. |
| Memory agent | An agent with a persistent memory folder that carries context across sessions | The agent needs accumulated history over weeks, shaped per owner |
| Document template | A template run by `bmad-facilitate`, standalone or carried by an agent | A person talks through a topic and produces a structured document |
| Rendered skill or agent *(advanced)* | Template-compiled workflow files rendered from team config before each run | A maintainer explicitly needs render-time block replacement inside steps |

Registration with BMad is a separate choice: any shape can register as a single-skill module, join a multi-skill module, or remain a plain unregistered skill. See [Modules and Registration](modules.md).

## Plain Skill

Most needs land here, including multi-step workflows. A plain skill can hold:

| File | Holds |
| --- | --- |
| `SKILL.md` | Frontmatter with `name` and `description`, followed by instructions |
| `references/<topic>.md` | Branch-specific instructions loaded only when that path runs |
| `scripts/<name>.py` | Bundled Python scripts only where exact machine contracts, scale, or repeated non-trivial code beat direct reads and shell tools, paired with tests |
| `assets/` | Starter templates and static files the skill emits |
| `customize.toml` | Settings teams can override without forking, added only when shared |
| `bmod.toml` | Module registration metadata for BMad |

Only `SKILL.md` is required. A small job stays one file, and a complex workflow stays a plain skill as long as each branch sits in its own reference file so a single run loads only what it needs. Start with goal-only prose, add an inline one-line shell command when exact flags prevent drift, and bundle a tested Python script under `scripts/` only when exact machine transforms, strict contracts, scale, or repeated non-trivial code beat direct reads and shell tools. See [Choose Between Prose, Shell Commands, and Scripts](write-a-good-skill.md#choose-between-prose-shell-commands-and-scripts).

## Agent with Capabilities

Choose an agent (`<prefix>-agent-<name>`) when a recurring judgment or voice improves the work, even for a single job. Users can describe what they need in conversation. Add a menu when it helps them discover or choose capabilities. For a task that needs no particular stance, use a plain skill.

The persona guides how the agent responds in open conversation when no specific capability runs.

### Internal and External Capabilities

A sentence can be the whole capability. For example, a release reviewer can explain which missing evidence would change a hold, using the same policy it already reads. A menu or separate file is optional.

| | Internal capability | External skill |
| --- | --- | --- |
| Lives in | The agent's own folder | Its own skill folder |
| Used by | This agent only | Any agent or skill that invokes it |
| Fits when | The job is tied closely to this agent's persona | The job stands alone, users run it directly, or several agents share it |

Keep distinct instructions in a reference when only this agent uses them. Promote a capability to a skill when another caller or owner needs it.

## Memory Agent

A memory agent stores its persona and topical memory files in a project folder and reloads them selectively each session. Build one only when the agent must accumulate knowledge across weeks of use (the test: would session thirty behave meaningfully differently from session one?). See [Agents with Memory](agents-with-memory.md).

## Document Template

When a user talks through a topic and ends with a structured document (such as an appraisal report, architecture decision record, or patient intake), Smithy builds a document template for `bmad-facilitate` rather than coding a hand-rolled interview workflow. That gives you guided questioning, review, cross-session resume, and team customization automatically. Smithy proposes the smallest fit: a standalone template, an agent carrying a set of templates when domain persona matters across documents, or a custom skill only when template coaching cannot do the job. See [Write a Facilitation Template](../customize/write-a-document-template.md).

Pass the conversation language and document language to the facilitator, including any one-time request. Test a correction after resuming in a different chat language. Check the reply, saved prose and any fields read by scripts separately.

## Rendered Skills and Agents (Advanced)

For complex shared workflows maintained by a module author (such as `bmad-agent-dev` or `bmad-agent-po`), a rendered skill or rendered agent keeps its instructions as Jinja templates compiled against the team's resolved configuration before each run. That lets teams select fixed routes or swap entire instruction blocks at declared extension points without forking. A standard plain skill or agent with `customize.toml` achieves nearly the same flexibility with far less machinery, so Smithy only builds the rendered shape when you specifically ask for it, and memory agents are never rendered.

## Changing Shape Later

A skill can change shape through [edit mode](modes.md#edit) as its scope grows. Adding a menu to a plain skill or adding persistent memory to an agent counts as a shape change, so Smithy confirms it with you before modifying the structure.
