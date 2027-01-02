---
title: 'BMad Eval'
description: 'Design and run Single, Ghost and Trigger Evals for skills, prompts, workflows and agents. Review the evidence and compare versions.'
sidebar:
  order: 8
---

Tell `bmad-eval` what you're working on and what would convince you to keep a change. You can also ask Smithy for `EVAL`. Bring a skill, agent, prompt or workflow.

“Test my interviewer” opens a conversation about what to check. Eval looks for existing tests, recommends a starting point and asks what matters. “Run the interview suite’s smoke tests once” goes straight to that selection. “Design a test for dropped corrections” returns an editable definition in chat. Ask to save it when you want a file.

You can ask Eval to add cases and run them in one request. For example, “Add a case where someone corrects their preferred language halfway through. Run just that case on both models.” Eval carries the request through without a separate approval step for routine model usage.

```text
bmad-eval, send in the ghosts. Compare my interview skill with the version on dev. Try a rushed expert and a hesitant beginner. Find out where they have to repeat themselves.
```

## Pick the right test

| Question | Technique | Saved input |
| --- | --- | --- |
| What does the skill produce from one request? | [Single Evals](single-evals.md) | `cases.json` |
| What changes when someone reacts to each reply? | [Ghost Evals](ghost-evals.md) | `gauntlet.json` |
| Should this skill load for these requests? | [Trigger Evals, isolated](trigger-evals.md) | `triggers.json` |
| Which skill loads when the whole install is available? | [Trigger Evals, installed matrix](trigger-evals.md#test-the-full-installation) | `trigger-matrix.json` |

Use fixed inputs when you already have everything the skill needs. When the skill must draw information out of a person, [see what a fixed test misses](ghost-evals.md). Save one definition or combine techniques in a [mixed suite](../reference/eval-format.md#mixed-suites). The full-install matrix is the installed scope of Trigger Evals.

## Set up a project

[Choose an environment](test-environments.md) that resembles the one your users have. Eval checks which capabilities and models your host offers. It helps choose the workspace, subject models, a driver for simulated users, an evaluator, concurrency and a private location for evidence. It asks about missing choices as they become relevant. If pricing is unavailable, expect a count of trials and an unknown price. You can request setup without launching anything.

```text
Set up Ghost Evals for this project. Find out which sessions you can drive here and recommend a setup. Keep local paths personal.
```

Use `bmad-customize` to save team defaults in `_bmad/custom/bmad-eval.toml` or personal preferences in `_bmad/custom/bmad-eval.user.toml`. You can also keep the choices specific to this run. See [settings and precedence](../reference/eval-format.md#project-settings).

## Single Evals

```text
Compare our summarizer with the bare model on these two reports. Run each three times. Check what it leaves out and flag any tentative decision it presents as final.
```

Each trial gives a fresh subject one input. In this example, two reports across two versions with three repeats produce 12 outputs per subject model. The bare model gets the same inputs without the tested skill or its companions. Eval looks at the actual deliverables and any consequential actions. Repeating the same task helps distinguish a consistent change from a lucky result.

## Ghost Evals

[Design a ghost gauntlet](gauntlets.md) when you want to repeat a conversation with different people or builds. A **ghost** is a simulated human with a goal, a perspective and private knowledge. A **driver** plays that person. The **subject** is the agent actually running your workflow. A **gauntlet** is a reusable set of scenarios, ghosts and comparisons.

```text
Plan only. Compare the current brainstorming skill with last week's version. One first-timer is shy about suggesting ideas. A returning organizer already has a plan. Both hate icebreakers. See if their veto survives into the final notes.
```

One scenario with two ghosts, two builds, one subject model and one repetition gives four subject sessions. The technical plan shows how and where the sessions run, who plays the ghosts, how to stage each build and who checks the results. It counts separate driver and reviewer sessions too.

A ghost might withhold the budget until asked, reject a suggestion or quit. To test recall, have the ghost give the budget only once. If success means the memo is ready to send, let the ghost read it and decide. The driver gets the private brief, stopping condition and turn limit, then chooses the next move after seeing the complete reply. Each trial starts a fresh interactive session and keeps it through delivery. Eval saves the exchanges and outputs for review, then grades the batch together.

### What makes a room clean?

For a personal workflow, keep the project rules and companion skills you use every day. For a skill you plan to share, Eval recommends a **cleanroom**. It tests the complete installation as a new user would receive it, without your parent `AGENTS.md`, private history or unrelated skills.

Keep native research, image generation, file tools and delegation available unless a scenario calls for restrictions. An illustrated guide needs a trial that delivers an image. A session without image generation can test the text fallback, but the illustration remains untested. Eval tries another suitable setup or explains how to verify what’s missing. If you can’t run sessions yet, you still get an opening and a private brief for the driver.

Include external connectors only when you explicitly choose them for the test. Eval checks effective access without reading unrelated live data and excludes contaminated results.

A simulated approval never gives a real agent permission to spend money or change a live account.

## Trigger Evals

Keep credentials in the host. Exclude login files and secret values from staged inputs, traces and reports.

Start with requests that should load one skill and plausible near misses. Then run a **trigger matrix** with the intended skills installed together. Look for misses and cases where a sibling wins. A routing probe measures selection. Treat suspected collisions as hypotheses until you see which skill loads. If you use reply markers, agree on a separate reply for “no match.” A missing marker can also mean the probe failed. Some hosts list only skill names. If “send in the ghosts” goes unrecognized, try “bmad-eval, send in the ghosts” as a separate control. Use a real task to see how the selected skill behaves.

```text
Check whether my release skill fires for release notes but stays quiet for blog edits. Then run those requests against the whole install and show which skills compete.
```

## Test a customization

Ask Eval to inspect the effective settings first. A personal setting might mask a team default. Lists may combine entries from both sources. Compare two private copies on the same inputs. Remove just the personal override from one copy so the team setting takes effect. Include one example that should improve and one that should stay unchanged. If you decide to switch, ask `bmad-customize` to remove your personal `workflow.review` override and verify the inherited value.

## Review and rerun

[Grade the result and the interaction](grading.md) separately. Single Evals and Ghost Evals share a [rubric and results format](../reference/eval-format.md#shared-rubrics). Verify exact obligations directly. Ask an independent judge to explain subjective ratings with references to turns and files. Compare the individual dimensions even if you also request an overall score.

If the score surprises you, grade an actual excerpt alongside the judge. A handoff note can mention every volunteer and still turn an offer into an assignment. Decide which mistakes should change the rating.

Ask for a written report or portable JSON run records when you need them. Follow a finding to the conversation and work it produced. For Ghost Evals, check whether the driver behaved plausibly. A ghost volunteering every answer can hide a weak interviewer.

```text
Rerun only the rushed expert. This time, reveal the budget only if asked. Compare both builds again and show me the first turn where the results diverge.
```

If a serious mistake earned a passing score, compare the grade to your own judgment of the output. To improve a weak test, try a plausible broken result and a known good example. If both pass, refine the criterion before comparing builds. For iterative changes to the subject use [BMad Optimize](bmad-optimize.md).

The original run remains available. You can also ask Eval to regrade the same evidence using a different rubric without reopening the subject sessions.

## Reuse an existing suite

Point Eval at your cases, trigger queries or saved results. Include any choices you used to pass as command flags, such as the baseline and the number of repeats. Eval can [replay fixed follow-ups](../reference/eval-format.md#cases) from an existing suite.

If you are replacing the CLI, finish interrupted jobs with the original runner and inputs first. Follow the [upgrade steps](install-toolsmith.md#upgrading-an-existing-installation) to preserve evidence and move your settings. Eval can review archived reports but cannot continue a legacy CLI job.
