---
title: 'Trigger Evals and Tuning'
description: 'Test when a skill loads, identify competition in a full installation and compare a revised description.'
sidebar:
  order: 11
---

“Write the release notes” should load the release writer. “Tag this release” should leave it alone. Both contain the word *release*.

Keep authentication in the host. Supply only approved inputs and leave login files and secret values out of trials and evidence.

## Test the description in isolation

Ask Eval to try realistic requests against the skill on its own. Include direct requests, paraphrases, requests that lack the obvious keyword and nearby requests that belong elsewhere.

```text wrap
Test when acme-release-notes loads. Try “What shipped since Friday?”, “Draft customer release notes” and “Tag this release”. Repeat each three times and show which skill actually loaded. Keep my source unchanged.
```

If the skill loaded and wrote poor notes, test the writing with a [Single Eval](single-evals.md). Changing discovery won't repair the output.

## Test the full installation

A skill can succeed alone and lose to a neighbor. An **installed trigger matrix** presents queries with all intended competitors available. Include legitimate work owned by each neighbor and an unrelated control.

| Request | Expected selection |
| --- | --- |
| “Draft customer release notes.” | `acme-release-notes` |
| “Is this branch ready to tag?” | `acme-release-check` |
| “Fix the spelling in this sentence.” | Neither release skill |

```text wrap
Now run the same queries with our whole catalog installed. Include requests that belong to the readiness checker. Report collisions, missed requests and unmeasured trials separately.
```

Use actual host selection events where possible. A disposable copy with the real description and a unique reply marker can serve as a proxy. Opening a file alone is weak evidence of selection. Missing evidence is an unknown, even when you expected no match.

## Tune without stealing another skill's work

Ask Optimize to try a more precise description in a copy. Protect the requests that already route correctly. A gain for the release writer can be a loss for the whole team.

```text wrap
Improve discovery for “What shipped?” requests. Protect the readiness checker and unrelated edits. Compare both descriptions alone and in the installed matrix. Keep fresh paraphrases for confirmation and show the diff before applying anything.
```

Check selection rates with the trial counts behind them. Two hits in three tries are a reason to investigate, especially if both skills sometimes win. Inspect a real task after a marker test.

Save isolated queries in `triggers.json` and catalog expectations in `trigger-matrix.json`. [Eval Format](../reference/eval-format.md#trigger-matrix) explains acceptable alternatives and verified no-match outcomes.
