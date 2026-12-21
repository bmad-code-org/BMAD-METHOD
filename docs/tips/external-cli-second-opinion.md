---
title: Isolate External CLI Second Opinions in a Subagent
description: Run external model command-line interfaces (CLIs) such as Codex or Gemini inside a dedicated subagent that returns only verified findings.
tags:
  - reviews
  - steering
contributor: Pawel N & J
validated: v7.1+
---

When you want a second opinion from another model through its command-line interface (CLI), run that check inside a subagent (an isolated child agent session with its own context window) rather than your main conversation.

In BMad V7, `bmad-advanced-elicitation` can run independent readers in parallel for full reviews. A quick “AE” plays out a short scene in the current chat. Say “AE direct” to skip the dialogue. Keep manual subagent isolation for external CLI reviewers such as Codex CLI or Gemini CLI so long review transcripts never crowd your main chat and only a crisp delta comes back.

## Try This in Chat

```text
Spawn a subagent to run Codex CLI (or Gemini CLI) against `git diff main` for security bugs and missed edge cases. Return only verified file:line findings as a concise numbered delta without changing files.
```

## Why This Works

- Your main session keeps a clean context window focused on implementation.
- You decide which numbered findings deserve a fix before anything edits your working tree.

See [Subagent Patterns](../toolsmith/subagent-patterns.md) and [Review a Change](../build/review-a-change.md).
