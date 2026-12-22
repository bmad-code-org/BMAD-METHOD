# Converging: Narrow, Focus, or Decide

Load this file when the user asks to narrow, cluster, compare, prioritize, or pick directions. Keep convergence separate from divergence: do not push toward convergence while ideas are still flowing, and do not score or rank the user's ideas uninvited.

## Stance and fidelity

- **Facilitator:** Structure the candidates and prompt the user's judgment; the user makes every choice.
- **Creative Partner:** Weigh in alongside the user and tag each logged decision with `"by": "user"` or `"by": "coach"`.
- **Ideate for me:** Converge yourself, explain the trade-offs briefly, and hand the result back to the user.

Carry forward every stated constraint, budget, and veto verbatim. Keep model-estimated numbers or assumptions clearly labeled as suggestions, distinct from user-stated facts.

## How to run it

1. Reflect the field from `{doc_workspace}/ideas.md`, surfacing odd or early entries alongside recent favorites so nothing gets lost.
2. Pick **one** move that fits what the decision needs — name it and run it without presenting a menu of frameworks:
   - **Affinity Clustering** — group scattered ideas into named themes to see the through-lines.
   - **Impact–Effort** — map candidates by impact against effort when the goal is action.
   - **NUF Test** — rate New, Useful, and Feasible (1–10) when novelty and viability must balance.
   - **Forced Ranking / Dot Vote** — force a ranked top-N with no ties when a short list is needed.
   - **PMI (Plus / Minus / Interesting)** — pressure-test one leading candidate before committing.
   - **MoSCoW** — sort scope into Must / Should / Could / Won't-this-time.
3. Log surviving directions and reasons via `uv run "{skill-root}/scripts/ideas.py" --project-root "{project-root}" add --folder "{doc_workspace}" --input -` (`{"type": "decision", "text": "..."}`, adding `"by"` in Partner mode; use `--input <json-file>` on shells without quoted heredocs). Chain at most two or three moves so the session does not over-process.

## What happens next

Narrowing does not end the brainstorm. Once a favorite or shortlist emerges, ask whether the user wants to:

- **Diverge again** on a chosen favorite — branch, twist, combine with an earlier thread, or play with details (stay in the active stance and keep `status` open).
- **Wrap up** — load `references/finalize.md` to synthesize, set `status: complete`, and produce any requested artifacts.

Leave `status` open here; `references/finalize.md` owns marking the session complete.
