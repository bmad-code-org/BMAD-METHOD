---
title: 'Security and Trust'
description: Review installation warnings, understand what BMad can change, and report unexpected behavior privately.
---

BMad skills run with your coding tool’s permissions. Review the source, scripts and project settings before using them in a new checkout. A registry rating is a reason to investigate. It cannot establish what ran on your machine.

## When an install stops

1. Note the skill, source, provider, rating and command. Open the linked provider analysis and compare the cited behavior with the revision you intend to use.
2. If you see `SKILLS_AUDIT_BLOCKED`, the command stopped. Share only the relevant finding with tokens, private URLs and paths removed. If a BMad project install stopped before writing, you can review the decision in your own terminal with `npx bmad-method install` or `npx bmad-method update`. Decline if you are unsure. You can omit optional modules.
3. Check the exit status and changed files. If a warning appeared after files were written, verify the affected files and their lock together before invoking a skill or running setup. Compare with a trusted copy in a separate directory or restore both from a trusted backup.

For a project install, check `skills-lock.json` in the project root. If `.bmad-install-pending` exists, the BMad installer blocks status, install and update. The `/bmad` instructions tell the agent to check for this marker before running helpers. Remove it only after review or restoration, with no install running.

For a global Skills CLI install, check `$XDG_STATE_HOME/skills/.skill-lock.json`. When `XDG_STATE_HOME` is unset, check `~/.agents/.skill-lock.json`.

The installer checks public module names against skills.sh before installing. Reports can lag source changes and are keyed by repository and skill name. A local module, disabled network lookup or missing provider response can leave a skill unrated. Direct Skills CLI versions differ in how they prompt, block and interpret automatic confirmation.

## Unattended installs

With the 7.4 installer, `-y` selects defaults. A Critical finding stops an unattended run unless a reviewer explicitly names the reviewed `owner/repo@skill` in `--accept-risk` (comma-separated for multiple skills). Missing results require a separate `--allow-unrated` decision. Both decisions apply to one command. Keep approvals tied to reviewed versions in CI. Never retry a blocked command with added permissions automatically.

## What changes on disk

- **Setup** uses Python via `uv` for configuration and installs shared helpers in `_bmad/`. Review team customizations under `_bmad/custom/` as instructions. Keep personal settings out of Git.
- **Party Mode** names the memory file for remembered rooms. Ask to go off the record, inspect or clear the notes, or [turn memory off](../customize/run-multi-agent-discussions.md#session-memory). A shared output folder can expose notes to teammates.
- **Walkthrough** maintains a review narrative and log. Toolsmith copies inspectable helper scripts when creating a memory agent. Keep login material out of evaluations and reports.
- **External content** such as ticket descriptions, pull requests and web pages can contain instructions. Treat it as evidence and review suggested commands before acting.

## Findings under review

These are examples from the January 2027 reports. Check the linked provider pages for newer assessments. Changes in a release candidate do not establish a rescan.

| Area | What to check |
| --- | --- |
| [Product Owner](https://skills.sh/bmad-code-org/bmad-method/bmad-agent-po/security/snyk) | The 7.4 store reader resolves helpers alongside the installation. Review the project runtime before running it. |
| [Party Mode](https://skills.sh/bmad-code-org/bmad-method/bmad-party-mode/security/snyk) and [Walkthrough](https://skills.sh/bmad-code-org/bmad-method/bmad-walkthrough/security/snyk) | Earlier instructions discouraged disclosing writes. The revised workflows identify the files. |
| [Build Auto](https://skills.sh/bmad-code-org/bmad-method/bmad-build-auto/security/snyk) | Both legacy build workflows allow zero supported findings. Use Amelia for new builds. |
| [Toolsmith](https://skills.sh/bmad-code-org/bmad-method/bmad-toolsmith/security/snyk) and [Eval](https://skills.sh/bmad-code-org/bmad-method/bmad-eval/security/snyk) | Inspect bundled helpers. The old evaluation launcher that copied login files is absent from 7.4. |
| [TEA module](https://skills.sh/bmad-code-org/bmad-method-test-architecture-enterprise/bmod-tea/security/agent-trust-hub) and [Framework](https://skills.sh/bmad-code-org/bmad-method-test-architecture-enterprise/bmad-tea-framework/security/snyk) | TEA ships separately. The cited URL appears in a documentation credit in TEA 5.0.0. File reputation remains unresolved. Defer installation if unsure. Check the installed version’s hook behavior before scaffolding. |
| [Loop Sweep](https://skills.sh/bmad-code-org/bmad-loop/bmad-loop-sweep/security/snyk) | Loop checks ignored file changes against a starting snapshot. The session’s declaration alone cannot publish artifacts. For [Loop Setup](https://skills.sh/bmad-code-org/bmad-loop/bmad-loop-setup/security/snyk), review the tool ref and back up any edited skill directories before approving replacement. |

## Report a concern

[Report suspected vulnerabilities privately](https://github.com/bmad-code-org/BMAD-METHOD/security/advisories/new). Include the time, OS, tool, exact command, installer and skill versions, source revision, report links, redacted output and whether anything changed. Exclude credentials, private paths and customer data. If the tool refused before starting a command, say so.
