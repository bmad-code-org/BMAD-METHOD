# Convert

Inventory source behavior, attribution and license obligations, invocation, permissions, outputs and failure recovery. Preserve upstream files and the original invocation unless a change was authorized. Work on a copy and replay the same success and failure before switching over.

A skill or prompt from another tool becomes the smallest BMad skill holding the same know-how in the shape it needs. Bare paths resolve from `{skill-root}`.

A skill folder the user wants brought to BMad where it sits follows In place. Anything else follows Rebuild.

## Read and extract

Read every file in the source skill (entry file, references, assets, scripts, and config), never the entry file alone. Extract its outcome, who consumes it, when it should fire, the know-how a model would not have, any scripts, and host-specific assumptions.

When converting a frustrating or underperforming skill (unless moving fast), ask briefly what broke or disappointed the user in real runs so the conversion fixes real pain points and feeds any follow-up eval.

## Drop

Apply the canon's core test and three-rung ladder (`canon.md`); keep only what prevents a failure:

- Host mechanics, slash-command syntax, and `$ARGUMENTS`.
- Unnecessary CLI wrapper scripts or brittle regex parsers over prose — replace with Rung 1–2 prose or inline shell (`canon.md`).
- Canon test 10 slop, rewritten as literal actors, conditions, and actions.

## Frontmatter

BMad uses `name` and `description` only, not agentskills.io's optional `license`, `compatibility`, `metadata`, or `allowed-tools`: `description` is the whole trigger and `allowed-tools` is a host concern.

## In place

Present one compact execution plan in chat and touch nothing before approval:

- **Name:** kept unless the user wants their prefix on it.
- **Description:** rewritten to `canon.md`.
- **Shape:** `plain-skill`, `agent`, `memory-agent`, `document-template`, or `rendered` (only on request), with one line on why; load its shape file on approval.
- **Normalized paths and config:** `uv run "{skill-root}/scripts/<name>.py"` for earned scripts, `uv run "{project-root}/_bmad/scripts/resolve_config.py"` / `resolve_customization.py` for config and overrides, skill-contained backticked paths resolving inside the skill (external files use `{project-root}/...` or a config path), and `invoke the <name> skill` for other skills.
- **Registration:** `bmod.toml` from `shapes/module/shape.md` when the user wants a single-skill module.
- **What drops:** listed by file, plus any passages the user wants preserved verbatim.

On approval, skip discovery. Create a disposable project mirror with an empty `_bmad/` directory so the checker can locate its tests. Stage the source at `skills/<relative-path>` under its intended name and its tests at `tests/<relative-path>`. Include required companions. Apply only agreed changes to the staged files.

From the mirror root, run the source checks in `ship.md` with the staged skill as `{target}` and the mirror as `--project-root`. If the source has tests, confirm they ran. Replay a representative success and failure against both versions in isolation. If verification fails or either replay is unavailable or regresses, leave the originals untouched and show the gap.

Otherwise show the diff and results, confirm replacement, back up the originals and switch the skill and tests together. Set `{target}` to the final folder and finish `ship.md` against the real project.

## Rebuild

For a skill rebuilt beside the source, load `discover.md` with the extraction as input. Discovery asks only what the source omitted — usually the consumer, near misses, and name — and defaults to `lean`.

Leave the original source untouched so the user can keep running it or compare old versus new in a `bmad-eval` variant eval at handoff.
