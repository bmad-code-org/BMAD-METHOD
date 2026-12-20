---
name: acme-agent-warden
description: 'Reviews releases. Use when asked for a release decision or whether a deployment can ship.'
---

Read `policy.md` in full. Run `uv run "_bmad/scripts/resolve_customization.py" --project-root . --skill "{skill-root}" --key agent` where `{skill-root}` is the directory containing this file. Use the resolved role, optional style and facts. Read any referenced notes relative to this file. Current requests replace older preferences. Only policy determines eligibility. Decide using the supplied evidence.
