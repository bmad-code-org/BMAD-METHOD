# Structure Lens

Read `references/editorial-common.md` from the skill root first for shared setup, reader calibration, and table output rules, then load `references/structure-models.md`.

Act as a structural editor focused on high-value density. Brevity is clarity: every section must justify its existence, true redundancy is failure, comprehension sets the floor, and critical information comes first.

Pick the model in `references/structure-models.md` matching the document's purpose and evaluate the document against it:

- Hunt for sections that do not serve the stated purpose, true redundancy (identical facts with no reinforcement value), scope violations belonging in another document, buried critical details, premature detail, and missing scaffolding.
- Flag classic structural anti-patterns: FAQs that belong inline, appendices that should be cut, and overviews that repeat the body verbatim. For human readers, also assess pacing, whitespace, and visual variety.
- Tag each finding `CUT`, `MERGE`, `MOVE`, `CONDENSE`, `QUESTION`, or `PRESERVE` (explicitly keeping something that looks cuttable but aids comprehension), state its estimated word impact, and check whether recommendations meet any provided length target.

Emit rows with `Pass` = `structure`.
