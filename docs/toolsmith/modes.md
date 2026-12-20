---
title: 'Work on an Existing Skill'
description: 'Edit, convert, review, cut, package, validate, and migrate an existing skill or module with Smithy, plus quick links to build and eval modes.'
sidebar:
  order: 5
---

Smithy (`bmad-toolsmith`) works on skills that already exist, including prompts or rules originally written for other tools. Describe what you want in plain English, or use one of the mode codes below as a shortcut.

| Mode | Code | What you get | Say |
| --- | --- | --- | --- |
| [Edit](#edit) | `EDIT` | One agreed change, with nothing else disturbed | `"Change"`, `"fix"`, `"extend"`, `"add a step to"` |
| [Convert](#convert) | `CONVERT` | A skill from another tool rebuilt as a BMad skill | `"Convert my Cursor rule"`, `"make this skill work with bmad"` |
| [Review](#review) | `REVIEW` | A report of findings, with nothing changed | `"Review this skill"`, `"is this any good"` |
| [Cut](#cut) | `CUT` | The skill's prose rewritten shorter, left uncommitted | `"Cut this skill down"`, `"make it smaller"` |
| [Package](#package) | `PACKAGE` | One skill or several wrapped as a module | `"Package these"`, `"make this a module"` |
| [Validate](#validate) | `VALIDATE` | Pass or fail on what would stop it working | `"Validate"`, `"check my skill"` |
| [Migrate](migrate-an-old-module.md) | `MIGRATE` | An old-format module converted to the current format | `"I have an old module"` |

To start something new instead of modifying an existing skill, Smithy also supports `BUILD` (for a new skill, agent, module, or document template), `SCAFFOLD` (for boilerplate files you write yourself), and `LOGS` (to propose skills from past chat logs); see [Ways to Build a Skill](approaches.md). To measure a skill with baseline, variant, customization, quality, trigger, or multi-skill `matrix` benchmarks, use `EVAL`; see [Eval Runner](bmad-eval.md).

Edit, convert, package, and migrate end with Smithy's ship checks: deterministic validation, hand-off guidance, and a one-time offer for a review (`low`, `medium`, or `high` depth) or a tailored `bmad-eval` conversation (variant comparison or targeted failure checks for edits and conversions). Routine edits run an inline craft check on touched files, conversions run a lean craft check (using at most one fresh-context reviewer for multi-file conversions), and package and migrate skip the craft check. Review and validate are read-only, and cut runs its token-and-rule verification before offering a `bmad-eval` variant comparison and leaving the final commit to you.

## Edit

Edit makes the change you ask for and leaves the rest of the skill untouched. When you are fixing an unreliable or annoying skill, Smithy captures the concrete failure first so the edit and any follow-up eval target it. He tells you what changes, what stays, and whether the trigger description changes (since that affects when the skill loads), then waits for your approval.

```text
Add a step to my release-notes skill that links each entry to its pull request.
```

When an edit touches the description or adds a capability and `triggers.json` already exists, Smithy proposes added positive and near-miss queries in chat and adds them only on approval. At hand-off, he offers a one-time `bmad-eval` variant comparison or targeted check on the motivating failure. To rethink a skill from scratch rather than adjust it, ask for a new build using the old skill as input.

## Convert

Convert turns a skill, Cursor rule, custom GPT, slash command, or prompt you keep pasting into a BMad skill. Smithy reads every file in the source skill (entry file, references, assets, scripts, and config), asks briefly what broke or disappointed you when converting an underperforming skill, preserves your domain know-how, and strips tool-specific mechanics such as `globs` or `$ARGUMENTS`. Point Smithy at the file, folder, or pasted text.

```text
Convert my Cursor rule at .cursor/rules/review.mdc.
```

By default you get a new skill beside the source (leaving the original untouched so you can keep running it or compare old versus new in a `bmad-eval` variant eval at hand-off) plus a list of anything that did not carry over. For an in-place conversion, approve the plan first. Smithy validates a copy and replays a success and a failure against both versions. If either replay is unavailable or reveals a regression, the original stays in place. Otherwise you can review the diff and approve the switch while keeping a backup. Converted skills typically gain a reliable trigger description, portable paths, project config reads, and module registration.

## Review

Every depth traces at least one claim to its actual data source and output. A high review also examines applicable installation, override and update interactions. Smithy writes only the report. Rendering and any execution of trusted target scripts or tests take place in disposable copies outside the project to keep generated files and caches out of the source tree.

Review reads a single skill, a whole module folder, or a skill diff and reports verified findings without changing any files. For modules, Smithy starts at each member skill and checks the record separately, including help routing, the agent roster and document templates.

```text
Review skills/acme-release-notes.
```

```text
Run a high review on skills/toolsmith.
```

Choose a review depth per run (`low`, `medium`, or `high`, or customize `workflow.review` and `workflow.review_model` through `bmad-customize`):

| Level | How it runs | Use when |
| --- | --- | --- |
| `low` | `prepass.py` plus a single-session inline two-pass sweep (cold read first, then canon and standards; zero subagents) | Quick sanity check while iterating or on a tiny plain skill |
| `medium` *(default)* | `prepass.py` plus two fresh parallel lenses (**Craft** and **Structure**, sharded per skill on a module), coverage gate, and 3-state live verification | Day-to-day review of any built, edited, or imported skill or module |
| `high` | `prepass.py`, selector render checks on rendered skills, up to five adaptive fresh parallel lenses, 3-state live verification, and one clean-slate gap sweep | Pre-PR or pre-release deep audit of flagship skills, agents, script-heavy skills, or full modules |

| Lens | Active on | Looks for |
| --- | --- | --- |
| Cold Consumer | `high` | First-time execution traps, unbound variables, dead ends, forced rituals, and rules fighting a capable model (with canon and pre-pass intentionally withheld) |
| Craft | `medium`, `high` | Prose leanness, bare-model cargo-culting, canon compliance (cutting slop, coined jargon, and metaphors), prose-vs-shell-vs-script discipline, and trigger accuracy |
| Structure | `medium`, `high` | Progressive disclosure, explicit full-file read cues, `bmad-facilitate` delegation, rendered selector variants, BMad manifest, help, customization wiring, and memory-agent invariants |
| Scripts & Tests | `high` *(when scripts or tests exist)* | Script correctness, edge cases, security/isolation hygiene, reinvented helpers duplicating shared utilities, and weak or tautological test assertions |
| Ecosystem & Evals | `high` *(when docs, siblings, or evals exist)* | Untouched stale docs or module help pages, sibling trigger collisions, core-vs-module boundary leaks, and eval rubrics testing rituals instead of outcomes |

Every lens emits findings with zero quota and no lens-assigned severity; Smithy independently verifies each candidate against live files (`CONFIRMED`, `PLAUSIBLE`, or `REFUTED`), grades severity independently, and routes surviving items in chat and in `{reports_folder}` into **Decision Needed**, **Fix**, and **Measure** (plus a **Rejected** appendix). Smithy can apply fixes via edit mode, apply prose cuts via cut mode, or hand `Measure` hypotheses to `bmad-eval`.

## Cut

Cut removes repetition while protecting decisions, intentional voice and examples that teach a difficult boundary. Compare a routine request and an exception before and after. If the shorter version changes a decision, restore the missing instruction.

```text
Cut this skill down. Keep the safety section word for word.
```

The trigger description, an agent's persona, and any passage you mark as protected stay verbatim. When a skill has been underperforming in real runs, Smithy also asks briefly what broke so the rewrite preserves the rules that address it. A checker compares each shortened file against the original, and Smithy restores anything whose removal would change what the model does. Nothing is committed automatically: you receive a table of tokens saved per file, inspect the diff, optionally run a `bmad-eval` variant comparison of the `<before>` copy against the rewritten skill, and commit what you accept.

## Package

Package wraps skills you already have into a BMad module so `bmad` can set them up, recommend them in help, and check them for updates.

```text
Package skills/acme-* as a module.
```

Smithy presents one plan covering the module code, prefix, setup questions, and files, and waits for your approval. One skill becomes a single-skill module, while several become a multi-skill module. Because adding a prefix renames a skill and changes how it is invoked, Smithy asks before renaming anything. See [Modules and Registration](modules.md).

## Validate

Validate reports anything that would stop a skill or module from installing, loading, or firing, without editing any files. Point Smithy at a skill, a module, or a whole repository.

```text
Validate skills/acme-release-notes.
```

Smithy reports what was checked and what remains untested. Draft validation permits marked placeholders. Source validation checks structure, references, manifests and customization. For third-party sources, use `--outside-bmad` to catch reserved names, even if a skill already starts with `bmad-`. For an installed catalog use `check_skill.py <flat-root> --installed`. If the validator rejects `--installed`, update BMad core alongside Toolsmith and retry. Run trusted tests in a disposable copy. Verify setup and actual invocation separately. An old-format module points to [migrate](migrate-an-old-module.md).
