# Headless Mode

Load this file only when `bmad-brainstorming` is launched without an interactive human in the loop. Interactive requests where a person asks you to generate ideas use `references/mode-autonomous.md` instead. Follow this file for the whole run.

## Detection

Headless applies only when an unambiguous machine signal holds and no human is conversing in the session:

- The caller passes `headless: true` (or an equivalent harness flag).
- Another skill or non-interactive runner invokes this skill with no human message stream.
- `{workflow.activation_steps_prepend}` explicitly declares headless execution.

When a human is present in chat, stay interactive regardless of phrasing.

## Inputs

Read what applies from the caller's first message:

- `topic` — what to brainstorm (required; if absent and uninferable, halt with `"status": "blocked"`).
- `goal` — desired outcome, constraints, or framing.
- `techniques` — specific methods to use; otherwise choose fitting ones from the library.
- `context` — file paths or text grounding the session.
- `doc_workspace` — explicit run folder; otherwise `{workflow.output_dir}/{workflow.output_folder_name}/`.
- `artifacts` — `html`, `intent`, or both (default: both).

## Run

Do not greet or ask questions. Record any inferred topic or goal in `assumptions[]`.

1. Bind `{doc_workspace}` and create `{doc_workspace}/ideas.md` (`mode: autonomous`) using `uv run "{skill-root}/scripts/ideas.py" --project-root "{project-root}" start --folder "{doc_workspace}" --input -` (single-quoted heredoc `<<'EOF'` on POSIX shells, or `--input <json-file>` on shells without quoted heredocs) so literal `$amounts` and quotes survive intact.
2. Select techniques from `uv run "{skill-root}/scripts/brain.py" --file "{workflow.brain_methods}" list --all` (using `show "<name>"` on demand), preferring `{workflow.favorite_techniques}` and merging `{workflow.additional_techniques}` via `--extra <json>` when non-empty.
3. Run a divergent session across contrasting creative domains (practical, experiential, inverted, constraint-driven, wildcard), respecting any length or count bound in the payload and preserving every stated constraint and veto verbatim. Keep model-estimated numbers distinct from caller-supplied facts. Log each technique shift (`"type": "technique"`) and generated idea (`"type": "idea", "by": "coach"`) via `ideas.py add --input`.
4. Synthesize the strongest directions and connections, log them with `ideas.py add --input` (`"type": "insight"`), and finalize `{doc_workspace}/ideas.md` with `ideas.py finalize --input` (writing the clear Final Summary, constraints, open questions, and line-numbered TOC above the preserved log while setting `status: complete`).
5. Produce the requested artifacts (`brainstorm.html` per the bespoke keepsake brief in `references/finalize.md`, and/or `{workflow.output_folder_name}.md`), delegating each to a subagent that reads `{doc_workspace}/ideas.md` as its sole source.
6. Execute each `{workflow.external_handoffs}` entry (recording returned URLs or IDs in `external_handoffs[]`, flagging unavailable tools while keeping local files), then run `{workflow.on_complete}` if non-empty.

## Return

End with one JSON status block (`complete` when artifacts stand on their own, `partial` when key inputs were inferred, `blocked` when no artifact was produced; omit keys for artifacts not produced):

```json
{
  "status": "complete",
  "intent": "brainstorm",
  "ideas": "{doc_workspace}/ideas.md",
  "html": "{doc_workspace}/brainstorm.html",
  "intent_doc": "{doc_workspace}/{workflow.output_folder_name}.md",
  "assumptions": [],
  "external_handoffs": []
}
```
