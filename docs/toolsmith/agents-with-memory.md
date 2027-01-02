---
title: 'Agents with Memory'
description: 'How persistent memory agents work in BMad: when to build one, private memory layout, shared workspace access, first-run onboarding, memory consolidation, and scheduled check-ins.'
sidebar:
  order: 25
---

A memory agent stores its persona, user context, and accumulated notes in a persistent folder inside your project and reloads a lightweight map at the start of every chat. Instead of resetting to a blank slate each session, it carries forward what it has learned: a fitness coach that tracks your training history and injuries, a writing partner that knows your characters and cut scenes, or a research assistant that knows your trusted sources and preferred summary format. This page explains how the pattern works technically and when it is worth the extra structure.

Toolsmith identifies each bundled Python helper and its destination before copying. You can inspect the source and verify the copies are identical.

## How Persistent Memory Works

Between chats, an AI model's live context window resets. A memory agent solves that with three practical rules built into its `SKILL.md` bootloader:

- The agent treats its memory folder (`_bmad/memory/<skill>/`, named the `sanctum` in the skill templates) as its persistent state on disk and reloads its identity files and a directory map at the start of every session.
- Save only approved decisions, preferences and sources. Ask for a session-only answer when an input should stay temporary.
- Ask what the agent remembers and which file supports a claim. Correct or forget a fact across raw material, summaries, pending items and session notes. Check again after tending and a new session. External copies and version history may remain.

