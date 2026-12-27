# Shape: plain skill

A `SKILL.md` an agent follows, with references, scripts, or assets only when needed. Bare paths resolve from `{skill-root}`.

## Files

| File | From | When |
|---|---|---|
| `{target}/SKILL.md` | `shapes/plain-skill/assets/SKILL-template.md` | always |
| `{target}/references/<topic>.md` | authored directly | branch-only rules loaded on demand |
| `{target}/scripts/<name>.py`, `{tests}/test_<name>.py` (`{tests}` is `tests_dir` from `prepass.py`) | authored directly | a required guarantee justifies bundled code under `canon.md` |
| `{target}/assets/<file>` | authored directly | template or static file emitted |
| `{target}/customize.toml` | `shapes/plain-skill/assets/customize-template.toml` | teams override settings |
| `{target}/bmod.toml` | `shapes/module/assets/single-bmod-template.toml` or `shapes/module/assets/member-bmod-template.toml` | registering in a module |

Load and read the needed starter templates in full and write them directly into `{target}`, leaving runtime tokens (`{project-root}`, `{skill-root}`, `{workflow.*}`, `{slug}`, config keys) untouched.

## Rules

- Follow `canon.md` (prose → inline shell → bundled script) and `lenses/standards.md`; load and read `shapes/plain-skill/assets/example.md` in full when you need a minimal finished example, and list `"scripts/frontmatter.py"` beside any exported `bmod.toml` script that imports it.
- Keep only needed activation steps and `customize.toml` keys; outside BMad, use plain paths and drop `_bmad/` scripts, `customize.toml`, `bmod.toml`, and `## On activation`.
- Give distinct modes one reference each (no router for a single-purpose skill), add a TOC to references over ~100 lines, and omit README, changelog, and install notes.
- State whether to run or read each bundled script so the agent skips script source; keep judgment in `SKILL.md`, and leave customization writes to `bmad-customize`.
