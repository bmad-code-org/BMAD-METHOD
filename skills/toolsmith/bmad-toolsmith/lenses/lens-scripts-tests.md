# Lens: scripts-and-tests

Lane: script correctness, safety, helper reuse, and test verification gaps for `{target}/scripts/` and its matching `tests_dir`.

Skip running builds or tests. Load and read `lenses/standards.md`, pre-pass JSON, every file under `{target}/scripts/`, and matching tests under `tests_dir` in full, listing every inspected script, utility, and test path in `checked` (`lens: "scripts-and-tests"`, `id` prefix `code-`). Zero quota: return `findings: []` if scripts and tests hold up.

## Script correctness and safety

- **Enclosing functions and edge cases:** walk branches, defaults, and error paths across every script function — empty or missing files, invalid JSON/TOML/YAML, UTF-8 BOM or binary bytes, off-by-one slices, unicode or case folding, symlink loops, and Windows vs. POSIX path or newline handling.
- **Security and isolation:** check for path traversal outside workspace/root boundaries, shell injection (`shell=True` or unquoted commands), leaked host env vars or `GIT_*` hooks in subprocesses, unclosed handles or leaked temp dirs, interactive auth/browser popups inside clean-room subprocesses, and swallowed exceptions or exit-0 failures.
- **BMad script contract:** verify PEP 723 metadata (`requires-python = ">=3.11"`), `argparse` `--help`, JSON for structured results (preserve the copied memory helpers’ text output), non-zero exit with reason on error, zero hardcoded model IDs or wall-clock estimates, and byte-for-byte vendored `scripts/frontmatter.py` when handling YAML frontmatter.

## Reinvented helpers

Whenever a skill script implements non-trivial parsing, config resolution, frontmatter I/O, path containment, clean-room execution, or manifest validation, search `{project-root}/_bmad/scripts/`, `skills/core-tools/bmad/scripts/`, and sibling skill `scripts/` for an existing shared utility or template doing the same job (or coverable with a small extension). Report duplicates citing both `file:line` sites.

## Verification gaps and test honesty

Read live tests in `tests_dir` (and search `{project-root}` for imports before claiming a behavior is untested):

- **Regression gaps:** name a concrete behavior or branch in `{target}/scripts/` that could break while every existing test stays green, stating the smallest realistic regression demonstration.
- **Disqualified assertions:** flag source-text or prompt-prose assertions (forbidden outside deterministic `render_skill.py` tests), no-throw/snapshot-only checks, mock-only tests that bypass production logic, formula-mirroring assertions, schema-drifting mocks, and inputs that cannot distinguish buggy from fixed behavior.
- **Stale tests:** flag tests asserting obsolete behavior or comments contradicting the assertions they describe.
