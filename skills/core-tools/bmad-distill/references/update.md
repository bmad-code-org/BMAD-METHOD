# Update or resume a collection

Find the matching JSON under the note folder’s `.distill/`. If missing, offer a fresh run from the named note’s sources. If ambiguous, ask which collection to use. Stop headless with the reason in either case.

Run `uv run "{skill-root}/scripts/collection.py" "<state>" show`. Recover the roots, filters, per-file and notes-only choices. Pass `--resume "<state>"` to inventory to exclude previous outputs. Rebuild the inventory from the complete selection, including additions. To replace or clear saved filters, pass `--reset-filters` with the new selection.

Use saved origins to check external inputs. For changed originals save fresh copies, preserve earlier files and repeat the origin mappings. Disclose unavailable originals.

Read `{{ rendered("references/multi-source.md") }}` in full. Follow that route even if the collection shrank. Run its plan with the same state path. Preserve every `protected` file and write its replacement at a free path. Leave orphaned notes on disk and remove them from active combinations.

- Reuse `verified` notes. Resume `written` at review and `reviewed` at final verification.
- Regenerate `pending` notes at their existing paths to keep links current, retaining unrelated metadata. Use a new path for protected files. Rebuild affected groups from current children, dropping empty groups and promoting singletons.
- Place additions in related groups. Reconsider cross-group corrections and conflicts before refreshing the final synthesis. Leave unaffected notes untouched.

Finish against the current selection so omitted sources or stale children block completion.
