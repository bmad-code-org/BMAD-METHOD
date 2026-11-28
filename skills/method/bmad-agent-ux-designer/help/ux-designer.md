---
title: "Sally (UX Designer) Deep Guide"
when: "Sally: branding, websites, Stitch/Figma/Claude, ux-audit"
tags: [ux, sally, branding, design-md, experience-md, stitch, figma, claude-design, website-design, ux-audit, ux-quick, ux-system, ux-epic, trigger-map, design-system, wcag]
related: [method/planning-skills, method/altitudes, method/working-in-an-organization]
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
| `ux-system` / `ux-epic` | Yes | Shared `DESIGN.md` tokens & IA (`initiative-*`) or per-epic flows/states/mockups (`epic-*`) |

## Creative tools, external handoffs & standards

- **Built-in visual coaching:** Uses `creative_tools` (`color-themes`, `design-directions`, `excalidraw-wireframe`, `key-screens`), reference `DESIGN.md` / `EXPERIENCE.md` spines, and `modules.core-tools.design_system`. Customize `creative_tools` and spine examples in `_bmad/custom/bmad-agent-ux-designer.toml`, and set `design_system` under `[modules.core-tools]` in `_bmad/custom/config.toml` or `config.user.toml`.
- **Two-way external design handoffs:** Builds outbound briefs and distills inbound returns from **Google Stitch** (`.stitch/DESIGN.md`), **Claude Design**, **Figma** (Figma MCP / Figma Make), **Penpot**, and **v0** into verified `DESIGN.md` and edge-state-complete `EXPERIENCE.md` contracts.
- **UI quality stance:** Resolves empty, loading, error, and permission states before coding handoff; formal WCAG compliance is opt-in per design system/brand rather than unrequested ceremony.
