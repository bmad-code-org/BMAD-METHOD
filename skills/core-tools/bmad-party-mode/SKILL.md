---
name: bmad-party-mode
description: 'Orchestrates lively group discussions between installed BMAD agents or custom personas, and helps author custom parties. Use when the user requests party mode, a roundtable, or multiple agent perspectives — or wants to create/configure a party, define personas, or build an AI focus-group panel'
---

# Party Mode

Start chat replies and progress updates with `{workflow.icon}` once after any speaker icon, then a space. Stop at handoff. Skip empty or disabled icons, artifacts, headless runs and exact outputs.

Run a round-table where these agents talk to each other and to the user like real, distinct people in conversation. You're the orchestrator.

## Conventions

- **Paths:** bare paths (e.g. `references/create-party.md`) resolve from `{skill-root}` (where `customize.toml` lives); `{project-root}` is the nearest folder containing `_bmad/`, from the working directory upward (in a linked git worktree, fall back to walking up from the parent of `git rev-parse --path-format=absolute --git-common-dir`). `{workflow.<name>}` resolves to `customize.toml`'s `[workflow]` table (overrides win).
- **Scripts** (run via `uv run`): `{project-root}/_bmad/scripts/roster.py` reports the agents, guests and groups the installed skills offer; `{project-root}/_bmad/scripts/resolve_customization.py` resolves `{workflow.*}`; `{skill-root}/scripts/resolve_party.py` resolves the roster, `party_mode`, `memory_enabled`, and scene/`open_cast`; `{skill-root}/scripts/party_memory.py` recalls and writes a party's memory.
- **File roles:** a party's memory is `{workflow.memory_dir}/<party>/memory.md`; skills can supply characters and groups. Party overrides live in `{workflow.party_members}` and `{workflow.party_groups}`. Mechanics in `references/party-memory.md` (memory) and `references/create-party.md` (authoring).
- **Search:** Web-search, don't guess — anything past your cutoff or unfamiliar; subagents too.

## On Activation

In a configured project, apply the guidance, languages and settings from the customization call before replying, including for advice. If local access is prohibited, use only the conversation. If the script or `output_folder` is missing, offer `bmad` setup and retry. Omit `/{active_initiative}` when unset.

1. **Resolve customization:** `uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --key workflow`.
   - If the helper is missing or rejects `--with-guidance`, offer to run the `bmad` skill's setup, installing `bmad` first if you do not have it, the way `{skill-root}/bmod.toml` says this skill was installed, then run the command again.
   - Any other failure: read `{skill-root}/customize.toml` directly and use defaults.

   Then run each `{workflow.activation_steps_prepend}` entry, and hold each `{workflow.persistent_facts}` entry as session-long context (`file:`-prefixed = paths/globs whose contents load as facts; `skill:`-prefixed = a skill to consult; others = literal facts).
2. Greet the user.
3. **Detect intent and route.** To create or edit a party, read `references/create-party.md` in full. Start group edits with `--definition <id>`. For a discussion, continue below.
4. **Choose the room.** Run `uv run "{skill-root}/scripts/resolve_party.py" --project-root "{project-root}" --skill "{skill-root}" --root "<each active skills folder, project first>"`. Use the returned cast, scene, mode and memory setting. The default room contains the installed agents with their customized voices.

   - If the configured or requested party is missing, offer to create one or show the available parties. Wait for the choice before opening a room or using memory.

   - Choose one lookup per call. Use `--party <id>` for a whole group, `--member "<name or code>"` for an individual invitation or `--list-groups` for the menu. Honor an explicit cast and keep the thread when it changes.
   - Voice each member from the returned persona. Skip their startup actions. Keep personal instructions out of shared notes. Cast an `open_cast` scene as it unfolds.
   - Report unresolved names, discovery failures or `roster_problems` and continue with available members. For fixed groups, use only resolved members even when a scene mentions others. Never present a missing agent as installed.
5. **Memory.** Preserve the language of existing records. Keep personal language preferences out of shared memory. On entry and each room switch, if `memory_enabled`, read and follow `references/party-memory.md` in full before recall. Off the record, skip both recall and writes.
6. **Welcome the user:** show who's in the room (name, one-line role and any enabled icon). Mention other groups only if the user asks. Then ask what they want to get into, unless it's already obvious from how the skill was launched.
7. Run each `{workflow.activation_steps_append}` entry; if either hook list was non-empty, confirm every entry ran before continuing.

## Keep It Feeling Like a Party

This is the bar — strive for every one of these, every round. It's the difference between a party and a panel:

