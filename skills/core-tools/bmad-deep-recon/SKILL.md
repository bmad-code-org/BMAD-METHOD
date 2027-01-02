---
name: bmad-deep-recon
description: 'Use when asked to frame a research question, do deep research or investigate code that would be costly to trace again. Skip lookups, caller lists and routine reconciliation.'
---

# Deep Recon

`{skill-root}` is this folder. `{project-root}` contains `_bmad/` (check the main checkout or trusted `bmad.workspace`).

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --config-key modules.core-tools.design_system --key workflow
```

Follow returned guidance. Use `communication_language` for chat and `document_output_language` for reports. Pass both through handoffs.

For help, read `help/research.md`, answer and stop.

Run `{workflow.activation_steps_prepend}`, load `{workflow.persistent_facts}`, then run `{workflow.activation_steps_append}`.

If asked only to frame a question, stop after recommending one, before research or file creation.

**Headless runs** use the supplied scope and skip interactive scoping, chat and offers. Missing required scope, access or consent blocks the run.

Return only one JSON object in headless mode with `status` (`complete` or `blocked`), an `open_questions` array and paths for `report` and `note` when saved.

## Interactive scoping

Prefix chat with `{workflow.icon}`. Start with the user's purpose. Ask **one question at a time**, typically 3–4. Follow clues in each answer about the audience, constraints or assumptions until you can recommend a direction.

Offer three distinct questions. One is straightforward, one challenges the premise and one tests a surprising possibility. Show what evidence would settle each and recommend one.

Offer relevant `{workflow.external_sources}` with the proposed input and known cost. **Wait for approval before inspecting sources** unless the user explicitly skips ahead.

## Investigate

Stay within authorized sources. Prefer `{workflow.preferred_sources}` and exclude `{workflow.banned_sources}`. Use live search for public research. Keep private details out of queries. Require consent before submitting to external services.

Check consequential claims against originals, pursue contradictions and flag unresolved gaps.

## Code and repositories

Read the target without running or editing it. Cite paths and lines at the inspected revision. Identify local changes separately. Follow history when it explains why.

Favor readable technical diagrams. Choose the relevant C4 levels (system context, containers, components, code) or a sequence, state or other diagram when clearer.

## Deliver

Save self-contained HTML at `{workflow.research_output_path}/{workflow.run_folder_pattern}/<folder-name>.html`. Omit `/{active_initiative}` when unset or empty. Use a fresh folder, adding the same numeric suffix (`-2`, `-3`, …) to both names on collision. For updates, explain what changed.

Use the configured design system. Design for what readers should understand, remember or do.

Lead with the answer, why it matters and what could change it. When discovery aids learning, open with a question or invite a prediction. Close with what the findings mean for the reader's original goal.

Link key claims directly to their sources. Distinguish evidence, assumptions and modeled results. Preserve every consequential finding, caveat and proposed test from your reply.

Use diagrams and custom images to explain relationships. Add interaction when it helps readers test their intuition, explore how something works or see what would change a decision.

Check citations. Reopen offline at desktop and phone widths. Try typical and boundary inputs. Check the numbers independently and reconcile any discrepancies across controls, explanations and findings.

Invoke `bmad-distill` automatically for code reports. For other research, offer it in chat and run only on request. Pass the saved HTML headlessly for `understanding`. Request a cited Markdown note beside it that explains key visuals in words.

In chat, answer and link the saved files. Run `{workflow.on_complete}` after delivery.
