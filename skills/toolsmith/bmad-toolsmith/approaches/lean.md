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

With real input, try the draft in a fresh context with only `{target}` and the request. Isolate writes in a disposable project. Check whether the consumer can act on the result. Try a relevant boundary or correction.

Trace a missed outcome or unnecessary user intervention to its cause. An instruction may be getting in the way. Remove or relax it if that solves the problem. Supply missing knowledge where needed. Leave successful adaptations alone.

If no real input exists, ask for one; when none is available, check `canon.md`'s tests line by line and tell the user the skill has not run yet.

## Then

Load and read `ship.md` in full.
