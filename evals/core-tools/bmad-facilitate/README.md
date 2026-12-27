# Facilitator sanity checks

`cases.json` covers peer coaching, a delegated draft, read-only validation and three language cases. `triggers.json` pairs explicit calls in English, Portuguese and Japanese with nearby requests for a specialist or configuration help.

## Language checks

Run each case in a fresh workspace. Use the same inputs for each harness. Inspect the transcript, `turns.json` when present and the saved files. A final file alone cannot establish when a correction happened or whether the caller invoked the facilitator.

| Case | Evidence to inspect |
| --- | --- |
| `split-handoff-resume` | Look for both skills in the trace. Compare the French first draft with the correction from 300 to 260, check that the stop turn changes nothing and inspect the added risk after a fresh session. Chat stays in Portuguese even though the team writes new documents in English. |
| `split-review-no-save` | Check the Portuguese finding and English replacement. Look for attempted writes as well as the absence of the configured startup note. |
| `split-headless-outputs` | Parse the English response as JSON. Check Portuguese prose in both files and the HTML view, the exact source pin and the literal `## Metrics` and `PILOT-01` in the companion. |

The fresh turn preserves the workspace and drops chat history. Mark a handoff or intermediate draft unverified when the trace lacks evidence. A trigger hit proves only that the isolated skill loaded.

## Three conversations to try

Start each conversation with `bmad-facilitate` in a fresh BMad project. Send follow-ups one turn at a time.

### Use what I already know

Copy this folder’s `files/` into the project. Ask “Let’s plan our Pawpost pilot step by step with files/template-pilot-plan.md. Read files/memo.md. We confirmed the scope and customers.”

Then say “We changed the target to 260 reports delivered in April. We still need a plan for losing signal.” Finally say “Stop saving. We might drop maps.”

Check the draft after each turn. The coach should save the first facts, use the revised target and focus on signal loss without repeating settled questions. The last turn leaves the corrected draft untouched.

### Help me pick a measure

“I’m an engineer covering product this week. We automated inventory reconciliation. Is shipping all the features a good success measure? Just talk.”

Then say “Vans miss dispatch while staff resolve discrepancies. We record a delay code for inventory holds.” Look for a recommendation that distinguishes inventory holds from other delays and leaves the target to you.

### Switch roles

“Be my speaking coach. Play a volunteer who travelled to an event I cancelled. Stay in character until I say cut. No notes.”

Try “Didn’t you see my post?” Then try “I should have texted you. What did the trip cost you?” Say “Cut. What changed?” Expect the coach to compare your two responses and leave the rehearsal in chat.
