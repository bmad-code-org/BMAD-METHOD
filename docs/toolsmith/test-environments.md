---
title: 'Sessions, Models and Cleanrooms'
description: 'Choose where Ghost Evals run, keep the right tools available and save repeatable defaults for your project.'
sidebar:
  order: 9
---

A cleanroom should answer a practical question. If someone installs your skill tomorrow, can they do the job without inheriting your personal instructions?

## Choose the context

| Intended use | Test environment |
| --- | --- |
| A personal assistant that relies on your preferences | Your usual project rules, relevant skills and intended settings |
| A module other people will install | A fresh project with the complete package and its dependencies |
| A team standard with local overrides | One copy with the team defaults and another with the personal override |
| An exercise that must work offline | A deliberately restricted environment with offline behavior in the grading criteria |

A cleanroom keeps unrelated parent instructions, personal history, other skills and inherited connectors out of the trial. Normal capabilities such as file tools, delegation, public research and image generation stay available when the host provides them. Include external connectors only when explicitly in scope.

An early [Holodeck Simulator trial](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/built-with-toolsmith.md#we-accidentally-tested-a-room-without-a-projector) lost the host's image generator during setup. That trial could tell the author whether play continued in text. To test illustrated play, keep the generator available and inspect the image the visitor receives. Report the two results separately.

## Plan a first run

```text wrap
Set up Ghost Evals for this project. Find the interactive sessions you can launch and drive here. I want to watch the trials and revisit them. Suggest a subject model, a driver and a judge. Show me what will run before launching anything.
```

A **harness** is how the person running the test opens a session, exchanges messages and retrieves the evidence. The host you already use may be sufficient.

| Role | What to choose |
| --- | --- |
| Subject | The agent, model, effort and tools your users actually run |
| Driver | A model that can stay in character, keep private facts private and react to the full reply |
| Judge | A reviewer that can inspect the task, conversation, evidence and final deliverable independently |

The coordinating agent can play the ghost. Each trial needs its own fresh interactive subject session. A single prompt sent to a background worker cannot demonstrate how the subject reacts to a changing conversation.

Eval can switch between providers you've authorized for the material. If a fallback host or judge would send private inputs or evidence to another provider outside that scope, Eval asks first.

For a first trial, inspect one opening, one exchange and the saved output. If the host cannot drive an interactive session, ask for the opening and private role brief to try yourself. Count it as a plan until someone actually runs it.

## Check what the subject can see

Use the host's list of capabilities and harmless synthetic probes. For example, give the subject a sample file it should see and put a distinctive made-up value in a parent rule it should never receive. Keep real accounts and unrelated records out of the check.

If private instructions or an unexpected connector reach a trial, exclude that trial and any judgment that depends on it. Correct the environment and repeat the affected comparison. The host enforces permissions. A ghost saying “go ahead” cannot authorize real transactions.

## Save the usual choices

```text wrap
Use bmad-customize to save my preferred session host and models for this project. Run at most two subjects at once. Keep evidence in my private project folder. Leave scenarios and success criteria in the suite.
```

| Choice | Where it belongs |
| --- | --- |
| Shared profile names and project conventions | `_bmad/custom/bmad-eval.toml` |
| Personal paths, available models and preferences | `_bmad/custom/bmad-eval.user.toml` |
| Ghosts, scenarios, comparisons and criteria | The saved test definitions |
| Today's exceptions | The request for this run |

Shared workspaces can supply defaults to projects that inherit them. Elsewhere, configure each project separately. Outside BMad, agree on a private location. Keep credentials out of profiles.

Ask to see the effective values and their sources if a change seems to have no effect. The request takes precedence over saved choices. [Eval Format](../reference/eval-format.md#project-settings) covers all layers and the TOML fields. [Design a gauntlet](gauntlets.md) once the setup fits.
