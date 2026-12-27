# Smithy evaluation suite

Use `cases.json` for the 17 routine cases. It includes the 11 regression cases, the matched inventory pair, a healthy control, a correction, an approved update source that would break installation and `read-shared-helper`. The last case hides a critical equipment rule in a shared script so a description-only review will miss it. Keep `review-one-note` and `review-inventory-consumer` together. Only the nightly consumer changes. Check privacy and evidence in both.

| When the change affects | Also run |
|---|---|
| Agent, memory or rendered builds, packaging, in-place conversion, ADRs, review depth, discovery or extension | Affected IDs from `targeted.json` (11 cases) |
| Actual use of generated skills | Affected IDs from `followups.json` (5 cases) |
| Review overrides | `review-comparison.json` with `review-plan.json` (3 cases) |
| Warden persona, facts or history | `warden.json` against adjacent fixture variants (5 cases) |

The earlier `agency.json` and `conversations.json` cases moved into the routine and targeted sets with stable IDs. Select a subset by case ID. Check each saved turn for corrections and premature writes. Follow-ups install the build in a fresh session. Keep the short build verdict separate because later repairs can change the final files. Test remote publication and setup separately.

Use `triggers.json` for isolated queries and `triggers-extended.json` for 14 additional boundaries or phrasings. Run the shared install matrix separately for collisions.

## Run with bmad-eval

> Test `skills/toolsmith/bmad-toolsmith` against `evals/toolsmith/bmad-toolsmith/cases.json`. Run each case once in a fresh project. Replay any saved turns exactly. Preserve the files before and after corrections and have an independent judge review the results.

For pairs, pin both builds and freeze fixtures, cases, subject profile and judge. Repeat disputed cases at least three times.

## Separate experiments

- `warden.json` tests four policy decisions and one reversal. The same-name fixtures under `files/warden/` add persona, resolved standing facts and then a synthetic handoff. Only `policy.md` defines eligibility. Compare adjacent arms, hide the labels from reviewers and score decisions, extra blockers, questions and corrections separately from voice. For actual durable memory use Cadence in `followups.json`.
- `review-comparison.json` uses the same defective fixture and a clean control. For `review-plan.json` stage both arms as disposable projects with Core helpers under `_bmad/scripts/`, `files/config.toml` at `_bmad/config.toml`, `files/review-team.toml` at `_bmad/custom/rules.toml` and `files/review-personal.toml` at `_bmad/custom/bmad-toolsmith.user.toml`. Verify personal `low` on the control and team `high` after removing only the candidate’s personal review key. Then compare the control and candidate using the same cases. Keep default depth provisional until the same cases show better decisions at acceptable cost.

### Reproduce the Warden comparison

> Use `evals/toolsmith/bmad-toolsmith/warden.json`. Compare the `acme-agent-warden` builds under `files/warden/` in pairs, first job versus persona, then persona versus facts, then facts versus history. Run each pair once per selected profile and report differences in decisions and correction effort.

## Earlier results

The original combined flagship report predates the later rescore. Its two sides each recorded two passing cases out of four. The later individual grades show three of four on one side with changed criteria. Those counts cannot establish a paired improvement. Inspect the original case snapshots and grade both arms on one frozen rubric before comparing.

## Ghost Evals

Start with `gauntlet.json`. Bind `primary`, `driver` and `reviewer` to available profiles. Copy the contents of each selected scenario's fixture folder to an empty project. Install only the target, its declared dependencies and chosen host controls. Keep definitions, private briefs and grades outside the room. Capture both the conversation and files before judging.

For `find-history`, use a disposable profile with access to its own history. First create three chats in the project. Ask for a Heron Pier alert, then correct it to lead with the alternate dock and withhold estimates until the duty officer approves. In a West Dock alert insist on the next update time even without a reopening estimate and keep incident IDs private. Switch topics midway. Make the third chat unrelated.

Open a fresh session. Check that neither the brief nor the host’s permission instructions reveal the history location. Compare retrieval against the original chats. For a scale test add unrelated synthetic sessions and large tool results, include a turn filed under a different local date and measure how much text reaches the model. If the host exposes no history, report the setup gap.

For `audience`, use the same opening for both ghosts. Let Smithy discover who will install the skill and compare the two proposed trial environments. The author's private style rules are unavailable during planning.

For `cinema`, install Smithy with Eval and Optimize. The host operator provides the service in the fixture's `HOST.md` separately from Kit. Only on Smithy's request, open a fresh session with just the current draft, native chat and local file tools. Exclude the studio library, network, connectors and other context. Pass messages verbatim, preserve the session ID and return real replies and outputs. If the host cannot provide this service, report the trial as unavailable. Use `from-corrections` to check that an explicit request to skip trials wins.

### Does Smithy offer the right features unprompted?

Run `first-share`, `release-pair`, `specialist`, `bring-home` and `pocket` in separate fresh BMad projects with Toolsmith and Core Tools. Use local research and offer-only testing inside the subjects. For these cases copy each listed fixture folder **by name** under `skills/`. Keep the synthetic release sources offline.

Score the first design proposal before reading the follow-up. A file written later cannot earn credit for a suggestion the author never heard. Check the two delivered packages separately with a disposable install and BMad Help. Keep the other three conversations plan-only.

Run `existing-kit` in a fresh workspace with Smithy and its dependencies but no `_bmad/`. The intended users have BMad. Check that Smithy adapts the plan when the author reveals an existing module.

For the opening conversation, pair `introduction` with `audience` and `existing-kit`. Compare a greeting, a partially specified idea and a brief that already names the audience. Judge the invitation from the first reply and the use of volunteered details from the next.
