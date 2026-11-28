---
title: "Module Registration, Naming, and Distribution"
when: "Module shapes, prefixes, npx skills add"
tags: [registration, naming, prefix, distribution, packaging, retired, update_source, bmad-prefix]
related: [toolsmith/shapes, core-tools/modules]
---

# Registration, Naming, and Distribution

## Registration options

| Choice | When to pick | What it gives |
|---|---|---|
| **Single-skill module (default)** | One skill in a BMad project (`bmod.toml` holds `[bmod]` + `[skill]`, `help/routing.toml` beside it). | `bmad setup <code>` questions, `bmad` Help routing, update checks, dependency resolution. |
| **Member of existing module** | Expanding an existing/custom module (`bmod = "bmod-<code>"` + `[skill.help]`). | Shares module namespace, setup questions, `routing.toml`, and `roster.toml`. |
| **Plain skill (no `bmod.toml`)** | Project has no `_bmad/`, or user explicitly opts out of registration. | Works standalone; invisible to `bmad` Help, setup, and updates. |

## Naming & prefixes

- Use your own org/module prefix (`acme-release-notes`, `acme-agent-reviewer`, record `bmod-acme`) so custom skills stay visually and operationally distinct from official `bmad-*` skills.
- Reserve `bmad-` for `bmad-code-org` modules (`bmad-<code>-<skill>`, agents `bmad-<code>-agent-<name>`).
- Record folders are always `bmod-<code>`.

## Adding to modules & publishing

- **Own/org module:** Build in the source repository (never inside an installed copy that updates overwrite), add member to `[bmod].skills`, update `help/routing.toml` (or `[skill.help]`), and add `roster.toml` entry if an agent.
- **Extending BMad Method locally:** Create your own prefixed module whose skills `require`/`recommend` Method skills rather than editing installed `bmod-method`.
- **Publishing & updates:** Place skills under `skills/`, set `update_source` (`github:<owner>/<repo>/skills`, `https://...`, or `plugin:<name>`), validate, test locally with `npx skills add <folder>` + `bmad setup <code>`, tag/push, and bump `[bmod].version` per release (retiring old names in `retired.toml` and shipping `migration-<n>.toml` when project files must change).
