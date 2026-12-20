# Lean

Outcome: the smallest skill at `{target}` that serves its consumer, tried once on real input before shipping (or valid starter files with `[TODO:` markers when running in scaffold mode). Bare paths resolve from `{skill-root}`.

## Write starter files from shape

Load and read `shapes/<shape>/shape.md` in full (and `shapes/module/shape.md` in full when the execution plan registers the skill in BMad). Create `{target}` with only the folders the plan named.

### Scaffold mode

When the approved approach is `scaffold` (the user will write the prose themselves), write all shape starter files directly into `{target}` (copying memory-agent `.py` scripts byte for byte per `shapes/memory-agent/shape.md`), keeping starter placeholders and `[TODO:` markers visible — including in `description` when no description was approved yet.

Give a five-line orientation in chat: `description` is the whole trigger, where domain know-how goes, what each created folder holds, that references stand alone one level deep, and the core test in `canon.md`. Then load and read `ship.md` in full.

## Draft the smallest `SKILL.md`

Write `{target}/SKILL.md` to `canon.md`, following its prose-to-script ladder (start without scripts unless the approved plan requires one). Show the `SKILL.md` draft and `description` in chat and confirm them before writing secondary reference, config, or asset files (and copying memory-agent `.py` scripts byte for byte per `shapes/memory-agent/shape.md`), so scope adjustments happen before secondary files exist.

## Try it once

Skip live execution for a newly built `memory-agent` against `{project-root}` so it never triggers First Breath or leaves an unfinished sanctum in `_bmad/memory/` (check `canon.md`'s tests line by line and tell the user First Breath runs on first activation).

Otherwise, when the user has a real input, run the skill once through a fresh subagent that sees only `{target}` and that input — using a temporary copy or isolated directory for any skill that writes or modifies files — and read the execution trace alongside the output:

- Multiple retries before succeeding: the rule is too vague; state what to do.
- Stalling between options: name a default.
- A rule firing outside its case: narrow the condition.
- The same non-trivial multi-line helper rewritten across turns: bundle a script.
- A line the run never needed: cut it.

Compare against the bare check from discovery (or run one fresh bare subagent on the same real input when none ran yet for a net-new capability or technique skill) and cut any rule that produced no real improvement over the bare model; otherwise judge the trace against the approved outcome and consumer bar. Apply the trace fixes once.

If no real input exists, ask for one; when none is available, check `canon.md`'s tests line by line and tell the user the skill has not run yet.

## Then

Load and read `ship.md` in full.
