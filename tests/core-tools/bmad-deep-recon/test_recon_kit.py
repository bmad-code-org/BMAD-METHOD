#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Tests for recon_kit.py."""

import io
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-deep-recon/scripts/recon_kit.py"
sys.path.insert(0, str(SCRIPT.parent))

import recon_kit  # noqa: E402
from recon_kit import add_months, parse_date, slugify  # noqa: E402


def main(argv):
    return recon_kit.main([*argv])


REPORT = """---
title: 'market research: widgets'
---

# Report

The market is growing fast [1] and pricing clusters at $20 [2].
An uncited assertion sits here [4].

```
[9] inside a fence never counts
```

## Source appendix

| [n] | Supports | Publisher | Pub date | Accessed | Confidence |
| --- | --- | --- | --- | --- | --- |
| [1] | market growth | [Gartner](https://example.com/g) | 2026-01 | 2026-07-01 | high |
| [2] | pricing | [Acme](javascript:alert(1)) | 2026-05 | 2026-07-01 | medium |
| [3] | never cited | https://example.com/x | 2025-11 | 2026-07-01 | low |
"""

LEDGER = """---
topic: widgets
updated: 2026-07-22T10:00
---

- (decision) plan approved
- (source) round 1 batch: 4 sources
- (claim) ref=[1] status=verified class=size/growth pub=2026-01 — market growing 12% CAGR
- (claim) ref=[2] status=unverified class=pricing pub=2026-05 — pricing clusters at $20
- (claim) ref=[2] status=verified class=pricing pub=2026-05 — confirmed by second source
- (claim) status=unverified class=behavior pub=2025-03 — users churn at day 8
- (event) dimension 1 complete
"""


def run(argv):
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(argv)
    return code, json.loads(buf.getvalue())


class CitationsTest(unittest.TestCase):
    def test_cross_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.md"
            report.write_text(REPORT, encoding="utf-8")
            code, result = run(["citations", str(report)])
        self.assertEqual(result["dangling_markers"], [4])
        self.assertEqual(result["orphaned_rows"], [3])
        self.assertNotIn(9, result["markers"])  # fenced content ignored
        self.assertEqual(code, 1)


def run_text(argv, text, name="report.md"):
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / name
        f.write_text(text, encoding="utf-8")
        return run([argv[0], str(f), *argv[1:]])


class CitationsEdgeTest(unittest.TestCase):
    def test_web_sources_require_clickable_links(self):
        report = (
            "Findings [1] [2] [3] [4] [5].\n\n"
            "| [n] | Supports | Publisher |\n| --- | --- | --- |\n"
            "| [1] | release | [Release notes](https://example.org/releases) |\n"
            "| [2] | price | example.org |\n"
            "| [3] | limits | `[manual](https://example.org/manual)` |\n"
            "| [4] | policy | [source](https:///policy) |\n"
            "| [5] | quota | [manual](https://[invalid) |\n"
        )
        self.assertEqual(run_text(["citations"], report)[0], 0)
        code, result = run_text(["citations", "--web"], report)
        self.assertEqual((code, result["unlinked_web_rows"]), (1, [2, 3, 4, 5]))

    def test_homepage_only_rows_are_advisory(self):
        report = (
            "Findings [1] [2] [3] [4].\n\n"
            "| [n] | Publisher |\n| --- | --- |\n"
            "| [1] | [Site](https://example.org) |\n"
            "| [2] | [Site](https://example.org/) [Release](https://example.org/releases) |\n"
            "| [3] | [Site](https://example.org/) |\n"
            "| [4] | [Policy](https://example.org/#policy) |\n"
        )
        code, result = run_text(["citations", "--web"], report)
        self.assertEqual((code, result["homepage_only_rows"]), (0, [1, 3]))
        self.assertEqual(run_text(["citations"], report)[1]["homepage_only_rows"], [])

    def test_temporary_web_redirect_fails_until_replaced(self):
        text = "Price [1].\n\n| [n] | Source |\n| --- | --- |\n| [1] | [Docs](https://example.org/grounding-api-redirect/abc) |"
        code, result = run_text(["citations"], text)
        self.assertEqual((code, result["temporary_redirect_rows"]), (1, [1]))
        self.assertEqual(run_text(["citations"], text.replace("grounding-api-redirect/", ""))[0], 0)

    def test_a_bare_number_table_is_not_the_source_appendix(self):
        text = (
            "Growth is fast [1].\n\n| Rank | Vendor |\n| --- | --- |\n| 1 | Acme |\n| 2 | Beta |\n| 3 | Gamma |\n\n"
            "| [n] | Supports |\n| --- | --- |\n| [1] | growth |\n"
        )
        code, result = run_text(["citations"], text)
        self.assertEqual(result["appendix_rows"], [1])
        self.assertTrue(result["ok"])
        self.assertEqual(code, 0)

    def test_tilde_and_long_backtick_fences(self):
        text = (
            "~~~\n[7] tilde fenced\n~~~\n\n"
            "````\n```\n[8] still fenced after an inner three-backtick line\n```\n````\n\n"
            "Read after the close [1].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        )
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertTrue(result["ok"])

    def test_a_fence_nested_in_a_list_item_hides_its_markers(self):
        text = (
            "- Example:\n\n    ```\n    [5] inside a list-nested fence\n    ```\n\n"
            "Cited [1].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        )
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertTrue(result["ok"])

    def test_a_marker_inside_inline_code_is_not_a_citation(self):
        text = "Reads `argv[2]` before the check [1].\n\n| # | Source |\n|---|---|\n| [1] | a |\n| [2] | b |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertEqual(result["orphaned_rows"], [2])
        self.assertEqual(code, 1)

    def test_inline_code_hides_no_dangling_marker(self):
        text = "Uses ``rows[0]`` and `` a`b[3] `` then [1].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertTrue(result["ok"])
        self.assertEqual(code, 0)

    def test_an_unclosed_backtick_does_not_hide_later_markers(self):
        text = "A stray ` backtick, then cited [1] and [2].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1, 2])
        self.assertEqual(result["dangling_markers"], [2])
        self.assertEqual(code, 1)

    def test_an_escaped_backtick_does_not_open_inline_code(self):
        text = "Fact [1]. Literal \\` [2] \\`.\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1, 2])
        self.assertEqual(result["dangling_markers"], [2])
        self.assertEqual(code, 1)

    def test_a_backslash_inside_inline_code_still_closes_it(self):
        text = "Path `C:\\dir\\[2]\\` then [1].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | x |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertTrue(result["ok"])

    def test_inline_code_wrapping_onto_the_next_line_is_not_a_citation(self):
        text = "Uses `rows\n[2]` then cites [1].\n\n| [n] | Supports |\n| --- | --- |\n| [1] | a |\n| [2] | b |\n"
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], [1])
        self.assertEqual(result["orphaned_rows"], [2])
        self.assertEqual(code, 1)

    def test_inline_code_never_spans_a_paragraph_or_block_break(self):
        text = (
            "A stray ` here [1].\n\nNext paragraph ` and [2].\n"
            "- item with ` tick [3]\n- next item ` tick [4]\n"
            "# Heading ` [5]\nBody ` [6]\n\n"
            "1. step ` [7]\n2) step ` [8]\n\n"
            "| Claim | Ref |\n| --- | --- |\n| x ` | [9] |\n| y ` | [10] |\n\n"
            "| [n] | Supports |\n| --- | --- |\n" + "".join(f"| [{n}] | s{n} |\n" for n in range(1, 11))
        )
        code, result = run_text(["citations"], text)
        self.assertEqual(result["markers"], list(range(1, 11)))
        self.assertTrue(result["ok"])

    def test_a_repeated_appendix_id_is_reported(self):
        text = (
            "Fact [1].\n\n| # | Source |\n|---|---|\n"
            "| [1] | first https://example.com/a |\n| [1] | second https://example.com/b |\n"
        )
        code, result = run_text(["citations"], text)
        self.assertEqual(result["appendix_rows"], [1])
        self.assertEqual(result["duplicate_rows"], [1])
        self.assertFalse(result["ok"])
        self.assertEqual(code, 1)


