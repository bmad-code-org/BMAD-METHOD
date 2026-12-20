"""Collection state is reconstructible through the shipped CLI alone."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-distill/scripts"


class CollectionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.inputs = self.root / "inputs"
        self.inputs.mkdir()
        self.state = self.inputs / ".distill" / "topic.json"
        self.context = self.root / "workflow.md"
        self.context.write_bytes(b"settings")
        self.a = self.inputs / "a.txt"
        self.b = self.inputs / "b.txt"
        self.a.write_bytes(b"first")
        self.b.write_bytes(b"second")

    def command(self, *args, fail=None):
        proc = subprocess.run([sys.executable, SCRIPTS / "collection.py", self.state, *args], capture_output=True)
        if fail:
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn(fail, proc.stderr.decode())
            return None
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout)

    def plan(self, *flags):
        inv = self.root / "inv.json"
        inv.unlink(missing_ok=True)
        resume = ["--resume", self.state] if self.state.exists() else []
        subprocess.run(
            [sys.executable, SCRIPTS / "inventory.py", self.inputs, "--save", inv, *resume],
            check=True,
            capture_output=True,
        )
        return self.command("plan", inv, "--context", self.context, *flags)

    def note(self, name, *sources, stage="verified", extra="", fail=None):
        path = self.inputs / name
        target = sources[0].name if len(sources) == 1 and sources[0].is_file() else "a.txt"
        path.write_text(f"- **1.1** Unsettled: [fact]({target}#L1){extra}", encoding="utf-8")
        flag = "--source-note" if len(sources) > 1 else "--source"
        subprocess.run(
            [
                sys.executable,
                SCRIPTS / "set_frontmatter.py",
                path,
                "--title",
                "Note",
                "--description",
                "Summary",
                *[v for s in sources for v in (flag, s)],
            ],
            check=True,
        )
        self.command("record", stage, path, fail=fail)
        return path

    def test_resume_and_protect_edits(self):
        self.plan("--per-file", "--notes-only")
        first = self.note("one.md", self.a, stage="written")
        self.assertTrue(self.command("show")["notes_only"])
        self.assertEqual(self.plan("--per-file", "--notes-only")["queue"][str(self.a)]["stage"], "written")
        self.command("record", "verified", first)
        self.command("finish", fail="missing coverage")
        self.note("two.md", self.b)
        self.assertEqual(len(self.command("finish")["notes"]), 2)
        first.write_bytes(first.read_bytes() + b"manual")
        update = self.plan("--per-file", "--notes-only")
        self.assertEqual(update["protected"], [str(first)])
        self.assertEqual(update["queue"][str(self.b)]["stage"], "verified")
        self.command("record", "verified", first, fail="manual edits")
        self.note("replacement.md", self.a)
        self.assertEqual(len(self.plan("--per-file", "--notes-only")["queue"]), 2)
        self.assertTrue(first.read_bytes().endswith(b"manual"))

    def test_transitive_invalidation_and_additions(self):
        c = self.inputs / "c.txt"
        c.write_bytes(b"third")
        self.plan("--per-file")
        first = self.note("one.md", self.a)
        second = self.note("two.md", self.b)
        third = self.note("three.md", c)
        group = self.note("group.md", first, second)
        self.command("finish", "--final", group, fail="missing coverage")
        final = self.note("final.md", group, third)
        report = self.command("finish", "--final", final)
        self.assertEqual(report["intermediate"], [str(group)])
        self.assertEqual(report["unsettled"], 1)
        self.assertEqual(self.plan("--per-file")["combined"][str(final)]["stage"], "verified")
        extra = self.inputs / "new.txt"
        extra.write_bytes(b"addition")
        refresh = self.plan("--per-file")
        self.assertEqual(refresh["combined"][str(group)]["stage"], "verified")
        self.assertEqual(refresh["combined"][str(final)]["stage"], "pending")
        extra.unlink()
        self.plan("--per-file")
        self.command("record", "verified", final)
        self.a.write_bytes(b"other")
        self.command("finish", "--final", final, fail="source changed")
        refresh = self.plan("--per-file")
        for note in (group, final):
            self.assertEqual(refresh["combined"][str(note)]["stage"], "pending")
        self.assertEqual(refresh["queue"][str(self.a)]["stage"], "pending")
        self.assertEqual(refresh["queue"][str(self.b)]["stage"], "verified")
        self.command("record", "verified", group, fail="unverified")
        self.b.unlink()
        refresh = self.plan("--per-file")
        self.assertEqual(refresh["orphaned"], [str(second)])
        self.assertTrue(second.exists())

    def test_grouping_and_settings_change(self):
        self.assertEqual(list(self.plan()["queue"]), [str(self.inputs)])
        self.note("summary.md", self.inputs)
        self.context.write_bytes(b"new purpose")
        self.assertEqual(self.plan()["queue"][str(self.inputs)]["stage"], "pending")
        self.b.write_bytes(b"b" * 995)
        self.assertEqual(len(self.plan("--threshold", "1")["queue"]), 2)

    def test_wrong_source_and_missing_attachment(self):
        self.plan("--per-file", "--notes-only")
        recording = self.inputs / "call.mp3"
        recording.touch()
        self.note("one.md", self.a, extra=" [recording](call.mp3)")
        note = self.note("two.md", self.b)
        self.command("finish")
        note.write_bytes(note.read_bytes().replace(b"(b.txt#", b"(a.txt#"))
        self.command("record", "verified", note, fail="uncited_point")
        recording.unlink()
        refresh = self.plan("--per-file", "--notes-only")
        self.assertEqual(refresh["queue"][str(self.a)]["stage"], "pending")

    def test_origin_must_match_copy(self):
        inv = self.root / "urls.json"
        first, second = "https://example.org/a", "https://example.org/b"
        subprocess.run(
            [
                sys.executable,
                SCRIPTS / "inventory.py",
                self.a,
                self.b,
                "--origin",
                self.a,
                first,
                "--origin",
                self.b,
                second,
                "--save",
                inv,
            ],
            capture_output=True,
            check=True,
        )
        self.command("plan", inv, "--context", self.context)
        note = self.inputs / "url.md"
        note.write_bytes(
            f"---\ntitle: X\ndescription: Y\ndistilled: 2026-12-19\nsource: {first}\n---\n- **1.1** [fact](a.txt#L1)".encode()
        )
        self.command("record", "verified", note, "--source", self.b, fail="URL does not match")
        self.command("record", "verified", note, "--source", self.a)
        selection = json.loads(inv.read_bytes())
        selection["origins"][str(self.a)] = second
        inv.write_bytes(json.dumps(selection).encode())
        refreshed = self.command("plan", inv, "--context", self.context)
        self.assertEqual(refreshed["queue"][str(self.a)]["stage"], "pending")

    def test_over_budget_requires_smaller_groups(self):
        third = self.inputs / "c.txt"
        third.write_bytes(b"third")
        self.plan("--per-file", "--threshold", "1")
        a, b, c = [self.note(f"{s.stem}.md", s, extra="x" * 500) for s in (self.a, self.b, third)]
        self.note("overview.md", a, b, c, fail="over budget")
        group = self.note("group.md", a, b)
        overview = self.note("overview.md", group, c)
        self.assertEqual(self.command("finish", "--final", overview)["intermediate"], [str(group)])
