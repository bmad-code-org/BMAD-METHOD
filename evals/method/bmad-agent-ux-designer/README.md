# Sally (`bmad-agent-ux-designer`) Eval Suite

Fast, clean-room single-turn behavioral and trigger evals for Sally (`skills/method/bmad-agent-ux-designer`).

## Files

- `cases.json`: 14 fast single-turn cases (`state_prefix` + staged fixtures) covering greeting/onboarding, conversational advice, out-of-lane redirect, human menu labels, Trigger Map pushback on features, Design Direction comp dissection, Brand Identity broken-`DESIGN.md` triage, Website Design Golden Circle + SEO lane split, System UX Coupling Test, Epic UX read-only inheritance + edge states, UX Audit defect triage, Stitch inbound Missing-States pass, measurable prototype QA self-verification, and 3-tier tokens with design-system postures.
- `triggers.json`: 22 trigger queries (`12` positive, `10` near-miss distractors).
- `files/`: Compact fixtures staged into each sandbox (`base.toml`, `with-initiative.toml`, `broken-DESIGN.md`, founder brainstorm dump, parent `ux-system` + epic ticket, React checkout snippet, Stitch HTML export).

## Run with bmad-eval

> Run Single Evals for `skills/method/bmad-agent-ux-designer` using `evals/method/bmad-agent-ux-designer/cases.json`. Start with one trial per case. Preserve the staged state, answers, actions and files. Grade each case independently.

Resolve fixtures from the active checkout. For a comparison, pin the prior build and the candidate and repeat each matched case three times.

For discovery, ask Eval to run `triggers.json` in isolation with three attempts per query. Keep these probes limited to observing selection. Check collisions separately with the full-install trigger matrix.
