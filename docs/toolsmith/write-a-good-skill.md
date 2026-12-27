---
title: 'Write a Good Skill'
description: 'The standard Smithy writes to and reviews against: outcomes over steps, what to cut, the description as the trigger, loading only what a run needs, and when to use a script.'
sidebar:
  order: 22
---

A skill is paid for on every run, in tokens and in the model's attention. A good skill holds what the model cannot work out for itself and little else. This page explains the standard Smithy writes to and reviews against, for when you write or judge a skill yourself.

## Write the Outcome, Not the Steps

Authors tend to script the path: phases, question banks, mandatory sections. A script is one imagined good session. Real sessions differ, and a model holding a rigid script spends its effort on following the script instead of solving the user's problem.

State where the work must end, and let the model find the way. An outcome-led skill holds five things:

| Part | What it says |
| --- | --- |
| Stance | Who the model is to the user |
| Outcome | What must exist at the end |
| Consumer | Who acts on it without having been in the conversation |
| Bar | What must be true of it for them |
| Non-inferables | Persona, conventions, wiring between systems, rules with consequences |

The consumer is the most useful line, because completeness, rigor, and tone all follow from it. A PRD that a team must act on without having heard the conversation has to state its scope and name its open questions; you do not need a step that says so.

## Decide What Earns Its Place

Ask what you would build today for the same user. Keep the facts, decisions and boundaries that make the result useful. Question existing steps, files, examples and settings just as you would new ones. Check who relies on them before removing anything.

A shift lead wants the decision, owner and supporting line from one note. The agent can read it directly. If a nightly import also consumes a script’s JSON inventory of thousands of notes, keep that interface for the import. The shift lead can skip it.

For a release reviewer, try the same migration a minute before a freeze and exactly at the boundary. Then change an irrelevant detail. Good guidance changes the decision only when the evidence changes. A short example can teach that distinction better than a general instruction to be careful.

## Keep the Reason

Explain a surprising constraint once. Knowing why a rule matters helps the model handle a case you haven’t seen yet.

## Keep Chat and Document Languages Separate

People can run a skill directly. Add `--resolve-languages` to the plain skill’s existing Core config call at activation. Follow the returned guidance before speaking. Keep language policy in Core. Users running a skill without Core supply their own instructions.

Run the renderer before speaking. In the workflow use `{{ language_guidance }}` at entry. Place `{{ document_language_guidance }}` beside writing instructions and `{{ conversation_language_guidance }}` before summaries and approval options. Keep them out of saved templates and pass both choices to the next skill.

Check a translation with nested frontmatter. A title can change while its key `title` stays literal. Preserve every nested key, machine value, identifier and heading used by a reader.

## Make Instructions Easy to Follow

- Describe the result and how the consumer can verify it. Let the model adapt to what it finds.
- Number steps only when order matters. Put each exception next to the decision it changes.
- Use the team’s domain language. Name the actor and condition when a vague instruction could cause a mistake.
- Keep a small example when it teaches judgment, taste or a tricky boundary. A different solution that meets the need can be better than the example.

| Freedom | Use it when | Write |
| --- | --- | --- |
| High | Several approaches are valid | A goal in prose |
| Medium | A preferred pattern exists | A template or format |
| Low | The operation is fragile or must be consistent | An exact command or script |

## Make the Description the Trigger

The description is all the model sees when deciding whether to load a skill, and every installed description is paid for on every session. Write two parts: one concise third-person sentence summarizing what the skill does, then `Use when the user says` with the quoted phrases people type.

```yaml
description: 'Writes customer release notes from merged pull requests. Use when the user says ''write the release notes'' or ''what shipped since the last tag''.'
```

- Give each phrase its own situation; two wordings of one situation add length and no reach.
- Describe the user's problem rather than a tool's symptom.
- Add `Not for ...`, naming the sibling skill, only when a skill is stealing a neighbor's requests.
- Keep the procedure out, because a description that explains the steps lets the model skip loading the body.
- For a skill only ever called by name, write one line and set `disable-model-invocation: true` where your tool supports it.

