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
| **Lean (default)** | Discovery → shape → minimal canon-compliant skill → test on 1 real input → lenses + validators + trigger eval offer. | User wants a working skill judged by real use. |
| **Scaffold and guide** | Creates folders, frontmatter, `bmod.toml`, and canon pointers; user writes prose. | User wants to author the body themselves. |
| **Eval-first** | Writes `evals/` trigger + output cases first, iterates until `bmad-eval` passes. | Output has objective deterministic/structural checks. |
| **Skill-creator loop** | Baseline vs skill loop + blinded description optimization, adding BMad canon/customization/manifest wiring. | Iterating on measured metrics or importing `evals.json`. |
| **From session logs** | Mines recent CLI session logs for repeated asks/corrections; proposes new skills, `bmad-customize` overrides, or `bmad-project-context` pitfalls. | Turning real session history into skills or fixes. |

## Modes for existing skills & modules

| Mode | Trigger phrases | What it does |
|---|---|---|
| **Edit** | "change", "fix", "extend", "add a step" | Plans and edits an existing skill (plus memory-agent script updates without touching memory), then runs a targeted leanness pass on edited files. |
| **Convert** | "convert my Cursor rule / GPT / slash command / prompt" | Rebuilds external rules/prompts into BMad skills (drops host-only syntax) either beside source or in place. |
| **Review** | "review this skill", "is this any good", "how could it be leaner" | Runs `prepass.py` + 5 parallel lenses (architecture, determinism, leanness, customization, trigger) into chat + report; advises only. |
| **Cut** | "cut this skill down", "make it smaller", "tighten this skill" | Rewrites every prompt file into minimal plain prose (stripping bloat, LLM slop, coined jargon, gratuitous metaphors, and hollow aphorisms) with a blind checker verifying no rule was lost or turned into a slogan. |
| **Package** | "package these", "make this a module" | Wraps one skill as a single-skill module or groups related skills under a module record with help and roster metadata. |
| **Validate** | "validate", "check my skill", "is this a valid bmod" | Runs manifest, file-ref, frontmatter, and customization gates; flags legacy v6 formats (`module.yaml`, `module-help.csv`). |
| **Migrate** | "migrate my v6 module", `module.yaml`, "move to new format" | Converts v6 modules in place to modular records, help routing, agent rosters, retired lists, and current config reads; prompt to run `bmad setup` afterwards. |
