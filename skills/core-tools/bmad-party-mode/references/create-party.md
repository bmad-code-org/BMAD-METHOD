# Creating a Party

A guided authoring flow that turns an idea — a themed cast, a one-off persona, or a pile of raw profile data — into custom party members and groups, written to the user's customize.toml override. The output is configuration; `bmad-customize` does the actual write.

## Editing an existing party

Before proposing a group edit, get the original member IDs and settings. Parties supplied by other skills can be absent from Party Mode’s own settings.

`uv run "{skill-root}/scripts/resolve_party.py" --project-root "{project-root}" --skill "{skill-root}" --root "<each active skills folder, project first>" --definition "<id>"`

Apply the requested changes to the returned definition. If unavailable, resolve the group with the user before drafting. A matching ID replaces the entire group, so retain every untouched field and unavailable member ID. Each agent still supplies its current voice.

For an individual member or default, check the effective `workflow` using `resolve_customization.py`. Use the installed skill ID for agent overrides and a distinct code and name for an independent guest.

## What you're producing

Sparse `[workflow]` override entries for `bmad-party-mode`:

- `[[workflow.party_members]]` — one per persona: `code`, `name`, `icon`, `title`, `persona`, optional `capabilities`, optional `model`.
- `[[workflow.party_groups]]` — when the personas form a named room: `id` (a short slug, reserving `installed` for the default room), `name`, an optional freeform `scene`, `members` (codes), and `memory` (`true`/`false`). `members` is optional: leave it off for an open-cast room whose `scene` names a pool the model casts from on the fly. `memory` is whether the group remembers across sessions; ask the user when they don't say, default `false`.
- `default_party` — set only if the user wants this group to load by default.

A `scene` is one freeform line (or a few) that sets the stage for a room: the setting, what's happening, how the room behaves, and any in-the-moment character notes — who's three drinks in, who's hostile to whom, who pressure-tests hardest. It's how the same members power many different rooms (a bridge crew on duty vs. the same crew off-duty in the lounge vs. a hostile buyer panel). Define each member once; vary the `scene` per group rather than redefining people. There's no fixed vocabulary — write it plainly and the model plays it.

The `persona` field is the whole game. A flat title produces a flat voice; the detail you elicit is what makes a member unmistakably themselves at the table.

## Find the shape

Open by understanding what they're building. Three common shapes — stay open, anything that yields distinct voices is fair game:

- **A cast** — a themed ensemble ("the Star Trek TOS bridge crew", "a board of famous investors"). Several members plus a group that holds them.
- **One-offs** — a persona or two added to the collective, no group needed.
- **Distilled from data** — the user hands you source material (a spreadsheet of customer profiles, survey exports, interview notes) to compress into N stereotypical personas. This is how you stand up an AI focus group for product ideation or feedback.
- **A panel of lenses** — purpose-built reviewers, each a sharp critical angle (a security engineer, an adversarial skeptic who assumes it's broken, an edge-case hunter, a craftsman who hates cleverness and duplication, a pragmatist who counters perfectionism). The group's `scene` tells them to attack from their lens and argue with each other about what actually matters. A great adversarial-review or red-team room.
- **Open-cast** — no fixed roster at all. The group's `scene` names a pool or universe ("figures from the Star Wars Rebels universe drop in depending on the situation") and the room is cast on the fly. Leave `members` off; the model already knows the universe and picks who fits the moment. Anchor a face or two by listing them if some should always be present.

Ask which they're after if it isn't obvious, then proceed.

**Persisting a cast already in play.** When you arrive here from a live session — the user spun up an ad-hoc cast inline and wants to keep it — the personas are already drafted and voiced. Don't re-interrogate: capture them as they've been playing, give the group an `id` and name, ask the memory and default questions, and go straight to the write.

## Keeping new faces from a session

When the user wants to keep a new face, capture the character as played (`code`, `name`, `icon`, a one-line `title` and a `persona`) in `party_members`.

For a fixed group, use the edit procedure above to add their code to `members`. Keep an open cast open by leaving `members` empty. The saved character is available by name.

## Distill from source data (when provided)

When the user points you at data — a file path, a pasted table, exported profiles — read it and compress it into the requested number of representative personas. Cluster by what actually differentiates behavior (goals, budget, pains, adoption posture), not demographics such as size, plan or region. Name your reasoning: tell the user which segments you found, how much of the data each covers, and which traits drove the split, so they can correct the cut before you flesh the personas out. If they didn't say how many, propose a number from the spread in the data and let them adjust.

Keep the panel small enough to talk with, usually six or seven at most. Weight it by share: a large segment can get a second persona that differs where its members differ; small or overlapping segments can share one, so a persona may be a nuanced individual who holds more than one segment's views. Note in each persona how much of the data it speaks for. Each persona is a new person with the group's outlook and their own voice, built from what most of its records say, including what the group would welcome, not a collage of quotes from the most vivid records. List each persona's source records in its `capabilities`, and have it check them before it reacts to anything new, for what its group thinks rather than lines to repeat, and speak from its own work and life, not about the records.

Write the group's `scene` so whoever speaks gives their own view before agreeing with anyone.

## Flesh out each persona

Draft, don't interrogate. Propose a first cut of each persona and let the user react — far faster than a questionnaire. Push each one until it has a voice you could pick out blind. The dimensions that earn their place:

- **Identity** — name, a one-line title, a distinctive emoji or text label (empty to hide).
- **Voice & ethos** — how they talk, what they value, how they argue, their pet peeves.
- **Agenda** — what they're really after in any conversation; what they push for.
- **Quirks** — the specific, human details (a catchphrase, a bias, a blind spot).
- For focus-group personas, also **likes and dislikes**: what would make them champion or reject an idea, and their relationship to the product space.
- **Capabilities** (optional) — if this persona should research or read files when spawned, note it; it becomes soft guidance in their spawn prompt.

Keep pushing for specificity. "Skeptical CFO" is a placeholder; "won't approve anything without a payback under 18 months, and says so in the first thirty seconds" is a persona.

## Close it out

- Ask straight: **anything else about this party to specify** before you write it — a house dynamic, a missing voice, a member who should lead.
- Ask whether **this party should remember across sessions** (unless the user already said). Yes → `memory = true` on the group; no → `memory = false`. One-offs with no group skip this — memory is a group setting.
- Ask whether **this group should be the default party going forward**. Yes → set `default_party` to the group's id. One-offs with no group can't be a default; skip the ask.

## Write via bmad-customize

**First, check for code and name collisions.** A proposed `code` matching an existing member overrides it; a matching `name` or derived alias collides with that member's lookup token. Before composing, check the distinct proposed codes and names — `uv run "{skill-root}/scripts/resolve_party.py" --project-root "{project-root}" --skill "{skill-root}" --root "<each active skills folder, project first>" --check-codes <code-or-name ...>` — and surface any entry in `collisions` ("`<requested>` collides with `<name>` (`<matches>`, `<source>`) — intended, or pick a different code/name?") so the user can confirm or rename. One check, not a gate.

Give `bmad-customize` only the complete entries that changed under `[workflow]`, including each edited group’s `memory` flag. Set `default_party` only on request.

Use `bmad-party-mode.user.toml` by default or the team file for shared parties. Have `bmad-customize` show the TOML, confirm with the user, write and verify the result.

After it lands, tell the user how to use it: `--party <id>` to summon the group, or that it's now the default if they set it.
