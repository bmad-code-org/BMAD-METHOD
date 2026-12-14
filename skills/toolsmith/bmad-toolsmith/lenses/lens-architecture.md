# Lens: architecture

Lane: structure and progressive disclosure, per the standards and the canon. The bar: the entry carries only what every route needs; everything the skill promises exists and resolves.

- Branch content in `SKILL.md`, a section only some routes use: high when it is a large share of the entry, else medium; it belongs in a reference. An entry every run needs whole stays whole at any size, and a small skill in one file is the right shape. `skill_md_tokens` and `files[].tokens` are evidence for this judgment, not a threshold.
- A reference smaller than its pointer: low; inline it.
- A reference that needs another reference's content to do its own work, or leans on "as described above": high. A route file that ends by naming the next file to load is a hand-off, not nesting.
- A router with one branch, or branches of a line each: medium; inline it.
- A route or step file loaded before its branch is reached: high when the run may never reach it, medium when it always loads later.
- `path_findings` that hold up: a path that does not resolve, a path into another skill, a bare `scripts/` call. High, critical if activation depends on it.
- A skill or capability that coaches a person through a document by hand (asks the questions, drafts the sections, reviews the draft), other than `bmad-facilitate` itself: medium; name it a candidate to become a `bmad-facilitate` template, which brings the review, the resume and the customization with it.
- An agent offering document templates, per the standards' Document templates section: `bmad-facilitate` missing from the `required_skills` of an agent with a `bmod.toml`, or the agent writing a template's document itself: high. A registered agent's templates left in `assets/`, or a module template the agent offers whose `agents:` does not name it: medium.
- Over-applied pattern (parallel reviewers on a one-file transform, a state file on a one-shot, a menu on a one-job skill): medium; state what removing it loses.
- Multi-turn build with no state across turns: medium.
- Skill that writes a document and also keeps a decision log to derive it from: medium; the draft holds the state unless the log is the skill's content (brainstorm ideas, claims ledger, memory).
- Agent (`shape_hint` is `agent`, `rendered-agent`, or `memory-agent`):
  - an `[[agent.menu]]` item or `SKILL.md` route pointing to a missing file (must resolve to an installed skill, an existing prompt file, or a complete inline prompt): high.
  - a capability file holding nothing the persona and one sentence would not supply: low; recommend inlining it.
  - overlapping capabilities, one job split across several, or a persona promising what no capability delivers: medium.
- `bmod_kind` is `none` while the skill ships `customize.toml` or calls `_bmad/scripts`, so help, setup and update checks never see it: critical when the execution plan registered it, medium with no plan, not a finding when the plan chose a plain skill. `invalid`: critical.
- Module record (`bmod_kind` is `record` or `record+skill`) or any skill shipping `help/*.md`, per the standards' Help files section: any pre-pass `help_findings` item (`missing-routing-toml`, `help-frontmatter-missing`, `help-frontmatter-invalid`, `help-frontmatter-keys`), `toml_errors` on `help/routing.toml`, or `help/routing.toml` duplicating skill descriptions verbatim: medium. Install mechanics or `bmod.toml` keys in a help file: low.
- Memory agent, per the standards' Memory agents section:
  - a sanctum seed the shape ships in `assets/`, or `{target}/scripts/wake.py`, `{target}/scripts/init-sanctum.py`, or `{target}/scripts/frontmatter.py`, missing: critical.
  - sanctum content in `SKILL.md`: high.
  - memory kept as one growing file loaded at waking, a token limit that forces pruning, or an index the agent updates by hand: high.
  - a bootloader or First Breath reading the owner's name or language from config: high.
  - facts of the work kept in the sanctum, or a script copying the skill's references or scripts into it: high.

Not flagged: a thin memory-agent `SKILL.md` (thin is the design); the identity files loaded whole on waking; branch lines too small to carve; the same point in two files, which the leanness lens owns; the other lenses' lanes.
