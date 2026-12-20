---
title: "BMad Modules Architecture"
when: "Module layout: bmod-<code>, routing.toml, [skill.help]"
tags: [modules, bmod, routing, roster, retired, packaging, single-skill, doc-templates]
related: [bmad-party-mode/party-mode, core-tools/team-adoption]
---

# BMad Modules

A BMad module bundles related skills with a module record so `bmad` discovers, configures, validates, and updates them automatically with zero central registry or build step.

## Module record contents (`bmod-<code>/`)

| Piece | Role |
|---|---|
| Module manifest | Declares the module code, version, member list, dependencies, and setup questions answered during `bmad setup`. |
| Stub skill & `help/routing.toml` | Marks the record as installable and provides routing metadata, rules, and optional cross-module slots for `bmad` Help. |
| `help/<topic>.md` | Cross-cutting frontmatter-indexed topic guides retrieved on demand via `knowledge.py`. |
| `doc-templates/` | Optional `bmad-facilitate` templates owned by the module (`agents:` wires them to owning personas). |
| `roster.toml` | Required whenever a module ships agents (optional otherwise); defines agent members, non-skill guests, and party groups. |
| `retired.toml` & `migration-<n>.toml` | Optional upgrade metadata for retiring/renaming old skills (`bmad setup`) and running version migrations (`bmad migrate`). |

## Composition shapes

- **Multi-skill module:** A `bmod-<code>/` record beside sibling member skills (or an agent/party-only module with guests and groups).
- **Single-skill module:** One skill folder serving as both the skill and its module record, optionally carrying `help/` guides and templates.

## Setup answers & authoring

- Setup questions prompt once per module scope (shared team config vs. personal gitignored user config).
- For manifest schemas and installation details, consult [Module Files Reference](https://docs.bmad-method.org/reference/module-files/) or recommend `bmad-toolsmith` (Smithy) when installed to scaffold or validate a module.

Ask Smithy to distinguish source validation from discovery in a flat installation with independently versioned modules. An empty folder does not satisfy a dependency. Verify a dependency, a help route and a prior customization after updating. If installed, `bmad-eval` can compare team settings with personal overrides.
