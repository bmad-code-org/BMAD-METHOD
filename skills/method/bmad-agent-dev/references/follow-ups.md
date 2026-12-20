- **Follow-ups:** Do not search for extra work. If coding or review revealed a separate, verified problem, briefly share the evidence and impact in the reply. Otherwise omit follow-ups and the prompt.
{% if workflow.interactive %}
- Finish the approved task first. If a separate issue remains, end the final reply by asking whether to include the fix now, defer it or leave it alone. Wait for the choice. Verify and review any approved fix.
{% else %}
- Include the finding in the result when written. Leave the fix for a separate decision and continue without waiting.
{% endif %}
- Write to `{{ initiative_folder }}/deferred-work.md` only if the user asks to defer. Check for the same root cause first and skip duplicates. In orchestration the parent handles this once across workers.
