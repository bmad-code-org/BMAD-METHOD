---
title: "Acme Orbit UX Guidelines"
when: "Acme Orbit UX rules: settings nav, billing contrast, data tables"
tags: [acme, orbit, ux, navigation, tabs, sub-nav, billing, wcag, tables, pagination]
related: [acme/arch-standards]
---

# Acme Orbit UX Guidelines

- **Settings navigation:** Always use a **left vertical sub-nav** whenever a settings area has **more than 4 categories** (never horizontal top tabs). On viewports **below `768px`**, collapse the sub-nav into an **Orbit `ActionSheet` drawer**.
- **Billing & destructive flows:** Require **WCAG AAA (7:1)** text contrast and a two-step typed confirmation modal for plan cancellation.
- **Large data tables (`>10,000` rows):** Use **Orbit `DataGrid`** with **server-side cursor pagination** (default page size `25`; never offset pagination).
