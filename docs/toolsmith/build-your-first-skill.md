---
title: 'Build Your First Skill'
description: 'Build a skill with Smithy from an idea to a working single-skill module, then add a second skill to make a module.'
sidebar:
  order: 4
---

In this tutorial you build a skill with Smithy (`bmad-toolsmith`), set it up with BMad, and try it on a real request. You then add a second skill, which grows it into a multi-skill module. The example creates release notes from merged pull requests, but any repeatable job works the same way.

## What You'll Learn

- How to give Smithy what he needs to design a skill
- How to settle the important design choices
- When a single-skill module helps your audience
- How to test that a skill loads on the right prompts
- How to test a conversation and compare a proposed improvement
- How one skill expands into a multi-skill module

:::note[Prerequisites]
- BMad installed in your project ([How to Install BMad](../start/install-bmad.md))
- Toolsmith installed ([Install Toolsmith](install-toolsmith.md))
- A repeatable job you have done with an AI tool more than once
- An input to test the skill on, such as a local copy of a recent pull request
:::

:::tip[Quick Path]
Describe the job to Smithy, answer his follow-up questions, run `bmad setup <code>`, and test the skill on one real request.
:::

## Understanding What Smithy Builds

For this BMad team, Smithy recommends registering the skill as a single-skill module so `bmad` can set it up, recommend it in help, and check it for updates. One skill does not need a separate wrapper folder; three files inside the skill's folder handle everything:

| File | What it is for |
| --- | --- |
| `SKILL.md` | The short trigger description your AI tool reads and the instructions the agent follows |
| `bmod.toml` | Module code, version, source, and `[skill.help]` routing summary |
| `help/routing.toml` | Short module rules and route table the `bmad` skill reads in its Turn-1 digest |

## Step 1: Say What You Want

Start `bmad-toolsmith` (or speak to Smithy by name) and describe the job in plain English, including anything you already know.

```text
Build a skill that turns the pull requests merged since the last tag into release notes for our customers.
```

If you have already thought through the details, say so and Smithy can build from your brief. If the idea is still thin, he pushes back on the gaps before writing anything.

## Step 2: Fill the Gaps

Smithy asks only for what your request left out, offering his best guess alongside each question so you can often just confirm. He checks:

- What the skill produces, for whom, and who acts on the output
- 1–3 concrete example inputs alongside what a genuinely good output (versus a mediocre default) looks like — one of the highest-leverage things you can share up front
- What must be true of the output for that person to use it without extra back-and-forth
- The phrases people type to reach the skill, and nearby requests it should ignore
- Where the domain know-how lives (such as a runbook, an example, or your own head)
- Whether the output can be verified automatically
- Whether this skill stands alone or more skills are planned alongside it

If the benefit is uncertain, Smithy can compare your request with and without the proposed skill. An existing setting or template might already cover your needs.

