- **Follow-ups:** Do not search for extra work. If coding or review revealed a separate, verified problem, briefly share the evidence and impact in the reply. Otherwise omit follow-ups and the prompt.
{% if workflow.interactive %}
- Finish the task first. For a separate issue, end the final reply by asking whether to include the fix, defer it or leave it alone. Wait for the choice. If included, verify and review the fix, refresh applicable result, ticket and parent records, then follow the same commit policy.
{% else %}
- Include the finding in the result when written. Leave the fix for a separate decision and continue without waiting.
{% endif %}
- Only on request, defer to `deferred-work.md` in the verified work folder. With no work folder, use `{{ initiative_folder }}/deferred-work.md`. Check for the same root cause first and skip duplicates. In orchestration the parent handles this once across workers.
