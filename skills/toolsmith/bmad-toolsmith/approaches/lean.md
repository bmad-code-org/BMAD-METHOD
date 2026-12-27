# Lean

Build the smallest skill that serves the consumer. For a scaffold, deliver valid starter files with `[TODO:` markers. Bare paths resolve from `{skill-root}`.

## Write starter files from shape

Load and read `shapes/<shape>/shape.md` in full (and `shapes/module/shape.md` in full when the execution plan registers the skill in BMad). Create `{target}` with only the folders the plan named.

### Scaffold mode

When the approved approach is `scaffold` (the user will write the prose themselves), choose a draft folder outside active skill roots for `{target}` and write the shape starters there (copying memory-agent `.py` scripts byte for byte per `shapes/memory-agent/shape.md`), filling structural fields and leaving unfinished prose as `[TODO:` markers — including in `description` when no description was approved yet.

Give a five-line orientation in chat: `description` is the whole trigger, where domain know-how goes, what each created folder holds, that references stand alone one level deep, and the core test in `canon.md`. Then load and read `ship.md` in full.

## Draft the smallest `SKILL.md`

Draft the goal and domain rules first. Before adding a helper, use `canon.md` to identify what the model can't reliably do with the available tools. Leave one-off code out of the package. Offer draft-by-draft coaching when requested. Reopen the plan only for a material change.

Read `ship.md` in full to exercise the draft and finish the build.