class TallyTest(unittest.TestCase):
    def test_last_status_wins_per_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "claims.md"
            log.write_text(LEDGER, encoding="utf-8")
            code, result = run(["tally", str(log)])
        self.assertEqual(result["by_type"]["claim"], 4)
        self.assertEqual(result["claims"], {"unverified": 1, "verified": 2})
        self.assertEqual(result["claims_total"], 3)  # ref=[2] counted once
        self.assertEqual(code, 0)

    def test_status_and_ref_inside_longer_keys_are_not_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "claims.md"
            log.write_text(
                "---\ntopic: t\n---\n\n- (claim) ref=[1] substatus=unverified status=verified a\n"
                "- (claim) xref=[9] status=unverified b\n",
                encoding="utf-8",
            )
            result = run(["tally", str(log)])[1]
        self.assertEqual(result["claims"], {"verified": 1, "unverified": 1})
        self.assertEqual(result["claims_total"], 2)


OLD_LEDGER = """---
topic: kiln booking tools
decision: 'build or adopt: which?'
updated: 2026-06-07T14:22
---


- (decision) drafted an external research prompt
- (claim) ref=[1] status=unverified class=pricing pub=2026-01 — the tool costs $20 a seat
"""


def run_err(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, err.getvalue()


class LedgerTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "research-kilns"
        self.ledger = self.folder / "claims.md"

    def entries(self):
        return [ln for ln in self.ledger.read_text(encoding="utf-8").splitlines() if ln.startswith("- ")]

    def test_literal_stdin_preserves_currency_and_validates_the_whole_batch(self):
        run(["ledger", str(self.folder), "--field", "topic=pricing"])
        argv = ["log", str(self.folder), "--type", "claim", "--stdin"]
        first = "ref=[1] status=verified — $1,655/$2,960 from `sales`"
        second = "ref=[2] status=verified — $50,000 USD"
        for invalid in ["  ", first + "\nmissing status"]:
            with mock.patch("sys.stdin", io.StringIO(invalid)):
                self.assertEqual(run_err(argv)[0], 2)
            self.assertEqual(self.entries(), [])
        with mock.patch("sys.stdin", io.StringIO(first + "\n\n" + second)):
            self.assertEqual(run(argv)[0], 0)
        self.assertEqual(self.entries(), [f"- (claim) {first}", f"- (claim) {second}"])

    def test_log_rejects_malformed_ledger_before_append(self):
        self.folder.mkdir()
        for bad in [b"---\ntopic: incomplete\n", b"---\nbad: [\n---\n", b"\xff"]:
            self.ledger.write_bytes(bad)
            code, _ = run_err(["log", str(self.folder), "--type", "claim", "--text", "ref=[1] status=verified"])
            self.assertEqual(code, 2)
            self.assertEqual(self.ledger.read_bytes(), bad)

    def test_a_folder_with_no_ledger_reports_none_and_writes_nothing(self):
        code, result = run(["ledger", str(self.folder)])
        self.assertEqual((code, result), (0, {"path": self.ledger.as_posix(), "exists": False, "created": False}))
        self.assertFalse(self.folder.exists())
        code, err = run_err(["log", str(self.folder), "--type", "source", "--text", "x"])
        self.assertEqual(code, 2)
        self.assertIn("no claims.md", err)

    def test_fields_create_the_ledger_once_and_never_rewrite_it(self):
        code, result = run(["ledger", str(self.folder), "--field", "topic=kilns: a study", "--field", "type=market"])
        self.assertEqual((code, result["created"], result["entries"]), (0, True, 0))
        self.assertEqual(
            {k: v for k, v in result["fields"].items() if k != "created"}, {"topic": "kilns: a study", "type": "market"}
        )
        self.assertRegex(result["fields"]["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d$")
        run(["log", str(self.folder), "--type", "decision", "--text", "approved the plan"])
        code, result = run(["ledger", str(self.folder), "--field", "topic=something else"])
        self.assertEqual((code, result["created"], result["entries"]), (0, False, 1))
        self.assertEqual(result["fields"]["topic"], "kilns: a study")
        self.assertIn("topic: 'kilns: a study'\n", self.ledger.read_text(encoding="utf-8"), "values are quoted")
        self.assertEqual(run_err(["ledger", str(self.folder / "x"), "--field", "no-equals"])[0], 2)
        self.assertEqual(run_err(["ledger", str(self.folder / "x"), "--field", "a b=c"])[0], 2)

    def test_log_adds_at_the_end_and_tally_reads_what_it_wrote(self):
        run(["ledger", str(self.folder), "--field", "topic=kilns"])
        run(["log", str(self.folder), "--type", "source", "--text", "three vendor\npricing pages"])
        run(
            [
                "log",
                str(self.folder),
                "--type",
                "claim",
                "--text",
                "ref=[1] status=unverified class=pricing — $20 a seat",
            ]
        )
        code, result = run(
            [
                "log",
                str(self.folder),
                "--type",
                "claim",
                "--by",
                "verifier",
                "--text",
                "ref=[1] status=verified class=pricing — $20 a seat",
            ]
        )
        self.assertEqual((code, result), (0, {"path": self.ledger.as_posix(), "entries": 3}))
        self.assertEqual(
            self.entries(),
            [
                "- (source) three vendor pricing pages",
                "- (claim) ref=[1] status=unverified class=pricing — $20 a seat",
                "- (claim by verifier) ref=[1] status=verified class=pricing — $20 a seat",
            ],
        )
        code, tally = run(["tally", str(self.ledger)])
        self.assertEqual((tally["entries"], tally["claims"]), (3, {"verified": 1}))

    def test_a_field_value_keeps_its_equals_signs(self):
        code, result = run(["ledger", str(self.folder), "--field", "decision=x=1 or y=2"])
        self.assertEqual(result["fields"]["decision"], "x=1 or y=2")

    def test_a_folder_that_is_a_file_is_an_error(self):
        self.folder.parent.mkdir(parents=True, exist_ok=True)
        self.folder.write_text("not a folder", encoding="utf-8")
        code, err = run_err(["ledger", str(self.folder), "--field", "topic=kilns"])
        self.assertEqual(code, 2)
        self.assertIn("cannot create", err)

    def test_several_texts_in_one_call_are_several_entries_in_order(self):
        run(["ledger", str(self.folder), "--field", "topic=kilns"])
        texts = [x for n in (1, 2, 3) for x in ("--text", f"ref=[{n}] status=unverified claim {n}")]
        code, result = run(["log", str(self.folder), "--type", "claim", *texts])
        self.assertEqual((code, result["entries"]), (0, 3))
        self.assertEqual(self.entries(), [f"- (claim) ref=[{n}] status=unverified claim {n}" for n in (1, 2, 3)])

    def test_a_claim_without_a_status_is_refused(self):
        run(["ledger", str(self.folder), "--field", "topic=kilns"])
        for text in (
            "ref=[2] the tool is popular",
            "ref=[2] status unknown so far",
            "ref=[2] substatus=verified",
            "ref=I2 status=unverified a ref the tally cannot read",
            "ref=two status=unverified",
        ):
            code, err = run_err(["log", str(self.folder), "--type", "claim", "--text", text])
            self.assertEqual(code, 2, text)
            self.assertIn("status=", err)
        self.assertEqual(
            run(["log", str(self.folder), "--type", "claim", "--text", "status=unverified no ref at all"])[0], 0
        )
        self.assertEqual(
            run(["log", str(self.folder), "--type", "source", "--text", "ref=I2 is fine outside a claim"])[0], 0
        )
        Path(self.ledger).write_text(self.ledger.read_text(encoding="utf-8").split("\n- ")[0] + "\n", encoding="utf-8")
        good = "ref=[1] status=verified — fine"
        code, err = run_err(["log", str(self.folder), "--type", "claim", "--text", good, "--text", "ref=[2] no status"])
        self.assertEqual(code, 2, "one bad claim refuses the whole call")
        self.assertEqual(self.entries(), [])

    def test_an_entry_type_the_tally_does_not_know_is_refused(self):
        run(["ledger", str(self.folder), "--field", "topic=kilns"])
        with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
            main(["log", str(self.folder), "--type", "claims", "--text", "ref=[1] status=verified"])
        self.assertEqual(self.entries(), [])

    def test_an_older_memlog_is_renamed_and_carried_on(self):
        self.folder.mkdir()
        old = self.folder / ".memlog.md"
        old.write_text(OLD_LEDGER, encoding="utf-8")
        code, result = run(["ledger", str(self.folder), "--field", "topic=ignored"])
        self.assertEqual(
            (code, result["created"], result["renamed_from"], result["entries"]), (0, False, ".memlog.md", 2)
        )
        self.assertEqual(result["fields"]["decision"], "build or adopt: which?")
        self.assertFalse(old.exists())
        run(["log", str(self.folder), "--type", "claim", "--text", "ref=[1] status=verified — $20 a seat"])
        self.assertEqual(
            self.ledger.read_text(encoding="utf-8"), OLD_LEDGER + "- (claim) ref=[1] status=verified — $20 a seat\n"
        )
        self.assertNotIn("renamed_from", run(["ledger", str(self.folder)])[1])

    def test_an_older_memlog_is_renamed_when_log_comes_first(self):
        self.folder.mkdir()
        (self.folder / ".memlog.md").write_text(OLD_LEDGER.rstrip("\n"), encoding="utf-8")
        run(["log", str(self.folder), "--type", "event", "--text", "refresh started"])
        self.assertFalse((self.folder / ".memlog.md").exists())
        self.assertEqual(self.ledger.read_text(encoding="utf-8"), OLD_LEDGER + "- (event) refresh started\n")

    def test_an_older_memlog_stays_put_when_claims_md_is_already_there(self):
        run(["ledger", str(self.folder), "--field", "topic=new"])
        old = self.folder / ".memlog.md"
        old.write_text(OLD_LEDGER, encoding="utf-8")
        self.assertEqual(run(["ledger", str(self.folder)])[1]["entries"], 0)
        self.assertEqual(old.read_text(encoding="utf-8"), OLD_LEDGER)

    def test_an_older_memlog_that_cannot_be_renamed_stops_the_command(self):
        if sys.platform == "win32" or os.geteuid() == 0:
            self.skipTest("needs POSIX permissions and a non-root user")
        self.folder.mkdir()
        old = self.folder / ".memlog.md"
        old.write_text(OLD_LEDGER, encoding="utf-8")
        self.folder.chmod(0o555)
        self.addCleanup(self.folder.chmod, 0o755)
        for argv in (["ledger", str(self.folder)], ["log", str(self.folder), "--type", "event", "--text", "x"]):
            code, err = run_err(argv)
            self.assertEqual(code, 2, argv[0])
            self.assertIn("cannot rename", err)
        self.assertEqual(old.read_text(encoding="utf-8"), OLD_LEDGER)
        self.assertFalse(self.ledger.exists())

    def test_appends_from_many_writers_at_once_all_land(self):
        run(["ledger", str(self.folder), "--field", "topic=kilns"])
        writers, each = 8, 100
        gate = threading.Barrier(writers)

        def write(w):
            gate.wait()
            for i in range(each):
                recon_kit.append_line(self.ledger, f"- (source) w{w} line {i}\n")

        threads = [threading.Thread(target=write, args=(w,)) for w in range(writers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(
            sorted(self.entries()), sorted(f"- (source) w{w} line {i}" for w in range(writers) for i in range(each))
        )


class StalenessTest(unittest.TestCase):
    def test_dates(self):
        self.assertEqual(parse_date("2026-01"), date(2026, 1, 1))
        self.assertEqual(add_months(date(2026, 1, 31), 1), date(2026, 2, 28))

    def test_windows(self):
        claims = json.dumps(
            [
                {"claim": "sizing", "class": "size/growth", "pub_date": "2024-06"},
                {"claim": "pricing", "class": "pricing", "pub_date": "2026-06"},
                {"claim": "odd", "class": "unmapped", "pub_date": "2026-06"},
            ]
        )
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "claims.json"
            f.write_text(claims, encoding="utf-8")
            code, result = run(
                [
                    "staleness",
                    str(f),
                    "--windows",
                    '{"size/growth": 18, "pricing": 3}',
                    "--today",
                    "2026-07-22",
                ]
            )
        self.assertEqual(result["stale_count"], 1)  # sizing recheck 2025-12 < today
        self.assertEqual(result["earliest_recheck"], "2025-12-01")
        self.assertEqual(result["no_window_classes"], ["unmapped"])
        self.assertEqual(code, 1)

    def test_malformed_claims_exit_2(self):
        for payload in ('{"x": 1}', '{"claims": [5]}'):
            err = io.StringIO()
            with tempfile.TemporaryDirectory() as tmp:
                f = Path(tmp) / "claims.json"
                f.write_text(payload, encoding="utf-8")
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    code = main(["staleness", str(f), "--windows", '{"pricing": 3}'])
            self.assertEqual(code, 2, payload)
            self.assertTrue(err.getvalue().startswith("error: "), payload)

    def test_stdin_is_read_as_utf8_whatever_the_locale(self):
        claims = json.dumps([{"claim": "café prices", "class": "pricing", "pub_date": "2026-06"}], ensure_ascii=False)
        stdin = io.TextIOWrapper(io.BytesIO(claims.encode("utf-8")), encoding="latin-1")
        original = sys.stdin
        sys.stdin = stdin
        try:
            code, result = run(["staleness", "-", "--windows", '{"pricing": 3}', "--today", "2026-07-01"])
        finally:
            sys.stdin = original
        self.assertEqual(result["claims"][0]["claim"], "café prices")
        self.assertEqual(code, 0)


class SlugTest(unittest.TestCase):
    def test_deterministic_folder(self):
        self.assertEqual(slugify("Créme Brûlée: AI Tools!"), "creme-brulee-ai-tools")
        code, result = run(["slug", "SMB Accounting SaaS"])
        self.assertEqual(result["folder"], "research-smb-accounting-saas")
        self.assertEqual(code, 0)
        pattern = "{research_type}-{topic_slug}-{date}"
        code, result = run(
            ["slug", "SMB Accounting SaaS", "--type", "market", "--date", "2026-07-22", "--pattern", pattern]
        )
        self.assertEqual(result["folder"], "market-smb-accounting-saas-2026-07-22")
        self.assertEqual(code, 0)


class UnterminatedFrontmatterTest(unittest.TestCase):
    def test_ledger_and_tally_fail_on_unterminated_frontmatter(self):
        broken = "---\ntopic: broken\n- (claim) status=verified — should not count\n"
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "claims.md"
            ledger.write_text(broken, encoding="utf-8")
            err_l, err_t = io.StringIO(), io.StringIO()
            with redirect_stderr(err_l):
                code_l = main(["ledger", tmp])
            with redirect_stderr(err_t):
                code_t = main(["tally", str(ledger)])
        self.assertEqual(code_l, 2)
        self.assertIn("not terminated", err_l.getvalue())
        self.assertEqual(code_t, 2)
        self.assertIn("not terminated", err_t.getvalue())


class StalenessLedgerTest(unittest.TestCase):
    def test_short_verdict_preserves_evidence_and_undated_claims(self):
        ledger = (
            "- (claim) ref=[1] status=unverified class=versions pub=2026-03 — Release date\n"
            "- (claim by verifier) ref=[1] status=verified\n"
            "- (claim) ref=[2] status=unverified kind=text — Manual\n"
            "- (claim by verifier) ref=[2] status=verified\n"
            "- (claim) ref=[3] status=verified class=pricing — Price list\n"
            "- (claim) ref=[4] status=verified kind=code — Function\n"
            "- (claim) ref=[5] status=overturned kind=text — Old manual\n"
        )
        code, result = run_text(["staleness", "--today", "2026-05-01"], ledger)
        self.assertEqual(code, 0)
        self.assertEqual(result["claims"][0]["claim"], "Release date")
        self.assertEqual(result["claims"][0]["recheck"], "2026-06-01")
        self.assertEqual([(c["ref"], c["claim"]) for c in result["undated"]], [(2, "Manual"), (3, "Price list")])
        self.assertEqual(result["undated"][0]["status"], "verified")

    def test_reads_claims_md_directly_with_last_status_wins(self):
        ledger = (
            "---\ntopic: pricing\n---\n\n"
            "- (claim) ref=[1] status=unverified class=pricing pub=2026-01 — Basic tier is $20\n"
            "- (claim by verifier) ref=[1] status=verified — Basic tier is $20\n"
            "- (claim) ref=[2] status=unverified class=pricing pub=2025-10 — Old tier was $10\n"
            "- (claim by verifier) ref=[2] status=overturned — Replaced\n"
            "- (claim) ref=[3] status=verified class=structural pub=2026-01 — Uses PostgreSQL\n"
        )
        code, result = run_text(["staleness", "--today", "2026-06-01"], ledger)
        self.assertEqual(code, 1)
        self.assertEqual(result["stale_count"], 1)
        self.assertEqual([c["ref"] for c in result["claims"]], [1, 3])
        self.assertEqual(result["claims"][0]["status"], "verified")
        self.assertTrue(result["claims"][0]["stale"])
        self.assertFalse(result["claims"][1]["stale"])


class FrontmatterCmdTest(unittest.TestCase):
    def test_flow_header_preserves_unrelated_fields_and_types(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "research.md"
            path.write_text(
                "---\n{title: old, claims: {verified: 1}, sources: [corpus], status: draft}\n---\n# Report\n",
                encoding="utf-8",
            )
            for field in ("title=new", "topic=demo"):
                self.assertEqual(run(["frontmatter", str(path), "--set", field])[0], 0)
                front, body = recon_kit.frontmatter.split(path.read_text(encoding="utf-8"))
                fields = recon_kit.frontmatter.load(front, typed=True)
                self.assertEqual((fields["title"], fields["sources"], fields["status"]), ("new", ["corpus"], "draft"))
                self.assertEqual(fields["claims"], {"verified": 1})
                self.assertEqual(body, "# Report\n")

    def test_source_paths_cannot_be_mistaken_for_tracks_or_marked_complete(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "report.md"
            original = "---\nstatus: draft\nsources: [orders.csv]\n---\n# Report\n"
            report.write_text(original, encoding="utf-8")
            for field in ["status=complete", 'sources=["orders.csv"]', "sources=[]", "sources=corpus"]:
                code, err = run_err(["frontmatter", str(report), "--set", field])
                self.assertEqual(code, 2)
                self.assertIn("corpus_paths", err)
                self.assertEqual(report.read_text(encoding="utf-8"), original)
            code, _ = run(["frontmatter", str(report), "--set", 'sources=["corpus"]', "--set", "status=complete"])
            self.assertEqual(code, 0)

    def test_updates_fields_removes_keys_and_imports_claims_from_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            report = Path(tmp) / "research-demo.md"
            report.write_text("---\ntitle: 'old'\nstatus: draft\ndrop_me: x\n---\n\n# Body\n", encoding="utf-8")
            ledger = Path(tmp) / "claims.md"
            ledger.write_text(
                "---\ntopic: demo\n---\n\n"
                "- (claim) ref=[1] status=unverified — A\n"
                "- (claim) ref=[1] status=verified — A\n"
                "- (claim) ref=[2] status=disputed — B\n",
                encoding="utf-8",
            )
            code, result = run(
                [
                    "frontmatter",
                    str(report),
                    "--set",
                    "status=complete",
                    "--set",
                    'sources=["codebase","web"]',
                    "--remove",
                    "drop_me",
                    "--claims-from",
                    str(ledger),
                ]
            )
            self.assertEqual(code, 0)
            self.assertEqual(result["fields"]["status"], "complete")
            self.assertEqual(result["fields"]["sources"], ["codebase", "web"])
            self.assertNotIn("drop_me", result["fields"])
            self.assertEqual(result["fields"]["claims"], {"disputed": "1", "verified": "1"})
            self.assertIn("# Body\n", report.read_text(encoding="utf-8"))


class InventoryTest(unittest.TestCase):
    def test_lists_runs_and_repo_areas_and_adrs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out_dir = root / "out"
            run_a = out_dir / "research-auth"
            run_a.mkdir(parents=True)
            (run_a / "research-auth.md").write_text(
                "---\ntitle: 'Recon: auth'\ntopic: auth\nsources: [codebase]\nstatus: complete\n---\n\n# Body\n",
                encoding="utf-8",
            )
            (run_a / "claims.md").write_text("---\ntopic: auth\n---\n", encoding="utf-8")

            repo = root / "repo"
            repo.mkdir()
            git(repo, "init")
            git(repo, "config", "user.email", "test@example.com")
            git(repo, "config", "user.name", "Test")
            (repo / "src").mkdir()
            (repo / "src" / "app.py").write_text("print(1)\n", encoding="utf-8")
            (repo / "docs" / "adr").mkdir(parents=True)
            (repo / "docs" / "adr" / "0001-queue.md").write_text("# Use Redis Queue\n\nDetails.\n", encoding="utf-8")
            (repo / "_bmad").mkdir()
            (repo / "_bmad" / "adr-ignored.md").write_text("# Ignored\n", encoding="utf-8")
            (repo / "README.md").write_text("# Repo\n", encoding="utf-8")
            git(repo, "add", ".")
            git(repo, "commit", "-m", "initial")

            code, result = run(["inventory", str(out_dir), "--repo", str(repo), "--exclude", "_bmad"])
            self.assertEqual(code, 0)
            self.assertEqual(len(result["runs"]), 1)
            self.assertEqual(result["runs"][0]["folder"], "research-auth")
            self.assertEqual(result["runs"][0]["status"], "complete")
            self.assertTrue(result["runs"][0]["has_report"])
            self.assertIn("src/", result["areas"])
            self.assertIn("(top-level files)", result["areas"])
            self.assertNotIn("_bmad/", result["areas"])
            self.assertEqual(result["adrs"], [{"path": "docs/adr/0001-queue.md", "title": "Use Redis Queue"}])

            for docs in ["docs/", str(repo / "docs")]:
                code, result = run(
                    [
                        "inventory",
                        str(out_dir),
                        "--repo",
                        str(repo),
                        "--exclude",
                        docs,
                        "--exclude",
                        "_bmad",
                        "--exclude",
                        str(out_dir),
                    ]
                )
                self.assertEqual(code, 0)
                self.assertEqual(result["excludes"], ["docs", "_bmad"])
                self.assertEqual(result["adrs"], [])
                self.assertEqual(result["areas"], ["src/", "(top-level files)"])


class CorpusIndexTest(unittest.TestCase):
    def test_partial_index_signals_errors_and_preserves_readable_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("intro", encoding="utf-8")
            (root / "b.json").write_text("{", encoding="utf-8")
            (root / "c.sqlite").write_bytes(b"invalid database")
            code, result = run(["corpus-index", str(root)])
            self.assertEqual(code, 1)
            self.assertEqual(result["files"][0]["lines"], 1)
            self.assertEqual([f["path"] for f in result["files"] if "error" in f], ["b.json", "c.sqlite"])
            code, result = run(["corpus-index", str(root), "--max-files", "1"])
            self.assertEqual((code, result["total_files"], result["truncated"]), (0, 1, True))

    def test_directory_scan_error_is_visible(self):
        with tempfile.TemporaryDirectory() as tmp:

            def denied(root, onerror):
                onerror(PermissionError(13, "unreadable", str(root)))
                return iter(())

            with mock.patch.object(os, "walk", denied):
                code, result = run(["corpus-index", tmp])
            self.assertEqual(code, 1)
            self.assertEqual(result["errors"][0]["path"], tmp)

    def test_index_stays_within_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "docs"
            root.mkdir()
            outside = Path(tmp) / "other.md"
            outside.write_text("# Outside", encoding="utf-8")
            try:
                (root / "linked.md").symlink_to(outside)
            except OSError as exc:
                self.skipTest(str(exc))
            code, result = run(["corpus-index", str(root)])
            self.assertEqual((code, result["files"]), (1, []))
            self.assertTrue(result["errors"])

    def test_streamed_text_and_deferred_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "a.md").write_text("x" * 150000 + "\n# Last heading\n" + "z" * 80000, encoding="utf-8")
            (root / "b.json").write_text('["large"]', encoding="utf-8")
            with mock.patch.object(recon_kit, "JSON_INDEX_BYTES", 4):
                code, result = run(["corpus-index", str(root)])
            self.assertEqual(code, 0)
            text, data = result["files"]
            self.assertEqual((text["lines"], text["headings"][0]["line"]), (3, 2))
            self.assertTrue(data["needs_extraction"])
            self.assertNotIn("items", data)

    def test_sqlite_quoted_table_and_uri_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sales#1.sqlite"
            db = sqlite3.connect(path)
            db.execute('CREATE TABLE "order""history" (id INTEGER)')
            db.close()
            code, result = run(["corpus-index", str(path)])
            self.assertEqual(code, 0)
            self.assertEqual(result["files"][0]["tables"], [{"name": 'order"history', "columns": ["id"], "rows": 0}])

    def test_indexes_markdown_csv_jsonl_sqlite_pdf_and_skips_shard_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "book.md").write_text("# Part One\n\nText\n\n## Chapter 1\n\nMore\n", encoding="utf-8")
            (root / "metrics.csv").write_text("id,amount\n1,10\n2,25\n", encoding="utf-8")
            (root / "events.jsonl").write_text('{"id":1,"kind":"a"}\n{"id":2,"extra":true}\n', encoding="utf-8")
            (root / "report.pdf").write_bytes(b"%PDF-1.4\n")
            shard_dir = root / "sharded"
            (shard_dir / ".source").mkdir(parents=True)
            (shard_dir / ".source" / "orig.md").write_text("# Should skip\n", encoding="utf-8")
            (shard_dir / "sharded.md").write_text("<!-- shard-pro:map -->\n# Map\n", encoding="utf-8")
            db = root / "store.sqlite"
            conn = sqlite3.connect(db)
            conn.execute("CREATE TABLE items (id INTEGER, name TEXT)")
            conn.execute("INSERT INTO items VALUES (1, 'a'), (2, 'b')")
            conn.commit()
            conn.close()

            code, result = run(["corpus-index", str(root)])
            self.assertEqual(code, 0)
            by_path = {f["path"]: f for f in result["files"]}
            self.assertNotIn("sharded/.source/orig.md", by_path)
            self.assertTrue(by_path["sharded/sharded.md"]["sharded_index"])
            self.assertEqual(by_path["book.md"]["headings"][1]["text"], "Chapter 1")
            self.assertEqual(by_path["metrics.csv"]["columns"], ["id", "amount"])
            self.assertEqual(by_path["metrics.csv"]["rows"], 2)
            self.assertEqual(by_path["events.jsonl"]["records"], 2)
            self.assertEqual(by_path["events.jsonl"]["keys"], ["id", "kind", "extra"])
            self.assertTrue(by_path["report.pdf"]["needs_extraction"])
            self.assertEqual(
                by_path["store.sqlite"]["tables"][0], {"name": "items", "columns": ["id", "name"], "rows": 2}
            )


SESSION_OLD = """class SessionStore:
    def load(self, key):
        return self.cache[key]

    def evict(self, key):
        del self.cache[key]
"""

# load moves from line 2 to line 5; evict and the old return line are gone.
SESSION_NEW = """import os


class SessionStore:
    def load(self, key):
        return self.cache.get(key)
"""


def git(repo, *args):
    """git in a fixture repository, shut off from the machine's config and from a hook's GIT_DIR."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1")
    ident = ["-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    proc = subprocess.run(["git", *ident, *args], cwd=repo, env=env, capture_output=True, text=True, check=True)
    return proc.stdout.strip()


@unittest.skipUnless(shutil.which("git"), "git is not on PATH")
class AnchorsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.report = Path(tmp.name) / "report.md"
        self.repo = Path(tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        self.old = self.commit(
            "add session store",
            {
                "README.md": "# demo\n",
                "app/[id]/page.tsx": "export default Page\n",
                "app/(site)/page.tsx": "export default Page\n",
                "app/i/page.tsx": "a\n",
                "src/legacy.py": "def old():\n    pass\n",
                "src/session.py": SESSION_OLD,
            },
        )
        (self.repo / "src" / "legacy.py").unlink()
        # app/i/page.tsx changes too: read as a glob, app/[id]/page.tsx would match it.
        self.new = self.commit("Make eviction one-way (#412)", {"src/session.py": SESSION_NEW, "app/i/page.tsx": "b\n"})

    def commit(self, subject, files):
        for name, text in files.items():
            path = self.repo / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "-q", "-m", subject)
        return git(self.repo, "rev-parse", "HEAD")

    def anchors(self, doc, *extra):
        self.report.write_text(doc, encoding="utf-8")
        return run(["anchors", str(self.report), "--repo", str(self.repo), *extra])

    def test_mixed_report_only_exempts_declared_corpus_citations(self):
        doc = (
            "---\nsources: [corpus, codebase]\ncorpus_paths: [operations.md, docs, src]\n---\n"
            f"README.md:1 (title) @ {self.old[:7]}\n"
            "operations.md:5 (Settlement recovery guide)\ndocs/policy.md:10-12 (Scope)\n"
        )
        code, result = self.anchors(doc)
        self.assertEqual((code, result["counts"]["anchored"]), (0, 1))
        for bad in [
            "src/session.py:2 (load)",
            "outside.md:3 (title)",
            "docs/../other.py:1 (symbol)",
            "operations.md:5 (guide) @ invalid",
        ]:
            code, result = self.anchors(doc + bad)
            self.assertEqual(code, 1, bad)
            self.assertEqual(len(result["unparsed"]), 1)
        self.assertEqual(self.anchors("operations.md:5 (guide)")[0], 1)

    def test_an_unchanged_file_is_anchored(self):
        old = self.old[:7]
        doc = (
            f"`README.md:1 (title) @ {old}` `app/[id]/page.tsx:1 (Page) @ {old}` (app/(site)/page.tsx:1 (Page) @ {old})"
        )
        self.report.write_text(doc, encoding="utf-8")
        code, result = run(["anchors", str(self.report), "--repo", str(self.repo / "src")])
        readme, page, group = result["code"]
        self.assertEqual(
            (readme["status"], readme["line_text"], readme["changed_since"], readme["head_line"]),
            ("anchored", "# demo", False, 1),
        )
        self.assertEqual(
            (page["status"], group["path"], group["status"]), ("anchored", "app/(site)/page.tsx", "anchored")
        )
        self.assertTrue(Path(result["repo"]).samefile(self.repo))  # found from a subfolder
        self.assertEqual(result["at"], self.new)
        self.assertEqual(code, 0)

    def test_a_moved_line_is_found_at_head(self):
        doc = f"`src/session.py:2-3 (SessionStore.load) @ {self.old[:7]}`\n"
        code, result = self.anchors(doc)
        claim = result["code"][0]
        self.assertEqual(
            (claim["status"], claim["end_line"], claim["line_text"], claim["head_line"]),
            ("moved", 3, "def load(self, key):", 5),
        )
        self.assertEqual(code, 0)
        code, result = self.anchors(doc, "--at", self.old[:7])
        self.assertEqual((result["at"], result["code"][0]["status"]), (self.old, "anchored"))

    def test_a_moved_range_is_matched_whole_before_its_first_line(self):
        models = "class A:\n    def __init__(self):\n        self.a = 1\n\n\nclass B:\n    def __init__(self):\n        self.b = 2\n"
        cited = self.commit("add models", {"src/models.py": models})[:7]
        self.commit("import os in models", {"src/models.py": "import os\n\n\n" + models})
        code, result = self.anchors(f"`src/models.py:7-8 (B.__init__) @ {cited}` `src/models.py:8-7 (B) @ {cited}`")
        self.assertEqual(
            [(c["status"], c["line_text"], c["head_line"]) for c in result["code"]],
            [("moved", "def __init__(self):", 10), ("moved", "self.b = 2", 11)],
        )
        self.assertEqual(code, 0)

    def test_head_line_is_null_when_the_text_or_the_file_is_gone(self):
        old = self.old[:7]
        code, result = self.anchors(f"`src/session.py:5 (SessionStore.evict) @ {old}` `src/legacy.py:1 (old) @ {old}`")
        self.assertEqual(
            [(c["path"], c["status"], c["head_line"]) for c in result["code"]],
            [("src/session.py", "moved", None), ("src/legacy.py", "moved", None)],
        )
        self.assertEqual(code, 0)

    def test_missing_files_lines_and_commits_exit_1(self):
        old = self.old[:7]
        code, result = self.anchors(
            f"`src/nope.py:1 (gone) @ {old}`, `src/session.py:7 (past) @ {old}`, "
            f"`src/session.py:6-9 (SessionStore.evict) @ {old}`"
        )
        self.assertEqual([c["status"] for c in result["code"]], ["missing"] * 3)
        self.assertEqual(code, 1)
        code, result = self.anchors('`README.md:1 (title) @ deadbeef` and `deadbeef "never made"`')
        self.assertEqual([c["status"] for c in result["code"] + result["history"]], ["unknown-commit"] * 2)
        self.assertEqual(result["counts"]["unknown_commit"], 2)
        self.assertEqual(code, 1)

    def test_a_cited_path_is_normalized_for_git_and_reported_as_written(self):
        old = self.old[:7]
        code, result = self.anchors(
            f"`src/../README.md:1 (title) @ {old}` `app/./[id]/page.tsx:1 (Page) @ {old}` "
            f"`src/../../repo/README.md:1 (title) @ {old}`"
        )
        self.assertEqual(
            [(c["path"], c["status"]) for c in result["code"]],
            [
                ("src/../README.md", "anchored"),
                ("app/./[id]/page.tsx", "anchored"),
                ("src/../../repo/README.md", "missing"),  # normalizes to ../repo, outside the repository
            ],
        )
        self.assertEqual(code, 1)

    def test_history_subjects_match_exactly_or_as_a_prefix(self):
        old, new = self.old[:7], self.new[:7]
        code, result = self.anchors(f'Added in `{old} "add session store"`, then `{new} "make eviction" #412`.')
        exact, prefix = result["history"]
        self.assertEqual((exact["status"], exact["actual_pr"]), ("anchored", None))
        self.assertEqual(
            (prefix["status"], prefix["pr"], prefix["actual_subject"], prefix["actual_pr"]),
            ("anchored", 412, "Make eviction one-way (#412)", 412),
        )
        self.assertEqual(code, 0)
        code, result = self.anchors(f'`{old} "add the session cache"`')
        self.assertEqual(result["history"][0]["status"], "subject-mismatch")
        self.assertEqual(code, 1)

    def test_a_quote_after_a_code_claim_sha_is_not_a_history_claim(self):
        old, new = self.old[:7], self.new[:7]
        code, result = self.anchors(
            f'README.md:1 (title) @ {old} "the title"\n{old} "add session store"\nThen `{new} "make eviction" #412`.\n'
        )
        self.assertEqual([c["path"] for c in result["code"]], ["README.md"])
        self.assertEqual(
            [(h["subject"], h["pr"]) for h in result["history"]], [("add session store", None), ("make eviction", 412)]
        )
        self.assertEqual(code, 0)

    def test_fenced_claims_count_and_duplicates_are_listed_once(self):
        old = self.old[:7]
        claim = f"README.md:1 (title) @ {old}"
        code, result = self.anchors(f'See `{claim}`.\n\n```text\n{claim}\n{old} "add session store"\n```\n')
        self.assertEqual([c["occurrences"] for c in result["code"]], [2])
        self.assertEqual(result["history"][0]["status"], "anchored")  # cited only inside the fence
        self.assertEqual(code, 0)

    def test_stdin(self):
        doc = f"`README.md:1 (title) @ {self.old[:7]}`\n"
        original = sys.stdin
        sys.stdin = io.TextIOWrapper(io.BytesIO(doc.encode("utf-8")), encoding="utf-8")
        try:
            code, result = run(["anchors", "-", "--repo", str(self.repo)])
        finally:
            sys.stdin = original
        self.assertEqual((result["file"], result["code"][0]["status"]), ("-", "anchored"))
        self.assertEqual(code, 0)

    def test_no_claims_exit_0_and_usage_errors_exit_2(self):
        code, result = self.anchors("No citations here.\n")
        self.assertEqual((result["code"], result["history"], code), ([], [], 0))
        plain = self.repo.parent / "plain"
        plain.mkdir()
        for repo, at in ((plain, "HEAD"), (self.repo, "no-such-rev")):
            err = io.StringIO()
            with redirect_stderr(err), redirect_stdout(io.StringIO()):
                code = main(["anchors", str(self.report), "--repo", str(repo), "--at", at])
            self.assertEqual(code, 2, repo)
            self.assertTrue(err.getvalue().startswith("error: "), repo)

    def test_dash_ranges_and_curly_quoted_subjects_parse(self):
        old = self.old[:7]
        code, result = self.anchors(
            f"`src/session.py:2\u20133 (SessionStore.load) @ {old}`, `src/session.py:5\u20146 (SessionStore.evict) @ {old}`"
            f" and {old} \u201cadd session store\u201d.",
            "--at",
            old,
        )
        self.assertEqual(
            [(c["line"], c["end_line"], c["status"]) for c in result["code"]], [(2, 3, "anchored"), (5, 6, "anchored")]
        )
        self.assertEqual([(h["subject"], h["status"]) for h in result["history"]], [("add session store", "anchored")])
        self.assertEqual((result["unparsed"], code), ([], 0))

    def test_citation_shaped_text_no_claim_matched_is_unparsed(self):
        old = self.old[:7]
        code, result = self.anchors(
            "Not citations: https://example.com:8080/a/b.py:3, localhost:3000, 127.0.0.1:8080, 10:30\u201311:00,\n"
            f"`uses: actions/checkout@{self.old}`, dev@{old}.io.\n"
            f"No commit `src/session.py:2`, a range `config/app.yaml:4\u20136 @ {old}`, empty `src/session.py:2 ()`.\n"
            f"No path shape `Dockerfile:3 @ {old}`, `src/session.py:2 (load()) @ {old}`, `src/session.py:2:5 (load) @ {old}`.\n"
            f"Upper case `README.md:1 (title) @ ABCDEF0`, single quotes {old} \u2018add session store\u2019.\n"
        )
        self.assertEqual(
            [(u["line"], u["text"]) for u in result["unparsed"]],
            [
                (3, "src/session.py:2"),
                (3, f"config/app.yaml:4\u20136 @ {old}"),
                (3, "src/session.py:2 ()"),
                (4, f"@ {old}"),
                (4, f"src/session.py:2 (load()) @ {old}"),
                (4, f"src/session.py:2:5 (load) @ {old}"),
                (5, "README.md:1 (title) @ ABCDEF0"),
                (5, f"{old} \u2018add session store\u2019"),
            ],
        )
        self.assertEqual((result["code"], result["history"], result["counts"]["unparsed"], code), ([], [], 8, 1))

    def test_an_empty_symbol_is_incomplete(self):
        old = self.old[:7]
        code, result = self.anchors(
            f"`README.md:1 () @ {old}` `src/session.py:2 ( ) @ {old}` `README.md:1 () @ deadbeef`"
        )
        self.assertEqual(
            [(c["status"], c["line_text"]) for c in result["code"]],
            [("incomplete", "# demo"), ("incomplete", "def load(self, key):"), ("unknown-commit", None)],
        )
        self.assertEqual(code, 1)
        self.assertEqual((result["counts"]["incomplete"], result["unparsed"]), (2, []))
        self.assertEqual([c["symbol_found"] for c in result["code"]], [False, False, None])

    def test_a_path_with_spaces_parses_whole_and_words_before_it_are_left_out(self):
        spaced = self.commit("add a spaced file", {"src/My File.java": "class A {\n  void load() {}\n}\n"})[:7]
        old = self.old[:7]
        code, result = self.anchors(
            f"`src/My File.java:2 (A.load) @ {spaced}`\nThe loader in src/My File.java:2 (A.load) @ {spaced} reads it, "
            f"as does src/session.py:2 (SessionStore.load) @ {old}. Gone: src/No File.java:1 (A) @ {spaced}."
        )
        self.assertEqual(
            [(c["path"], c["status"], c["occurrences"]) for c in result["code"]],
            [("src/My File.java", "anchored", 2), ("src/session.py", "moved", 1), ("File.java", "missing", 1)],
        )
        self.assertEqual((result["unparsed"], code), ([], 1))

    def test_a_subject_with_a_quoted_phrase_parses_whole_with_its_pr(self):
        quoted = self.commit('fix: handle "cached" sessions (#412)', {"README.md": "# demo 2\n"})[:7]
        code, result = self.anchors(
            f'`{quoted} "fix: handle "cached" sessions (#412)" #412` and then {quoted} "fix: handle "cached" sessions" #412 '
            f'landed. Reverted in `{self.old[:7]} "add session store"`.'
        )
        self.assertEqual(
            [(h["subject"], h["pr"], h["status"]) for h in result["history"]],
            [
                ('fix: handle "cached" sessions (#412)', 412, "anchored"),
                ('fix: handle "cached" sessions', 412, "anchored"),
                ("add session store", None, "anchored"),
            ],
        )
        self.assertEqual((result["unparsed"], code), ([], 0))

    def test_a_subject_ending_in_a_pr_needs_the_citation_to_name_it(self):
        old, new = self.old[:7], self.new[:7]
        code, result = self.anchors(
            f'`{new} "Make eviction one-way"` `{new} "Make eviction one-way" #999` `{new} "Make eviction one-way (#412)"` '
            f'`{new} "Make eviction one-way (#412)" #999` `{old} "add session store" #7`'
        )
        self.assertEqual(
            [(h["status"], h["actual_pr"]) for h in result["history"]],
            [("pr-mismatch", 412), ("pr-mismatch", 412), ("anchored", 412), ("pr-mismatch", 412), ("anchored", None)],
        )
        self.assertEqual((result["counts"]["pr_mismatch"], code), (3, 1))

    def test_symbol_found_is_reported_and_never_fails_the_run(self):
        big = self.commit("add a long file", {"src/big.py": "def target():\n" + "    pass\n" * 90})[:7]
        old = self.old[:7]
        code, result = self.anchors(
            f"`src/big.py:81 (target) @ {big}` `src/big.py:82 (target) @ {big}` "
            f"`src/session.py:3 (SessionStore.load) @ {old}` `src/session.py:2 (SessionStore.loa) @ {old}` "
            f"`README.md:1 (title) @ {old}`"
        )
        self.assertEqual(
            [(c["status"], c["symbol_found"]) for c in result["code"]],
            [("anchored", True), ("anchored", False), ("moved", True), ("moved", False), ("anchored", False)],
        )
        self.assertEqual(code, 0)
        code, result = self.anchors(f"`src/nope.py:1 (target) @ {old}` `README.md:1 (title) @ deadbeef`")
        self.assertEqual([c["symbol_found"] for c in result["code"]], [None, None])

    def test_git_errors_other_than_a_missing_object_exit_2(self):
        real_git = recon_kit.git
        self.report.write_text(
            f'`src/session.py:2 (load) @ {self.old[:7]}` `{self.new[:7]} "Make eviction one-way" #412`',
            encoding="utf-8",
        )
        for failing in ("-e", "blob", "diff", "log"):

            def offline(repo, *args, failing=failing):
                if failing in args:
                    stderr = "fatal: could not fetch 3f2a9c1 from promisor remote\n"
                    return subprocess.CompletedProcess(["git", *args], 128, "", stderr)
                return real_git(repo, *args)

            err = io.StringIO()
            with self.subTest(failing), mock.patch.object(recon_kit, "git", offline):
                with redirect_stderr(err), redirect_stdout(io.StringIO()):
                    code = main(["anchors", str(self.report), "--repo", str(self.repo)])
                self.assertEqual(code, 2)
                self.assertTrue(err.getvalue().startswith("error: git "))
                self.assertIn("could not fetch 3f2a9c1 from promisor remote", err.getvalue())


if __name__ == "__main__":
    unittest.main()
