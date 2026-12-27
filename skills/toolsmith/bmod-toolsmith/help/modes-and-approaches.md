---
title: "Toolsmith Modes and Build Approaches"
when: "Smithy edit/cut/review/convert/migrate"
tags: [modes, approaches, edit, cut, review, convert, package, validate, migrate, session-logs]
related: [toolsmith/shapes, toolsmith/craft, bmad-eval/evals, bmad-eval/ghost-evals, bmad-optimize/optimize]
---

# Toolsmith Modes and Build Approaches

Tell Smithy what you want to build or improve and who will use it. Share as much as you have in one message. An old prompt, an example you keep correcting or a sample of a great result all help. A rough idea is enough to start.

Smithy builds from your brief, reads the source of relevant skills and checks specialist guidance. He shows which ideas made it into your skill. A typical build includes a fresh trial with Eval, a fix for any observed failure and a retest. “Offer only” applies to all live trials, including installed skills and standalone templates. An explicit request takes precedence. Set `workflow.research` and `workflow.testing` through `bmad-customize` to change these defaults.

To design a new quarterly review template, start with Smithy. To add an owner section to an existing review, use `bmad-customize`. To walk through this quarter’s review, use `bmad-facilitate`. Ask Smithy for `EVAL` to test the review with simulated users, fixed inputs or triggers.

## Build approaches (new skills)

| Approach | How it runs | Use when |
|---|---|---|
| **Lean** | Research the job, build the smallest useful skill and try a realistic task. Scaffolds get a draft check only. | Build a working skill or a starter. |
| **Eval loop** | Ask Eval for one measurement or Optimize for bounded, matched experiments on copies. | Use when the decision needs evidence. |
| **From session logs** | Finds available sessions by project and time range or reads transcripts you supply. Uses repeated requests and corrections to suggest skills, `bmad-customize` overrides or `bmad-project-context` pitfalls. | Turning real session history into skills or fixes. |

## Modes for existing skills & modules

| Mode | Trigger phrases | What it does |
|---|---|---|
| **Edit** | "change", "fix", "extend", "improve" | Keep narrow fixes local. For optimization, reconsider the design and check consumers before proposing removal. Use `bmad-customize` for installed settings. |
| **Convert** | "convert my Cursor rule / GPT / slash command / prompt" | Build beside the source by default. Before in-place replacement, validate the copy, isolate trusted tests from live data, replay a success and failure, show the results and get approval. Preserve the original on missing or failed checks. Reuse evidence for the identical final copy. |
| **Review** | "review this skill", "is this any good", "how could it be leaner" | Review a skill, module or diff at `low` (inline), `medium` (two lenses) or `high` (up to five lenses and a gap sweep). If removal is viable, distinguish that choice from repairs needed only if retained. For deleted skills check the base revision and current callers. Write only the report. Test trusted code in a disposable copy. |
| **Cut** | "cut this skill down", "tighten this skill" | Protect rules, voice and examples that teach decisions. Verify protected text verbatim and compare a typical case and a boundary. |
| **Package** | "package these", "make this a module" | Wraps one skill as a single-skill module or groups related skills under a module record with help and optional parties. |
| **Validate** | "validate", "check my skill" | Check drafts, source and installs. Deprecated and explicit-only skills can omit the trigger phrase. Run trusted tests in disposable copies. |
| **Migrate** | "migrate my v6 module", "old YAML module" | Stage the conversion with a recovery copy. Verify setup and retained assets before applying the approved changes. |
| **Eval** | "test this agent", "send in the ghosts" | Pass the request and any limits to `bmad-eval` for suite updates, runs or evidence review. |
| **Optimize** | "try three shorter versions" | Pass the objective, constraints and budget to `bmad-optimize` for measured changes in isolated copies. |
