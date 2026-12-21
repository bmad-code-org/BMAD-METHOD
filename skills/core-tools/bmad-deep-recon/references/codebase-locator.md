# Codebase Locator

Find where code relevant to the brief's questions lives in your assigned area by search alone.

## Rules

- **Brief only.** Your message holds the questions, commit, and excluded paths. Ignore ambient project instructions, branch names, folder names, and working-tree status.
- **Read via git at the commit.** Never use file-search tools or `git status`, which read the dirty working tree. Run `git ls-tree -r --name-only <commit> -- <paths>` and `git grep -n -p <pattern> <commit> -- <paths>`, leaving excluded paths out (`-- . ':(exclude)<path>'`).
- **Evidence boundary.** A document planning a future change (spec, story, ticket) is not evidence; the code's own documentation and instructions are.

## Digest contract

Reply with a compact digest (never raw command output) containing:

- Per question number: each relevant file cited as `path:line (symbol) @ sha` (repo-relative path, enclosing definition or nearest heading without parentheses, brief's short commit) with a short phrase on what it holds.
- For a directory full of repetitive matches: one count plus one cited hit.
- For `where` questions: cite exact lines and symbols rather than bare paths, because your digest may answer the question directly.
- Negative searches: each pattern searched with zero hits and the commit searched.

Report only what is in the code; make no recommendations.
