"""Check Markdown links as a reader sees them, including malformed links."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-distill/scripts/verify_notes.py"


class VerifyTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "raw notes.md").write_bytes(b"one\r\ntwo")
        self.note = self.root / "note.md"
        self.header = "---\ntitle: Summary\ndescription: Short\ndistilled: 2026-01-02\nsource: raw notes.md\n---\n"

    def check(self, body, ok=False, *flags):
        self.note.write_bytes((self.header + body).encode())
        proc = subprocess.run(
            [sys.executable, SCRIPT, self.note, *flags, "--temporary", self.root / "scratch"], capture_output=True
        )
        self.assertEqual(proc.returncode, 0 if ok else 1, proc.stderr or proc.stdout)
        return json.loads(proc.stdout)

    def test_citations_in_prose_only(self):
        result = self.check(
            "- **1.1** Unsettled: [fact](<raw notes.md#L1-L2>)\n- **1.2** [fact](raw%20notes.md#L2) `Unsettled:`\n\n~~~md\n[x](missing)\n~~~\n",
            True,
        )
        self.assertEqual((result["points"], result["citations"], result["unsettled"]), (2, 2, 1))

    def test_broken_link_even_alongside_a_valid_link(self):
        result = self.check("- **1.1** [valid](<raw notes.md#L1>) and [invalid](<raw notes.md>#L2)")
        self.assertEqual(result["notes"][0]["errors"], [{"code": "malformed_citation", "line": 7}])

    def test_multiple_failures(self):
        (self.root / "doc.pdf").touch()
        result = self.check(f"""- **1.1** [x](<raw notes.md#L0>)
- **1.2** [x](<raw notes.md#L2-L1>)
- **1.3** [x](<raw notes.md#L3>)
- **1.4** [x](doc.pdf#L1)
- **1.5** [x](absent.md)
- **1.6** no link {self.root / "scratch"}

```text
[x](raw%20notes.md)
""")
        codes = [e["code"].split()[0] for e in result["notes"][0]["errors"]]
        self.assertEqual(codes.count("uncited_point"), 6)
        self.assertEqual(codes.count("invalid_line_range"), 2)
        self.assertTrue(
            {"line_out_of_range", "non_text_line_anchor", "missing_target", "unclosed_fence", "temporary_path"}
            <= set(codes)
        )

    def test_incomplete_metadata_and_missing_points(self):
        self.assertEqual(self.check("# Title")["notes"][0]["errors"][0]["code"], "no_numbered_points")
        for header in ("---\ninvalid: [\n---\n", self.header.replace("raw notes.md", "missing")):
            self.header = header
            self.assertEqual(self.check("")["notes"][0]["errors"][0]["code"], "invalid_note")

    def test_relative_temporary_paths_and_unrelated_citations(self):
        scratch = self.root / "scratch"
        scratch.mkdir()
        (scratch / "page.txt").write_bytes(b"temp")
        (self.root / "unrelated.txt").write_bytes(b"other")
        body = "- **1.1** [temp](scratch/page.txt#L1)\n- **1.2** [wrong](unrelated.txt#L1)"
        errors = self.check(body)["notes"][0]["errors"]
        self.assertTrue(errors[0]["code"].startswith("temporary_path"))
        self.assertEqual(sum(e["code"] == "uncited_point" for e in errors), 2)
        self.header = self.header.replace("raw notes.md", "scratch/page.txt")
        self.assertIn("temporary_path", self.check(body)["notes"][0]["errors"][0]["detail"])

    def test_numbered_chunk_keeps_original_labels(self):
        raw = self.root / "raw notes.md"
        raw.write_bytes("---\r\ntitle: café\r\n---\r\n\r\nα\r\nβ\r\n".encode("utf-8-sig"))
        proc = subprocess.run(
            [sys.executable, SCRIPT, "--numbered", raw, "--lines", "4", "7"], capture_output=True, check=True
        )
        self.assertEqual(json.loads(proc.stdout), {"L4": "", "L5": "α", "L6": "β"})

    def test_empty_and_layout_only_passages_even_beside_a_valid_link(self):
        (self.root / "raw notes.md").write_bytes(b"# Decision\n \t\n| :--- | ---: |\n---\nApproved\n")
        result = self.check(
            "- **1.1** [fact](<raw notes.md#L4-L5>) [blank](<raw notes.md#L2>) [header](<raw notes.md#L1-L4>)"
        )
        self.assertEqual(result["citations"], 1)
        self.assertEqual([e["code"] for e in result["notes"][0]["errors"]], ["empty_passage", "layout_only"])

    def test_evidence_exposes_exact_targets_even_for_a_misplaced_link(self):
        (self.root / "raw notes.md").write_bytes("Monday\r\n\r\nTuesday\r\n  if approved".encode("utf-8-sig"))
        point = "**1.1** [Tuesday](<raw notes.md#L1>) [condition](<raw notes.md#L3-L4>)"
        body = "- " + point
        self.assertNotIn("evidence", self.check(body, True)["notes"][0])
        evidence = self.check(body, True, "--evidence")["notes"][0]["evidence"]
        self.assertEqual(len(evidence), 1)
        self.assertEqual((evidence[0]["line"], evidence[0]["point"]), (7, point))
        self.assertEqual(
            evidence[0]["citations"],
            [
                {"target": "raw%20notes.md#L1", "passage": ["Monday"]},
                {"target": "raw%20notes.md#L3-L4", "passage": ["Tuesday", "  if approved"]},
            ],
        )

    def test_hash_line_in_plain_text_is_not_markdown(self):
        (self.root / "log.txt").write_bytes(b"# 84 approved")
        self.header = self.header.replace("raw notes.md", "log.txt")
        self.check("- **1.1** [approved](log.txt#L1)", True)

    def test_text_point_requires_line_anchor_even_beside_valid_link(self):
        result = self.check(
            "[Source](<raw notes.md>)\n\n"
            "- **1.1** [file](<raw notes.md>)\n"
            "- **1.2** [one](<raw notes.md#L1>) and [section](<raw notes.md#decision>)",
            False,
            "--evidence",
        )
        note = result["notes"][0]
        self.assertEqual(
            [e["code"] for e in note["errors"]], ["missing_line_anchor", "uncited_point", "missing_line_anchor"]
        )
        self.assertEqual(note["citations"], 1)
        self.assertEqual(note["evidence"][0]["citations"], [])
        self.assertEqual(note["evidence"][1]["citations"][0]["passage"], ["one"])

    def test_empty_text_file_cannot_supply_evidence(self):
        (self.root / "raw notes.md").write_bytes(b"")
        result = self.check("- **1.1** [fact](<raw notes.md>)")
        self.assertEqual(result["citations"], 0)
        self.assertEqual(result["notes"][0]["errors"][0]["code"], "missing_line_anchor")

    def test_page_and_timestamp_citations_keep_original_locators(self):
        (self.root / "report.pdf").touch()
        (self.root / "call.mp3").touch()
        self.header = self.header.replace("source: raw notes.md", "sources: [report.pdf, call.mp3]")
        result = self.check("- **1.1** [decision](report.pdf#page=3)\n- **1.2** [offer](call.mp3) 00:12:40", True)
        self.assertEqual(result["citations"], 2)

    def test_underlined_headings_require_body_text(self):
        (self.root / "raw notes.md").write_bytes(b"Decision\n========\n\nScope\n-----\nApproved\n")
        result = self.check(
            "- **1.1** [title](<raw notes.md#L1-L2>)\n"
            "- **1.2** [subtitle](<raw notes.md#L4>)\n"
            "- **1.3** [both](<raw notes.md#L1-L5>)\n"
            "- **1.4** [fact](<raw notes.md#L4-L6>)"
        )
        self.assertEqual(result["citations"], 1)
        errors = result["notes"][0]["errors"]
        self.assertEqual([e["line"] for e in errors if e["code"] == "layout_only"], [7, 8, 9])

    def test_heading_syntax_inside_code_is_content(self):
        (self.root / "raw notes.md").write_bytes(b"~~~text\n# Decision\nScope\n=====\n~~~\n")
        self.check("- **1.1** [title](<raw notes.md#L2>)\n- **1.2** [scope](<raw notes.md#L3-L4>)", True)
