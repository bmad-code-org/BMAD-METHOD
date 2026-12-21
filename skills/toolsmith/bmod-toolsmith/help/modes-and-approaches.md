---
title: "Toolsmith Modes and Build Approaches"
when: "Smithy edit/cut/review/convert/migrate"
tags: [modes, approaches, edit, cut, review, convert, package, validate, migrate, session-logs]
related: [toolsmith/shapes, toolsmith/craft, bmad-eval/evals]
---

# Toolsmith Modes and Build Approaches

Smithy works from the brief and confirms a plan before writing. For an urgent request, go straight to the decision.

To design a new quarterly review template, start with Smithy. To add an owner section to an existing review, use `bmad-customize`. To walk through this quarter’s review, use `bmad-facilitate`. To measure whether the change helped, use `bmad-eval`.

## Build approaches (new skills)

| Approach | How it runs | Use when |
|---|---|---|
| **Lean** | Start with what is known, agree scope once and test a realistic task and boundary. Scaffolds use a separate draft check. | Build a working skill or a starter. |
| **Eval loop** | Calibrate on examples, freeze criteria, compare one change at a time and validate on unseen work. Keep cases and results outside the shipped skill. | Measure quality or tune triggers. |
| **From session logs** | Mines recent CLI session logs for repeated asks/corrections; proposes new skills, `bmad-customize` overrides, or `bmad-project-context` pitfalls. | Turning real session history into skills or fixes. |

## Modes for existing skills & modules

| Mode | Trigger phrases | What it does |
|---|---|---|
| **Edit** | "change", "fix", "extend", "improve" | Keep narrow fixes local. For optimization, reconsider the design and check consumers before proposing removal. Use `bmad-customize` for installed settings. |
| **Convert** | "convert my Cursor rule / GPT / slash command / prompt" | Build beside the source by default. Before in-place replacement, run validation and matching tests from the disposable project, replay a success and failure, show the results and get approval. Preserve the original if replay is blocked or behavior regresses. |
| **Review** | "review this skill", "is this any good", "how could it be leaner" | Review a skill, module or diff at `low` (inline), `medium` (two lenses) or `high` (up to five lenses and a gap sweep). If removal is viable, distinguish that choice from repairs needed only if retained. For deleted skills check the base revision and current callers. Write only the report. Test trusted code in a disposable copy. |
| **Cut** | "cut this skill down", "tighten this skill" | Protect rules, voice and examples that teach decisions. Check the diff with `cut_check.py` and replay a typical case and a boundary. |
| **Package** | "package these", "make this a module" | Wraps one skill as a single-skill module or groups related skills under a module record with help and roster metadata. |
| **Validate** | "validate", "check my skill" | Distinguish draft, source validity and installed discovery. Run trusted tests only on a disposable copy. |
| **Migrate** | "migrate my v6 module", "old YAML module" | Stage the conversion with a recovery copy. Verify setup and retained assets before applying the approved changes. |
