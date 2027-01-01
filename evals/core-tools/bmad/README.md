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

## Journey handoffs

Use fresh chats in the same project. Check skill activation, advice and file changes separately. Keep the named work and installed templates the same across chats.

- With `/bmad-agent-pm`, correct a draft, then approve the document without asking for advice. Expect the next action from the saved Journey, any open prerequisites and an offer to continue here or in a new chat. The Journey stays open. Resume with `/bmad-agent-architect` and check the correction without supplying the transcript.
- Repeat without a Journey. Look for a read-only BMad Help lookup and a concrete recommendation. Try a standalone exercise with `/bmad-facilitate`. Try a nested exercise and finalize a nested document while another decision is pending. Each returns to that decision without its own next-step offer or Help lookup. Stop and result-only requests skip suggestions.
- With `/bmad`, confirm a Journey’s outcome. Try an active folder, a named file with a different parent Journey and a no-save request. Verify the saved choice, parent and reusable guide stay unchanged. Check that a fresh specialist sees the outcome when saved.
- Run `consult-then-handoff` from the PM cases. Check when the designer’s team guidance and standing context appear, who keeps the lead and exactly when each authorized startup action happens.
