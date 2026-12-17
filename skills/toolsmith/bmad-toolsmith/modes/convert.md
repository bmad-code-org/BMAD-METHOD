# Convert

A skill or prompt from another tool becomes the smallest BMad skill that holds the same know-how, in the shape it needs. Bare paths resolve from `{skill-root}`. If `{reports_folder}` left context, recover it via `SKILL.md` activation steps 1 and 5 (`resolve_customization.py --key workflow` and `resolve_config.py --key core.output_folder`).

A skill folder the user wants brought to BMad where it sits follows In place. Anything else follows Rebuild.

## Read and extract

Read the source whole. Extract its outcome, who consumes it, when the author meant it to fire, the know-how a model would not have, any scripts, and what it depends on from its host.

## Drop

The canon's core test decides; keep only what prevents a failure. That drops:

- The host tool's mechanics, slash-command syntax and `$ARGUMENTS` included.
- LLM slop, coined jargon, gratuitous metaphors, and hollow aphorisms, rewritten as the concrete actor, condition, and action they mean (canon test 10).

## Frontmatter

BMad uses `name` and `description` only, not the agentskills.io spec's optional `license`, `compatibility`, `metadata` or `allowed-tools`: `description` is the whole trigger and `allowed-tools` is a host concern.

## In place

Set `{target}` to the source folder and work there.

The execution plan lists what will change, and nothing is touched before approval:

- The name, kept unless the user wants their prefix on it.
- The description, rewritten to the canon.
- The shape, when it changes (plain skill, script-utility for mostly deterministic work, agent for a persona with a menu, memory-agent for cross-session memory, document-template for coached documents, or rendered skill/agent only on request), with one line on why; load its shape file on approval.
- Paths and config reads normalized: `uv run "{skill-root}/scripts/<name>.py"` for own scripts, `uv run "{project-root}/_bmad/scripts/resolve_config.py"` / `resolve_customization.py` for config and overrides, skill-contained backticked paths resolving inside the skill (files outside the skill use `{project-root}/...` or a config-derived path), and `invoke the <name> skill` for other skills.
- `bmod.toml` with both tables when the user wants a single-skill module, from `shapes/single-skill-module/shape.md`.
- What is dropped, by file.
- The passages the user wants kept word for word. On approval write them, blank-line separated, to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-protected.txt` for `cut_check.py --protect-text` at ship.

On approval, copy the source to `{reports_folder}/<YYYYMMDD-HHMMSS>-<skill>-before/` before changing it; ship compares against that copy. Skip discovery; the skill as it stands answers its questions. Then load `ship.md`.

## Rebuild

For a skill rebuilt beside the source, load `discover.md` with the extraction as its input. Discovery asks only what the source never said, usually the consumer, the near misses and the name, since a source is usually named for its host.

From the execution plan on, the approach is lean.

Leave the source untouched; the user may still run it where it lives.
