# Lens: scripts-and-tests

Lane: script correctness, safety, helper reuse, and test verification gaps for `{target}/scripts/` and its matching `tests_dir`.

Skip running builds or tests. Load and read `canon.md`, `lenses/standards.md`, pre-pass JSON, every file under `{target}/scripts/`, and matching tests under `tests_dir` in full, listing every inspected script, utility, and test path in `checked` (`lens: "scripts-and-tests"`, `id` prefix `code-`). Zero quota: return `findings: []` if scripts and tests hold up.

## Necessity and correctness

Identify the consumer and guarantee each operation serves. Consider native tools, a direct command or removing the operation, even when tested. Preserve public interfaces and consequential guarantees. If retention is uncertain, make dependent repairs conditional.

- Trace realistic inputs and failures. Prioritize incorrect results, lost data, false success and failures on supported platforms.
- Check trust boundaries, including path containment, shell inputs, credential exposure, isolation, cleanup and unintended side effects.
- **BMad script contract:** verify PEP 723 metadata (`requires-python = ">=3.11"`), `argparse` `--help`, JSON for structured results (preserve the copied memory helpers’ text output), non-zero exit with reason on error, zero hardcoded model IDs or wall-clock estimates, and byte-for-byte vendored `scripts/frontmatter.py` when handling YAML frontmatter.

## Reinvented helpers

Check existing core and sibling helpers for the same operation. Cite both sites and account for standalone installs before proposing reuse.

## Verification gaps and test honesty

Read live tests in `tests_dir` (and search `{project-root}` for imports before claiming a behavior is untested):

- **Regression gaps:** identify an important behavior that could fail undetected and the smallest check that distinguishes the failure. Untested branches alone do not establish risk.
- **Disqualified assertions:** flag source-text or prompt-prose assertions (forbidden outside deterministic `render_skill.py` tests), no-throw/snapshot-only checks, mock-only tests that bypass production logic, formula-mirroring assertions, schema-drifting mocks, and inputs that cannot distinguish buggy from fixed behavior.
- **Stale tests:** flag tests asserting obsolete behavior or comments contradicting the assertions they describe.
