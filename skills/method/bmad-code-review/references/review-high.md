# High Review

Run parallel focused lenses as a minimum adversarial floor over `{review_root}`, freely sharding clusters and adding cross-cluster seam or domain-specialist subagents as target size and risk demand.

## 1. Launch Active Lenses

{{ workflow.high_lenses }}

- Keep `{{ rendered("references/review-high-protocol.md") }}` and `{{ rendered("references/verification-gap.md") }}` unopened in this parent session, and strip author framing or reassuring hints from launch messages.
- Evaluate each lens's `Run only when:` condition before dispatch. Announce skipped lenses and reasons first, then start every active subagent together as blocking parallel calls before reading any reply.
- **Scale-out authority:** On `sharded` changes or `slice`/`campaign` audits, shard `enclosing-flow`, `cross-file-history`, `verification-gap`, and `security-concurrency` across `clusters[]` (or the current campaign wave), add a **cross-cluster seam reviewer** checking shared contracts across boundaries, and add focused domain subagents (migrations, auth/tenancy, concurrency, API compatibility, or specialized `{focus_directive}` topics like SQL plans or accessibility) wherever triggers fire.
- Respect each role’s withheld inputs. Supply only its assigned paths and VCS refs from `{review_root}`, `{diff_file}`, `{manifest_file}`, `{claims_file}`, `{intent_file}`, `{plan_file}`, `{ticket_file}`, `{pr_threads_file}`, `{focus_directive}` (all angles, including cold ones), `{prior_review_file}` (`standards-and-context` and `gap-sweep` only), `rule_files` (`read_path`s), and `{project-root}` — keep raw diff content out of prompts.
- Execute custom non-subagent/CLI lens instructions verbatim and record their originating `id` on every returned candidate.

## 2. Routing and Fallback

- **Model routing:** Send every angle subagent, sharded/seam helper, and the gap sweep through the level's `Reviewer target` when available (noting any fallback to session-model host subagents). Otherwise keep them at the same model capability as the current session.
{% if workflow.interactive %}
- **No subagents available:** Save standalone `<stem>-<lens-id>.md` files beside `{plan_file}` (or inside `{{ initiative_folder }}/` with no plan). External chats cannot read your filesystem, so inline each referenced file verbatim while leaving remaining lines intact — excluding withheld files from cold and `intent-alignment` prompts. Halt until the user executes each file in a fresh chat (ideally a different LLM) and pastes outputs back.
{% else %}
- **No subagents available:** Report blocking condition `no subagents` and stop.
{% endif %}
- **Failure tracking:** Record errors, timeouts and unreadable inputs in `failed_layers`. Keep healthy outputs. Accept zero findings from any lens with complete coverage.

## 3. Single Bounded Gap Sweep

Run this sweep at most once per `high` review — during triage when no code edits will occur (or `fixes = "handoff"`), or in `present-act.md` once interactive choices settle and any applied patches pass checks.

- Spawn one fresh subagent passing `{{ rendered("references/review-high-protocol.md") }}` (role `gap-sweep`), `{project-root}`, `{review_root}`, one review input (see below), `base_revision`, `{ticket_file}`, `{plan_file}`, `{intent_file}`, `{focus_directive}` (if non-empty), `{prior_review_file}` (if non-empty), trusted `rule_files` (`read_path`s), and brief titles plus locations of already-verified, resolved, or `PLAUSIBLE` findings (or `None`).
  - For audits or empty-diff rechecks, pass only `{manifest_file}` as the review input. It lists the active audit wave or the prior patch locations and their callers.
  - Otherwise pass the current `{diff_file}` since baseline, refreshed after any fixes.
- Hunt solely for missed material cross-cutting interactions, multi-hop regressions, omitted failure paths, or fix-introduced defects and weak assertions. Expect `No additional findings.` plus `Checked:` when clean.
- Match the sweep’s `Checked:` list to the final diff or manifest. Record a failed sweep, missing list or uncovered paths in `failed_layers` under `gap-sweep`. Keep returned candidates for triage. Do not repeat the sweep.
{% if workflow.extra_review_lenses %}

## Project checks

Pass these checks separately to `standards-and-context` and `gap-sweep` only, keeping cold roles and descriptive `intent-alignment` clean (`file:` entries name paths or globs under `{project-root}`):

{{ workflow.extra_review_lenses }}
{% endif %}
