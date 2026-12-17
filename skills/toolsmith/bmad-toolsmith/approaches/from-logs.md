# From logs

The one approach that starts before `discover.md`. Its outcome: skill candidates mined from what the user did, one chosen and handed to discovery. Bare paths resolve from `{skill-root}`. If `{reports_folder}` left context, recover it via `SKILL.md` activation steps 1 and 5 (`resolve_customization.py --key workflow` and `resolve_config.py --key core.output_folder`).

## Which logs

Read the logs the user's request points to: by default your own recent session logs for this project, wherever your harness keeps them; or the projects, time span or files they name. Confirm the location, or ask when you cannot find it, and wait for a yes before reading.

## Digest

Run `uv run "{skill-root}/scripts/digest_logs.py" <paths> [--since YYYY-MM-DD]` to parse the confirmed JSONL session logs into structured turns (`user`, `tools` with files touched, `next_user`), `skills_invoked`, and `files_touched`. For each entry in `unsupported`: report missing or unreadable paths with their reason, and summarize readable non-JSONL transcripts in a subagent batch so your own context stays free for judgment. Decide which follow-up user messages are corrections.

## Candidates

Group the requests by meaning, not exact words, and weigh each group by its evidence: how often it came up, in which words, which tools ran in which order, and the corrections verbatim. Keep raw counts, tool sequences, and full correction lists for your judgment and discovery so proposals stay concise (include only a short quote that clarifies a candidate, unless the user asks for details).

Propose the ideas the logs support, strongest first. Each is a repeated request, or a need the logs show without one, such as an ongoing pursuit a memory agent could carry. Give each in a few sentences: what it would do and how it would help, with a short quote when one makes the need plain.

The corrections are the know-how a skill encodes. A request repeated without corrections is still a candidate when the user typed the same instructions each time.

When an installed skill already covers a request, drop the candidate unless corrections show a shortfall; when they do, classify it as:

- an edit, if the user owns the skill (ask when unsure);
- a customization via `bmad-customize`, if the skill's `customize.toml` or templates expose the change;
- an upstream report: name the shortfall with its corrections for the user, and drop the candidate.

When a correction is a repository-specific rule for agents rather than a reusable skill, classify it as an `AGENTS.md` pitfall.

The user picks one or none. When they pick none, write the list to `{reports_folder}`, and this approach ends.

## Hand-off

- **Edit:** load `modes/edit.md` with the skill and the corrections as input.
- **Customization:** invoke `bmad-customize` with the corrections; if it is not installed, offer to install it or show the override TOML for `_bmad/custom/`.
- **Pitfall:** invoke `bmad-project-context`'s `record` intent with the task, mistake, correction, and source log; if it is not installed, offer to install it or draft the pitfall entry for `AGENTS.md`.

Each of those three ends this approach.

For a new skill, load `discover.md` with the candidate as its input: discovery confirms the purpose, consumer, trigger phrases and know-how from the digest and asks only what the logs cannot say. Name the declined candidates so discovery does not re-propose them. From the execution plan on, the approach is lean unless the user named another.
