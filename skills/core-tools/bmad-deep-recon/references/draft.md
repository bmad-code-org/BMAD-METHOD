# Draft Prompt

Specify the requested report language in the exported prompt. Keep cited text verbatim.

Export the approved factual question plan as a self-contained prompt the user can run in an external deep-research tool (ChatGPT, Gemini, Perplexity, Grok, or similar), carrying this skill's citation and claim-class standards.

## Sequence

1. Confirm the neutral topic, approved factual questions (and comparison criteria if `Select`), and ask which external tool the user will run so you can tune scope and social/community search guidance (write tool-neutral if unknown).
2. Compose a paste-ready prompt containing:
   - The numbered factual questions (and comparison criteria when comparing candidates), framed neutrally with no leading conclusions.
   - Relevant freshness windows and primary-source rules from the claim-class table in `./web.md`.
   - Source policy: `{workflow.preferred_sources}` to consult first and `{workflow.banned_sources}` never to cite.
   - Strict citation contract: every factual claim paired with source URL and publication date, contradictions reported with both sides cited, PII redacted from user quotes, and evidence gaps stated explicitly rather than padded.
   - Output structure: answers grouped under the numbered questions followed by a numbered source list so the returned report can be interrogated cleanly via Local Corpus Recon or summarized via `bmad-distill`.
3. Bind `{doc_workspace}` under `{workflow.research_output_path}` using `uv run "{skill-root}/scripts/recon_kit.py" --project-root "{project-root}" slug "<neutral-subject>" --pattern "{workflow.run_folder_pattern}"`, open `claims.md` via `recon_kit.py ledger "{doc_workspace}" --field topic="<subject>" --field sources="draft"`, log the prompt scope as a `decision`, and write the prompt to `{doc_workspace}/brief.md`.
4. Present the prompt paste-ready in chat and close (Draft does not assemble `<folder name>.md` or enter `./finalize.md`). Tell the user that once the external tool finishes, they can bring the report back to interrogate specific questions via Local Corpus Recon (`bmad-deep-recon`) or condense it whole via `bmad-distill`.
