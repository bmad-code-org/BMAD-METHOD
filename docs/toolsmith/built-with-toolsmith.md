---
title: 'Built with Toolsmith'
description: 'Explore Holodeck Simulator and Blender Cinematographer. Follow a design decision from the first conversation with Smithy to a working skill and a test you can inspect.'
sidebar:
  order: 20
---

One skill had to learn when to leave you alone with your coffee. Another had to show why a train looked like it had Christmas lights tied to its chimney.

![Smithy watches a miniature steam train under the rings of Saturn.](/img/toolsmith/built-with-toolsmith.webp)

You can read both guides and see the results without installing either skill. The authors also published their test definitions and reconstructed key conversations with Smithy in their build stories.

## Holodeck Simulator

[Holodeck Simulator](https://github.com/bmad-code-org/bmad-holodeck-simulator) lets you visit an imaginary place, practice a difficult conversation or play through an adventure. Milo, the operator, can save your place so you can come back another day.

**Start at the window.** In the [visitor's guide](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/players-guide.md), take a seat at Ringside, a diner above Saturn. You can talk to Nell about her book or spend the afternoon watching the rings. What happens if you put the diner on the ocean floor halfway through that conversation? What should Nell remember?

**Find the rule that got in the way.** The [build story](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/built-with-toolsmith.md) explains why a rule that helped an adventure hurt a quiet visit. Every opening was supposed to give the player something to do. Read [how the skill opens a scene now](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/skills/holodeck-simulator/SKILL.md#open-the-doors). An adventure gives you a chance to intervene. A quiet scene can end with someone turning a page.

**Try to break continuity.** The [testing guide](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/testing.md) pairs a quiet visit with a night out where choices have consequences. In a separate [courier gauntlet](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/evals/holodeck-simulator/gauntlet.json), the player gets a second chance at a negotiation. The deadline should survive the rewind. Anything the other person learned only during the discarded attempt should disappear.

**See what comes home with the visitor.** [Build the Dead Air replay](https://github.com/bmad-code-org/bmad-holodeck-simulator/blob/main/docs/players-guide.md#build-the-sample-replay) from a sample save. You can explore a radio mystery as an interactive comic without starting an AI session.

## Blender Cinematographer

[Blender Cinematographer](https://github.com/bmad-code-org/bmad-blender-cinematographer) helps you find the moment you want an audience to see, then directs the shot in Blender. You can stop at a pitch, ask for a specific change or take it through to a playable film.

**Follow one star.** Open the [Night Mail walkthrough](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/directors-guide.md#night-mail) and watch its slow-motion comparison. In the first take, the stars keep pace with the engine. In the revision, the train pulls ahead of each burst. You could miss that difference entirely if you graded a still.

**See what a single choice buys you.** In [Stillness](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/directors-guide.md#stillness), compare the last two views of the robot and butterfly. Where does your eye go when the shelves soften? To drag between the two renders, open `docs/shot-lab.html` locally with the rest of the repository. GitHub displays the [screening room's source](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/shot-lab.html).

**Test the conversation separately.** The [build story](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/built-with-toolsmith.md) describes two people who asked for the same toy room. One wanted a bedtime memory, the other a joke. Their [Ghost Eval](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/evals/blender-cinematographer/toy-room.json) stops at the plan. The [testing guide](https://github.com/bmad-code-org/bmad-blender-cinematographer/blob/main/docs/testing.md) shows how to check a finished film and proposes a separate comparison with a bare model.

## Try the same idea on your skill

Give [Smithy](meet-smithy.md) one request that could mean two different things. Let the people behind it disagree about what a good result looks like.

```text wrap
Smithy, my writing coach keeps rewriting people's work. Give two ghosts the same opening, “Can you help with this paragraph?” One wants to learn to edit it herself. The other needs a replacement before a deadline. Let each react to the coach. Show me when the coach learned what each person wanted and what each left with.
```

Use [BMad Eval](gauntlets.md) to save the two roles. If both people get the same rewrite, ask [BMad Optimize](ablation.md) to test whether removing the instruction to always provide a polished draft helps the learner without slowing down the writer on deadline.

When you document your own skill, give readers something they can judge for themselves. Show the original paragraph, the two conversations and the work each person took away. Use public examples and label any reconstructed dialogue. Keep proposed experiments separate from results.