![A memory agent's life](/diagrams/toolsmith-memory-agent.svg)

## When to Build One

Build a memory agent only when accumulated history materially changes how the agent behaves over time. Apply a concrete test: if you use the agent daily for a month, will the thirtieth session behave meaningfully differently from the first? If persistent memory is just a nice-to-have, use a standard stateless agent with static `persistent_facts` instead.

| Agent | What the thirtieth session knows that the first did not |
| --- | --- |
| Fitness coach | Your training log, personal records, current injuries, and weeks you skipped |
| Writing partner | Your characters, plot arcs, cut scenes, and target prose voice |
| Dream journal | Recurring symbols and people in your entries and what they mean to you |
| Research assistant | Your field, the primary sources you trust, and how you want briefs formatted |
| Executive coach | Your stated quarterly priorities, past decisions, and where your calendar drifted |
| Code coach | Your codebase patterns, concepts you have mastered, and recurring mistakes |

During discovery, Smithy asks four capability questions; each yes adds one optional layer:

| Capability question | What it adds |
| --- | --- |
| Remember you and your work across sessions? | The private memory folder (`_bmad/memory/<skill>/`) |
| Accept outside transcripts, notes, or files to archive and distill? | The intake capability (`raw/` archival plus distillation) |
| Learn new user-taught workflows over time? | Evolvable capabilities (`capabilities/` folder) |
| Run periodic check-ins while nobody is at the keyboard? | Scheduled check-ins (`PULSE.md`) |

He also asks whether the agent owns or maintains project folders outside its private memory. Those external workspace folders are configured as its `dominion`; an agent that owns no external files (such as a standalone coach or journal) leaves that layer out.

## The Private Memory Folder (Sanctum)

The agent's private state lives at `_bmad/memory/<skill>/` under your project root. The installed skill folder stays a lean bootloader holding the startup script, built-in capability references, and core rules, while everything the agent learns about you lives in the memory folder:

```text
_bmad/memory/<skill>/
├── PERSONA.md              # agent identity, tone, and working style
├── CREED.md                # mission, standing orders, and boundaries
├── BOND.md                 # owner name, language, and preferences
├── HOW-I-REMEMBER.md       # short guide to the memory folder layout
├── CAPABILITIES.md         # built-in and learned capability index
├── memory/                 # small topical files by subject and date
│   ├── sessions/           # per-session logs
│   └── pending.md          # follow-up items to raise next session
├── raw/                    # untouched source files handed to the agent
├── capabilities/           # user-taught workflows and overrides
└── PULSE.md                # scheduled check-in checklist (optional)
```

Because the memory folder holds only learned state and never copies built-in scripts or reference files, updating the skill later upgrades the agent's behavior without wiping what it remembers. To adjust how the agent sounds or behaves, edit those markdown files directly or tell the agent what to change in chat.

## Shared Workspace Folders (Dominion)

An agent's `dominion` is the set of workspace folders outside its private memory that it owns or tends, such as a notes vault, a client log directory, or a shared brand folder. Storing actual work artifacts in workspace folders rather than inside `_bmad/memory/<skill>/` lets people and other agents read those files directly, and protects your work if the agent's memory is ever reset.

Workspace folders that are identical across every install are declared as `[[agent.dominion]]` entries in `customize.toml`. Folders chosen by an individual owner are recorded during first-run setup in `_bmad/custom/<skill>.toml` (or `.user.toml`). Each managed folder carries a `README.md` documenting its layout, except when the agent manages the whole workspace, in which case `AGENTS.md` documents it. An area can also be marked private to tell other agents to stay out.

## Startup Cost and Selective Loading

After onboarding, `wake.py` prints identity and capabilities with a directory summary. Individual notes load on demand. Use `--map-offset 40` to see the next 40 folders. The raw file list pages separately. It shows up to 20 uncited raw files per page (`--raw-offset 20` for the next page) and the first 2,000 characters of pending items. Inventory cost can still grow with your collection.

## Memory Organization and Consolidation

The agent keeps small topic files describing what is currently true. Approved raw material can support those notes until corrected or erased.

To prevent memory drift, the agent periodically runs a consolidation pass (called tending). Whenever the directory map shows new session notes since the last consolidation, the agent distills unprocessed `raw/` files into topical notes, merges duplicate files, updates standing facts contradicted by recent sessions, surfaces open items in `pending.md`, and logs the consolidation date. Nothing is deleted simply for being old.

## First-Run Onboarding (First Breath)

The agent first explains the location and asks whether to remember anything. You can decline and still get one-off help. On approval it initializes the memory folder and asks about your goals. Stop whenever you want. If you return before setup finishes, the agent asks again before loading those answers. You can also ask to remove them. Once onboarding finishes, normal wake-ups use your saved settings.

For skill authors, a default `wake.py` call during unfinished setup reports its status and built-in capabilities. After consent and initialization, `wake.py <project-root> --resume-setup` shows saved answers and open questions. This option only works before `memory/.born` exists. Retrying initialization restores a missing or empty local Git ignore file. Check separately whether Git already tracks any personal files.

Use one private location per owner. New memory folders contain a local `.gitignore`. This reduces accidental commits but cannot restrict access or make tracked files private. Check existing copies before resuming. Loading the agent at startup and scheduling background work require separate approval.

## Naming the Agent

A shipped name can help discovery. A name chosen at onboarding stays in `PERSONA.md`. Use `/<skill-folder>` for a reliable invocation after updates. Review local capability overrides when their shipped counterparts change.

## Scheduled Check-Ins (Pulse)

Pulse is optional. A scheduled invocation waits for completed setup and a nonempty `PULSE.md` with `enabled: true` in its frontmatter. The helper stays idle if the checklist is missing, disabled, blank or still contains Pulse template fields. Optional `quiet_start` and `quiet_end` use quoted UTC times such as `"22:00"` and `"06:00"`. Enable Pulse only after approving the tasks, scope, schedule and time limits. Each scheduled run resolves agent settings first and stops if resolution fails. Relevant facts and constraints still apply. Pulse skips interactive startup and can only perform approved tasks. Set `enabled: false` and remove the scheduler entry to stop. Older memory agents need a reviewed helper update and explicit settings to gain these checks.

| Agent | Example scheduled check-in tasks |
| --- | --- |
| Creative muse | Revisit recent session sparks and leave one fresh angle in `pending.md` |
| Research assistant | Check tracked topics and log notable new findings |
| Project monitor | Inspect repo status and flag emerging risks |
| Content curator | Read newly saved links in `raw/` and draft brief summaries |
| Fitness coach | Review the past week's sessions and draft next week's training plan |

## Building a Memory Agent

Ask Smithy to build an agent that remembers you across sessions, and follow [Build Your First Skill](build-your-first-skill.md). Smithy first checks whether persistent memory is warranted and suggests a stateless agent if not. His execution plan shows the agent name, mission, optional layers, and onboarding questions; onboarding runs automatically the first time you start the finished agent.

[Validate mode](modes.md#validate) flags helpers that differ from the current templates. Ask [Edit mode](modes.md#edit) to compare the two versions and preserve your local changes before approving an update.

:::tip[Memory agents serve one owner]
A memory agent is designed for one person. In a repository shared with teammates, tell the agent it is a shared repo during onboarding so it keeps `_bmad/memory/<skill>/` and your personal workspace list out of Git. Files inside workspace folders follow your repository's normal Git rules, so keep personal folders outside the repo or add them to `.gitignore`.
:::
