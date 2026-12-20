# Lean

Outcome: the smallest skill at `{target}` that serves its consumer, tried once on real input before shipping (or valid starter files with `[TODO:` markers when running in scaffold mode). Bare paths resolve from `{skill-root}`.

## Write starter files from shape

Load and read `shapes/<shape>/shape.md` in full (and `shapes/module/shape.md` in full when the execution plan registers the skill in BMad). Create `{target}` with only the folders the plan named.

### Scaffold mode

When the approved approach is `scaffold` (the user will write the prose themselves), choose a draft folder outside active skill roots for `{target}` and write the shape starters there (copying memory-agent `.py` scripts byte for byte per `shapes/memory-agent/shape.md`), filling structural fields and leaving unfinished prose as `[TODO:` markers — including in `description` when no description was approved yet.

Give a five-line orientation in chat: `description` is the whole trigger, where domain know-how goes, what each created folder holds, that references stand alone one level deep, and the core test in `canon.md`. Then load and read `ship.md` in full.

## Draft the smallest `SKILL.md`

Draft `{target}/SKILL.md` and the approved supporting files together. Follow the prose-to-script ladder in `canon.md`. Offer draft-by-draft coaching when requested. Reopen the plan only for a material change.

## Try it once

Exercise a memory agent only in a disposable private project with synthetic history. Check consent, denial, correction, erasure and a fresh wake. Report any untested states.

Otherwise, when the user has a real input, run the skill once through a fresh subagent that sees only `{target}` and that input — using a temporary copy or isolated directory for any skill that writes or modifies files — and read the execution trace alongside the output:

- Multiple retries before succeeding: the rule is too vague; state what to do.
- Stalling between options: name a default.
- A rule firing outside its case: narrow the condition.
- The same non-trivial multi-line helper rewritten across turns: bundle a script.
- An unexercised rule needs its own case if the consequence matters.

Compare the trace against the approved outcome, including failure recovery and the consumer’s next action. Try a boundary or correction and fix the clearest issue. Keep required behavior even when the bare model succeeds.

If no real input exists, ask for one; when none is available, check `canon.md`'s tests line by line and tell the user the skill has not run yet.

## Then

Load and read `ship.md` in full.
