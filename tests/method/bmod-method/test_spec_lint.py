import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/method/bmod-method/scripts/spec_lint.py"


def run_lint(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        encoding="utf-8",
        capture_output=True,
        check=False,
        cwd=cwd,
    )


class SpecLintTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write_md(self, rel: str, text: str) -> Path:
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        return p

    def test_valid_ears_and_ste100_spec_passes_clean(self):
        spec = self.write_md(
            "epic-checkout.md",
            """---
type: epic
title: "Checkout flow"
refined: true
---

# Checkout flow

## Description

This epic enables shoppers to submit orders and track payment results.

## Invariants

- INV-1 — **Atomic capture:** The payment service shall capture payment once per order.
- INV-2 — **Missing stock:** IF inventory lacks requested units, THEN the checkout service shall reject submission.

## Requirements

- REQ-01 — **Cart pricing:** WHEN a shopper updates quantities, the pricing service shall calculate the subtotal.
- REQ-02 — **Pending guard:** WHILE payment authorization runs, the checkout form shall disable duplicate clicks.
- REQ-03 — **Coupon support:** WHERE discount codes are enabled, the pricing service shall validate the submitted code.
- REQ-04 (OKR-1) — **Combined check:** WHILE a cart holds items, WHEN checkout finishes, the telemetry service shall emit `checkout_done`.
- **E01-REQ-05 — Prefixed epic ID:** WHEN a shopper requests a receipt, the mailer service shall send the invoice PDF.

## References

- doc — docs/fast-robust-notes.md, seamlessly ignored in References
""",
        )
        res = run_lint("--fail-on-findings", str(spec))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["files_checked"], 1)
        self.assertEqual(data["summary"]["total"], 0)

    def test_flags_missing_ears_patterns_and_multiple_shall(self):
        spec = self.write_md(
            "bad-ears.md",
            """---
type: story
title: "Bad EARS"
---

## Requirements

- REQ-01: Shoppers can add items to the cart.
- REQ-02: IF the token expires, the auth service rejects the request.
- REQ-03: IF the token expires, the auth service shall return HTTP 401.
- REQ-04: WHEN checkout runs, the order service shall save the order and shall email the receipt.
""",
        )
        res = run_lint("--fail-on-findings", str(spec))
        self.assertEqual(res.returncode, 1)
        data = json.loads(res.stdout)
        rules_by_line = {(f["line"], f["rule"]) for f in data["findings"]}
        self.assertIn((8, "ears-missing-pattern"), rules_by_line)
        self.assertIn((9, "ears-missing-pattern"), rules_by_line)
        self.assertIn((10, "ears-missing-pattern"), rules_by_line)
        self.assertIn((11, "ears-multiple-shall"), rules_by_line)

    def test_flags_vague_qualifiers_passive_shall_and_oversized_clauses(self):
        spec = self.write_md(
            "bad-ste.md",
            """---
type: epic
title: "Bad STE"
---

## Description

This service runs seamlessly and handles errors gracefully for a user-friendly experience, etc.

## Requirements

- REQ-01: The order record shall be updated when payment finishes.
- REQ-02: The checkout flow shall stay fast and robust under load.
- REQ-03: WHEN a user clicks pay, the browser shall send the cart payload and wait for confirmation from billing before showing a long detailed confirmation banner with timestamps and order numbers.
- REQ-04: WHILE checkout submission runs, the submit button shall be disabled.
""",
        )
        res = run_lint(str(spec))
        self.assertEqual(res.returncode, 0)
        data = json.loads(res.stdout)
        rules_by_line = {(f["line"], f["rule"]) for f in data["findings"]}
        self.assertIn((8, "ste-vague-qualifier"), rules_by_line)
        self.assertIn((12, "ste-passive-shall"), rules_by_line)
        self.assertIn((13, "ste-vague-qualifier"), rules_by_line)
        self.assertIn((14, "ste-sentence-length"), rules_by_line)
        # Valid state adjective ("shall be disabled") must not falsely flag ste-passive-shall.
        self.assertNotIn((15, "ste-passive-shall"), rules_by_line)

        strict_len = json.loads(run_lint("--max-words", "8", str(spec)).stdout)
        self.assertTrue(any(f["line"] == 12 and f["rule"] == "ste-sentence-length" for f in strict_len["findings"]))

    def test_excludes_frontmatter_comments_fences_backticks_and_closed_tickets(self):
        ignored_regions = self.write_md(
            "regions.md",
            """---
type: story
title: "Seamlessly fast robust frontmatter"
status: draft
---

<!-- seamlessly robust passive shall be updated inside comment
- REQ-99: Not an EARS clause inside comment
-->

## Description

Use `spec_lint.py` to catch `seamlessly` and `shall be updated` without triggering on inline code.

```markdown
- REQ-98: Missing shall inside code fence, seamlessly fast!
```

## Requirements

- REQ-01: WHEN `spec_lint.py` checks `Requirements`, `spec_lint.py` shall ignore `shall` inside backticks.
""",
        )
        done_ticket = self.write_md(
            "tickets/story-done.md",
            """---
id: 1
type: story
status: done
---

## Requirements

This legacy done story runs seamlessly without EARS and shall be updated freely.
""",
        )
        dropped_ticket = self.write_md(
            "tickets/story-dropped.md",
            """---
id: 2
type: story
status: dropped
---

## Requirements

Dropped legacy text with zero EARS clauses.
""",
        )
        # Non-spec auxiliary files in directory scans are skipped automatically.
        self.write_md("tickets/.memlog.md", "- (note) seamlessly old\n")
        self.write_md("tickets/story-done-plan.md", "---\nticket: 1\nstatus: done\n---\nrobust plan\n")

        res = run_lint("--fail-on-findings", str(self.root))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["files_checked"], 1)
        self.assertEqual(
            sorted(data["files_skipped"]),
            sorted([done_ticket.as_posix(), dropped_ticket.as_posix()]),
        )
        self.assertEqual(data["summary"]["total"], 0)
        self.assertTrue(ignored_regions.exists())

    def test_dogfood_epic_shape_lints_clean(self):
        epic = self.write_md(
            "epic-demo/epic-demo.md",
            """---
type: epic
title: "Demo Epic"
refined: true
---

# Demo Epic

## Invariants

- INV-1 — **Legacy compatibility:** `tickets.py` shall parse existing v7.0 and v7.1 trees without errors.

## Requirements

- REQ-01 — **EARS check:** WHEN `spec_lint.py` scans `Requirements`, `spec_lint.py` shall report non-EARS lines and multiple `shall` clauses.
- REQ-02 (OKR-1) — **OKR tracking:** WHERE an epic declares `OKR-1`, `tickets.py` shall verify story measurement coverage.
""",
        )
        story = self.write_md(
            "epic-demo/tickets/story-one.md",
            """---
id: 1
type: story
title: "Demo Story"
covers: [REQ-01, REQ-02]
okrs: [OKR-1]
invariants: [INV-1]
refined: true
---

## Requirements

- REQ-01: WHEN `spec_lint.py` scans `Requirements`, `spec_lint.py` shall flag invalid EARS lines.
- REQ-02 (OKR-1): `tickets.py` shall map `OKR-1` to a story-owned measurement requirement.
""",
        )
        res = run_lint("--fail-on-findings", str(epic.parent))
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["files_checked"], 2)
        self.assertEqual(data["summary"]["total"], 0)
        self.assertTrue(story.exists())

    def test_review_hardening_bold_handles_tables_links_comments_and_narrative_skip(self):
        bold_and_complex = self.write_md(
            "bold-complex.md",
            """---
type: epic
title: "Bold and complex"
---

<!-- example comment with fence:
```
-->

## Description

See [checkout flow](docs/fast-checkout.md) with fail-fast guardrails.

## Invariants

- **INV-1 — Tenant isolation:** IF a request lacks a tenant, the gateway shall reject it.

## Requirements

- **REQ-01: Cart pricing:** WHEN checkout runs, the pricing service shall compute tax.
- REQ-02 — **Complex guard:** WHILE active, IF a token is expired, the auth service shall return 401.
- REQ-03 — **Valid complex:** WHILE active, IF a token is expired, THEN the auth service shall return 401.
- REQ-04: WHEN `spec_lint.py` scans `context:` metadata, `spec_lint.py` shall preserve `status: ok`.
""",
        )
        srs = self.write_md(
            "srs-table.md",
            """---
template: srs
title: "SRS"
---

## Functional requirements

| ID | Requirement | Source | Verification |
| --- | --- | --- | --- |
| SRS-01 | Data shall be updated fast and seamlessly. | BR-1 | Test |
| SRS-02 | The service validates records quickly. | BR-2 | Test |
| SRS-03 | WHEN a save runs, the ledger service shall record the checksum. | BR-3 | Test |
""",
        )
        prfaq = self.write_md(
            "prfaq-launch/prfaq-launch.md",
            """---
template: prfaq
title: "Launch PRFAQ"
---

# Press Release

Customers get a fast, user-friendly experience that launches seamlessly.
""",
        )

        bold_res = json.loads(run_lint(str(bold_and_complex)).stdout)
        bold_rules = {(f["line"], f["rule"]) for f in bold_res["findings"]}
        # Fails on bold-handled INV-1 IF missing THEN and complex WHILE+IF missing THEN, skips link/fail-fast.
        self.assertIn((16, "ears-missing-pattern"), bold_rules)
        self.assertIn((21, "ears-missing-pattern"), bold_rules)
        self.assertFalse(any(f["line"] == 12 and f["rule"] == "ste-vague-qualifier" for f in bold_res["findings"]))
        self.assertFalse(any(f["line"] == 22 for f in bold_res["findings"]))
        self.assertFalse(any(f["line"] == 20 and f["rule"] == "ste-sentence-length" for f in bold_res["findings"]))

        srs_res = json.loads(run_lint(str(srs)).stdout)
        srs_rules = {(f["line"], f["rule"]) for f in srs_res["findings"]}
        self.assertIn((10, "ste-passive-shall"), srs_rules)
        self.assertIn((10, "ste-vague-qualifier"), srs_rules)
        self.assertIn((11, "ears-missing-pattern"), srs_rules)
        self.assertFalse(any(f["line"] == 12 for f in srs_res["findings"]))

        # Directory scan skips persuasive/narrative templates (prfaq) automatically.
        dir_res = json.loads(run_lint(str(prfaq.parent)).stdout)
        self.assertEqual(dir_res["files_checked"], 0)
        self.assertEqual(dir_res["files_skipped"], [prfaq.as_posix()])

    def test_cli_help_and_missing_path_error(self):
        help_res = run_lint("--help")
        self.assertEqual(help_res.returncode, 0)
        self.assertIn("--fail-on-findings", help_res.stdout)

        err_res = run_lint(str(self.root / "missing.md"))
        self.assertEqual(err_res.returncode, 1)
        self.assertIn("error", json.loads(err_res.stderr))

    def test_srs_subsections_bug_ac_vs_spike_and_ux_microcopy_exemption(self):
        srs_all = self.write_md(
            "srs-all.md",
            """---
template: srs
title: "Full SRS"
---

## Interface requirements

| ID | Clause | Source | Verification |
| --- | --- | --- | --- |
| INT-01 | The gateway shall sign outgoing webhooks with HMAC-SHA256. | BR-1 | Test |
| INT-02 | The gateway sends payloads without EARS modal verb. | BR-2 | Inspection |

## Quality requirements

| ID | Clause | Source | Verification |
| --- | --- | --- | --- |
| QUA-01 | API p95 latency shall stay below 200ms. | BR-3 | Benchmark |
| QUA-02 | Endpoints respond fast under normal load. | BR-4 | Test |

## Compliance requirements

| ID | Clause | Source | Verification |
| --- | --- | --- | --- |
| CMP-01 | Audit service shall retain immutable access logs for 365 days. | RULE-1 | Audit |
""",
        )
        bug_doc = self.write_md(
            "bug-bad.md",
            """---
id: 1
type: bug
title: "Bug AC EARS"
---

## Acceptance Criteria

- BUG-01: WHEN billing runs, billing shall round cents to two decimals.
- BUG-02: Regression test fails before the fix and passes after.
""",
        )
        spike_doc = self.write_md(
            "spike-ok.md",
            """---
id: 2
type: spike
title: "Spike AC exempt"
---

## Acceptance Criteria

1. **Candidate comparison:** Compare candidates against the deciding criteria.
   Verify: docs/spike-notes.md
""",
        )
        ux_doc = self.write_md(
            "EXPERIENCE.md",
            """---
template: ux-epic
title: "Checkout UX"
---

## State patterns

- WHEN payment fails, the banner shall disable resubmit until fields change.

## Microcopy and accessibility

- Don't: "Oops — retry gracefully and quickly so you can get fast results!"
- Do: "Card declined. Check your security code and submit again."
""",
        )

        srs_res = json.loads(run_lint(str(srs_all)).stdout)
        srs_rules = {(f["line"], f["rule"]) for f in srs_res["findings"]}
        self.assertIn((11, "ears-missing-pattern"), srs_rules)
        self.assertIn((18, "ears-missing-pattern"), srs_rules)
        self.assertIn((18, "ste-vague-qualifier"), srs_rules)

        bug_res = json.loads(run_lint(str(bug_doc)).stdout)
        bug_rules = {(f["line"], f["rule"]) for f in bug_res["findings"]}
        self.assertIn((10, "ears-missing-pattern"), bug_rules)
        self.assertFalse(any(f["line"] == 9 for f in bug_res["findings"]))

        self.assertEqual(run_lint("--fail-on-findings", str(spike_doc)).returncode, 0)
        ux_res = run_lint("--fail-on-findings", str(ux_doc))
        self.assertEqual(ux_res.returncode, 0, ux_res.stdout)

    def test_installed_layout_falls_back_to_bmad_scripts_frontmatter(self):
        installed_script = self.root / "_bmad/method/scripts/spec_lint.py"
        installed_script.parent.mkdir(parents=True)
        installed_script.write_text(SCRIPT.read_text(encoding="utf-8"), encoding="utf-8")

        core_frontmatter = SCRIPT.parents[3] / "core-tools/bmad/scripts/frontmatter.py"
        installed_fm = self.root / "_bmad/scripts/frontmatter.py"
        installed_fm.parent.mkdir(parents=True)
        installed_fm.write_text(core_frontmatter.read_text(encoding="utf-8"), encoding="utf-8")

        doc = self.write_md(
            "prd-ok.md",
            """---
template: prd
title: "Installed Layout Check"
---

## Invariants

- **INV-1 — Tenant isolation:** Service shall scope every query to the authenticated tenant.
""",
        )
        res = subprocess.run(
            [sys.executable, str(installed_script), "--fail-on-findings", str(doc)],
            encoding="utf-8",
            capture_output=True,
            check=False,
            cwd=self.root,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

    def test_pr_review_hardening_fixes(self):
        # 1. Closed stories with status in sibling *-plan.md are skipped cleanly.
        plan_done = self.write_md(
            "tickets/story-closed-via-mark.md",
            """---
id: 10
type: story
title: "Closed in plan"
---

## Requirements

- Legacy behavior runs seamlessly without EARS modal verb.
""",
        )
        self.write_md("tickets/story-closed-via-mark-plan.md", "---\nticket: 10\nstatus: done\n---\n")
        plan_done_res = json.loads(run_lint("--fail-on-findings", str(plan_done)).stdout)
        self.assertEqual(plan_done_res["files_checked"], 0)
        self.assertEqual(plan_done_res["files_skipped"], [plan_done.as_posix()])

        # 2. Direct file scan skips narrative templates identically to directory scan.
        prfaq = self.write_md(
            "direct-prfaq.md",
            """---
template: prfaq
title: "Direct PRFAQ"
---

# Press Release

Customers get a fast, user-friendly experience that launches seamlessly.
""",
        )
        direct_prfaq_res = run_lint("--fail-on-findings", str(prfaq))
        self.assertEqual(direct_prfaq_res.returncode, 0)
        self.assertEqual(json.loads(direct_prfaq_res.stdout)["files_skipped"], [prfaq.as_posix()])

        # 3. Complete-word `fast` check avoids matching breakfast/steadfast; `----` is not bad frontmatter.
        rules_doc = self.write_md(
            "rules-edge.md",
            """----

## Description

Order breakfast and stay steadfast with fail-fast checks, while fast remains flagged.
""",
        )
        rules_res = json.loads(run_lint(str(rules_doc)).stdout)
        fast_findings = [f for f in rules_res["findings"] if f["rule"] == "ste-vague-qualifier"]
        self.assertEqual(len(fast_findings), 1)
        self.assertIn("'fast'", fast_findings[0]["message"])

        unterminated = self.write_md("bad-fm.md", "---\ntitle: Unterminated\n\n## Description\nHello\n")
        bad_res = run_lint(str(unterminated))
        self.assertEqual(bad_res.returncode, 1)

        # 4. Escaped pipe inside table cell does not split clause prematurely; wrapped lines are joined cleanly.
        table_and_wrapped = self.write_md(
            "table-wrapped.md",
            """---
type: epic
title: "Table and wrapped"
---

## Requirements

| ID | Requirement | Source | Verification |
| --- | --- | --- | --- |
| REQ-01 | WHEN the input contains `left \\| right`, the parser shall reject it. | BR-1 | Test |

- REQ-02: WHEN checkout validates carts, the pricing service shall save the order
  and shall send a confirmation email with invoice totals.
  Verify: tests/checkout.py
- REQ-03: WHEN checkout runs, the checkout service shall reject every submitted cart
  whose item prices differ from current regional catalog prices at confirmation time and compute totals cleanly now.
""",
        )
        tw_res = json.loads(run_lint(str(table_and_wrapped)).stdout)
        tw_rules = {(f["line"], f["rule"]) for f in tw_res["findings"]}
        self.assertFalse(any(line == 10 for line, _ in tw_rules))
        self.assertIn((12, "ears-multiple-shall"), tw_rules)
        self.assertIn((15, "ste-sentence-length"), tw_rules)

    def test_closed_story_sibling_plan_fallback_and_malformed_plan_errors(self):
        # 1. Renamed/truncated closed story resolved via sibling *-plan.md `ticket: <id>` is skipped.
        renamed = self.write_md(
            "epic-a/tickets/story-renamed-slug.md",
            """---
id: 4
type: story
title: "Renamed closed story"
---

## Requirements

- Legacy text without EARS modal verb.
""",
        )
        self.write_md("epic-a/tickets/story-4-plan.md", "---\nticket: 4\nstatus: done\n---\n")
        renamed_res = json.loads(run_lint("--fail-on-findings", str(renamed)).stdout)
        self.assertEqual(renamed_res["files_checked"], 0)
        self.assertEqual(renamed_res["files_skipped"], [renamed.as_posix()])

        # 2. Backlog story matched by file stem via `plan-<stem>.md` is skipped.
        backlog_story = self.write_md(
            "backlog/story-backlog-task.md",
            """---
type: story
title: "Backlog closed story"
---

## Requirements

- Legacy text without EARS modal verb.
""",
        )
        self.write_md("backlog/plan-backlog-task.md", "---\nticket: story-backlog-task\nstatus: dropped\n---\n")
        backlog_res = json.loads(run_lint("--fail-on-findings", str(backlog_story)).stdout)
        self.assertEqual(backlog_res["files_checked"], 0)
        self.assertEqual(backlog_res["files_skipped"], [backlog_story.as_posix()])

        # 3. Malformed YAML in sibling `<stem>-plan.md` exits 1 with JSON error.
        broken_story = self.write_md(
            "epic-b/tickets/story-broken-plan.md",
            '---\nid: 7\ntype: story\ntitle: "Broken plan"\n---\n\n## Requirements\n\n- REQ-01: App shall log errors.\n',
        )
        self.write_md("epic-b/tickets/story-broken-plan-plan.md", "---\nticket: [unclosed\nstatus: done\n---\n")
        broken_res = run_lint(str(broken_story))
        self.assertEqual(broken_res.returncode, 1)
        self.assertIn("story-broken-plan-plan.md", json.loads(broken_res.stderr)["error"])

        # 4. Unrelated malformed sibling plan does NOT block linting another open story.
        healthy_story = self.write_md(
            "epic-c/tickets/story-healthy.md",
            '---\nid: 8\ntype: story\ntitle: "Healthy"\n---\n\n## Requirements\n\n- REQ-01: App shall save state.\n',
        )
        self.write_md("epic-c/tickets/other-plan.md", "---\nticket: [unclosed\n---\n")
        healthy_res = run_lint("--fail-on-findings", str(healthy_story))
        self.assertEqual(healthy_res.returncode, 0, healthy_res.stderr)

        # 5. Result receipts (*-result.md) are skipped by directory scan and mark sibling stories closed.
        closed_result_story = self.write_md(
            "epic-d/tickets/story-result-closed.md",
            '---\nid: 9\ntype: story\ntitle: "Result closed"\n---\n\n## Requirements\n\n- Legacy text without modal verb.\n',
        )
        self.write_md(
            "epic-d/tickets/story-result-closed-result.md",
            "---\nticket: 9\nstatus: done\n---\nrobust result receipt\n",
        )
        dir_res = json.loads(run_lint("--fail-on-findings", str(closed_result_story.parent)).stdout)
        self.assertEqual(dir_res["files_checked"], 0)
        self.assertEqual(dir_res["files_skipped"], [closed_result_story.as_posix()])

        # 6. Open ticket whose title ends in "result" (story-show-result.md) is STILL linted in directory scans.
        open_result_titled = self.write_md(
            "epic-e/tickets/story-show-result.md",
            '---\nid: 10\ntype: story\ntitle: "Show result"\n---\n\n## Requirements\n\n- REQ-01: App shows the result fast.\n',
        )
        open_dir = run_lint("--fail-on-findings", str(open_result_titled.parent))
        self.assertEqual(open_dir.returncode, 1)
        open_data = json.loads(open_dir.stdout)
        self.assertEqual(open_data["files_checked"], 1)
        self.assertTrue(any(f["file"] == open_result_titled.as_posix() for f in open_data["findings"]))

    def test_indented_id_colon_continuation_does_not_split_clause(self):
        wrapped = self.write_md(
            "wrapped-id-colon.md",
            """---
type: epic
title: "Wrapped ISO token"
---

## Requirements

- REQ-01: WHEN an event arrives, service shall format timestamps in
  ISO-8601: UTC timestamp and shall emit audit.
""",
        )
        res = json.loads(run_lint(str(wrapped)).stdout)
        rules = {(f["line"], f["rule"]) for f in res["findings"]}
        self.assertIn((8, "ears-multiple-shall"), rules)
        self.assertFalse(any(f["line"] == 9 for f in res["findings"]))

    def test_directory_scan_skips_hidden_subdirectories_only_below_root(self):
        self.write_md(
            "epic-hidden/epic-hidden.md",
            '---\ntype: epic\ntitle: "Clean"\n---\n\n## Requirements\n\n- REQ-01: App shall save state.\n',
        )
        self.write_md(
            "epic-hidden/.eval-runs/run-1/bad.md",
            '---\ntype: story\ntitle: "Noise"\n---\n\n## Requirements\n\n- REQ-01: App should run fast and smoothly.\n',
        )
        res = json.loads(run_lint(str(self.root / "epic-hidden")).stdout)
        self.assertEqual(res["files_checked"], 1)
        self.assertEqual(res["summary"]["total"], 0)

        # Scanning a directory whose own ancestor is hidden still scans its visible files.
        hidden_root = self.write_md(
            ".hidden-workspace/epic-ok/epic-ok.md",
            '---\ntype: epic\ntitle: "OK"\n---\n\n## Requirements\n\n- REQ-01: App shall save state.\n',
        ).parent
        res_hidden = json.loads(run_lint(str(hidden_root)).stdout)
        self.assertEqual(res_hidden["files_checked"], 1)
        self.assertEqual(res_hidden["summary"]["total"], 0)


if __name__ == "__main__":
    unittest.main()
