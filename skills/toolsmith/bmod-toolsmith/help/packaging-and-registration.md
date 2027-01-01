---
title: "Module Registration, Naming, and Distribution"
when: "Module registration options, naming prefixes, and distribution"
tags: [registration, naming, prefix, distribution, packaging, retired, bmad-prefix]
related: [toolsmith/shapes, core-tools/modules]
---

# Registration, Naming, and Distribution

## Registration options

| Choice | When to pick | What it gives |
|---|---|---|
| **Single-skill module (default)** | One standalone skill registered in a BMad project. | Setup questions, `bmad` Help routing, update checks, and dependency resolution. |
| **Member of existing module** | Expanding an existing or custom module. | Shared module namespace, setup questions, routing and named parties. |
| **New multi-skill module** | Several related skills ship together. | One setup for shared settings, guidance on which skill to use and automatic agent discovery. |
| **Plain skill (unregistered)** | Standalone use outside BMad or you prefer to skip registration. | Runs in your host without BMad Help, setup, or update checks. |

Tell Smithy who will use the skill and what they might ask for. He recommends a fit and shows how BMad Help could guide a newcomer to the right skill.

When several skills need the same practices from the first recommendation, ship a short guide in the module record. A registered skill can load it alongside its own customization. Keep document-specific instructions with the template.

## Naming & prefixes

- Use your own org/module prefix (`acme-release-notes`, `acme-agent-reviewer`, record `bmod-acme`) so custom skills stay visually and operationally distinct from official `bmad-*` skills.
- Reserve `bmad-` for official modules (`bmad-<code>-<skill>`, agents `bmad-<code>-agent-<name>`).
- Module record folders use `bmod-<code>`.

## Adding to modules & publishing

- **Own/org module:** Author inside your source repository (never inside an installed copy that updates overwrite), register the new skill with the module, and update routing and named parties through Smithy's build or package flow.
- **Extending BMad Method locally:** Create your own prefixed module whose skills depend on or recommend Method skills rather than editing installed Method files.
- **Distribution & versioning:** Organize skills cleanly under the repository's `skills/` directory, validate before tagging a release, bump the module version per release, and ship retirement/migration descriptors when breaking changes land. For exact manifest fields and CLI steps, consult `bmad-toolsmith` or the [Module Files Reference](https://docs.bmad-method.org/reference/module-files/).

Use matching versions of BMad core and Toolsmith for installed validation. Verify the release parent, required dependencies, help discovery, roster and template merge in a separate install. A partial install can reveal undeclared settings. Check unused settings with all members present. Test a previous answer and personal override after updating. Keep a nonconforming skill independent if the owner declines renaming it.

## Journeys

A module can offer a way to approach a goal through `journeys/<slug>.toml` beside its record. Use a Journey for choices across skills and templates. Keep direct skill recommendations in Help. Ask Smithy to check the approach against the installed catalog, including missing optional contributors.
