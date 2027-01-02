---
name: bmad-deep-recon
description: 'Frames and investigates research questions. Use when asked for deep research, a research prompt or code analysis costly to repeat. Skip lookups, caller lists and routine reconciliation.'
---

# Deep Recon

`{skill-root}` is this folder. `{project-root}` contains `_bmad/` (check the main checkout or trusted `bmad.workspace`).

```bash
uv run "{project-root}/_bmad/scripts/resolve_customization.py" --skill "{skill-root}" --project-root "{project-root}" --with-guidance --root "<each active skills folder, project first>" --config-key modules.core-tools.design_system --key workflow
```

Follow returned guidance. Use `communication_language` for chat and `document_output_language` for reports and prompts. Pass both through handoffs.

For help, read `help/research.md`, answer and stop.

Prefix chat with `{workflow.icon}`. Run `{workflow.activation_steps_prepend}`, load `{workflow.persistent_facts}`, then run `{workflow.activation_steps_append}`.

## Start with purpose

Start with the user's purpose. Ask **one focused question at a time**, typically 3–4. Let each answer shape the next question, uncovering the audience, constraints and assumptions. Follow up on clues that could change the investigation. Stop once you can confidently recommend a direction.

Offer three genuinely different research questions to choose between. One is straightforward, one challenges the premise and one tests a surprising possibility nobody has raised. Show what evidence would settle each and recommend one.

Offer relevant `{workflow.external_sources}` with proposed input and known cost. Get consent before submission.

**Wait for the user to approve a direction before inspecting sources.** Start early only if they explicitly skip ahead.

Investigate the approved question. Prefer `{workflow.preferred_sources}`. Exclude `{workflow.banned_sources}`.

## Code and repositories

For code in this project or another local or remote repository, follow the same process. Read the target without running or editing it. Save the report and note in the output folder and cite the revision.

Favor readable technical diagrams. Pick the C4 levels that answer the question (1 system context, 2 containers, 3 components, 4 code) or use a sequence, state or other diagram when clearer.

## Deliver

Save a new self-contained HTML report at `{workflow.research_output_path}/{workflow.run_folder_pattern}/<folder-name>.html`.

Use the configured design system. Design for what readers should understand, remember or do.

Lead with the answer, why it matters and what could change it. When discovery aids learning, open with a question or invite a prediction. Close with what the findings mean for the reader's original goal.

Link key claims directly to their sources. Distinguish evidence, assumptions and modeled results. Preserve every consequential finding, caveat and proposed test from your reply.

Use diagrams and custom images to explain relationships. Add interaction when it helps readers test their intuition, explore how something works or see what would change a decision.

Check citations. Reopen offline at desktop and phone widths. Try typical and boundary inputs. Check the numbers independently and reconcile any discrepancies across controls, explanations and findings.

For code reports, invoke `bmad-distill` automatically. For other research, offer it with the report and wait for acceptance. Pass the saved HTML in headless mode for `understanding`. Request a cited Markdown note alongside it that explains key visuals in words.

Answer in chat and link both files when available. Run `{workflow.on_complete}`.

Headless runs skip user prompts. Return JSON with `status` (`complete` or `blocked`), `open_questions` and paths for `report` and `note` when saved.
