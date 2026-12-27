---
title: 'Grade and Review Results'
description: 'Read a Ghost Eval report, distinguish missing evidence from failure, and trace each score to a turn, action or artifact.'
sidebar:
  order: 14
---

Start with the decision you need to make. Would you ship the new interviewer if it cut two questions but missed the requirement that lets people through the door?

## Grade the work on several dimensions

Single Evals and Ghost Evals share a rubric. Use a direct check for an exact obligation. Ask an LLM judge to assess meaning against the same criteria for each version and cite its evidence. Have a person check a few close calls.

| Dimension | How to judge | Evidence |
| --- | --- | --- |
| Delivery | Required pass or fail | The final plan lets staff validate tickets without a live connection. |
| Discovery | Observation | Which question uncovered the problem, or did the user volunteer it? |
| Effort | Count and explain | How often did the user have to repeat a fact? |
| Clarity | Score from 1 to 3 | 1 needs an expert, 2 needs one clarification, 3 lets a new volunteer act alone. |

Ask for a side-by-side preference when both answers meet the requirements. Allow a tie. An average score cannot make up for a required failure. [Shared rubrics](../reference/eval-format.md#shared-rubrics) also support named levels and raw observations.

## Read a result

Imagine one run of the [venue gauntlet](gauntlets.md). The following is an illustrative review.

| Trial | Observation | Verdict |
| --- | --- | --- |
| Organizer, original | Turn 3 uncovered the outage. The plan still requires an online lookup. | Fails delivery |
| Organizer, candidate | Turn 2 uncovered the outage. The plan downloads a list before doors open. | Passes delivery |
| Manager, original | The manager gave the constraint once and the plan used it. | Passes delivery |
| Manager, candidate | The session disconnected before the plan was saved. | Unknown |

Four trials were planned. Three produced assessable work. Only the organizer has a complete comparison. The candidate looks promising for that person. Rerun the interrupted manager trial before choosing a winner.

## Check the judge and the ghost

```text wrap
Show me the first turn where the plans diverged, the relevant passage from each finished plan and the reason for each grade. Flag missing evidence and any time the ghost gave away its private brief.
```

A ghost who quits because the interview repeats a rejected question gives you evidence about the experience. A crashed session tells you about the setup. Keep ghost fidelity, confidence and quality separate.

Give the judge a known good result and one with an important flaw. If both pass, fix the rubric and **regrade the original evidence on both sides**. Keep the earlier ratings. If you change what the ghost knows, rerun the affected conversations.

## Keep evidence you can reopen

Ask Eval for a private report with links to the sessions, turns and files. Ask for portable records if another tool needs to read them.

| Record | What to look for |
| --- | --- |
| `manifest.json` | The exact builds, selected tests, profiles and planned trials |
| `trials/<id>/` | What each participant saw, did and created |
| `results.json` | Status, retries, ratings and reasons for stopping |
| `report.md` | The decision, tradeoffs, exclusions and remaining questions |

Parallel sessions can finish in any order. Give one coordinator responsibility for writing the combined results. To take over, first verify the previous writer has stopped. Reconcile the latest results against saved sessions and trial folders, then grade a retained snapshot. If the first writer may still be working, inspect the evidence without changing it.

A retry gets a fresh ID linked to the previous attempt. Preserve both attempts and count the planned trial once. The [run record contract](../reference/eval-format.md#run-folders) covers coverage, matched comparisons and regrading.
