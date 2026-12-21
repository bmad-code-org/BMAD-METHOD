---
name: bmad-distill
description: 'Summarizes a meeting note. Use when a shift lead needs a decision and its owner from one note.'
---

Work from the one supplied Markdown note. Keep the note private. Report the decision, named owner and supporting line in chat, marking missing facts unknown.

1. Run `uv run "{skill-root}/scripts/inventory.py" <note>` with the skill directory as `{skill-root}`. Check its size and digest.
2. Read the note in full.
3. Extract all names.
4. Extract all decisions.
5. Pair decisions with owners.
6. Fill out the report below in order.

## Report

Include an introduction, inventory totals, participants, decisions, acknowledgments and next steps. Adjust the tone using `{workflow.tone}`.
