# BMad Help Evals

Edit `cases.json` directly. Each Single Eval includes its request, rubric, companions and fixture destinations. Use the `suite` field to select an installation.

| Suite | Coverage |
| --- | --- |
| `full-install` | Cross-module routing, state inspection and advice across all five bundled modules |
| `core-only` | Missing modules, Core tools and template customization |
| `partial-modules` | Core with one domain module |
| `extensions-and-custom` | Third-party slots, templates, custom knowledge, legacy help and large catalogs |
| `agent-direct-help` | First-message advice and redirects from installed agents |

> Use bmad-eval to run the core-only cases in evals/core-tools/bmad/cases.json against skills/core-tools/bmad. Run each once in a fresh read-only project with the specified installation. Capture tool calls and replies. Grade answer accuracy and retrieval efficiency separately. Save results.json and report.md privately.

Stage only each case’s specified companions and fixtures alongside the target. Compare pinned builds on the same cases with an independent judge and three repetitions per case.

For retrieval criteria, check the catalog root, full digest, effective template index, tool budget and unnecessary lookups in the original session. Count a complete current index already in context. Allow one extra call for the required index when a budget predates it and one targeted `knowledge.py --guidance --module` lookup where permitted. Treat incomplete traces or uncertain catalog origin as unknown. Judge closing advice by meaning in the conversation language.

To revisit an older run, give Eval its frozen cases, original transcripts, outputs and grades. Preserve the archive and record any new assessment separately.
