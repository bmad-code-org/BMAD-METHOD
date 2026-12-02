---
title: 'Walk Through an Existing Codebase'
description: 'Tutorial: inherit a working room booker with no planning documents, give agents a project context, make a small change, then add two features by the route each needs.'
---

You inherit the room booker that [Walk Through Three Routes](./walk-through-three-routes.md) started: a working app with rooms, booking, and a calendar, but no planning documents and nobody left to ask. Over four parts you orient yourself and change it using the route each task calls for.

| Part | The work | Route | Time |
| --- | --- | --- | --- |
| [0. Get oriented](#part-0-get-oriented) | Run the app and give agents a project context | `bmad-project-context` | About 10 minutes |
| [1. Make a small change](#part-1-make-a-small-change) | Book a meeting again from the booking screen | Straight to `bmad-build` | About 25 minutes |
| [2. Calendar export](#part-2-calendar-export) | Bookings in people's own calendar apps | An epic: [John](../agents/john-pm.md)'s epic PRD, [Sofia](../agents/sofia-po.md)'s stories, then builds, with [Winston](../agents/winston-architect.md)'s epic architecture before the story that needs it | About an hour |
| [3. Check in or lose the room](#part-3-check-in-or-lose-the-room) | A door tablet for check-in, and rooms freed when nobody turns up | Deep recon, Sofia, UX, shared architecture, stories, the first story built (freeing rooms comes in a later story) | About 2 hours |

Work through the parts in order, because each part builds on the code left by the previous one.

:::note[Before You Start]
You need the prerequisites listed in [Install BMad](./install-bmad.md). Clone the sample tutorial repository at the point where you inherit it:

```bash
git clone --depth 1 --branch brownfield-start https://github.com/ilya-baimetov/bmad-room-booking-app.git
cd bmad-room-booking-app
git switch -c my-changes
```

The `brownfield-start` branch holds the finished app with every BMad file removed, and `--depth 1` leaves out the build history. Next, [install BMad and run `/bmad setup`](./install-bmad.md) inside the cloned folder. Setup shows one summary of proposed settings, with the app's own `roombooker/static/tokens.css` as the design system; say "Accept them as they are." After setup, it may suggest a tour and a star for the repository; skip those. Part 0 runs the `bmad-project-context` it suggests.
:::

The steps work the same way as in [Walk Through Three Routes](./walk-through-three-routes.md#how-the-steps-work), which also explains the [terms](./walk-through-three-routes.md#terms-youll-see) used here: paste the text blocks, follow the notes for choices that shape the walkthrough, and accept the agent's recommended default for everything else.

## Part 0: Get Oriented

### 1. Run the App

The repository README lists the commands to start it locally. From the repository root, run:

```bash
uv sync
uv run alembic upgrade head
uv run python -m roombooker.seed seeds/build-people.csv --demo-bookings
uv run uvicorn roombooker.app:app
```

Open `http://127.0.0.1:8000/` and pick a name. The seed loads 30 sample people across three offices and two weeks of bookings. As you browse the code, you will notice comments referencing old architecture decision IDs whose original design documents are gone.

### 2. Give Agents a Project Context

A project context is a short, verified block in `AGENTS.md` that every later coding session reads: how to run the tests, where files live, and what must not change. The skill may also add or offer a short `CLAUDE.md` pointing Claude Code at `AGENTS.md`. In a new session, run:

```text wrap
/bmad-project-context
```

It detects no existing instruction file, reads the repository, and checks each factual claim against the code.

- When it asks what rules you bring, say "Nothing beyond the repository."
- When it asks what agents get wrong here, say "I don't know yet. I just inherited it."
- When it asks anything else an inheritor cannot know (such as team branching rules or where the real employee directory lives), say "I don't know." If it asks about the missing decision documents cited in code comments, say "Those documents are gone."
- If it offers extra lines or checks for the block, accept its recommendation.
- When it shows the drafted block, say "Write it."
- If it offers to create a `CLAUDE.md` pointing to `AGENTS.md`, say "Yes" if you use Claude Code.

`bmad-project-context` never commits automatically. Check `git status` and commit the files it created (typically `AGENTS.md` and `CLAUDE.md`; omit any file not listed):

```bash
git add AGENTS.md CLAUDE.md && git commit -m "docs: add agent instructions"
```

## Part 1: Make a Small Change

Starting with one self-contained change shows how `bmad-build` respects code it did not write. In a new session, run:

```text wrap
/bmad-build On a booking's details page, add "Book again": it opens the booking form with the same room, start time, length, title and attendees, one week later. If that slot is taken, the form says so and lets you pick another time.
```

- If it reports uncommitted changes (such as BMad setup files), say "Commit them first."
- If it asks whether this work belongs to an initiative or has no active initiative, say there is no active initiative for this standalone change.
- If it asks whether it may use subagents, say "Yes." If it asks a design question, take its recommendation.
- If it presents a plan, say "Approved."

It inspects the existing code first, matches the patterns it finds, adds tests, and commits locally (on a new branch if it creates one, or on `my-changes`). Stay on that branch so the remaining parts build on top of it. Restart the server (`uv run uvicorn roombooker.app:app`), open a booking from My bookings, and click Book again to confirm the form opens one week later and warns you when that slot is taken.

## Part 2: Calendar Export

Staff want their room bookings in the calendar apps they already use. It's one capability that needs a few stories, so BMad plans it as an epic. Product questions are still open, such as what an event shows and what happens when someone leaves, and a secret feed address in an app with no sign-in raises the stakes. So BMad starts with John, the Product Manager, for an epic PRD (a product requirements document for this one epic). Sofia, the Product Owner, then writes the epic and its stories.

Sofia may offer Winston, the Architect, before she splits the epic, which is the usual order. Here he waits until the feed story, so the download can be built first.

### 1. Plan the Epic

Describe the work and let BMad size it:

```text wrap
/bmad People want their room bookings in their own calendar app. I'd like to plan this as a new piece of work.
```

BMad sizes it as one epic and recommends an epic PRD from John (`bmad-agent-pm`) in a fresh chat, then Sofia. The prompts on this page call the epic `epic-calendar-sync`; if BMad gives it another name, use that name in every prompt and reply. If it offers to make the epic the active one, so later work is filed in its folder, say "Yes, make epic-calendar-sync active." Then, in a new session, start John; if there is no epic folder yet, he creates it:

```text wrap
/bmad-agent-pm Write the prd-epic for epic-calendar-sync.
```

When he asks for a brain dump of what you want, paste:

```text wrap
People want their room bookings in the calendar app they already use: Outlook, Google Calendar or Apple Calendar.

Each booking gets an "Add to calendar" download, a standard .ics file.

Each person also gets a private calendar feed address that their calendar app subscribes to. It shows the bookings they made or were invited to, and changes when a booking changes or is cancelled.

The feed address is secret. A person can reset it, and the old address stops working.

No sign-in to Microsoft or Google, and nothing comes back from those calendars: the room booker stays the only place to book.
```

He asks a few rounds of questions. Answer them like this:

- What the calendar events show: "Room, office, title and organiser. No attendee names."
- Cancellations and closed rooms: "A cancelled booking disappears, closed rooms too."
- Where the feed lives: "Feed address and reset on My bookings. Anyone who can open a booking can download its .ics."
- How fast calendars update, and the date range: "Your suggestion is fine."
- How you will measure success: "I don't know yet. Record it as an open question."
- That a downloaded `.ics` file never updates: "Acceptable, and the download should say so."
- What happens when someone is removed from a booking or leaves the company: "Their feed stops showing those bookings. If they leave the company, the feed stops working."
- For anything else he asks, take his suggestion.
- When he lists his least certain calls, say "Keep as is. Make it final."

In a new session, ask `/bmad What's next?`. BMad suggests Sofia, to write the epic from John's PRD and split it into stories; say "Yes." If that only makes the epic active and BMad tells you to start Sofia in a fresh chat, open a new session and run:

```text wrap
/bmad-agent-po Write the epic from the calendar sync PRD.
```

She checks John's PRD against the code, so she may stop before splitting it into stories: the app cannot change a booking or remove people from one, several questions are open, and she offers to go back to John, Winston, or [Sally](../agents/sally-ux-designer.md) first. Answer her in one reply:

```text wrap
I'll answer here. Leave changing bookings and removing people from them out of this epic. Picking your name is enough protection for now. Keep the feed dates as the PRD has them. Record whether outside services can reach the app and what proves it worked as open questions. Your assumptions are fine. Slice it now, as few stories as you can, and leave Winston until the feed story.
```

On a real project, take her offer and bring Winston in before the split.

- If she only asks you to confirm assumptions, say "All fine."
- If she flags that the feed cannot use the sign-in cookie the rest of the app relies on, say "Fix it." She hands that decision to Winston.
- When she shows the split and a few more questions, say "For the rest, take your suggestions or the simplest safe option, and drop anything the app cannot do today. The split is right."
- When she asks you to approve the story, say "Yes."

The epic's folder, such as `_bmad-output/epic-calendar-sync/`, now holds the epic, John's PRD, `tickets/tickets.toml` with two or so stories, and a story file with acceptance criteria for the first one. Sofia commits them. She leaves the feed story until Winston has designed it, which step 3 covers.

### 2. Build Each Story

Run this step once per story. In a new session, ask `/bmad What's next?`. BMad suggests `bmad-build` for the next ready story; say "Yes." If it suggests Winston instead, do step 3 first.

- If it reports uncommitted changes, such as BMad setup files, say "Commit them first."
- If it asks which branch to build on, accept its recommendation; a new story branch starts from the one you are on. If it doesn't ask, it stays on your current branch, which is fine.
- If it shows a build plan, say "Approved."

Verify each story yourself. Ask "How do I run the app?" After each build, run `uv run alembic upgrade head` before restarting the server; it does nothing when the build added no database change, and skipping it after one makes pages such as Rooms, My bookings, or the new download return a server error. Then check what the story delivered:

- Add to calendar: open a booking and click Add to calendar. A `.ics` file downloads.
- Calendar feed: on My bookings, copy the calendar feed address and open it in a private browser window to confirm a `.ics` file downloads. Reset the address, confirming if asked, then open the old one again: it now returns a not-found error.

Then open a new session, ask `/bmad What's next?`, and say "Mark it done with Sofia." BMad may suggest something else first, such as accepting the story with [Amelia](../agents/amelia-dev.md), a code review, or the epic's retrospective; mark the story done anyway.

Sofia may take your word that you checked it, may note that its checks in real calendar apps are still pending, and may ask to set the epic to in progress; accept her recommendation. The epic stays open, which is expected here: closing it takes a retrospective and then Sofia, as in [Three Routes, Part 3](./walk-through-three-routes.md#9-run-the-retrospective-then-close-the-epic), and this walkthrough skips both.

### 3. Settle the Feed Design with Winston

When a story waits on a design decision, such as how feed addresses are stored, BMad suggests Winston before its build (it may call this an epic tech design or a decision record):

1. In a new session, start him with `/bmad-agent-architect Write the arch-epic for epic-calendar-sync.` (use your epic's name). He drafts the epic architecture and asks a few questions.
   - Answer them with "Go with your leans. I don't know yet where the app runs or whether the internet can reach it."
   - When the draft is ready, say "Make it final."
2. In a new session, ask `/bmad What's next?`. BMad suggests Sofia, to adopt the architecture and unblock the story; say "Yes."
   - When she asks you to approve the story, say "Yes. Take your picks: start now, no UX. I don't know yet whether Google Calendar or Outlook can reach the app, or who owns hosting. Record it as an open question."
   - If she then offers tighter wording, say "Yes. Fix." For other choices, take her pick.
   - If she asks separately to commit Winston's document, say "Yes."
3. Build the story as in step 2.

## Part 3: Check In or Lose the Room

Booked rooms often sit empty because nobody turns up. This feature adds a tablet at each room's door where people check in and frees any room nobody checks into within 15 minutes of its start. Because it changes booking lifecycles, adds a new screen, and requires deciding where the no-show timer runs, you research the existing code first and then add UX and shared architecture before slicing stories. This is the "Check in or lose the room" feature referenced in [the example app](./how-bmad-works.md#the-example-app). This part builds only the epic's first story; you build the rest, including freeing rooms, the same way.

### 1. Learn How Bookings End Today

Nobody remembers how bookings currently end when no one shows up. Ask `bmad-deep-recon` for a cited factual account of the code before planning anything. In a new session, run:

```text wrap
/bmad-deep-recon before we add check-in, how do bookings end today, and what depends on that?
```

The calendar epic from Part 2 is still active, so the research plan may offer to file the account there. When it shows the plan, say "Go ahead. Loose. It isn't part of calendar export." ("Loose" means filed on its own, outside any epic or initiative.) It writes a factual account with file and line citations and no recommendations about the code; it may end by suggesting who plans the change next. If it offers to fetch full Git history or write a decision record, say "No," because the shallow clone omits history on purpose.

### 2. Write the Requirements

Check-in covers several capabilities (checking in, freeing rooms, the weekly count), so it is an initiative. In a new session, create it:

```text wrap
/bmad Start a new initiative called check-in. People check in at a tablet by the room's door, and rooms nobody checks into are freed.
```

BMad may suggest `bmad-forge-idea` or a PRD with John first. This walkthrough goes straight to Sofia because your notes below already settle the product questions; when they are open, or several people must agree on the product, take the PRD.

Now open Sofia (`bmad-agent-po`) in the same session to write the requirements directly from your notes and the research report:

```text wrap
/bmad-agent-po Write the initiative requirements for check-in from my description and the deep-recon report on how bookings end today.
```

When she asks for the details, or starts by asking how you will measure success, paste:

```text wrap
This is a new feature for our existing room booking app. Read the deep-recon account of how bookings end today.

Booked rooms often sit empty because nobody turns up.

Each room gets a tablet by its door, showing the room's bookings for today. People check in on the tablet, from 5 minutes before the start until 15 minutes after.

If nobody checks in within 15 minutes of the start, the room is freed: anyone can book the rest of that slot, and the booking shows as freed in its owner's calendar.

Office managers see how many bookings were freed in their office this week.

No QR codes, sensors, badges or notifications in this release. The tablets are ordinary tablets showing a web page, and an office manager sets each one up once.
```

When she asks her open questions, such as who may check in or which rooms can be freed, answer them together and take her suggestions for the rest:

```text wrap
Any tap on the tablet checks in. Only rooms with a tablet free bookings. Freed time is booked on the normal booking pages, not on the tablet. Attendees see the booking marked freed. Record the success target as an open question.
```

- When she lists the assumptions she made, say "All fine." She may list them with her open questions; then send both answers in one reply.
- She may show the draft with her questions and ask to commit it; answer the questions first, and she commits once your answers are in. If she still asks, say "Looks good, save it."
- If she offers to start slicing immediately, say "Not now." You will design the screen and settle the technical contract next.

### 3. Design the Door Screen

For this walkthrough, you intentionally design the door screen before slicing stories so Sofia and every coding session build from the same layout and states. In a new session, open Sally (`bmad-agent-ux-designer`):

```text wrap
/bmad-agent-ux-designer Let's go fast. Design the door tablet's check-in screen, and the check-in and freed states in My bookings.

The tablet is read from a few steps away: the room name, free or booked, and the current booking big enough to see from the door.

Checking in is one tap.

Keep the app's existing look.
```

- When she walks through her design choices, accept her suggestions. When she asks you to confirm her least certain calls, say "Take your suggestions. Mark it final."
- She may build a clickable mockup in a `mockups/` folder on her own. If she offers a review pass, say "No."

### 4. Settle the Shared Architecture

Next, bring in Winston (`bmad-agent-architect`) to inspect the existing codebase and settle where the no-show timer runs and how check-in fits the existing data model. In a new session, open Winston directly:

```text wrap
/bmad-agent-architect Let's go fast. I only need the architecture document, nothing else.

There is no architecture document yet. Read the code for the decisions it already makes, and settle what check-in adds.

This is a walkthrough, so please skip the reviewer gate.
```

- If he asks whether to commit earlier files first, say "Commit them first."
- When he asks about design decisions, such as where the no-show timer runs, accept his recommendations (in fast mode he may settle them directly).
- When he shows the draft and asks you to confirm his assumptions, say "Fine."
- If he offers to commit the document, say "Yes." If he leaves it uncommitted, Sofia commits it in the next step.

### 5. Run Epic Inception and Build the First Story

In a new session, ask `/bmad What's next?`. BMad suggests Sofia to adopt Sally's design and Winston's architecture into the initiative and split it into epics; say "Yes."

- She may list places where your requirements, Sally's design, and Winston's architecture disagree, and point out screens the design left out (tablet setup, the weekly count), without suggesting an answer for every one. Answer in one reply: "Side with the architecture and UX. Follow Manage rooms for the screens the design left out."
- For anything else she lists, take her suggestions.
- When she proposes epics, say "One epic for now: check in or lose the room." If she proposes them in the same message as the disagreements, put both replies in one message.
- If she asks whether you mean the whole initiative or only the check-in part, take her recommendation.
- She may make the epic cover checking in and freeing rooms only, and park the freed view for owners and the weekly count for later; that is fine here. On a real project, keep the epics she first proposed.
- If she asks to commit, say "Yes."

She saves the epic. If she suggests refining it in a fresh chat, open a new session and ask `/bmad What's next?`; otherwise carry on in the same chat. Either way, what follows is **epic inception** (the just-in-time pass where an epic outline expands into concrete requirements and refined stories right before building), run by Sofia. She or BMad may suggest John for an epic PRD, or Winston for an epic architecture, first. For Winston, say "I'd like to plan the stories with Sofia now. The architecture spine is enough." (The spine is the shared architecture document from step 4.) For John, use the first reply below.

- If she asks whether to write an epic-level PRD with John first or lists open epic questions, say "Skip the epic PRD and fill the epic in from the initiative, UX, and architecture, using the simplest defaults for this walkthrough."
- When she proposes the stories, say "Keep it to as few cohesive stories as possible, all running on my computer, with the tablet as a browser window."
- When she shows the stories, say "Yes." She then writes the refined story files and may ask a few questions about them; take her suggestions and say "Approve them."
- If she starts planning the first story's build in the same chat, say "Approve and stop" so you can build it in a fresh session.

Sofia or BMad may advise a new branch from `main` before you build. Skip that advice: your clone has no `main`, and a branch from the original code would leave out your work from Parts 1 and 2. Build the first story as in Part 2, step 2, up to its browser checks, including `uv run alembic upgrade head` before you restart the server. If the build offers a new branch from the one you are on, accept it. You mark this story done after the door-screen checks below.

To verify the door screen (allow about 20 minutes, because it follows the real clock), ask the build "How do I run the app?"; its answer names an office manager. Then:

1. In a private browser window sized like a tablet, pick an office manager, open Manage rooms, and set up a door screen for a room as the build describes. The door screen, in that window or at the address you get, shows the room as free until its next booking.
2. In your main window, book that room for the next quarter hour at least 5 minutes away (the app uses UK time). From 5 minutes before the start, reload the door screen until it shows the room as booked, and tap Check in if this story includes it.
3. In your main window, as the office manager, reset, revoke, or set up that room's door screen again in Manage rooms, whichever the build offers. Reload the old door screen: it now says it is not set up.

To mark the story done, open a new session, ask `/bmad What's next?`, and say "I checked it on the door screen. Mark it done with Sofia." BMad may suggest the next story or a walkthrough first; mark this one done anyway. Sofia may set the epic and initiative to in progress, or ask whether to; take her recommendation. Continue through the rest of the epic with `/bmad What's next?`.

## What You Did

You inherited an undocumented codebase, gave every future session a verified project context in `AGENTS.md`, and extended the code three different ways: a standalone change straight through `bmad-build`, a multi-story epic planned with John, Sofia, and Winston, and a complex feature backed by codebase research, UX design, and shared architecture before slicing stories. Each build read the live code first and matched the patterns it found.

:::tip[Key Takeaways]
On an existing codebase, set up `AGENTS.md` with `bmad-project-context` first, then run one small build to see how BMad follows your repo's conventions before planning larger features. When nobody remembers how a critical path works, run `bmad-deep-recon` for a cited factual account before making any design calls.
:::
