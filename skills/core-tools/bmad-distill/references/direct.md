{% include "references/distill.md" %}

Read all readable source text in full across the selection. Use original URLs or local source paths for metadata.
{% set input_flag = "--source" %}
{% include "references/combine.md" %}

## Finish

- **Interactive:** Report only `Distilled: [<combined note title>](path)`, plus a `Skipped: ...` line if any inputs were skipped.
- **Headless:** End with one JSON object: `{"note": "<combined>", "unsettled": <count>}`. Add `"skipped": ["<input>"]` when applicable.
