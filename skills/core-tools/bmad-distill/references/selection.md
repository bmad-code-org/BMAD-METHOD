# Inventory the selection

Run `uv run "{skill-root}/scripts/inventory.py" <local paths...> --save "<new scratch JSON>"`. Read the saved inventory for individual paths. Pass `--output "<path>"` for each generated folder inside an input or individual output alongside originals.

Include fetched copies explicitly. Pair each external copy with its path or URL via `--origin "<copy>" "<original>"`.
{% if workflow.include %}
Repeat `--include` for these quoted patterns:
{{ workflow.include }}
{% endif %}
{% if workflow.exclude %}
Repeat `--exclude` for these quoted patterns:
{{ workflow.exclude }}
{% endif %}

Apply caller filters with repeated quoted `--include` and `--exclude` patterns. Use only selected files in every read and handoff. Inventory walks subdirectories, skips internal folders and counts text bytes separately from attachments.
