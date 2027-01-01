---
title: 'The BMad Agent'
description: 'Meet the BMad Agent (bmad), your guide to learning BMad, choosing what to use next, managing modules and updates, and combining BMad with any other skills in your coding tool.'
---

The best way to learn BMad, discover what it can do, and decide what to use next is to talk directly to the BMad Agent (`bmad`) inside your AI coding tool. You do not need to read every documentation page or memorize skill names before getting started, because the BMad Agent inspects what is actually installed in your workspace and guides you from there.

Installed with Core Tools in every BMad project, the BMad Agent acts as your Chief of Staff across every module you have added. It answers questions from your installed modules rather than generic documentation, keeps your installation current, adds or removes modules, manages your active work, and helps you combine BMad skills with any other non-BMad skills available in your AI coding tool so everything works together cohesively.

The crown 👑 identifies the BMad Agent in chat. You can [change or hide it](../customize/customize-bmad.md#change-or-hide-chat-icons) without changing how the agent works.

:::tip[Start by Asking]
Once BMad is installed, open your AI coding tool chat and ask `bmad` what to do with the goal in front of you. Talking to the BMad Agent beats searching documentation every time because its answers match your exact setup and current project files.
:::

## Ways to Talk to the BMad Agent

Try “Fale comigo em português e escreva este plano em inglês.” BMad uses Portuguese for the conversation and English for this plan. Ask to remember a preference if you want it to apply next time. See [Conversation and document languages](../reference/configuration.md#conversation-and-document-languages).

Invoke the BMad Agent using whichever syntax your AI coding tool uses (`/bmad`, `$bmad`, `bmad`, or plain English like `"Hey BMad, ..."`), and describe what you want in everyday language:

```text
Hey BMad, I have an existing web app and want to add Stripe billing safely. What should I use first, and how does it fit with the skills I already have installed?
```

```text
/bmad what should I work on next?
```

```text
Hey BMad, check if my BMad installation is up to date, and add the Founder module to this folder.
```

```text
Hey BMad, customize Amelia (bmad-agent-dev) to always check our API compatibility rules when modifying endpoints, and default to high review.
```

## What the BMad Agent Can Do

### Answer Questions and Coach Your Next Step

Ask the BMad Agent anything about how BMad works, which agent or skill fits your situation, or what order to run things in. It reads the help of every BMad module installed in your project and checks your current project folder and active initiative so it can tell you the clearest next step and explain why.

When several approaches fit, ask for a [Journey](./journeys.md). Describe what you want to accomplish in this session and any work you already have. You can also start with a specific skill.

You can [ask for a specialist’s view](../agents/agents.md#ask-for-an-opinion-or-change-leads) and stay with `/bmad`. If you want the specialist to run the next activity, ask them to take the lead.

Because it sees your whole working setup, it can also coach you on how to combine BMad skills with any non-BMad skills or tools you already use in your coding tool (such as `grill-me`, framework skills, MCP integrations, or custom team prompts) so you get one cohesive workflow rather than competing instructions — and [Toolsmith](../toolsmith/toolsmith.md) can even optimize, evaluate, or make third-party skills customizable for you.

### Run, Route, and Customize Skills for You

When you already know your goal and do not want to remember individual skill names, ask the BMad Agent to handle it. For example, ask for a first draft and bring the facts you have. BMad can start it here and ask about decisions that change the result. Ask for advice alone to compare options before starting. If your task takes a short sequence of skills, it walks through them one at a time and checks each result with you before moving on.

That includes customization: instead of hunting for configuration files or remembering `bmad-customize`, you can tell the BMad Agent in plain English how you want a skill, agent, or facilitation template to behave, and it routes straight to `bmad-customize` to apply and verify the change. See [Customize BMad](../customize/customize-bmad.md).

### Keep BMad Up to Date and Healthy

Setup, status checks, updates, repairs, and upgrades all run through the BMad Agent:

- Run first-time setup in a project, answer module configuration questions once, and take an optional quick tour of your installed agents and tools (you can ask for the tour again anytime).
- Surface missing or stale `_bmad/` scripts and newer module releases on startup (cached for 24 hours), with changelog links and per-version dismissal if you prefer to skip a release until a newer version ships.
- Check live installation health (`bmad status`) to see installed module versions, available updates, missing requirements, duplicate copies, or retired skills.
- Update installed modules when newer versions ship and clean up retired or duplicate skill copies after asking for your confirmation.
- Detect and run module migrations when a project upgrades across versions, showing you the migration plan and checklist before changing any files.

### Add and Remove Modules

As your needs grow beyond software delivery, ask the BMad Agent what official modules are available or ask it to add [Founder](../founder/founder.md), [Creative](../creative/creative.md), [Toolsmith](../toolsmith/toolsmith.md), [Test Architect (TEA)](https://bmad-code-org.github.io/bmad-method-test-architecture-enterprise/), [BMAD Loop](https://github.com/bmad-code-org/bmad-loop), or custom team modules. You can also ask it to remove an installed module (it always previews every affected path, lock entry, and warning before confirming, preserves `_bmad/custom/` overrides, and never deletes plugin-managed copies), clean up legacy v6 leftovers after taking an automatic backup, or review and update your saved setup answers. See [Add Modules](../customize/add-modules.md).

### Track and Switch Your Active Work

Your [active folder](../reference/configuration.md#active-work) tells BMad where to resume. Ask BMad to select, switch or clear it. An initiative, an epic or an ordinary folder can be your starting point. If a folder has moved, name the new location.

For one request, give the agent a ticket or path such as `backlog/bug-total.md`. A fresh chat can pick up the saved Journey, decisions and parent rules from that work. Name the file again in a new chat. Creating a document or working on one ticket leaves your active folder unchanged.

## How It Stays Grounded in Your Workspace

Instead of answering from stale memory, the BMad Agent checks your installed modules, templates, and current project folder before replying. It never deletes files, changes your setup, or runs a migration without telling you what it found and getting your approval first, and if something is not installed or cannot be answered from your workspace, it tells you plainly rather than guessing.

## When You Are Unsure, Ask the BMad Agent First

Whenever you want to learn how a feature works, figure out which agent or skill to run, combine BMad with other skills in your coding tool, customize a workflow, or keep your installation healthy and up to date, start by talking to the BMad Agent in chat. These docs are here whenever you want a written overview or reference, while the BMad Agent is always the fastest, most accurate way to learn and use BMad day by day in your own workspace.
