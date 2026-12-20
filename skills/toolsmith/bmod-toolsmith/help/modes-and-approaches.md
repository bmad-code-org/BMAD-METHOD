---
title: "Toolsmith Modes and Build Approaches"
when: "Smithy edit/cut/review/convert/migrate"
tags: [modes, approaches, edit, cut, review, convert, package, validate, migrate, session-logs]
related: [toolsmith/shapes, toolsmith/craft, bmad-eval/evals]
---

# Toolsmith Modes and Build Approaches

Smithy coaches by default and waits for execution-plan approval before writing. Asking for speed ("in a hurry" / fast path) skips extended discovery and jumps to confirmation + execution plan.

## Build approaches (new skills)

| Approach | How it runs | Use when |
|---|---|---|
| **Lean (default)** | Discovery (asking for 1–3 example inputs + what good looks like, plus a bare-model gap check on net-new capability skills) → one chat execution plan → write minimal skill directly → test on 1 real input vs. bare → deterministic + lean craft checks + optional review (`low`/`medium`/`high`) or `bmad-eval` conversation. Includes `SCAFFOLD` for starter `[TODO:]` files. | User wants a working skill judged by real use, or starter files to author themselves. |
| **Eval loop** | Opt-in `bmad-eval` cycle: whole-skill alignment conversation + confirmed coverage list → first-run cross-family calibration (including `judge.md` taste exemplars for subjective skills and dropping checks bare already passes) → repeated baseline runs vs. bare model → one change per round + stripped-minimal ablation when skills grow past ~2k tokens + optional held-out trigger optimization. | Measured proof against the bare model, regression protection, or trigger tuning (objective checks and rubric/A/B craft). |
| **From session logs** | Mines recent CLI session logs for repeated asks/corrections; proposes new skills, `bmad-customize` overrides, or `bmad-project-context` pitfalls. | Turning real session history into skills or fixes. |

## Modes for existing skills & modules

| Mode | Trigger phrases | What it does |
|---|---|---|
| **Edit** | "change", "fix", "extend", "add a step" | Plans and edits an existing skill (capturing concrete failures on fixes; updates stale memory scripts without touching memory), runs deterministic + touched-file craft checks, and offers a `bmad-eval` variant or targeted check. |
| **Convert** | "convert my Cursor rule / GPT / slash command / prompt" | Reads every file of an external rule or prompt and rebuilds it into a BMad skill (dropping host-only syntax) beside source or in place, with an optional `bmad-eval` variant check at handoff. |
| **Review** | "review this skill", "is this any good", "how could it be leaner" | Supports single skills, whole modules, or skill diffs at `low` (inline two-pass), `medium` (2 fresh lenses + 3-state verification), or `high` (up to 5 adaptive fresh lenses: Cold Consumer, Craft, Structure, Scripts & Tests, Ecosystem & Evals + 3-state verification + gap sweep) with optional `review_model`; routes verified findings into `decision-needed`, `fix`, and `measure` without editing files. |
| **Cut** | "cut this skill down", "make it smaller", "tighten this skill" | Rewrites every prompt file into minimal plain prose (stripping bloat, slop, jargon, and metaphors) with `cut_check.py` and a blind checker verifying no rule was lost, plus an optional `bmad-eval` variant comparison on `<before>` vs after. |
| **Package** | "package these", "make this a module" | Wraps one skill as a single-skill module or groups related skills under a module record with help and roster metadata. |
| **Validate** | "validate", "check my skill", "is this a valid bmod" | Runs manifest, file-ref, frontmatter, and customization gates; flags legacy v6 module formats. |
| **Migrate** | "migrate my v6 module", "old YAML module", "move to new format" | Reads legacy v6 module files directly and converts them in place to modular records, help routing, agent rosters, retired lists, and current config reads; prompt to run `bmad setup` afterwards. |
