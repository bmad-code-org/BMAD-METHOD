---
title: Moonshot
description: "Use the conversation you're already having to discover a bigger goal and test how close you can get. Use Moonshot on its own or with other BMad skills."
sidebar:
  order: 2
---

**Push for the ridiculous and achieve greatness.**

> “We choose to go to the moon in this decade and do the other things, not because they are easy, but because they are hard…”
>
> — [John F. Kennedy, Rice University, September 12, 1962](https://www.rice.edu/kennedy)

What would you ask for if you didn't have to know how to pull it off?

Moonshot (🚀🌕 `bmad-moonshot`) takes your request, the conversation so far, or the skill you're using and helps you imagine a goal that sounds a little ridiculous. **You can ask the model to help you figure out what to ask of it.** Then you get to push back, take the idea further, and see how close you can get.

## Why Choose a Hard Goal?

Ask for a better family slideshow and a model might suggest music, captions, and a stronger ending. You know how much work went into last year's slideshow. The model knows you asked for one. Neither of you has much reason to imagine anything else.

Watch what happens when you let Moonshot suggest the goal, then follow an idea only you could have supplied.

:::note[Example conversation]
**You** — “At our reunions Grandma used to pass around photos and tell us about the street she grew up on. They tore it down years ago. Last year we put them on a screen. The kids barely looked up. Moonshot this year's reunion.”

**Moonshot** — “What if the kids miss being able to interrupt Grandma and ask a question? Let's aim for something the screen can't give them. **Could the kids take Grandma for a walk down a street that no longer exists?**”

**You** — “She'd love that. The cousins are scattered across three countries, though. Half the kids don't speak her language.”

**Moonshot** — “We could have each household recreate one doorway with a photo, an object, and a story. Or the cousins could build a shared audio walk with recordings in both languages, using live translation to help them interview relatives. What would Grandma recognize with her eyes closed?”

**You** — “The bell on her dad's bakery door. My brother still has it. Wait, could we get the kids to open the bakery again for one afternoon?”

**Moonshot** — “Let's try one customer first. Can a grandchild learn Grandma's welcome, ring the bell, and serve her something she remembers? Ask her what we got wrong. If she starts teaching the next child how it was done, you've got the makings of a reunion.”
:::

Only you knew about the bell. The model helped you remember why it mattered. By the end, you were asking it to help three generations reopen a bakery. Where would you have put that in a prompt for better slides?

## Get a Fresh Perspective

After an hour spent picking photos, even a creative suggestion might still be about slides. When the conversation keeps circling an earlier idea, or you ask for independent ideas, Moonshot can ask three subagents for ideas in parallel. Each gets the underlying need, essential facts and your firm decisions. The earlier pitches and the model's favorite solution stay out of the brief.

- The **Inventor** asks what a new technique or invention could make possible.
- The **Rebel** asks which assumption you could reverse.
- The **Dreamer** imagines the moment everyone would remember and works backward.

Moonshot checks the ideas against the full conversation before showing you the strongest options. If the slideshow is a promise you made to Grandma, say so. Every option must keep it. If nobody wants to install another app, the brief can spell out what everyone already has, such as a phone and the family group chat.

Three extra calls can take more time and use more tokens. Say “work alone” to explore the same questions in the current conversation. Moonshot also does that for a fresh brief or when independent sessions are unavailable or disallowed. You can go straight to an approach you've already picked.

## What the Skill Adds to “100× This”

Ask a model to “make this faster” and you might get a sensible improvement. Ask it to “make this **100× faster**” and it might try something entirely different. Suppose the result is **60% faster**. You missed the target and still gained far more than you would have settled for. Those numbers illustrate the idea.

Moonshot helps you find a target worth trying. It looks at how things used to work, what's possible today, and which limits you and the model still take for granted. It can suggest using new technology, inventing something, changing who participates, or reviving something valuable that the current approach lost.

Consider a shipping decision. Comparing one free-shipping threshold used to take a day. Today's report takes 20 minutes. A 100× speedup would bring that down to 12 seconds. Now give the model a harder job.

```text wrap
Moonshot this. In those 12 seconds, can we compare all 100 thresholds on last year's orders so we can choose one during the meeting? Try a different calculation or a new query engine if that helps. Include setup time and check every answer against the original report. Coach me first.
```

That last question changes what the team can decide in the room. The test also makes it harder to claim a win by hiding work or skipping orders.

During development, the BMad team tested Moonshot across multiple models and compared it with the same tasks run without the skill, including prompts like “moonshot this,” “think better,” and “100× this.” People also tried it in their own work across different fields. Many reported finding improvements they hadn't imagined asking for. The evaluation cases range from practicing jazz piano and organizing a neighborhood party to speeding up a log parser.


## Try It on a Familiar Problem

Moonshot comes with [Core Tools](../start/install-bmad.md). You can start with an ordinary request like “shorten our weekly meeting.” A tighter agenda might help. What would it take to give everyone the hour back?

```text wrap
/bmad-moonshot Eight of us spend an hour every Monday reporting status. Could we give everyone that hour back and still have an owner for every blocker by noon? Count prep time too. Coach me first.
```

**Coach** is the default. Moonshot keeps the first pitch under 180 words by default. You get two or three different approaches and choose what to pursue. Ask for more detail whenever you want it. For this team, the alternatives might look like this.

| Approach | What changes | What could go wrong |
| --- | --- | --- |
| Have people flag only blocked work | Everyone skips routine updates. | A person who doesn't realize they're blocked may stay silent. |
| Find dependencies in the work board | A report pairs stalled tasks with the people who can unblock them. | An outdated board can hide urgent work. |
| Give one person a rotating triage shift | One teammate checks open work and brings together only the people needed for a decision. | The coordinator may spend the whole morning chasing answers. |

Which would you try? If the team keeps its board current, the second option is cheap to test. If most blockers surface in conversation, that same option could be the riskiest.

## Challenge a First Answer

You can also start halfway through a conversation. If you already have ten creative agendas, you may still be assuming the meeting has to stay. Try this follow-up on any answer, draft, or plan.

```text wrap
Moonshot your last answer. What did we both assume was out of reach? What's possible today that wasn't when we first chose this approach? Give me a goal that sounds ridiculous and two very different ways we might pull it off. Coach only.
```

Look at the limits it lists. Correct any it got wrong. If everyone must meet because the group has to vote in person, say so. Now the question becomes how to spend the meeting making decisions while moving the reporting elsewhere. Count that extra work, too.

## Choose the Kind of Help You Want

Suppose the model just suggested a 30-minute agenda for your weekly meeting.

| What you want | What to say | What comes back |
| --- | --- | --- |
| Draw out your own ideas | “Brainstorm with me. Ask me about the most useful meeting I remember.” | A starting point in your own experience. You decide which ideas to explore. |
| Check the answer | “AE on that agenda.” | [Advanced Elicitation](./advanced-elicitation.md) plays out what happens when the agenda runs out of time. Say “AE direct” for just the recommendation and reasoning. |
| Change the goal | “Moonshot this.” | The model might ask what it would take to reclaim the entire hour and still resolve blockers by noon. You choose which possibility to pursue. |

You can ask for both kinds of model work in one turn.

```text wrap
Moonshot our Monday meeting, then use AE direct on each option. Keep the goal of giving everyone the hour back. Find the work we'd be moving onto someone else and show how to test that. Give me one set of choices. Coach only.
```

For example, a rotating coordinator might spend two hours chasing replies. Try timing one rehearsal and checking who still lacks an owner by noon. That gives you a reason to keep, change, or drop the idea before you cancel anything.

## Test the Answer You Like

Continue the meeting example with a copy of last week's board from **before** the meeting. Keep the meeting notes aside as the answer key.

```text wrap
Launch the board approach. Use only the pre-meeting export to predict blockers and owners. Freeze the list, then compare it with the meeting notes. Show every miss. Don't change the board, message anyone, or cancel the meeting.
```

Suppose the report finds four of the five blockers in the notes. The missing one was a supplier delay that someone mentioned aloud. You now know exactly where the board fell short. The “every blocker” requirement failed, even if the report took seconds.

If the report finds all five, you still need to know whether people will accept ownership by noon. Try it alongside one real meeting. Record who acknowledged each blocker, when they did it, and how much work went into preparing the report. Eight people spending 15 minutes apiece on updates would still cost the team two hours a week. Keep the meeting if anything slips through.

## Run Moonshot on Its Own

Say **Launch** when you want Moonshot to choose a testable direction and proceed. It keeps experiments separate from your original work. Launch grants no permission to send messages, publish, deploy, or spend money.

**Software.** Give it a baseline, a representative input, and a behavior it must preserve.

```text wrap
/bmad-moonshot Launch. Our log parser takes 40 seconds on the attached sample. Can it finish in four? Verify the baseline, keep the same output and error handling, and test malformed input. Leave the original untouched.
```

**A finished proposal.** Ask for a second version so you can compare the trade-offs.

```text wrap
/bmad-moonshot Launch. Give me a second version of this pilot proposal that reaches twice as many schools on the same budget. Preserve the citations, show the arithmetic, and flag any work shifted onto teachers.
```

**Learning a skill.** You can use Moonshot entirely in chat.

```text wrap
/bmad-moonshot I've spent a year practicing piano scales alone. Could I sit in with a jazz trio at my birthday next month? I have 20 minutes a day. Coach me in chat and help me hear when I'm ready.
```

If BMad setup is missing, Moonshot offers it once. You can decline and continue with what it can do in chat using the shipped defaults.

## Combine Moonshot with Other Skills

You can add Moonshot while another skill is working, or hand it a finished result. The original workflow keeps its approval steps, citations, and delivery format. Use the following prompts with the relevant skills installed.

### Start with ideas or research

| Try this prompt | What you get |
| --- | --- |
| “Use `bmad-brainstorming` to explore ways to teach debugging. Once I pick one, moonshot it into a ten-minute exercise with no slides.” | A broad set of ideas first, then a short exercise you can rehearse. |
| “Use `bmad-forge-idea` to pressure-test our tool library. If the idea survives, moonshot a pilot that needs no inventory purchases.” | A decision about the idea, followed by a practical test of the biggest cost assumption. |
| “Use `bmad-deep-recon` to research why people abandon onboarding. Moonshot the experiment we could run based on the findings. Wait for my research plan approval.” | Cited findings and a proposed experiment. You can see which claims come from sources and which still need a trial. |

### Push an existing draft further

| Try this prompt | What you get |
| --- | --- |
| “Winston, moonshot this architecture. Can it handle ten times the traffic on the same hardware? Give me a design comparison only.” | [Winston](../agents/winston-architect.md) compares designs and identifies the load test needed to verify the estimate. |
| “Clio, moonshot this keynote. Let the audience discover the conclusion through a live choice. Keep my voice and the 15-minute limit.” | [Clio](../creative/creative.md) revises the talk and gives you a moment to rehearse with a test audience. |

### Put a result to work

| Try this prompt | What you get |
| --- | --- |
| “Use `bmad-party-mode` to debate the Moonshot result from the coordinator's and participants' perspectives. Who takes on extra work?” | A [roundtable](../customize/run-multi-agent-discussions.md) that surfaces trade-offs for the people involved. It supplements the experiment's evidence. |
| “Ask Toolsmith to turn the verified board check into a reusable skill. Keep the missed supplier delay as a test case.” | [Toolsmith](../toolsmith/toolsmith.md) has a concrete task, known limits, and an example the skill must handle. |

## Read the Verdict

Moonshot compares the baseline, target, and actual result. A reviewer challenges the evidence and any assumptions about people using the result. If a separate review is unavailable, Moonshot performs the check in the same conversation and discloses that limitation.

| Verdict | What it means |
| --- | --- |
| **Breakthrough** | The result met the target and passed the required checks. |
| **Partial landing** | A useful gain fell short, a caveat limits the result, or a promising proposal still needs a real-world test. |
| **Hit wall** | A hard requirement failed, a fair test found no material gain, or the evidence ruled out the approach under your constraints. |
| **Verdict withheld** | Evidence or a required review is missing or out of date. Moonshot names the check you still need. |

## Decide What to Keep

You can try another approach, keep selected changes, discard the experiment, or hand the findings to someone else. A handoff can happen in chat. If you want a durable record, say **“Distill this to production intent.”** Moonshot saves the experiment record and a `production-intent.md` file covering what to reuse, what failed, and what to test before adoption.

For the meeting example, the most valuable thing to keep might be the missed supplier delay. Every future proposal to replace that meeting now has a test it must pass.
