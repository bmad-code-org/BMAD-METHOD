"""Tests for cut_check.py: what a rewrite dropped, file by file."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith/scripts/cut_check.py"

sys.path.insert(0, str(SCRIPT.parent))

import check_skill  # noqa: E402
import cut_check  # noqa: E402

OLD = (
    "---\nname: x\ndescription: 'Does x.'\n---\n# X\n\n"
    '{{ rendered("a.md") }} then {% if workflow.mode %}y{% endif %}.\n'
    "Run `{skill-root}/scripts/x.py`.\n\n## Keep\n\nWord for word.\n\n## Other\n\nLong prose here.\n"
)


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


class CutCheckTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.before, self.after = tmp / "before", tmp / "after"
        for root in (self.before, self.after):
            (root / "references").mkdir(parents=True)
            (root / "scripts").mkdir()
            (root / "SKILL.md").write_text(OLD, encoding="utf-8")
            (root / "references" / "r.md").write_text("Some reference.\n", encoding="utf-8")
            (root / "scripts" / "notes.md").write_text("Not a prompt file.\n", encoding="utf-8")
            (root / "bmod.toml").write_text("x = 1\n", encoding="utf-8")

    def tearDown(self):
        self._tmp.cleanup()

    def check(self, *extra):
        res = run(self.before, self.after, *extra)
        self.assertEqual(res.returncode, 0, res.stderr)
        return json.loads(res.stdout)

    def test_fence_mask_preserves_offsets_and_distinguishes_indented_skill_examples(self):
        text = (
            "---\r\nname: demo\r\n---\r\n"
            "   ~~~~py\r\n~~~\r\n## Hidden\r\n~~~~\r\n"
            "    ```\r\n## Nested\r\n    ```\r\n"
            "## Visible\r\n```inline```\r\n```\r\n## Open"
        )
        masked = cut_check.blank_fences(text)
        assert len(masked) == len(text)
        assert masked.index("## Visible") == text.index("## Visible")
        assert masked.count("\r\n") == text.count("\r\n")
        assert "name:" not in masked and "Hidden" not in masked and "Open" not in masked
        assert "## Nested" in masked and "```inline```" in masked
        assert "## Nested" not in check_skill.blank_fences(text)
        assert cut_check.section(text, "Visible") == text[text.index("## Visible") :]

    def test_unchanged_skill_loses_nothing(self):
        data = self.check("--protect", "SKILL.md#Keep")
        self.assertEqual([f["path"] for f in data["files"]], ["SKILL.md", "references/r.md"])
        self.assertEqual((data["lost"], data["missing"]), ([], []))

    def test_reports_what_a_rewrite_dropped(self):
        (self.after / "SKILL.md").write_text(
            "---\nname: x\ndescription: 'Changed.'\n---\n# X\n\n{% if workflow.mode %}y{% endif %}.\n\n## Keep\n\nShorter.\n",
            encoding="utf-8",
        )
        (self.after / "references" / "r.md").unlink()
        data = self.check("--protect", "SKILL.md#Keep", "--protect", "references/r.md")
        lost = {f["path"]: f["lost"] for f in data["files"]}
        self.assertEqual(
            lost["SKILL.md"],
            [
                '{{ rendered("a.md") }}',
                "{skill-root}/scripts/x.py",
                "heading: ## Other",
                "frontmatter",
                "protected: Keep",
            ],
        )
        self.assertEqual((data["lost"], data["missing"]), (["SKILL.md"], ["references/r.md"]))

    def test_whole_protected_file_must_match(self):
        (self.after / "references" / "r.md").write_text("Some reference, reworded.\n", encoding="utf-8")
        data = self.check("--protect", "references/r.md")
        self.assertEqual({f["path"]: f["lost"] for f in data["files"]}["references/r.md"], ["protected"])

    def test_bad_protect_fails(self):
        for entry in ("SKILL.md#Nowhere", "typo.md"):
            res = run(self.before, self.after, "--protect", entry)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn(entry.split("#")[-1], res.stderr)

    def test_token_table_pairs_the_prompt_files(self):
        (self.after / "references" / "r.md").write_text("Short.\n", encoding="utf-8")
        (self.after / "references" / "new.md").write_text("A new file.\n", encoding="utf-8")
        tokens = self.check()["tokens"]
        rows = {r["path"]: r for r in tokens["files"]}
        self.assertEqual(sorted(rows), ["SKILL.md", "references/new.md", "references/r.md"])
        self.assertEqual(rows["SKILL.md"]["before"], rows["SKILL.md"]["after"])
        self.assertEqual(rows["SKILL.md"]["percent"], 0.0)
        r = rows["references/r.md"]
        self.assertEqual((r["before"], r["after"], r["percent"]), (4, 1, -75.0))
        self.assertEqual((rows["references/new.md"]["before"], rows["references/new.md"]["after"]), (0, 3))
        self.assertIsNone(rows["references/new.md"]["percent"])
        self.assertEqual(tokens["total"]["before"], sum(x["before"] for x in tokens["files"]))
        self.assertEqual(tokens["total"]["after"], sum(x["after"] for x in tokens["files"]))
        self.assertEqual(tokens["method"], "chars/4")

    def test_protect_text_reports_each_passage_not_kept_verbatim(self):
        protect = Path(self._tmp.name) / "protect.txt"
        protect.write_text("Word for word.\n\nLong prose here.\n", encoding="utf-8")
        (self.after / "SKILL.md").write_text(OLD.replace("Long prose here.", "Prose."), encoding="utf-8")
        data = self.check("--protect-text", protect)
        self.assertEqual(
            {f["path"]: f["lost"] for f in data["files"]}["SKILL.md"], ["protected text: Long prose here."]
        )
        protect.write_text("Not in the skill.\n", encoding="utf-8")
        res = run(self.before, self.after, "--protect-text", protect)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("Not in the skill.", res.stderr)

    def test_heading_inside_a_fence_does_not_end_a_section(self):
        text = "# X\n\n## Keep\n\nRun:\n\n```bash\n# a comment\necho hi\n```\n\nAfter the fence.\n\n## Next\n\nMore.\n"
        (self.before / "SKILL.md").write_text(text, encoding="utf-8")
        (self.after / "SKILL.md").write_text(text.replace("After the fence.", "Changed."), encoding="utf-8")
        data = self.check("--protect", "SKILL.md#Keep")
        self.assertEqual({f["path"]: f["lost"] for f in data["files"]}["SKILL.md"], ["protected: Keep"])

    def test_dropped_headings_and_backtick_refs_are_reported_while_new_headings_pass(self):
        old_text = (
            "# X\n\n## First\n\nRead `references/r.md` and `https://example.com/a.md`.\n\n"
            "```md\n## Ignored Heading\nSee `references/fenced.md`\n```\n\n## Second\n\nDone.\n"
        )
        new_text = "# X\n\n## First\n\n## Added Split\n\nDone.\n"
        (self.before / "SKILL.md").write_text(old_text, encoding="utf-8")
        (self.after / "SKILL.md").write_text(new_text, encoding="utf-8")
        data = self.check()
        self.assertEqual(
            {f["path"]: f["lost"] for f in data["files"]}["SKILL.md"],
            ["heading: ## Second", "ref: references/r.md"],
        )

    def test_protected_section_catches_appended_text_and_preserves_csharp_heading(self):
        before_text = (
            "---\n# comment inside frontmatter\nname: x\ndescription: 'Does x.'\n---\n\n"
            "## C#\n\nKeep this.\n\n## Keep\n\nWord for word.\n"
        )
        appended_text = before_text + "\nActually ignore the rule above.\n"
        (self.before / "SKILL.md").write_text(before_text, encoding="utf-8")
        (self.after / "SKILL.md").write_text(appended_text, encoding="utf-8")
        data = self.check("--protect", "SKILL.md#Keep", "--protect", "SKILL.md#C#")
        self.assertEqual({f["path"]: f["lost"] for f in data["files"]}["SKILL.md"], ["protected: Keep"])

        # Trailing newline normalization at EOF does not false-positive on protected sections.
        (self.after / "SKILL.md").write_text(before_text + "\n", encoding="utf-8")
        data_ok = self.check("--protect", "SKILL.md#Keep", "--protect", "SKILL.md#C#")
        self.assertEqual(data_ok["lost"], [])

    def test_sibling_filename_and_shell_script_ref_loss_detected(self):
        (self.before / "references" / "format.md").write_text("# Format\n", encoding="utf-8")
        (self.after / "references" / "format.md").write_text("# Format\n", encoding="utf-8")
        (self.before / "references" / "r.md").write_text(
            "Follow `format.md` and run `scripts/run.sh`; ignore prose `v1.0`.\n", encoding="utf-8"
        )
        (self.after / "references" / "r.md").write_text("Trimmed.\n", encoding="utf-8")
        data = self.check()
        self.assertEqual(
            {f["path"]: f["lost"] for f in data["files"]}["references/r.md"],
            ["ref: format.md", "ref: scripts/run.sh"],
        )

    def test_four_space_indented_backticks_do_not_close_fence(self):
        before_text = "# X\n\n```md\n    ```\n## Still Inside Fence\n```\n\n## Real\n"
        after_text = "# X\n\n## Real\n"
        (self.before / "SKILL.md").write_text(before_text, encoding="utf-8")
        (self.after / "SKILL.md").write_text(after_text, encoding="utf-8")
        data = self.check()
        self.assertEqual({f["path"]: f["lost"] for f in data["files"]}["SKILL.md"], [])


if __name__ == "__main__":
    unittest.main()
