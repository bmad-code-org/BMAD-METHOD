---
name: acme-changelog
description: 'Builds customer-facing changelogs from tagged commits. Use when the user says "generate release notes" or "build changelog".'
---

# Acme Changelog

Build customer-facing changelogs from recent commits.

## Steps

1. Run `uv run "{skill-root}/scripts/format_notes.py" --since-tag <tag> --output CHANGELOG.md` to collect formatted entries.
2. Check `references/publish.md` for releasing.
