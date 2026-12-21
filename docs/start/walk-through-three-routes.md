---
title: 'Walk Through Three Routes'
description: 'Tutorial: build three new projects of different sizes, from a quick build to the full planning route, and see how BMad sizes the planning to the work.'
---

This walkthrough builds three new projects of different sizes so you can see how BMad matches the amount of planning to the scope and risk of the work.

| Part | The work | Route | Time |
| --- | --- | --- | --- |
| [1. Quick build](#part-1-quick-build) | A single-page meeting cost timer | Straight to `bmad-agent-dev` | About 15 minutes |
| [2. Product Owner route](#part-2-product-owner-route) | A small web app with a few stories | [Sofia](../agents/sofia-po.md), the Product Owner, then build | About an hour |
| [3. Full route](#part-3-full-route) | A company tool with several epics | Brief, PRD, UX, epics, shared architecture, stories, one epic built, retrospective | About 2 hours |

Jump to the part that matches your work, or run all three in order.

:::note[Before You Start]
Each part is a separate new project. Give each part its own Git repository with at least one commit, then [install BMad and run `/bmad setup`](./install-bmad.md) inside it. Setup shows one summary of proposed settings; say "Accept them as they are." After setup, it may suggest a tour, a star for the repository, and `bmad-project-context`; skip them for now. Putting all three in one shared repository would cause later parts to build on top of earlier code. Parts 2 and 3 build Python apps, so make sure Python 3 is installed too.
:::

## Terms You'll See

| Term | Meaning |
| --- | --- |
| Initiative | The top-level folder that holds the planning documents and tickets for a product or feature set, usually split into several epics. Part 3 uses one. |
| PRD | Product requirements document: what the product must do and what stays out of scope. An epic PRD covers one epic. |
| Epic | One cohesive capability of an app, made up of one or a few stories. A small app can be a single epic with its own folder, as in Part 2. |
| Epic inception | The just-in-time planning pass right before you build an epic, when Sofia expands its outline, checks whether it needs an epic PRD, UX, or architecture, and writes its refined stories while later epics stay light. |
| Story | One bounded piece of user-facing behavior you verify end to end as one unit, even if building it takes more than one coding session. |
| Built | The code for a story is written, tested, reviewed, and committed, ready for you to check. |
| Done | You checked a built story yourself and told Sofia to mark it done. |
| Step-by-step, freeform, or fast | Step-by-step and freeform work through each section with you; fast drafts everything for you to correct. This walkthrough always picks fast. |

## How the Steps Work

Most steps follow the same pattern:

1. Ask `/bmad What's next?`
2. BMad recommends the next skill. Say "Yes," unless the step gives you a different reply.
3. When the skill asks for details, paste the step's text block if one is shown.
4. Answer its follow-up questions using the notes in that step. One message often asks several things; put all the matching replies in one answer.

BMad often ends with "Start a fresh chat (or compact) before continuing." On your own work, take that advice, so each agent reads your written files instead of a long conversation. In these walkthroughs, "Yes" starts the skill in the session you are in, so open a new session only where a step says so. If BMad names a different agent than the step does, name the one you want, as in "Start Sofia here."

The first step of each part uses its own prompt instead of `What's next?`. Start each part in a new chat session; "new session" and "fresh chat" mean the same thing on these pages. Within a part, each step notes whether to stay in the current session or open a fresh one. BMad determines what comes next from the files already in your repository.

Because agents phrase questions differently on each run, treat these notes as guidance rather than a literal script. Follow the notes for choices that change the walkthrough outcome, and accept the agent's recommended default for everything else. If it asks something the notes don't cover and recommends nothing, say "Take your suggestions or the simplest safe option."

Your coding tool asks permission before running commands it has not seen before, such as test suites or browser checks. Approve those commands so verification steps can run.

## Part 1: Quick Build

A single, self-contained change or small app goes straight to `bmad-agent-dev`. It drafts a quick spec if none was supplied, writes the code and tests, runs its checks and review, and commits locally with no initiative folder.

The project is a single web page that shows how much a meeting is costing in real time. Start with:

```text wrap
/bmad I want a fun web page that shows how much a meeting is costing while it runs. What's next?
```

BMad recommends `bmad-agent-dev` because this is one self-contained build. Say "Yes." Paste these details with your first reply so it builds from your requirements:

```text wrap
I type how many people are in the meeting and their average hourly pay.

I press Start, and a big number counts up the cost, second by second.

Buttons to pause and reset.

When it passes 100, 500 and 1,000, show a funny message.

One page that opens in my browser. Nothing to install.
```

If it asks a few quick questions or drafts a concise `spec-<slug>.md`, confirm the behavior and tell it to build (or if you choose its fresh-session handoff option, open a fresh chat and run the printed `/bmad-agent-dev <spec-path>` command). Supplied specs or tickets go straight to code, tests, review, and commit without an upfront code plan; plain prompts draft a quick spec first so you agree on behavior before source or test changes. At the end you have a working meeting cost timer you can open in your browser.

## Part 2: Product Owner Route

A web app with several connected features needs ordered stories so each build fits cleanly into the last, but one clear hobby idea does not need a PRD, formal UX specs, or a shared architecture document. BMad treats it as one epic: Sofia, the Product Owner (`bmad-agent-po`), writes the epic's numbered requirements, splits it into a few stories with their acceptance criteria, and you build them one at a time.

### 1. Write the Epic and Its Stories

In a fresh repository, tell BMad about the app:

```text wrap
/bmad I'm starting a small meeting room booking web app as a hobby project.
```

BMad sizes it as one epic and recommends Sofia, or [John](../agents/john-pm.md), the Product Manager, for a short epic PRD first. The block below settles the rules, so either way, in the same session, say "The rules are settled. Start Sofia here, and plan it as one epic with a few stories." Without the last part, Sofia may plan an app this small as a single story; on your own project, let her choose. When she asks for the rules, or what would show it worked, paste:

```text wrap
A simple web page where office staff can see which meeting rooms are free today, and book one.

Five rooms: Room 1-5, seating 4, 4, 6, 8 and 12.

To book, you click a free slot and give your name, a meeting title and a length from 30 minutes to 2 hours.

Two bookings in the same room must never overlap. A meeting ending at 11:00 and one starting at 11:00 is fine.

If two people book the same slot at the same moment, one wins and the other sees "This slot has just been booked."

Tech: Python with FastAPI, a SQLite database, running on my own computer.

Not included: login, repeat bookings, editing, cancelling, time zones, mobile.

It's a hobby project.
```

Then guide her replies:

- When she lists the assumptions she made, say "All fine."
- If she asks which hours can be booked or which lengths are allowed, say "08:00 to 18:00 in 30-minute slots. Lengths of 30, 60, 90 or 120 minutes."
- If she asks whether past slots can be booked or whether bookings must finish by 18:00, say "No, slots that have passed can't be booked. Bookings must finish by 18:00."
- If she asks whether a slot passes when it starts or ends, say "Starts."
- If she asks what happens when a length runs into the next booking, say "Refuse it with a clear message."
- If she asks whether a booked slot shows who booked it, say "Show the name and title."
- If she asks what someone with an out-of-date page sees, say "They see 'This slot has just been booked.'"
- If she asks who can open the page or where it runs, say "Everything runs on my computer, with no deployment yet."
- If she asks what proves it worked, say "It worked if I can book a room in my browser and nothing is ever double-booked. I'll check that by trying it."
- When she proposes the stories and asks you to confirm her choices, say "Your recommendation is fine. Everything runs on my computer, with no deployment yet."
- When she shows each story's acceptance criteria and asks you to approve them, say "Yes."

The epic's folder, such as `_bmad-output/epic-meeting-room-booking/`, now holds the epic with its numbered requirements, `tickets/tickets.toml` with the stories in build order, and a story file with the acceptance criteria for each. Sofia commits them.

### 2. Build Story 1

In a new session, ask `/bmad What's next?`. BMad suggests `bmad-agent-dev` for story 1; say "Yes." Then:

- If `What's next?` offers to merge the previous story first, say "Yes." If the build has not started after that, say "Start the build here."
- If it reports uncommitted changes (such as BMad setup files), say "Commit them first," even if it recommends leaving them. If it asks which branch to build on in the same question, add "Take your recommendation on the branch."
- If it asks which branch to build on, accept its recommendation. It may put each story on its own branch, and may merge the previous one into `main` first; step 4 merges what is left.
- If it asks a clarifying question on a detail the story left open, take its recommendation.
- If it asks whether it may use subagents, say "Yes."
- Refined stories build directly without an upfront code plan; if it pauses on an open question or draft spec, confirm it so implementation runs.

You get working code, tested and committed, with story 1 marked `built`. If the build's last message doesn't say how to run the app, ask "How do I run the app?" Start the app, open the address in your browser, and try what the build says to check. If the story you built includes booking, book a free slot and reload the page to confirm the booking persists. Slots that have already started can't be booked, so nothing can be booked after 17:30; check it before then.

### 3. Mark Story 1 Done

In a new session, ask `/bmad What's next?`. Whatever BMad suggests first, often building story 2 or reviewing story 1 with `bmad-walkthrough` (which takes you through the code change), mark story 1 done before moving on: say "I checked it in my browser. Mark it done with Sofia." If Sofia then offers to merge the branch, you can leave it for later; if she asks to set the epic's status, accept her recommendation.

Story 1 is done and story 2 is next. Repeat steps 2 and 3 for each remaining story. To check the story where two people book the same slot, open the booking form for the same free slot in two browser tabs, fill in both, then submit one and then the other: the second tab shows "This slot has just been booked." When the final story is done, BMad suggests a retrospective and then closing the epic with Sofia. Part 3 walks through both, so you can skip them here and go to step 4.

### 4. Merge the Work into Main

The builds may leave stories on their own branches, so `main` may not have the whole app yet. BMad may merge some of them along the way; your coding tool's agent merges the rest when you ask. When the final story is done, in a new session:

```text wrap
Merge my work into main.
```

It merges the branches into `main` on your computer, leaves you on `main`, and keeps the story branches. Run `git branch --show-current` to confirm you are on `main`. For team branching habits and pull requests, see [Branches and Pull Requests](../build/build-and-verify.md#branches-and-pull-requests).

## Part 3: Full Route

Now build the same concept as a company-wide tool, close to the [room booker](./how-bmad-works.md#the-example-app) used across these guides. Multiple offices, more screens, and two user roles (staff and office managers) mean more can collide, so each planning step catches decisions that later sessions would otherwise guess differently. At the end you build one epic and run its retrospective.

In this walkthrough, UX design runs before Sofia writes the initiative so her requirements draw from the finished screens. [Plan a Feature as a Team](../scenarios/plan-a-feature-as-a-team.md) shows the other order, where Sofia writes and slices the initiative first.

### 1. Start a New Initiative

In a fresh repository set up with BMad, start the initiative:

```text wrap
/bmad Start a new initiative called company-room-booking. It's the meeting room booker grown into a tool for a whole company. I want the full path: brief, PRD, UX, then initiative, epics, architecture, stories and build.
```

Creating the initiative sets it as active, so every planning document and ticket in this repository lands in that folder by default. BMad lists the steps it will follow, sometimes with architecture before the initiative, and suggests [Mary](../agents/mary-analyst.md) for the brief. Whatever order it lists, follow the steps below; each one says which agent to start. If it asks where the existing booker is, say "There is none. Start from scratch." That reply may also settle a question about its order and start Mary.

:::tip[Outside This Walkthrough]
In real projects you do not need to name every document up front. Tell John, the Product Manager, what you are trying to achieve, and he proposes the planning document that fits and explains why. Part 3 names the brief and PRD so every reader gets the same run.
:::

### 2. Write the Brief

A brief is a one- or two-page summary of the product, why it matters, and who it serves. Mary, the Business Analyst (`bmad-agent-analyst`), writes it. If she has not started yet, ask `/bmad What's next?` in the same session and say "Yes." When she asks you to describe the product or for a brain dump, paste:

```text wrap
I'd like a brief, and let's go fast.

The idea: a meeting room booking tool for our whole company. About 300 staff across three offices.

The problem: people waste time hunting for rooms, rooms get double-booked, and booked rooms often sit empty because nobody turns up.

Who it's for: all staff, plus office managers who look after the rooms.

What success looks like: no double bookings, and anyone can find a free room in seconds.

Not in the first release: checking in at the room to free rooms nobody turns up for.

It's an internal tool.
```

- Answer her follow-up questions with sensible details. If she asks about integrating with a company calendar, say "No, standalone."
- When she reviews her assumptions or reviewer findings, accept her suggestions. If she shows a table of wording edits, say "Apply them all."
- When she presents the draft, say "Make it final."

### 3. Write the PRD

A PRD (product requirements document) spells out what the product must do and what stays out of scope. In the same session, ask `/bmad What's next?`. BMad suggests John, the Product Manager (`bmad-agent-pm`); say "Yes." He is still in fast mode from the brief, so he may ask a few questions first or draft the whole PRD straight away. Either way, paste this, and he builds the PRD around it:

```text wrap
Build the PRD from the brief, and let's go fast.

No accounts or passwords in the first release. The offices, rooms, and people are already loaded, each person with a home office and some marked as office managers. You use the app by picking your name.

Each person sees their own bookings in a built-in calendar, by day and by week.

Each office has its own rooms. Staff see their own office first.

Office managers can add, edit and close rooms.

Works on a laptop and a phone.

Tech: Python with FastAPI and a SQLite database, running on my computer.
```

Include these specifics when asked (or paste them together with the block above):

- Offices: London, Manchester, and Leeds, with 10 to 15 rooms each.
- A booking has a room, time, length (15 minutes to 4 hours), title, and attendees.
- Overlaps are never allowed.
- Anyone can see a booking's room, time, title, and who booked it.
- Check-in, visitors, catering, desk booking, and external calendar links are not included.

If John points out that 300 staff cannot reach an app running on your laptop, say "My computer is for building and testing. Leave hosting to the architecture." If he flags that anyone can pick anyone else's name, say "That's fine for the first release. Sign-in comes later." When he shows the draft or starts walking through assumptions, say "Make it final." He records any skipped items as open assumptions. The PRD also maps out the epics, which Sofia starts from in step 5.

### 4. Design the UX

UX design defines how the app looks and how people move through it. In the same session, ask `/bmad What's next?`. BMad suggests [Sally](../agents/sally-ux-designer.md) (`bmad-agent-ux-designer`); say "Yes." She reads your brief and PRD first and may draft the UX from them straight away. Either way, paste this, and she builds the design around it:

```text wrap
Let's go fast. It's an internal tool.

Main screen: today's rooms in my office, free and booked, like a calendar.

Booking takes three taps or fewer.

On a phone, show the next free rooms as a list, not a calendar.

A My bookings calendar for each person, by day and by week.

An admin screen for office managers to manage rooms.

Use our company colors: navy and white.
```

- If she asks about the front-end stack, say "No preference, keep it simple."
- When she walks through her design decisions, accept her suggestions.
- If she offers a review pass or interactive mockups, say "No."
- If she asks you to confirm the documents are final, say "Final." She may finalize them on her own.

Sally produces `EXPERIENCE.md` describing how the app behaves, alongside `DESIGN.md` capturing visual tokens and styling rules, and an index file that links the two.

### 5. Write the Requirements and Split Them into Epics

In a new session, ask `/bmad What's next?`. BMad suggests Sofia, or [Winston](../agents/winston-architect.md) for the architecture first; either way, say "Start Sofia here." She distills the brief, PRD, and UX documents into numbered requirements in the initiative, then splits the work into epics.

- When she lists the assumptions she made, say "All fine."
- If she asks where the list of people comes from, say "A seed file for now."
- If she finds that the documents disagree on searching by room size or capacity, say "Show capacity on each room, no filter in the first release." For other disagreements she has no recommendation on, say "For the others, leave open."
- If she asks who owns the success numbers, say "The office managers own the adoption numbers and the stop signal." For any other open decision, accept her recommendation.
- When she proposes epics (she starts from the epic map in the PRD), say "Yes. Make the first epic offices and rooms, because nothing can be booked until the rooms exist. Put deployment in a later epic of its own." Without that last sentence, epic 1 cannot close until the app is deployed.
- She saves the epics and commits the plan, sometimes straight away. Check that offices and rooms comes first and deployment is an epic of its own; if not, send that reply again.
- If she shows the epics first and asks to save them, or recommends changes, say "Looks good, save it."
- If she offers to start the shared architecture right away, say "Not now." You will do that in a fresh session.

### 6. Settle the Shared Architecture

Shared architecture records the technical rules every epic must follow so separately built parts fit together cleanly. Your epics all share the same people, rooms, booking rules, and calendar data, so settle them now. In a new session, ask `/bmad What's next?`. BMad suggests John for an epic PRD of the first epic, or Winston (`bmad-agent-architect`); either way, say "Start Winston here, for the shared architecture document." He may open with a few design questions. Paste the block below; if he asked questions, add "On your questions, go with your leans." (his recommended answers).

```text wrap
Let's go fast. I only need the architecture document, nothing else.

This is a walkthrough, so please skip the reviewer gate.
```

:::caution[Keep "skip the reviewer gate"]
Without that line, three reviewer agents audit the architecture draft, which can take more than 20 minutes. On a real project you would let them run. If reviewers start anyway, say "Stop. Skip the reviewer gate."
:::

- When he shows the draft and asks you to confirm his assumptions, or lists the calls he is least sure of (such as access rules or front-end libraries), say "Fine."
- If he offers slides or extra diagrams, say "No."

He saves the document in the initiative folder, usually without committing it, and points you to a fresh chat. Sofia adopts it into your plan in the next step.

### 7. Plan the First Epic's Stories (Epic Inception)

Because epics start as thin outlines, you prepare each epic just in time right before building it, a step BMad calls **epic inception**. Later epics stay light until their turn arrives so lessons from epic 1 can still reshape them.

In a new session, ask `/bmad What's next?`. BMad suggests Sofia to adopt the architecture, and may name John for the inception after that; say "Start Sofia here." Sofia adopts it and then runs epic inception on the first epic.

- If she asks whether to fix or accept each conflict, say "Accept them all and commit. Then refine the offices and rooms epic." On a real project, have Winston fix the architecture first.
- If she offers to fix them herself in the plan instead, say "Side with the architecture." Between the PRD and the UX documents, pick the option that leaves the UX documents unchanged.
- If she offers to commit the architecture and re-slice (re-split) the epics it changed, say "Both." When she shows the re-slice, or asks to commit with no re-slice, say "Yes. Then refine the offices and rooms epic."
- If she offers an epic-level PRD with John, epic UX designs with Sally, or epic architecture with Winston in a fresh chat first, say "Skip the epic PRD and fill the epic in from the initiative and UX, keeping it light for this walkthrough. Use the simplest default for each question."
- When she shows those defaults and asks to commit them and draft the stories, say "Yes to both."
- If she suggests a fresh chat before planning the stories, say "Plan the stories here."
- When she proposes the stories, say "Two stories, both running on my computer, with no deployment yet." Without that last phrase, she may include production deployment in story 2, which is outside this local walkthrough.
- When she shows the stories and asks to save the breakdown and refined story files, say "Yes."

### 8. Build Both Stories

Run this step once per story. In a new session, ask `/bmad What's next?`. BMad suggests `bmad-agent-dev` for the next ready story; say "Yes." Then:

- If it reports uncommitted changes (such as BMad setup files), say "Commit them first."
- If it suggests a new branch for the story, or asks which branch to build on, accept its recommendation. For story 2, that may first bring story 1 into `main`.
- If `What's next?` offers to merge the previous story first, say "Yes." If the build has not started after that, say "Start the build here."
- If it asks a clarifying question on a detail the story left open, take its recommendation.
- Refined stories build directly without an upfront code plan; if it pauses on an open question or draft spec, confirm it so implementation runs.

:::tip[Want to tailor how builds run?]
If you ever want to adjust how `bmad-agent-dev` writes tests, handles review depth, or enforces team conventions, invoke `bmad-customize` and describe what you want changed. See [Customize BMad](../customize/customize-bmad.md) for examples.
:::

To verify the finished story, ask "How do I run the app?" Start the app and walk through the checks the build lists in your browser at the widths it names, such as laptop and phone, sometimes tablet too (using your browser's responsive device mode). If the app cannot pick a person yet, the build tells you how to act as one by hand, for example by setting a cookie in your browser's developer tools. Sofia may ask about those checks before closing the epic.

Then open a new session and ask `/bmad What's next?`. BMad suggests checking the story by hand or reading it with `bmad-walkthrough`, sometimes a code review; say "I checked it at laptop and phone width. Mark it done with Sofia." (Name the widths you checked.) Repeat the step for story 2.

### 9. Run the Retrospective, Then Close the Epic

Once both stories are marked done, run the retrospective to evaluate the finished epic as a whole against what it set out to deliver. In a new session, ask [Amelia](../agents/amelia-dev.md):

```text wrap
/bmad-agent-dev run the retrospective on the offices and rooms epic
```

She proposes cited agent-environment improvements (automated checks, `REVIEW.md`, `CONTRIBUTING.md`, `TESTING.md`, `GLOSSARY.md`, or `AGENTS.md` updates and pruning) along with an epic verdict, and leaves team discussion off unless you ask for it. Approve any environment diffs you want (or skip them) and confirm the verdict. The compact retrospective is saved inside the epic's folder.

Next, in a new session, ask Sofia to validate the epic against its requirements and completion criteria and close it, as described in [Finish an Epic](../learn/finish-an-epic.md):

```text wrap
/bmad-agent-po close the offices and rooms epic
```

She checks each completion criterion first. If she asks how to handle open items, take her recommendations, then say "Close it." If she notes that the epic expects a deployed app, say "Close it for running on my computer and move deployment to a new epic." If any check (such as phone width) was not confirmed yet, verify it now and report what you saw, then confirm closure. She may also file the retrospective's fixes as draft tickets in `_bmad-output/backlog/`.

If the builds left the epic on story branches, merge them into `main` as in [Part 2, step 4](#4-merge-the-work-into-main). Once you are on `main`, continue with `/bmad What's next?` to move on to the next epic.

## What You Built

You built a one-page timer straight through `bmad-agent-dev`, a small hobby app built story by story from Sofia's requirements, and the first epic of a company-wide tool planned from a brief through shared architecture, built, reviewed, and closed. The planning scaled with the risk and coupling of the work: none for the timer, requirements and stories for the hobby app, and full multi-role planning for the company tool.

[Walk Through an Existing Codebase](./walk-through-an-existing-codebase.md) picks up the finished company tool as inherited code you need to understand and extend.

:::tip[Key Takeaways]
Ask `/bmad What's next?` whenever you are unsure; BMad reads your project files and recommends the next step. Start each step in a fresh chat when noted so the agent works from your written files rather than stale conversation history.
:::
