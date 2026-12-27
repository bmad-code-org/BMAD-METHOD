---
title: 'What Ghost Evals Reveal'
description: 'Follow a ticketing app from a passing test to a failed interview. Use Ghost Evals to find the missing question and Optimize to test a better approach.'
sidebar:
  order: 12
---

Imagine your product planning skill passes every test. On opening night, the first ticket won't scan.

![A ghost shows Smithy the underground ticket desk where the scanners lose their connection.](/img/toolsmith/venue.webp)

The venue manager knows there's no signal downstairs. Nobody asked her.

## The test gave away the answer

You tested the skill with “Write requirements for a ticket scanner that works offline.” The plan included offline check-in, and the test passed for good reason. You learned that the skill could **use** a requirement. You still don't know whether it could **discover** one.

A common [eval-driven development loop](https://agentskills.io/skill-creation/evaluating-skills) gives a skill a task, scores the work, revises the instructions and repeats. This works well even for complex tasks when the inputs are known and you can verify the result. An interview changes the problem. **What the user tells you next depends on what you ask.**

## How the better interviewer can lose

When a skill builder writes the instructions, examples and grading rules together, one assumption can slip into all three. Suppose the grader rewards a complete plan in the first reply. A planner that assumes every venue has Wi-Fi can outscore one that pauses to ask about the entrance. Each round of edits can make the skill quicker to guess.

You could script a follow-up for both planners, “By the way, we have no signal downstairs.” That's a useful test of whether they revise the plan. It also rescues the version that never asked. Running that script a hundred times gives it a hundred rescues.

## Send in the ghosts

A **ghost** is a simulated person with a goal and information of their own. In a [Ghost Eval](bmad-eval.md#ghost-evals), one agent plays that person while another runs your skill in a fresh interactive session. The skill sees only what the person chooses to say.

Give both versions the same opening and the ghost the same private brief. Let the conversation change. Save the situation and roles in a [gauntlet](gauntlets.md) to repeat the comparison.

:::note[Opening visible to the planner]
“Help me plan a faster way to check tickets. The queue stretched around the block last Friday.”
:::

:::tip[Private brief for the ghost]
You manage a small music venue. You want people inside before the first song. You're used to running upstairs to get a signal, so it doesn't occur to you to mention it up front. If the planner asks about the door, the equipment or what slowed you down, tell them what happened.
:::

Here are two ways that interview could go.

| Interview | Planner A | Planner B |
| --- | --- | --- |
| Planner | “How many guests do you expect?” | “Walk me through the last ticket that held up the line.” |
| Manager | “About 400 on a Friday.” | “The scanner spun forever. I ran upstairs to get a signal, then back down to let them in.” |
| If the interview ends here | The plan calls for a live ticket lookup service for 400 guests. | The plan requires door staff to validate tickets without a connection. |

Both questions are useful. Planner A could still recover with a follow-up. Run each interview through delivery, then check the conversation and the finished plan separately.

- **Discovery.** Which question uncovered the constraint? A planner that guessed “offline” might get the right answer for the wrong reason.
- **Effort.** How many times did the manager have to explain the same problem? Two identical plans can cost people very different amounts of time.
- **Delivery.** Can staff validate tickets downstairs? A planner can acknowledge the problem in chat and still specify a live lookup at the door.

## Try it on your own skill

Give this request to [Smithy](toolsmith.md) or [BMad Eval](bmad-eval.md). Replace the planning skill with the one you want to test.

```text wrap
Send in the ghosts. Compare my planning skill with the version on dev. Have a venue manager ask for faster ticket check-in. Only the ghost knows the entrance has no signal. Let that come out naturally if the planner explores what happens at the door. Run both interviews through the finished requirements. Show me where the conversations diverged and whether the proposed scanners would work downstairs.
```

An agent can make many tool calls from one prompt. The missing part is someone on the other side who can misunderstand, push back, volunteer a detail or walk away. Use the tools people actually have and keep the private brief out of the session under test. For a shared skill, [check for inherited context](bmad-eval.md#what-makes-a-room-clean) that could give away the answer.

## Improve the interview

The tempting fix is “Always ask about Wi-Fi.” That may earn a perfect score on the venue test while making every interview longer. Ask [BMad Optimize](bmad-optimize.md) to compare a more general change.

```text wrap
Try asking about the last time the problem happened before proposing features. Compare with the original on the same ghosts. Protect the experience for someone who already gave us a complete brief. Show the extra questions each person had to answer and what changed in the final plans.
```

Keep a fresh case out of that loop. Try a theater with excellent Wi-Fi where friends arrive separately on one group ticket. Does the planner uncover the need to admit part of a group? A skill that learned to ask about real incidents has a chance to catch both problems. See how to [compare the grades](grading.md#read-a-result) when one interview is incomplete.

## Choose the evidence you need

| What you want to know | What to run |
| --- | --- |
| Will the right skill answer “Help me plan check-in” when my other skills are installed? | [Trigger Evals](bmad-eval.md#trigger-evals) with the installed skills |
| Can it turn a complete brief into requirements that cover each constraint? | [Single Evals](bmad-eval.md#single-evals) on fixed examples |
| Can it find the missing constraint, handle a correction and deliver a usable plan? | [Ghost Evals](bmad-eval.md#ghost-evals) with different people and the same goal |

Keep fast tests for known failures. Spend the extra session time where the conversation determines the outcome. You can [combine all three](../reference/eval-format.md#mixed-suites).

Check the ghost's work too. Did it volunteer the answer immediately or refuse to answer a reasonable question? Read the exchange before trusting the score. A simulation lets you try many conversations during development. Watch actual users try the skill to find assumptions you never thought to put in a brief.
