---
title: 'Install and Upgrade Toolsmith'
description: 'Install the three skills, bring forward settings and reports from an older release, and verify that a fresh session can find your tools.'
sidebar:
  order: 2
---

Toolsmith needs [Core Tools](../start/install-bmad.md#prerequisites). BMad Method is optional. Start in the folder where you'll do the work.

## Upgrading an existing installation

:::caution[Finish old runs before replacing the runner]
If the old Eval CLI has an interrupted job you want to finish, resume it with its original runner, inputs and run folder **before** upgrading. If you need to finish later, keep that installation and its inputs intact and install the upgrade separately. The new Eval can review old evidence but cannot resume an old CLI job.
:::

Copy any old `.eval-results` and the evidence those reports reference to a private location outside the install. Open one copied report and check that you can still reach a transcript and its output.

Update Core Tools and install the complete Toolsmith module below. Updating just the folders you already have can miss `bmad-optimize`.

## Install the skills

Check the [prerequisites](../start/install-bmad.md#prerequisites). Run these commands from the project folder. Skip the first if Core Tools 7.3.1 or later is already installed.

```bash
npx skills add bmad-code-org/BMAD-METHOD/skills/core-tools --skill '*'
npx skills add bmad-code-org/BMAD-METHOD/skills/toolsmith --skill '*'
```

Select your agent host and project scope if the installer asks. Open that project in your AI tool. Ask the `bmad` skill to run `bmad setup` for a new project or `bmad setup toolsmith` for an existing one.

## Bring forward your preferences

If you used the old CLI, ask for this after setup.

```text wrap
Use bmad-customize to replace my old Eval harness settings with named profiles. Help me choose a private reports folder outside the skill. Keep unrelated overrides and show which settings this project will use.
```

Eval ignores saved launcher commands and report paths under `{skill-path}`. Replace `[workflow.harness]` and `[workflow.harnesses.*]` with [named profiles](../reference/eval-format.md#project-settings). Moving historical reports is a separate step from changing the destination for future runs.

## Check the installation

Open a fresh chat. Ask `bmad` which installed skills can build a skill, run a Ghost Eval and compare changes. Look for **Smithy** (`bmad-toolsmith`), **BMad Eval** (`bmad-eval`) and **BMad Optimize** (`bmad-optimize`).

Try the one you need first.

| Goal | First message |
| --- | --- |
| Build | “Smithy, help me turn my interview notes into a coaching skill.” |
| Test | “Plan a Ghost Eval for my coach. Show me which interactive sessions you can drive here. Plan only.” |
| Improve | “Help me compare two ways to give hints without giving away the answer. Plan only.” |

If a skill is missing, check the project folder and host you installed into. Run the full Toolsmith install again if a member is absent, ask `bmad` for `bmad setup toolsmith` and start a fresh chat. A host that can find Eval may still need help [opening interactive sessions](test-environments.md).