That last question matters because when more skills are planned, Smithy settles a shared module code and prefix right away so nothing needs renaming later. If you describe several skills at once, he plans the whole module first. See [Modules and Registration](modules.md#three-ways-to-register).

## Step 3: Check the Design

If you want to review the design first, ask Smithy to show it before writing. Your brief can already cover these choices.

:::note[Example]
| Field | Value |
| --- | --- |
| Name | `acme-release-notes` |
| Purpose | Customer-facing release notes from merged pull requests, ready for the support team to publish |
| Description | `Writes customer release notes from merged pull requests. Use when the user says 'write the release notes' or 'what shipped since the last tag'.` |
| Shape | Plain skill |
| Registration | Single-skill module, code `acme` |
| Approach | Lean |
| Location | The folder your agent reads skills from |
:::

Use a prefix of your own rather than `bmad-`, which is reserved for official BMad skills. A shared prefix also keeps your team's skills grouped together in listings.

## Step 4: Let Smithy Build It

Smithy reads relevant skills and release-writing guides before building. Ask for a draft first if you prefer more guidance.

Smithy tries the draft on a realistic task, checks what the support team would receive and retests any fixes. He also checks the files against the authoring standard. At handoff he shows you what changed, the sources behind those choices and any gaps in testing.

## Step 5: Set Up and Try the Skill

Ask the `bmad` skill to run `bmad setup acme`. Setup registers the module, installs any scripts it declares under `_bmad/<code>/scripts/`, and asks any setup questions the module defines.

Start a fresh chat so your AI tool picks up the new skill, then try one of your real trigger phrases:

```text
Write the release notes for everything since v1.4.0.
```

Check that the skill loaded, and judge the output from the perspective of the person who will actually publish it. To adjust anything, ask Smithy to edit the skill.

## Step 6: Test That It Fires

The draft trial checks the work itself. To check discovery, ask [BMad Eval](bmad-eval.md) to test realistic requests and nearby requests that should go elsewhere. For example, “write release notes” should load the skill. “Tag this release” should leave it alone.

### Try a release that needs a conversation

One pull request says “New dashboard merged.” Only the release manager knows that customers can't use it yet. A test that supplies the rollout date up front skips an important question. Ask for a [Ghost Eval](ghost-evals.md) to see if the skill asks it.

```text wrap
Smithy, test acme-release-notes with a simulated release manager. Use a sample pull request for a merged dashboard. Only the manager knows it's still staff-only. Have them explain that if asked who can use it. Show me what customers would read and how the skill decided what to announce.
```

Check that the manager had a reason to reveal the restriction. Look for what customers would understand from the final copy. If the draft promises a dashboard customers can't open, try [BMad Optimize](bmad-optimize.md).

```text wrap
Compare the original with a version that checks availability when the pull request leaves it unclear. Try the manager again, then try a release where every feature is clearly marked live. Can we prevent the false announcement without adding questions to the straightforward release?
```

## Step 7: Add a Second Skill

When a second skill belongs with the first, ask Smithy to add it to the same module:

```text
Build acme-release-check for the acme module. It checks that a release branch is ready to tag.
```

The execution plan shows the new skill registered as a member of `acme`. Because a single-skill module has no separate record folder yet, Smithy moves the shared record into a new `bmod-acme` folder first. Any configuration answers people already gave keep working because the module code stays the same.

## What You've Accomplished

You built a working skill, registered it with BMad, tested that it fires, and expanded it into a multi-skill module that `bmad` can set up, recommend, and update.

```text
skills-folder/
├── bmod-acme/                  # the shared module record
│   ├── SKILL.md                # directs users to run bmad setup acme
│   ├── bmod.toml               # code, version, source, members, questions
│   └── help/
│       └── routing.toml        # compact module rules and routes for bmad help
├── acme-release-notes/
│   ├── SKILL.md
│   └── bmod.toml               # points to the bmod-acme record
└── acme-release-check/
    ├── SKILL.md
    └── bmod.toml
```

## Quick Reference

| You want to | Ask |
| --- | --- |
| Build a skill | Smithy, `"build a skill that..."` |
| Change a skill | Smithy, `"change this skill to..."` |
| Check it fires | Smithy, `"run a trigger eval on this skill"` |
| Package finished skills | Smithy, `"package these as a module"` |
| Set up a module | `bmad`, `"bmad setup <code>"` |

## Common Questions

- [Do I have to make a module?](#do-i-have-to-make-a-module)
- [What if my project has no `_bmad` folder?](#what-if-my-project-has-no-_bmad-folder)
- [Can I write the skill myself?](#can-i-write-the-skill-myself)
- [Does every job need a skill?](#does-every-job-need-a-skill)

### Do I have to make a module?

No. Tell Smithy you want no module record and he builds a plain skill. It still works in your AI tool, although `bmad` will not recommend it, run setup for it, or check it for updates.

### What if my project has no `_bmad` folder?

Tell Smithy who will install the skill. He can build a standalone skill anywhere or package it for BMad users even when your current folder has no BMad setup.

### Can I write the skill myself?

Yes. Use the [scaffold option](approaches.md#scaffold) so Smithy lays out the starter files and leaves the writing to you.

### Does every job need a skill?

No. A one-off task needs no skill. A skill earns its place when it saves you retyping a format, preference, or convention, or holds domain know-how the model cannot infer on its own.

## Getting Help

- Ask the `bmad` skill; it reads Toolsmith's help files and recommends the right mode.
- Ask in the [BMad Discord](https://discord.gg/gk8jAdXWmj).
- [Open an issue](https://github.com/bmad-code-org/BMAD-METHOD/issues) for a bug.

:::tip[Key Takeaways]
- Ask for a plan first if you want to review the design before Smithy writes files.
- For BMad users, Smithy recommends a module. You can also ask for a standalone skill.
- Tell Smithy early when more skills are planned so the module prefix is settled up front.
- The description decides whether a skill loads; test it with a trigger eval before relying on it.
:::
