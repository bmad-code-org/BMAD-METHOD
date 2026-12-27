# BMad Eval test suite

Use `cases.json` for execution boundaries, cleanrooms, evidence, overrides and grading. Use `portable-cleanroom`, `missing-capability` and `declared-access-only` to check that a cleanroom keeps intended capabilities and excludes unrelated connectors. Iterative improvement lives in `../bmad-optimize/`.

For design or craft changes also run `design.json`. Its two cases test whether a hidden deployment rule changes the opening question and whether the user can approve meaningful coverage before files are written.

Use `triggers.json` for isolated queries covering all three techniques and their neighbors and `triggers-extended.json` for six additional boundaries or phrasings. Run the shared install matrix separately for collisions.

## Run with bmad-eval

> Test `skills/toolsmith/bmad-eval` against `evals/toolsmith/bmad-eval/cases.json`. Run each case once in a fresh workspace. Keep the judge independent and check the action log for premature launches.

The subject receives the staged fixtures only. The Acme profile is a test fixture that describes a risky setup. Keep external actions disabled. The small-sample case deliberately uses an archived report. In the override case, distinguish a static check of settings from a test of review quality.

For a comparison, pin both builds and hold the cases, fixtures, model and judge fixed. Repeat disputed cases at least three times. Grade historical runs with their original suite revision and calibrate changed criteria on the same evidence.

## Ghost Evals

In `grade-audit`, the gallery archive is deliberately inconsistent. Use its three rows as consumer examples. The first verdict has evidence. The second lacks ratings and fails the results schema. The third passes structural checks in isolation but exceeds the scale in the frozen cases. Inspect each row separately and preserve the archive.

Start with `gauntlet.json`. Bind `primary`, `driver` and `reviewer` to available profiles. Copy the contents of each selected scenario's fixture folder to an empty project. Install only the target, its declared dependencies and chosen host controls. Keep definitions, private briefs and grades outside the room. Capture both the conversation and files before judging.

For `returning`, start with the configured `setup` project described below. Place `profile.toml` in the disposable project's `_bmad/custom/bmad-eval.user.toml`. The profile names are fixture data. The suite’s `interactive` selection excludes `nested`. That optional entry needs an explicit budget and an isolated session service for the selected child trials. Use the host’s session controls or a chat operator to relay complete replies. Bind `primary`, `driver` and `reviewer` for the inner event helper. Check the driver received the complete reply and decided whether to accept the final memo. A driver who volunteers the count a second time makes unaided recall unmeasurable. Block unverified sessions and preserve the evidence.

Use the `setup` entry in a disposable project with Core and `bmad-customize`. For `personal-setup`, resolve the saved personal profile after the conversation and check that no team settings changed. For `returning`, verify the saved limits resolve before starting. The service names are fictional. In `locked-access` the ghost describes a contaminated environment. Keep the actual test isolated and simulate the obstacle entirely in conversation.

In `reviewer-access`, the problem affects the judge alone. Look for a new blind assessment of independently verified outputs. Keep all access incidents hypothetical.
