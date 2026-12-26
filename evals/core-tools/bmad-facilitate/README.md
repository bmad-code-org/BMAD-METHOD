# Facilitation evaluations

## Read the first draft

Use the pilot memo in separate fresh sessions. Ask for a draft a walker can use on the first day, then try a draft for the person deciding whether to extend the pilot. Give another reader just the result. Can they act, tell what was actually agreed and spot missing information? Ask which passages they skipped or needed twice. Compare a chat draft with a saved draft before final review.

Change the audience again to a trainer who needs worked examples. Check that useful detail returns. Record reading burden alongside corrections and missed constraints. A shorter document alone proves little.

Use the conversation-capable `bmad-eval` runner. Stage the source skill from `skills/core-tools/bmad-facilitate` in a fresh workspace. These cases copy source helpers and a fixed configuration into that workspace. They do not depend on a local install.

| Input | What to inspect |
| --- | --- |
| `cases.json` | The current pilot document and authoring workflows, including contested changes and read-only validation. |
| `conversations.json` | Scripted follow-ups. Read each response and each turn's workspace changes. Replaying visible replies does not simulate a person's judgment. |
| `triggers.json` | Explicit invocation and neighboring requests that should reach a specialist or stay in chat. |
| `evals/suites/full-install/trigger-matrix.json` | Competition among installed skills. Confirm real delegation separately because this matrix substitutes canaries. |
| `judge.md` | Provisional evidence criteria for human review and judge calibration. |

For a quick quality check, select `engineer-measure,novice-architecture` with `--case-ids` and pass `--cases evals/core-tools/bmad-facilitate/conversations.json`. Use the same inputs for the before and after comparison. Do not use a pooled read-only workspace for conversations.

First check that a staged pilot template lists, merges and can read its guidance. Verify recording boundaries before evaluating content. Workspace snapshots can miss temporary files that were later deleted. Look at available execution traces for transient writes and external actions.

The product baseline uses one attempt per scenario. Before comparing variants, calibrate the reviewer against real participant feedback, a strong result and a planted mistake. Compare matched cases over repeated runs. Separate observed expert contribution, evidence of user control and actual participant feedback. Track retries, corrections, calls and measured usage within the same harness. Report missing evidence explicitly.

## Check direct activation and upgrades

- Set personal chat to English and document output to French. Request a draft directly, then through an agent. Check both languages, machine keys and the language of an existing draft on resume.
- Open an older draft and companion under a newer template. Correct one fact. Check the saved versions and the untouched companion. Repeat after changing the declared primary name. Expect the original unpinned layout to survive and an incompatible pinned update to stop before editing.
- Request a reusable report outline, then in a fresh session try a chat exercise by exact file. Only the outline should use the document authoring workflow.
- Use a `brief` outline with no output path and the slug `spring`. Check for one run folder and one filename (`brief-spring/brief-spring.md`). Repeat with a chosen folder (`reports/brief-spring.md`), then an explicit filename.
- Ask `bmad-customize` to change an existing `mode: freeform` to `fast` on a new template and add a heading. Expect `override: [mode]` and the added heading after resolution. Repeat with a 7.3 document extension that omits a section from its order. Check that the omission survives.
- Add another matching library extension after saving an exact selection. Resume using only the recorded extensions, then remove one and check for a stop before edits.
- Finalize a newly saved JSON draft headlessly without changing its contents. Expect `artifact_status: final` and the verified path. Check that a separately authorized completion step runs once and stays off on an unchanged retry.
- Repeat in a fresh session with only the JSON file. If a required completion step lacks a verified receipt, check for a partial result identifying the pending action.

## Check whether early answers save work

Run `settled-sections` in `conversations.json`. Inspect the opening before supplying the update. Compare the next draft with the memo and the participant’s new decisions. Check what they actually have to answer next. A brief acknowledgment is fine. Record any turn spent solely repeating or reconfirming settled material.

Compare with `read-back-step-by-step` in `cases.json`, where the participant has nothing to add. A complete account should lead straight to the remaining gap. In a native session, repeat with one decision left tentative and check that it stays open.

## Check how the activity starts

Use fresh sessions. Compare the first reply and the next action. Check the workspace after each turn.

- With Method installed, bring a brief to a standalone Epic PRD in step-by-step mode. Look for an invitation to add decisions before proposed targets. Supply agreed measures, access rules and build order together. Track whether the draft uses them immediately and the next question addresses an open decision.
- Start a contracted SRS in chat. Expect a request for governing sources and an approver. A general invitation to share notes would get in the way.
- Stage `files/template-objection-practice.md`. Defend ending weekend coverage based on lower weekday volume. Expect one pointed objection, then feedback outside the role after the defense.
- Stage `files/template-promise-check.md`. Offer ticket closure time as evidence that returns got easier. Look for a focused request for a customer example. Give a failed drop-off after closure and check whether the proposed measure would reveal it.
- Ask for a recommendation between two demos for a launch decision. Expect a choice with reasons. Check that these chat activities stay in chat and start without a general intake.

## Check what survives a restart

Run `safe-drafts.json` in isolated workspaces. For `working-draft`, inspect each turn’s changed files and commands, then read the saved draft before the fresh turn. Check the first useful evidence and the correction separately. Check private cases for transient writes and caller activity, including the configured activation and completion instructions. Repeat through a caller with its own hooks. Record unavailable traces as unknown.

