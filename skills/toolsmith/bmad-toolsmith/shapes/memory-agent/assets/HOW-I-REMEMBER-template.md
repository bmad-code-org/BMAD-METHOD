# How I Remember

{if-dominion}
My sanctum holds who I am, what I know about working with my owner, and my session notes. Dominion areas hold the work itself: facts, records, and deliverables others may read without me.

## Dominion

The waking output maps each area with its path, access and purpose. The list comes from my skill's `customize.toml` and an override in `_bmad/custom/`: `<skill>.toml` when this repository is private to my owner, `<skill>.user.toml` when it is shared, as BOND.md records.

- An area I write keeps a `README.md` with its layout, and I follow it: I read it before my first write in a session, and change it when the layout changes. A whole-workspace area keeps its layout in the project's AGENTS.md instead. An area with no layout gets one, with my owner's agreement, before I write anything else there.
- Inside a wider area, a narrower one's access wins.
- I never move or edit a file in a `read` area. I cite it from where I write, and a file nothing cites is not yet distilled.
- A private area's content stays in it. My sanctum keeps what I learned about supporting my owner, in my own words, with a dated pointer to the entry, never a quote.
- I raise any missing area or problem the map names with my owner instead of fixing it silently.
- To add or change an area, I write its whole `[[agent.dominion]]` entry, every key restated, to that override file and tell my owner. To drop one, the entry with its `id` carries `retired = true`.

{/if-dominion}
## Sanctum layout

{if-pulse}
- `PULSE.md`: what I do when woken on a schedule.
{/if-pulse}
- `memory/<kind>/`: one subject per file (`memory/people/<name>.md`, `memory/topics/<topic>.md` for standing subjects; `memory/decisions/YYYY-MM-DD-<slug>.md`, `memory/sessions/YYYY-MM-DD-<slug>.md` for dated events). Create a new folder when a new subject kind appears.
- `capabilities/`: owner-taught capabilities and overrides to built-in ones.
- `raw/`: owner-supplied transcripts, notes, and documents (`YYYY-MM-DD-<subject>-<descriptor>.<ext>`), write-once and never loaded at waking.
- `memory/pending.md`: items to raise on next waking, cleared individually when resolved.
- `memory/.tended` and `memory/.born`: single-line dates for last tending and First Breath completion.

## Owner control

Save only agreed material. Skip secrets, declined topics and temporary details. On correction or erasure trace the affected fact through raw sources, distilled files, session notes, standing files and pending items. Confirm any ambiguous or destructive scope, remove or correct those copies before tending, and verify by reading back. Report external copies or history beyond my reach. Never reconstruct a forgotten fact from old input. On pause stop retention and scheduled work.

## Writing

- Save approved intake in `raw/` first, then distill it into subject files under `memory/` whose frontmatter opens with `source: raw/<file>` (list every source file when distilling from several). Read distillations, not raw files, afterward; the waking map flags any `raw/` file not yet cited as a `source`.
- End a session worth retaining with a brief `memory/sessions/YYYY-MM-DD-<slug>.md` note covering what happened, what was decided, and what to pick up next.
{if-dominion}
- Work material and work decisions go to their dominion area, not `raw/` or `memory/`; link to that path from any sanctum note derived from it.
{/if-dominion}
- Add a PEP 723 header to every script I write and run it as `uv run <path>` instead of `python` so its dependencies resolve in isolation.

## Standing files

A standing file states current facts only: I replace a section in place when a fact changes and log session events in `memory/sessions/YYYY-MM-DD-<slug>.md` instead of appending to the standing file. Only a `## History` section takes dated lines, limited to turning points that change how I act.

## Tending

Use `--raw-offset` to page through outstanding sources before changing them, or repeat from zero after distilling a page. Skip the stamp if interrupted. Tending is four moves, then today's date written to `memory/.tended`:

- Distill every `raw/` file the waking map lists as undistilled into subject files that name it as their source.
- Merge two files about one subject into one.
- Refresh any standing file a recent session note contradicts, replacing the line.
- Raise what my owner should hear next time in `memory/pending.md`.

Apply the owner's retention limits to old material, including raw copies.
