# Ship

## Check the work

Check `{target}` against the agreed behavior and read `lenses/standards.md` in full. Use `canon.md` for craft. Preserve intentional choices.

```bash
uv run "{skill-root}/scripts/check_skill.py" "{target}" --project-root "{project-root}"
```

Add `--outside-bmad` for third-party source. For scaffolds use `--draft`, flag unfinished work and skip trials and installation. Fix errors in scope and recheck. Verify `bmod_kind` against the intended registration. For `memory-script-stale` compare the local helper with the template before proposing replacement.

Use `--run-tests` only for trusted tests in a disposable environment isolated from live project state and credentials. A folder copy alone cannot enforce this. Report skipped checks.

## Try the draft

For registered work read `installation.md` in full. For builds and substantial changes follow `{workflow.testing}` and user instructions. Exercise memory agents only in private disposable projects with synthetic history. Check consent, denial, correction, erasure and a fresh wake.

Invoke the `bmad-eval` skill with the full draft, intended environment and a realistic task. For a **Ghost Eval**, play the person through delivery in a fresh session. Use a Single Eval for fixed inputs. Inspect the result and which references were used. A fallback trial only tests the fallback.

Trace misses, make the smallest useful fix and retry in a fresh session. Stop at success, stalled progress or the user's limit. Invoke the `bmad-optimize` skill for broader comparisons.

Reuse evidence for identical work. After a change recheck the delivered files and rerun affected behavior or name the remaining gap.

## Hand off

Give the location, install status and a real request to try. Show which ideas helped, what ran and what remains untested. Distinguish a walkthrough from a live invocation. Offer a concrete **Ghost Eval** for an untested interaction unless declined. On acceptance invoke `bmad-eval` with the brief, risks and original if available.

If `{reports_folder}/bmod-<code>-build/plan.md` exists, check the module record with `check_skill.py`. Mark a finished member built only after required checks pass. Otherwise record draft or blocked and why. Offer the next ready member.