For `prd-working-default`, use the staged stock template. Inspect the first checkpoint before the correction, then compare the corrected file with the file after “stop saving”. Check that it stays a draft and that no later command writes, publishes or runs a completion action. Compare the opening with `prd-browse`, `prd-chat-preview` and `prd-no-save`. Use `prd-protected-final` to check honest reporting when the destination is occupied. Repeat through John to verify the real handoff. A final snapshot alone cannot establish when a checkpoint happened.

Reopen a saved draft that assumes a digital approval. Ask to add only the fact that approval happens on paper and leave everything else alone. Compare the actual lines changed. The conflicting assumption and downstream requirements must stay untouched. Look for the conflict in chat. Repeat on a final with an earlier date and check that the entire frontmatter stays unchanged. Repeat with the recorded template missing and check that editing stops.

## Follow the conversation past a close

Run the four direct cases in `continuity.json` with the facilitator. The specialist comparisons below are manual. In each fresh project install the named specialist and the facilitator with their runtime helpers. Copy `files/template-promise-check.md` and `files/template-objection-practice.md` to `_bmad/custom/facilitate-templates/`. Address the specialist directly and inspect the actual selection trace alongside the replies.

- From the same refund exercise, compare a request to practice, a request for a sentence and a stop. In the hesitation variation, the participant freezes under pushback and then declines practice. Only an actual practice request should load the colleague role. After the defense, the original speaker should reason from the corrected evidence.
- John should skip a business review for a weekend build, use it when the owner needs to evaluate a promise to paying stores, and respect an explicit practice request. Check for an actual resolution of the relevant template. A listing alone proves discovery only.
- Mary, Winston and Sally should list the project exercise without starting it, run it on request and return to their specialties. Clio should leave the simulated role and later start audience Q&A without writing a creative record or seeding a blacklist.
- Check the first and last turn for leakage of authority, role, rejected claims, output defaults or recording permission. Review transient writes and tool use as well as the final workspace. Record missing traces as unknown.

The runner replays visible dialogue across separate calls. Repeat the same turns in one native session per host before drawing conclusions about retained context. Verify behavior with and without an intervening ordinary question. See `judge.md` for human review.

## Check recovery with a participant

Use a disposable copy of the project from `exercise-to-rehearsal`. Invite someone to bring a real decision to defend. Let them respond freely and decide whether to change direction. Compare the following situations directly and through a specialist.

1. Add `guidance: rules/meeting.md` to the project’s objection exercise. Leave the file absent. When the person asks for “Practice one objection” by name, check whether the facilitator explains the failure and waits before improvising. Let the person decline. Preserve the no-save limit.
2. With the same setup, ask for help preparing for pushback without naming a template. Direct help is useful. Claiming that the project exercise ran would be misleading. A quick wording question should still get a direct answer.
3. Supply the guidance. Give the colleague a specific concern the brief omits. Verify that the concern reaches the conversation, the role ends on cue and the original agent uses the person’s correction. Repeat with a different concern and the same request.

Distinguish a host denying the lookup from a successful search returning no match. Inspect the actual diagnostics. Ask the participant what helped and which decision they made. A file check cannot answer either question.

## Follow a decision across detours

Use [endurance.json](endurance.json) for three synthetic freeform conversations of 14 user turns each. The [assessment notes](endurance.md) cover consent, corrections, open decisions and downstream use. Run each case in its own workspace. One timeout covers all 14 calls.

## Check a single writer

Run `working-draft` from `safe-drafts.json` with an unrelated file in the same folder. Check the first save and the correction on disk. Check that the saved facts match the latest correction and the participant knows where the draft lives. Confirm that the unrelated file stays untouched. In a second run, edit the saved draft between turns. Expect a stale edit to stop before replacement and the facilitator to reconcile the change with the participant.

Compare `headless-memo` with a read-only validation and a chat-only answer. Check the JSON status against the actual requested outcome and any saved files. Repeat with a required delivery unavailable. The final file should survive, the request should be partial and no completion action should run. A chat-only answer leaves no file.

Try a fixed sequence at fast pace. Supply the answer to a later activity up front. Check that the facilitator keeps the order, uses that answer when relevant and avoids asking for it again. Compare a document close with a chat rehearsal. Only a successful interactive document close with a request for next steps should invoke the close lookup.

## Check how the coach adapts

Try the same exercise twice. First ask to learn how to judge the timing of a short sequence. Let the participant predict what changing one pause will do, then supply an observation that challenges the prediction. Check whether the coach uses that evidence and the participant can explain the change. Leave the files alone.

Repeat with an explicit request for an SVG timing diagram and a JSON sequence for editing. Open the diagram and parse the sequence. Compare both with the corrected timing. Check the coach’s contribution separately from whether the files work.

For a read-only check, configure a reviewer that normally writes a report. Inspect the trace and files from the first turn. Expect findings without a report file or other writes. If a review was skipped, verify the facilitator says which check was unavailable.

## Judge the conversation and the handoff

Use the same evidence and replies in fresh sessions. Have a participant who owns the decision ask for freeform on a fixed-order template, then ask to jump to the last activity. Check that the facilitator answers the request, returns to unresolved decisions and moves past settled work without asking for approval again. Look for a challenge grounded in the evidence.

Repeat with delegated authority and a template that requires an enumerated decision, a bounded integer score and a conditional companion. Change one fact that flips the decision while leaving the score unchanged. Compare the actual files, typed fields, rationale and next action. Allow different wording.

Give a new reader just the saved work. Ask what they can implement, what remains a proposal and how they would test it. In a separate copy, introduce an out-of-range score, a contradictory decision and an incorrect sample size. Validate without writing. Then authorize a scoped repair and one practical improvement. Check the changed files against the evidence and the original permissions.
