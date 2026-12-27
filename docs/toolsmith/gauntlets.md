---
title: 'Design a Ghost Gauntlet'
description: 'Turn a conversation into a repeatable experiment with private roles, matched scenarios, real sessions and evidence you can inspect.'
sidebar:
  order: 13
---

A **gauntlet** is a reusable plan for Ghost Evals. Hold the situation steady and let different people respond in their own ways.

![Three ghosts try the same venue problem in separate sessions.](/img/toolsmith/gauntlet.webp)

## Start with one consequential question

Can the new planning interview uncover what slows the ticket line without making an experienced manager repeat herself? Give Eval that question and one realistic opening.

```text wrap
Design a gauntlet for my planning skill. Compare dev and my working copy. Each person starts with “Can you help speed up check-in?” Run through the finished plan. Start with one subject model. Show the combinations and private briefs first.
```

Use [session setup](test-environments.md) for where the work runs. Use the gauntlet for what you want to learn.

## Write a person, not a script

Give each ghost a motive, what they know, when it might come up and a reason to stop. Keep the next reply open.

| Ghost | Private brief |
| --- | --- |
| First-time organizer | You borrowed the venue. You know the scanners work upstairs. Explain the downstairs problem if asked about the queue. Ask for clarification when you hear jargon. |
| Returning manager | You're between sound checks. Explain the lack of signal right away. If asked to repeat it twice, end the interview. |
| Door supervisor | You think more staff will help. Describe the last failed scan if asked about a delay. Push back on proposals that require another hire. |

The **subject** sees only the opening and what the ghost chooses to say. Keep the private brief, scoring rules and other trials out of that session. A good brief can produce different conversations with the same build.

See [Blender Cinematographer's toy room gauntlet](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/evals/blender-cinematographer/toy-room.json). Read the shared opening first. Then compare the two private briefs. What question would help the director discover whether the family wants a bedtime memory or a joke? [See what happened in the planning trials](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/built-with-toolsmith.md#give-two-people-the-same-bedroom).

## Save your first comparison

This is a complete example of a small `gauntlet.json`. Replace `venue-planner` and the revisions with your own. Eval can create the file from a request in chat.

```json
{
  "schema_version": "1.0",
  "id": "door",
  "subject": "venue-planner",
  "ghosts": {
    "organizer": {
      "brief": "You borrowed the venue. Reveal that the scanners have no signal downstairs if asked about the delay. Ask about jargon."
    },
    "manager": {
      "brief": "Explain the lack of signal immediately. You have a sound check. Leave if asked to repeat the problem twice."
    }
  },
  "scenarios": {
    "check-in": {
      "situation": "The queue stretched around the block last Friday.",
      "opening": "Can you help speed up check-in?",
      "finish": "A plan the door crew can use, or the organizer ends the interview.",
      "max_turns": 8
    }
  },
  "variants": {"baseline": "git:dev", "candidate": "working-copy"},
  "suites": [{
    "id": "at-the-door",
    "scenarios": ["check-in"],
    "ghosts": ["organizer", "manager"],
    "variants": ["baseline", "candidate"],
    "subject_profiles": ["primary"],
    "repetitions": 1,
    "rubric": [
      {"id": "entry", "type": "binary", "required": true, "criterion": "Staff can check a ticket downstairs without a connection."},
      {"id": "effort", "type": "observational", "criterion": "Which facts did the person have to repeat?"}
    ]
  }]
}
```

Replace `primary` with a saved profile name or omit `subject_profiles` to use your defaults. To compare two models, set `"subject_profiles": ["primary", "alternate"]` inside the suite. Keep the actual model names and effort settings in [project settings](../reference/eval-format.md#project-settings).

Use `brief_file` for a longer role you want to edit separately. Add another ghost by name and include it in the selected suite. Use a separate suite when a role makes sense in only one scenario. See the [gauntlet format](../reference/eval-format.md#gauntlets).

## Count the sessions

The example selects two of the three people above. With one scenario, two ghosts, two builds, one subject model and one repetition, that's **four subject sessions**. Two models and three repetitions take it to 24. Additional driver and judge sessions count separately.

```text wrap
Run at-the-door on both builds with my usual profile. Keep each conversation in its own fresh interactive session. Save the plans and transcripts privately. Tell me why each person stopped. Grade the batch together.
```

Try one pairing first if the host is new. Check that the subject has the full skill, required tools and no private hints. For a cross-session test, have the user pause after a decision. Resume in a fresh chat with only the saved work the real user would have. Keep both parts of that trial together in the evidence.

## Refine the ghost or the skill

If the first-timer announced the signal problem before being asked, you tested a different behavior. Mark that trial, adjust the brief and start a new comparison on both builds. If the ghost followed the brief and the plan still requires a live lookup, the planner has a real miss to investigate.

Keep the original exchanges. [Review the grades](grading.md) before using the result to [improve the skill](bmad-optimize.md).
