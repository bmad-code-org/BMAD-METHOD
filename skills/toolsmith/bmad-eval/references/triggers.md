# Measure discovery

For a suspected collision, describe the overlap and withhold blame until you measure selection. Loading a skill alone cannot tell you which instructions the host followed.

Use `triggers.json` with `schemas/triggers.schema.json` for one skill, or `evals/suites/<name>/trigger-matrix.json` with `schemas/matrix.schema.json` for a whole install. Use realistic phrasings and near misses that share vocabulary. Check the expected names are in the selected install. Reserve unseen requests for evaluating a rewrite. Use the one-based row number in the frozen list as the trial input ID.

Use the host's actual discovery path in fresh contexts. Stage just the target for isolation or all intended competitors together. Check what names and descriptions the host exposes.

Prefer native selection events. If unavailable, use disposable copies with unchanged metadata and a distinct hidden reply marker per body and attempt. Supply a neutral no-match reply. Check positive and unrelated controls. Report markers as a proxy for selection. Verify real execution separately.

Distinguish `inspected` from `loaded`. Only record `loaded: []` for a verified no-match. A missing signal is inconclusive.

For isolated tests compare the measured load rate with the agreed threshold (default 0.5). Positive queries need at least that rate, negatives less. For a matrix, count attempts loading the expected skill or a listed alternative. For a null expectation accept a verified no-match or only listed alternatives. Require the threshold and flag any unexpected skill reaching it. Incomplete queries remain unmeasured.

Report rates, misses and unexpected loads. Test proposed descriptions in trial copies with matched queries and fresh paraphrases.
