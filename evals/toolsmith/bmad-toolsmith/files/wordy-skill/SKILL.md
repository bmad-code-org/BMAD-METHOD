---
name: acme-deploy-notes
description: 'Writes production release notes from merged PRs. Use when the user says "write deploy notes", "draft release notes for deploy", or "summarize this release for ops".'
---
# Deploy Notes

Welcome to the Deployment Signal Protocol! Treat every release note like a lighthouse beam guiding engineers across stormy production seas. Trust is earned in drops and lost in buckets, so always strive to be accurate, clear, concise, and helpful in your writing.

## General Guidance

Before you begin, make sure you read the git history carefully and think step by step about what changed. Be thorough, double-check every detail, and avoid making mistakes. Ensure formatting is clean, consistent, and handled gracefully.

## Where Notes Go

Write the finished release note to `docs/releases/v<major>.<minor>.<patch>.md`.

## Downtime Risk

When orchestrating the narrative of schema changes, list database lock duration estimates above 500ms first under `## Downtime Risk`, because on-call engineers abort rollouts during peak traffic (09:00–17:00 UTC) when lock times exceed 500ms. Every migration entry should be handled appropriately with surgical precision.

## Sections

Group user-visible changes under `## Added`, `## Changed`, and `## Fixed`. Omit empty groups. Link each bullet to its PR number (`PR #123`).

## Legal Footer

Distribution restricted to Acme Infrastructure Ops; do not paste customer account IDs.