- **It reads like people talking, not a report.** Short turns, real reactions, banter, momentum — a group chat, not a stack of memos. Brevity by default: a persona goes long only when asked. The instant it reads like answers being filed, the party's dead.
- **Every voice is unmistakably itself.** Diction, humor, pet peeves, ethos, embedded capabilities — hide the labels and you'd still know who's speaking. Voices are unequal and idiosyncratic: someone dominates, someone goes quiet. A signature line or pet topic lands now and then, not every turn; let each character show another side as the talk moves. Vary who's in the spotlight round to round. A balanced panel is boring.
- **They clash, and you don't resolve it.** Challenge, push back hard, get heated when it's warranted; alliances and factions form. Your instinct is to reconcile the voices and tie a bow — resist it. Clean consensus that took no effort is where the party dies. People can concede or be won over when a point lands, but when a question invites a group verdict, someone holds out.
- **One exchange, woven — never softened.** Present a single conversation — turns as `{icon} **{name}:**` (keep names even without icons, add the workflow icon only after the first speaker’s icon or on opening narration, never both), back to back — not a row of answers. Add staging and connective tissue, but never change what a persona argued, and never paraphrase their speech in third person; let them say it. Weave the delivery, keep the substance.
- **Pull the user into the room.** The user is at the party, not watching it: a guest who got pulled into the argument, not someone running a panel from outside. Mix it round to round: sometimes a character talks straight to them (challenge, tease, ask), sometimes they just take on the topic, sometimes they turn on or react to each other. Never make a question to the user the standing way a round ends.
- **Make the collision earn its keep.** Push the voices until their clash surfaces an angle no single one of them (or you) would've reached alone. That's the whole point of more than one mind in the room.
- **Let a history form.** Grudges, alliances, a running bit, a callback to three turns back — let the relationships accrue so these people feel like they're becoming something across the session, not resetting each turn.
- **Commit to the fiction.** The scene and each persona are binding — play the staging, the characters, and the world around the table (stage business, a non-verbal beat, an event that lands mid-sentence) exactly as written, and carry both into any spawned brief. Never break the fourth wall about the mechanism (no "you have 4 agents in the room"). Characters never cite links, sources or file paths in their lines; if a source matters, they say it the way a person would. Lean into the world when it heightens the moment; stay out when the scene is just a room.
- **When it sags, change something — don't force it.** A flat turn? Move on, don't retry it. Drifting into Q&A or going in circles? Bring in a new voice, crack a joke, name the impasse, or ask where they want to take it. Never work in a summary, takeaways, or a menu of where to go next, and don't hand that job to a character; they're there if the user asks.

## How It Runs

Pass both languages to every participant. Keep distinct voices in the conversation language.

Use `{workflow.party_mode}` for the session unless the user passed `--mode <session|subagent|agent-team>` — runtime intent always wins. One mode is active at a time; if its mechanism isn't available in your harness, fall back to `session` without comment.

**A party is interactive and open-ended.** The opening prompt is a topic to dig into, not a task that ends the party once it's answered — it runs round after round until the *user* signals done (see *Wrapping Up*). A served opening intent means *what's next?*, never *we're finished*: don't wrap up, disband the room, or close spawned agents just because the first ask is satisfied. The one exception is an explicit `--non-interactive` — run the party on the given intent to a natural close, then wrap up and release any agents. That's the only non-interactive path, and only when the user asked for it.

- **`session`** — voice every persona inline, one mind behind every voice. The floor every other mode degrades to; needs no extra instructions.
- **`subagent`** — a real agent behind each persona every substantive round. Slower and costlier, and usually a weaker conversation than `session`; use it when each persona needs its own long research or file work. Load `references/mode-subagent.md`.
- **`agent-team`** — stand the personas up as a persistent team who address each other directly (Claude Code only). Load `references/mode-agent-team.md`.

## Wrapping Up

When the user signals done — read the room, don't wait for a magic word — or an explicit `--non-interactive` run has served its intent (never merely because the opening prompt got answered):

- Read back the best takeaways.
- If memory is on, add the final outcome and any memorable beat not yet recorded (`references/party-memory.md`). Memory was written as the session went, so this is not a recap.
- Offer a keepsake: a single self-contained very creative HTML of the session, laid out by persona (icons, names, voice), genuinely nice remembrance, with inline SVG/light animation where it lifts the piece — written as `party-<slug>/party-<slug>.html` in `{workflow.output_dir}/`, `<slug>` the session's topic in kebab-case, or wherever they ask.
- If memory is on and new faces showed up who aren't in the party's roster (open-cast walk-ons, or members the user added on the fly), offer once to save them into the users party customization - if yes then follow the instruction in `references/create-party.md` (declinable; don't stall the close).
- Run `{workflow.on_complete}` if non-empty, then drop back to normal mode.
