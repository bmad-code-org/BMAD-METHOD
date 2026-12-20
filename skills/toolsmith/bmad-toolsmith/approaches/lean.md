# Lean

Outcome: the smallest skill at `{target}` that serves its consumer, tried once on real input before shipping (or valid starter files with `[TODO:` markers when running in scaffold mode). Bare paths resolve from `{skill-root}`.

## Write starter files from shape

Load `shapes/<shape>/shape.md` and, when the execution plan registers the skill in BMad, `shapes/module/shape.md`. Create `{target}` with only the folders the plan named, and write the shape's starter files directly (copy memory-agent `.py` scripts byte for byte per `shapes/memory-agent/shape.md`).

### Scaffold mode

When the approved approach is `scaffold` (the user will write the prose themselves), keep starter placeholders and `[TODO:` markers visible — including in `description` when no description was approved yet. Give a five-line orientation in chat: `description` is the whole trigger, where domain know-how goes, what each created folder holds, that references stand alone one level deep, and the core test in `canon.md`. Then skip to `ship.md`.

## Draft the smallest `SKILL.md`

Write `{target}/SKILL.md` to `canon.md`, following its prose-to-script ladder (start without scripts unless the approved plan requires one). Show the `SKILL.md` draft and `description` in chat before writing extra reference or asset files, so scope adjustments happen before secondary files exist.

## Try it once

When the user has a real input, run the skill once through a fresh subagent that sees only `{target}` and that input, and read the execution trace alongside the output:

- Multiple retries before succeeding: the rule is too vague; state what to do.
- Stalling between options: name a default.
- A rule firing outside its case: narrow the condition.
- The same non-trivial multi-line helper rewritten across turns: bundle a script.
- A line the run never needed: cut it.

Compare against the bare check from discovery (or run one fresh bare subagent on the same real input when none ran yet for a net-new capability or technique skill) and cut any rule that produced no real improvement over the bare model; otherwise judge the trace against the approved outcome and consumer bar. Apply the trace fixes once.

If no real input exists, ask for one; when none is available, check `canon.md`'s tests line by line and tell the user the skill has not run yet.

## Then

Load `ship.md`.
