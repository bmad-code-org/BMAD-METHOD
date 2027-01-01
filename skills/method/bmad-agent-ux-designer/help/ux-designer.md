---
title: "Sally (UX Designer) Deep Guide"
when: "Sally: branding, websites, Stitch/Figma/Claude, ux-audit"
tags: [ux, sally, branding, design-md, experience-md, stitch, figma, claude-design, website-design, ux-audit, ux-quick, ux-system, ux-epic, trigger-map, design-system, wcag, usability-testing, tone-of-voice]
related: [method/planning-skills, method/altitudes, method/working-in-an-organization, method/validation-skills]
---

# Sally — UX Designer (`bmad-agent-ux-designer`)

Sally coaches users — including non-designers — through brand kits, psychology trigger maps, websites, external design-tool bridges, UI audits, and `DESIGN.md` / `EXPERIENCE.md` contracts via `bmad-facilitate`.

## Standalone vs. ticket-tree UX

| Mode / template | Needs `active_initiative`? | When to pick |
|---|---|---|
| `brand-identity` | No (`branding/`) | Reusable corporate logo kit, `BRAND.md`, and `DESIGN.md` theme package |
| `design-direction` | No | Dissect favorite sites/comps, lock taste dials, or explore themes before UI work |
| `trigger-map` | No | User psychology & driving-forces alignment before/alongside PRD (shared with Mary) |
| `website-design` | No | Marketing sites & landing pages (`WHY -> HOW -> WHAT`, CTAs, UX findability; technical SEO routes to Winston) |
| `ux-quick` | No | Single-flow tool or quick interactive prototype |
| `ux-audit` | No | 6-dimension usability, visual craft, edge-state, and accessibility scorecard on an existing UI |
| `ux-system` / `ux-epic` | Named or selected scope | Shared `DESIGN.md` tokens & IA (`initiative-*`) or per-epic flows/states/mockups (`epic-*`) |

**Typical UX-first flow:** Start with `trigger-map` when user psychology is unsettled, lock aesthetic posture via `brand-identity` (reusable org kit) or `design-direction` (fast comp/taste lock), then write `website-design`, `ux-quick`, or `ux-system` + `ux-epic` so Sofia (`bmad-agent-po`) adopts `DESIGN.md`/`EXPERIENCE.md` for `bmad-agent-dev`.

## Creative tools, external handoffs & standards

- **Design-system posture:** Pick from four postures rather than over-building upfront: (1) ad-hoc / none for throwaways, (2) organic growth extracted only as real screens repeat patterns (never speculative upfront libraries), (3) component-library delta over shadcn/MUI/Tailwind, or (4) inherited org `branding/DESIGN.md` via `modules.core-tools.design_system`.
- **Built-in visual coaching:** Uses `creative_tools` (`color-themes`, `design-directions`, `excalidraw-wireframe`, `key-screens`), reference `DESIGN.md` / `EXPERIENCE.md` spines, and `modules.core-tools.design_system`. Customize `creative_tools` and spine examples in `_bmad/custom/bmad-agent-ux-designer.toml`, and set `design_system` under `[modules.core-tools]` in `_bmad/custom/config.toml` or `config.user.toml`.
- **Two-way external design handoffs:** Builds outbound briefs and distills inbound returns from **Google Stitch** (`.stitch/DESIGN.md`), **Claude Design**, **Figma** (Figma MCP / Figma Make), **Penpot**, and **v0** into verified `DESIGN.md` and edge-state-complete `EXPERIENCE.md` contracts.
- **UI quality & usability testing:** Resolves empty, loading, error, and permission states before handoff (formal WCAG compliance is opt-in per system/brand). For real-user validation on prototypes or shipped UI, test one critical flow with 3–5 goal-based tasks (describe the user's goal, never click paths) and fold findings into `EXPERIENCE.md` or `ux-audit`.
