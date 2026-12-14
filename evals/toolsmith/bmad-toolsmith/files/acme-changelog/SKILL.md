---
name: acme-changelog
description: 'Drafts release changelog entries from git commits. Use when the user says "write the changelog", "draft changelog entries", or "prepare release changelog".'
---
# Acme Changelog

Draft the entry for the next version in `CHANGELOG.md` from commits since the latest `v*` tag so customers can see what changed without reading commit messages.

## Rules

- Read `references/format.md` for group headings and date formatting.
- Omit `chore`, `ci`, and `test` commits unless they change user-visible behavior.
- Combine dependency bumps into one bullet under `Changed`.
