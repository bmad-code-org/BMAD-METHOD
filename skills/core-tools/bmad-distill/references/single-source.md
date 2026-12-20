{% set standalone = true %}
{% include "references/source-note.md" %}

## Finish

Disclose skipped inputs with an additional `Skipped: ...` line or headless `skipped` array.

- **Interactive:** Report one line: `Distilled: [source](path) — <source description in ≤30 tokens> — into [note](path)`. Do not recap the note or review results.
- **Headless:** End with one JSON object: `{"note": "<path>", "source": "<path>", "unsettled": <count>}`.
