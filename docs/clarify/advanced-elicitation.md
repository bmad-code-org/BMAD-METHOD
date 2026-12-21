---
title: Advanced Elicitation
description: "Type AE to see a short scene that tests an answer. Use AE direct for the improved result, or choose how to challenge it."
sidebar:
  order: 2
---

Sometimes you can tell an answer could be better without knowing what to ask next. Type **AE** in the same chat. Advanced Elicitation (`bmad-advanced-elicitation`) takes a second look at the answer, decision, or passage already in front of you.

AE and [Party Mode](../customize/run-multi-agent-discussions.md) are [commands you can use anytime](../start/how-bmad-works.md#commands-you-can-use-anytime) with [Core Tools](../start/install-bmad.md). AE gives you a recommendation in one reply. Party Mode lets you join the discussion and ask follow-up questions.

If your project needs setup, AE offers to run `bmad setup`. If the BMad Agent is missing, AE offers to install it first. Both steps need your approval.

## See What the First Answer Missed

Imagine you're saving old family photographs for your grandchildren. The first suggestion was to scan each photo and use its handwritten caption as the filename.

:::note[An example in Scene, the default]
**You** — AE. Take us thirty years into the future.

🏗️ **Winston** — “The drive survived. I restored every photo, right down to the filenames.”

📊 **Mary** — “Here's the bakery! ‘Mum opening the shop.’ Which one is Mum?”

🏗️ **Winston** — “Who wrote that?”

📊 **Mary** — “That's what I'm asking.”

**AE** — Keep the original handwriting by scanning both sides. Add a note naming the writer and the person pictured. Start with this photo while someone still remembers. Would you like to try that on the bakery album?
:::

The scene gives you a chance to spot something yourself. Maybe you recognize the handwriting. Maybe two relatives disagree about who opened the shop. Tell AE what you'd keep or change. It can revise the suggestion in the same conversation.

AE voices familiar agents from your installed roster, such as [Mary](../agents/mary-analyst.md) and [Winston](../agents/winston-architect.md). If your project has no named agents, AE can use roles that fit the moment, such as a grandchild and an archivist. The conversation is imagined. A real relative still needs to identify the people in the photo.

## Go Straight to the Answer

Say **AE direct** for a revision and a brief explanation. You can also specify exactly what you want back.

```text wrap
AE direct. Give me just the revised instruction for the family.
```

> Scan both sides of each photo. Keep the caption exactly as written. Alongside it, record who wrote it, who appears in the photo, and who identified them. Mark uncertain names as guesses.

If the original answer holds up, AE can tell you why and what would change its recommendation.

## Choose How to Challenge It

AE chooses a technique and gets started. You can steer it at any point.

| Try saying | What happens |
| --- | --- |
| “AE again.” | Try another angle while keeping valid corrections. |
| “AE, what can I try?” | Browse categories, then pick from a few relevant methods. Your app can offer a picker or a short list in chat. |
| “Mix future scenarios with arguing the other side.” | Stay within those directions as you try more approaches. |
| “AE, pre-mortem.” | Imagine what went wrong and find the decision that made it likely. |
| “AE 3.” | Try three approaches. In Scene, see the strongest moment and one revision. |
| “AE 3 direct.” | Challenge the same answer three ways and return one improved version. |
| “AE 3 show me.” | See a brief exchange for each approach, then one combined recommendation. |

For the family archive, **Find what is missing** might ask, “Whose story is absent from this caption?” **Stress against the future** might ask, “Who will know where the originals are in thirty years?” Pick a category to see a few techniques, each with an example for your situation. Choose **Surprise me** to jump straight in.

The shipped catalog has 48 techniques. A number after AE counts approaches. Say “AE method 3” to choose a specific catalog entry by number.

## Set Your Preference

To make Direct your personal default, ask the customization skill.

```text wrap
/bmad-customize Set workflow.default_mode to direct for bmad-advanced-elicitation in my personal settings.
```

**AE show me** brings back a scene for one turn. Set the same preference to `scene` to restore the default. Teams can set a shared preference, and your personal setting takes priority.

## Take a Discovery Further

- **Discuss it.** Say “Party mode, let's explore Mary's question about who wrote the caption.” [Party Mode](../customize/run-multi-agent-discussions.md) opens a discussion you can join and steer.
- **Review a draft.** Point AE at a document or section for a [full review](../reference/skills-and-agents.md#bmad-advanced-elicitation). You can choose numbered changes before the original is edited. Say “quick check in chat” to keep it conversational.
