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
| **Eval loop** | Calibrate on examples, freeze criteria, compare one change at a time and validate on unseen work. Keep easy regression checks. | Measure quality or tune triggers. |
| **From session logs** | Mines recent CLI session logs for repeated asks/corrections; proposes new skills, `bmad-customize` overrides, or `bmad-project-context` pitfalls. | Turning real session history into skills or fixes. |

## Modes for existing skills & modules

| Mode | Trigger phrases | What it does |
|---|---|---|
| **Edit** | "change", "fix", "extend" | Confirm source scope and preserve local behavior. Diff divergent helpers before replacing. For an installed override use `bmad-customize`, for a comparison use `bmad-eval`. |
| **Convert** | "convert my Cursor rule / GPT / slash command / prompt" | Reads every file of an external rule or prompt and rebuilds it into a BMad skill (dropping host-only syntax) beside source or in place, with an optional `bmad-eval` variant check at handoff. |
| **Review** | "review this skill", "is this any good", "how could it be leaner" | Supports single skills, whole modules, or skill diffs at `low` (inline two-pass), `medium` (2 fresh lenses + 3-state verification), or `high` (up to 5 adaptive fresh lenses: Cold Consumer, Craft, Structure, Scripts & Tests, Ecosystem & Evals + 3-state verification + gap sweep) with optional `review_model`; routes verified findings into `decision-needed`, `fix`, and `measure` without editing files. |
| **Cut** | "cut this skill down", "tighten this skill" | Protect rules, voice and examples that teach decisions. Check the diff with `cut_check.py` and replay a typical case and a boundary. |
| **Package** | "package these", "make this a module" | Wraps one skill as a single-skill module or groups related skills under a module record with help and roster metadata. |
| **Validate** | "validate", "check my skill" | Distinguish draft, source validity and installed discovery. Run trusted tests only on a disposable copy. |
| **Migrate** | "migrate my v6 module", "old YAML module" | Stage the conversion with a recovery copy. Verify setup and retained assets before applying the approved changes. |
