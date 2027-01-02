---
title: "BMad Modules Architecture"
when: "Module layout: bmod-<code>, routing.toml, [skill.help]"
tags: [modules, bmod, routing, roster, retired, packaging, single-skill, doc-templates]
related: [bmad-party-mode/party-mode, core-tools/team-adoption]
---

# BMad Modules

Keep project, global and plugin updates separate. A blocked or declined audit stops the update. Review the named skills before retrying. If `.bmad-install-pending` remains, the BMad Agent stops before running helpers. Verify or restore the project files and `skills-lock.json` together before removing it. Global Skills CLI installs have a separate `.skill-lock.json`.

A BMad module bundles related skills with a module record so `bmad` discovers, configures, validates, and updates them automatically with zero central registry or build step.

The BMad Agent uses the installed routing digest to identify relevant modules and applies their shared guidance before recommending a skill. Specialists and templates also receive that guidance when they start. For chat-only advice, a specialist can load its instructions without saving a workflow snapshot.

Ask for advice to compare approaches and see how to start with installed tools or a simpler option outside BMad. Ask for a result to start the clear part of the work here.

At activation, `knowledge.py --template-index` lists each local template once with its description and declared owners. The facilitator resolves the selected template with its extensions before the exercise or document starts.

If a Journey option is unavailable, check the installed skill and its menu settings. Other options can still work.

A saved Journey can include a one-line `confirmed_outcome` before its first phase. It records the person's decision to finish that Journey. Keep it out of reusable guides.

Ask BMad to remember one active folder in this checkout. Naming a file or another folder for one request leaves the default alone. Linked worktrees inherit personal preferences without copying the main checkout’s current selection.

## Module record contents (`bmod-<code>/`)

| Piece | Role |
|---|---|
| Module manifest | Declares the module code, version, member list, dependencies, and setup questions answered during `bmad setup`. |
| Shared guidance | Optional practices that apply from the first recommendation across the module's skills and templates. |
| Stub skill & `help/routing.toml` | Marks the record as installable and provides routing metadata, rules, and optional cross-module slots for `bmad` Help. |
| `help/<topic>.md` | Cross-cutting frontmatter-indexed topic guides retrieved on demand via `knowledge.py`. |
| `doc-templates/` | Optional `bmad-facilitate` templates owned by the module (`agents:` wires them to owning personas). |
| `customize.toml` | A record can share characters and parties through `workflow.party_members` and `workflow.party_groups`. Each agent defines its personality in its own skill’s `[agent]` table. |
| `retired.toml` & `migration-<n>.toml` | Optional upgrade metadata for retiring/renaming old skills (`bmad setup`) and running version migrations (`bmad migrate`). |

## Composition shapes

- **Multi-skill module:** A `bmod-<code>/` record beside sibling member skills (or an agent/party-only module with guests and groups).
- **Single-skill module:** One skill folder serving as both the skill and its module record, optionally carrying `help/` guides and templates.

## Setup answers & authoring

For offline rendering, run `uv run _bmad/scripts/render_skill.py --help` from the project root while connected. Repeat with `uv run --offline` to check the dependency cache.

- Setup questions prompt once per module scope (shared team config vs. personal gitignored user config).
- For manifest schemas and installation details, consult [Module Files Reference](https://docs.bmad-method.org/reference/module-files/).
- Verify discovery in the installed catalog separately from source validation. An empty folder does not satisfy a dependency. After an update, check a dependency, a help route and a prior customization.
