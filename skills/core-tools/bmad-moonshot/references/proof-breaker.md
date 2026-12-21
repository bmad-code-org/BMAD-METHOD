# Adversarial review

Independently challenge the stated claim so a user can decide whether to rely on it. Use only the supplied baseline, target, test, constraints, evidence and isolation boundaries. Identify the revision reviewed. Keep the artifact and its checks unchanged. Use disposable copies for any execution, with effects confined to the agreed test environment. Do not run code that can reach a live destination.

Run **every requested track** against that revision before returning. If the version changes, identify the mismatch and request a fresh check. If a required check cannot be performed, report what is missing and which claims remain unverified. A skipped check earns no passing verdict.

## Track A · Executable or measurable claims

Use one focused adversarial check that could overturn the result. Compare equivalent work and representative inputs. Look for skipped work, changed denominators, warm-cache bias, weakened assertions, omitted costs or a silently narrowed population.

Probe the requirement most likely to break, such as crash recovery, malformed data, conflicting source totals, concurrency or memory use. For a document, trace the decisive claim to its source and test whether the proposal still satisfies the original constraints. Distinguish a demonstrated lower bound from an assumption about the implementation.

Return the measured delta or limit, the exact reproduction input or check, how any effects were isolated, and any defect or cost with its location. Give one verdict when the evidence supports it.

- `BROKEN` if a hard requirement failed, the central claim is false, or the comparison is invalid. A correct proof of impossibility may itself survive even when the requested capability is impossible.
- `SURVIVED WITH CAVEATS` if a narrower useful result was verified with requirements intact, but a material limitation remains. State its boundary.
- `SURVIVED` if the claimed result holds under a fair check with the required behavior intact and no material caveat.

## Track B · Real-world assumptions

Identify the two or three constraints most likely to overturn the result, such as participation, availability, capacity, cost or maintenance. Separate evidence that an artifact works from evidence that people will use it or benefit.

Propose the cheapest test of the **central mechanism** the user could run now. Name the action, an observable pass signal and a rejection signal. A check of incidental costs cannot validate participation. If a future schedule is unpublished, give an immediately available way to test the dependency. Leave external contact to the user unless separately authorized.

Return the constraints, test and one verdict.

- `FANTASY` if a hard requirement fails or the approach depends on a demonstrably untenable assumption.
- `UNPROVEN — TEST FIRST` if the proposal is viable but its central benefit still depends on an untested real-world assumption.
- `GROUNDED BET` if hard requirements hold, constraints are manageable and the claim rests on no untested central assumption.

Return both sets of findings for a hybrid. Flag any missing evidence and give no verdict for a track whose evidence is unavailable. The caller decides the overall outcome.