An agent is the exception on length: its `Use when` starts with asking for it by name and then lists the phrases of every capability inside it. The validator enforces a ceiling of 1024 characters.

When a description fails, adjust its situations and boundaries rather than pasting the failed query into it. See [BMad Eval](bmad-eval.md#trigger-evals).

## Load Only What a Run Needs

The agent reads `SKILL.md` on every run. Measure what it needs to read for a particular request. Move specialized guidance into a reference the agent can open at the point of use.

[Blender Cinematographer](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/skills/blender-cinematographer/SKILL.md) gives the user one director. A conversation about a childhood memory can use the [style guide](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/skills/blender-cinematographer/references/style-and-era.md). Planning when the toy car hits a switch calls for [motion checks](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/skills/blender-cinematographer/references/motion-verification.md). The person directing the shot never has to choose which guide to open.

- Split by relevance rather than arbitrary line count, placing branch-only rules in references.
- Keep references one level deep so one reference never chains into another.
- Name a reference only at the branch where it is needed, not ahead of time.
- Make clear which instructions must be read in full and which examples are optional.
- Make each file stand alone, because the entry prompt can scroll out of context in long chats.
- Hold every file a model reads to the same leanness standard, templates included.

## Choose Between Prose, Shell Commands, and Scripts

Ask what would fail without a bundled script. For example, a model can write temporary code to group a shop’s returns by fault. The skill should explain which records count and what to redact. If a nightly job also consumes a fixed export, keep that interface and test it separately.

| Rung | Use it when | Write |
| --- | --- | --- |
| 1. Goal-only prose | The model can adapt native tools or temporary code to the input | Give the goal, constraints and domain rules |
| 2. Inline shell command | Exact flags or output shape prevent drift or wasted turns (`git diff --stat`, `gh pr view --json`, `rg`, `jq`) | Put the exact one-line shell command directly in prose, with zero script maintenance |
| 3. Bundled Python script | An exact transform, safe state change, automation contract or measured performance need that existing tools cannot reliably meet | A standalone PEP 723 script under `scripts/` paired with deterministic tests |

Never bundle thin wrappers around standard CLIs or mechanical regex parsers for work that needs judgment. When a script earns its place, keep judgment in `SKILL.md` and follow these rules:

- Python with a PEP 723 header, so `uv run` provides dependencies and the user installs nothing manually.
- Invoked as `uv run "{skill-root}/scripts/<name>.py"`, never `python`, `pip`, or a bare `scripts/x.py`.
- Supports `--help`, prints JSON on stdout when an agent reads the result, and exits non-zero with a clear reason on failure.
- Uses the Python standard library first, with no network calls unless the docstring explains why.
- Includes a `unittest` test outside the skill under `tests/` at the repository root (mirroring the skill's path under `skills/`) asserting deterministic script outputs.
- Hardcodes no model IDs, because users run skills across different models.

## Patterns Worth Using

Use what the user has already provided. Ask about gaps that change the result. A correction matters more than following a planned interview. Before adding a default or step after a retry, check whether the user lost time or the result suffered. Sometimes dropping a constraint fixes the problem.

## Test It Against the Smallest Version

When the benefit is unclear, compare the natural request, a minimal version and the current skill on the same input. Give them the same authoritative facts and permissions.

| What you see | What it means |
| --- | --- |
| The small one wins | The extra structure got in the way, so cut it |
| They tie | Check what saves repeated effort or protects a real dependency. Prefer the simpler version when those benefits survive |
| The small one is rougher but recovers in a turn or two | Decide whether saving those corrections is worth the extra guidance |
| The small one stays materially worse | The structure earned its place, for now |

Before retiring a skill, compare saved explanations, predictable handoffs and rare failure handling. Use a baseline or variant run in [BMad Eval](bmad-eval.md) and keep the same policy facts available to both versions.
