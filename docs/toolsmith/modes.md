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
| [Eval](bmad-eval.md) | `EVAL` | A test design, run, comparison or independent review | "Send in the ghosts", "check my suite" |
| [Optimize](bmad-optimize.md) | `OPTIMIZE` | Measured experiments on copies and a recommendation | "Find the shortest version that works" |

To start something new instead of modifying an existing skill, Smithy also supports `BUILD` (for a new skill, agent, module, or document template), `SCAFFOLD` (for boilerplate files you write yourself), and `LOGS` (to propose skills from past chat logs); see [Ways to Build a Skill](approaches.md). Use `EVAL` for [Ghost Evals, Single Evals and trigger tests](bmad-eval.md).

Edit, convert, package and migrate finish with validation and handoff guidance. Review and validate are read-only. Cut checks that the shorter version keeps the agreed rules and leaves the final commit to you.

## Edit

Smithy keeps a narrow fix local. For a new capability or a redesign he checks existing work, researches the missing expertise and tries the changed behavior in a fresh session.

```text
Add a step to my release-notes skill that links each entry to its pull request.
```

When an edit touches the description or adds a capability, Smithy checks for existing trigger tests. Ask for new matches, near misses and a run in the same request. To rethink a skill from scratch, ask for a new build using the old skill as input.

## Convert

Point Smithy at a skill, rule, command or prompt. For a faithful conversion he reads the complete source and traces a request through to the output. If you ask for improvements too, he researches alternatives and distinguishes new behavior from what the original already did.

```text
Convert my Cursor rule at .cursor/rules/review.mdc.
```

By default you get a new skill beside the source (leaving the original untouched so you can keep running it or compare old versus new at hand-off) plus a list of anything that did not carry over. For an in-place conversion, approve the plan first. Smithy checks the staged files and runs only trusted tests in an environment isolated from live project data and credentials. Missing required checks block replacement. Smithy then replays a success and a failure against both versions. If a check fails or a replay is unavailable or regresses, the original stays in place. Otherwise you can review the diff and approve the switch while keeping a backup. Smithy checks the delivered files against the tested copy and reuses matching evidence. Converted skills typically gain a reliable trigger description, portable paths, project config reads, and module registration.

## Review

Every depth traces at least one claim to its actual data source and output. A high review also examines applicable installation, override and update interactions. Smithy writes only the report. Rendering and any execution of trusted target scripts or tests take place in disposable copies outside the project to keep generated files and caches out of the source tree.

Review reads a single skill, a whole module folder, or a skill diff and reports verified findings without changing any files. For deleted skills, Smithy examines the base revision and checks current callers and registration. For modules, Smithy starts at each member skill and checks the record separately, including help routing, the agent roster and document templates.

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
| Craft | `medium`, `high` | Whether guidance improves decisions, whether constraints exclude better solutions, script necessity and trigger accuracy |
| Structure | `medium`, `high` | Progressive disclosure, access to required instructions, `bmad-facilitate` delegation, rendered selector variants, BMad manifest, help, customization wiring, and memory-agent invariants |
| Scripts & Tests | `high` *(when scripts or tests exist)* | What each operation guarantees, existing alternatives, consequential failures, isolation and useful regression checks |
| Ecosystem & Evals | `high` *(when docs, siblings, or evals exist)* | Untouched stale docs or module help pages, sibling trigger collisions, core-vs-module boundary leaks, and eval rubrics testing rituals instead of outcomes |

A clean review can have no findings. Smithy verifies each candidate, assigns severity and reports **Decision Needed**, **Fix** and **Measure** with a **Rejected** appendix. If removing a component would resolve several problems, Smithy presents that choice before the repairs needed to retain it. Current risks remain visible until resolved.

## Cut

Use Edit to reconsider the design. Cut shortens prose while protecting decisions, intentional voice and examples that teach a difficult boundary. Compare a routine request and an exception before and after. If the shorter version changes a decision, restore the missing instruction.

```text
Cut this skill down. Keep the safety section word for word.
```

The trigger description, an agent's persona, and any passage you mark as protected stay verbatim. When a skill has been underperforming in real runs, Smithy also asks briefly what broke so the rewrite preserves the rules that address it. A checker compares each shortened file against the original, and Smithy restores anything whose removal would change what the model does. Nothing is committed automatically: you receive a table of tokens saved per file, inspect the diff, optionally run a BMad Eval comparison of the `<before>` copy against the rewritten skill, and commit what you accept.

## Package

Package wraps skills you already have into a BMad module so `bmad` can set them up, recommend them in help, and check them for updates.

```text
Package skills/acme-* as a module.
```

Smithy presents one plan covering the module code, prefix, setup questions, and files, and waits for your approval. One skill becomes a single-skill module, while several become a multi-skill module. Because adding a prefix renames a skill and changes how it is invoked, Smithy asks before renaming anything. See [Modules and Registration](modules.md).

## Validate

Validate reports anything that would stop a skill or module from installing, loading, or firing, without editing any files. Point Smithy at a skill, a module, or a whole repository. Descriptions that begin with `Deprecated` and skills with `disable-model-invocation: true` can omit the trigger phrase.

```text
Validate skills/acme-release-notes.
```

Smithy reports what was checked and what remains untested. Draft validation permits marked placeholders. Source validation checks structure, references, manifests and customization. For third-party sources, use `--outside-bmad` to catch reserved names, even if a skill already starts with `bmad-`. For an installed catalog use `check_skill.py <flat-root> --installed`. If the validator rejects `--installed`, update BMad core alongside Toolsmith and retry. Run trusted tests in a disposable copy. Verify setup and actual invocation separately. An old-format module points to [migrate](migrate-an-old-module.md).
