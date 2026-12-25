# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Exercise real temporary output sets without invoking a facilitator or external service."""

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-facilitate/scripts"
sys.path.insert(0, str(SCRIPTS))

import outputs  # noqa: E402

SPEC = """---
template: event
description: Agree how readers handle a change.
outputs:
  - path: contract.md
  - path: schema/event.json
    definition: schema.md
  - path: rollout.md
    when: An existing reader must change.
---
## Facilitation
Ask about existing readers.
"""
PRIMARY = "contract.md"
NATIVE = "schema/event.json"
OPTIONAL = "rollout.md"
CONTENT = b'{"type":"integer"}\n'


class OutputTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.root = self.folder / "run"
        self.tpl = self.folder / "template.md"
        self.tpl.write_text(SPEC)
        (self.folder / "schema.md").write_text("Describe the format.")
        self.base = ["inspect", self.root, "--template", self.tpl]

    def cli(self, *args, fail=False):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = outputs.main([str(x) for x in args])
        result = json.loads(out.getvalue())
        self.assertEqual(code, 1 if fail else 0, result)
        if "work" in result:
            self.work = Path(result["work"])
            self.stage = Path(result["stage"])
            self.selected = result["selected"]
            self.addCleanup(self.discard, self.work)
        return result

    def discard(self, work):
        if work.exists():
            self.cli("discard", work)

    def prepare(self, *args, intent="create", fail=False):
        return self.cli(*self.base, *args, "--prepare", intent, fail=fail)

    def fill(self):
        selected = self.selected
        (self.stage / PRIMARY).write_text(
            f"---\nstatus: final\nartifacts: {json.dumps(selected)}\n---\nKeep duplicate event IDs."
        )
        (self.stage / NATIVE).write_bytes(CONTENT)

    def check(self):
        return self.cli("check", self.work)

    def finish(self, *args, fail=False):
        return self.cli("save", self.work, "--final", self.check()["fingerprint"], *args, fail=fail)

    def test_default_run_under_chosen_parent_validates_managed_drafts_and_finals(self):
        self.tpl.write_text("---\ntemplate: release-note\nversion: 1.2.0\n---\nExplain the change.")
        plan = self.prepare("--slug", "winter-2")
        run = self.root / "release-note-winter-2"
        name = run.name + ".md"
        self.assertEqual(Path(plan["root"]), run.resolve())
        self.assertEqual(plan["selected"], [name])
        path = self.stage / name
        header = {
            "template": "release-note",
            "template_version": "1.2.0",
            "title": "Winter",
            "status": "draft",
            "updated": "2026-12-21",
            "sources": [],
        }

        def write(**changes):
            path.write_text(outputs.progress.frontmatter.dump(header | changes) + "\nUpdated delivery dates.")

        for key, bad in [
            ("template", "other"),
            ("template_version", "0.9"),
            ("title", " "),
            ("status", "approved"),
            ("updated", "2026-02-30"),
            ("sources", "unknown"),
        ]:
            with self.subTest(key=key):
                write(**{key: bad})
                self.assertEqual(self.check()["invalid"], [name])
                self.cli("save", self.work, "--draft", fail=True)
                write(**{"status": "final", key: bad})
                self.finish(fail=True)
                self.assertFalse(self.root.exists())
        write()
        self.cli("save", self.work, "--draft")
        self.assertEqual((run / name).read_bytes(), path.read_bytes())
        write(status="final")
        self.finish()
        self.assertEqual((run / name).read_bytes(), path.read_bytes())
        self.prepare("--slug", "winter-2", fail=True)

    def test_named_outputs_keep_filenames_and_validate_only_managed_markdown(self):
        plan = self.prepare("--slug", "orders", "--include", OPTIONAL, "--add", "verbatim.md")
        self.assertEqual(plan["primary"], PRIMARY)
        self.assertEqual(set(plan["managed"]), {PRIMARY, OPTIONAL})
        self.fill()
        (self.stage / "verbatim.md").write_text("Exact copy.")
        header = "---\ntitle: Orders\ntemplate: event\nstatus: final\nsources: []\nupdated: 2026-12-21\n"
        (self.stage / PRIMARY).write_text(header + "---\nDetails.")
        (self.stage / OPTIONAL).write_text("Change the reader.")
        self.assertEqual(self.check()["invalid"], [PRIMARY, OPTIONAL])
        self.finish(fail=True)
        (self.stage / PRIMARY).write_text(header + f"artifacts: {json.dumps(self.selected)}\n---\nDetails.")
        (self.stage / OPTIONAL).write_text(header + "---\nChange the reader.")
        self.finish()
        run = self.root / "event-orders"
        self.assertEqual((run / NATIVE).read_bytes(), CONTENT)
        self.assertEqual((run / "verbatim.md").read_text(), "Exact copy.")
        self.assertFalse(
            self.cli("inspect", run, "--template", self.tpl, "--managed", "--add", "verbatim.md")["findings"]
        )

    def test_default_path_refuses_unsafe_names_and_conflicting_destinations(self):
        for slug in ("", "../escape", "a/b", "a\\b", "."):
            self.prepare("--slug", slug, fail=True)
        self.prepare("--slug", "sample", "--primary", PRIMARY, fail=True)
        self.prepare("--slug", "sample", "--authoring", fail=True)
        self.cli("inspect", self.root, "--slug", "sample", fail=True)
        self.tpl.write_text("---\ntemplate: ../escape\n---\nBad name.")
        self.prepare("--slug", "sample", fail=True)
        self.tpl.write_text("---\ntemplate: event\noutput: fixed\n---\nFixed destination.")
        self.prepare("--slug", "sample", fail=True)
        self.assertFalse(self.root.exists())

    def test_read_only_validation_does_not_prepare_or_modify_anything(self):
        self.root.mkdir()
        (self.root / PRIMARY).write_text("## Decision\n<!-- open -->")

        def snapshot():
            return {p: p.read_bytes() if p.is_file() else None for p in self.folder.rglob("*")}

        before = snapshot()
        with patch("outputs.tempfile.mkdtemp", side_effect=AssertionError):
            result = self.cli(*self.base, "--include", OPTIONAL)
        self.assertEqual(snapshot(), before)
        self.assertEqual(result["documents"][PRIMARY]["open_markers"], 1)
        self.assertIn(f"{OPTIONAL}: missing", result["findings"])
        self.assertNotIn("work", result)

    def test_native_and_markdown_bytes_reach_only_verified_local_handoff(self):
        plan = self.prepare("--exclude", OPTIONAL)
        self.assertEqual(plan["selected"], [PRIMARY, NATIVE])
        self.assertEqual(plan["definitions"][NATIVE], str((self.folder / "schema.md").resolve()))
        self.assertFalse(self.root.exists())
        self.fill()
        old = self.check()["fingerprint"]
        (self.stage / PRIMARY).write_text(
            "---\nstatus: final\nartifacts: [contract.md, schema/event.json]\n---\nReject duplicate IDs."
        )
        self.cli("save", self.work, "--final", old, fail=True)
        self.assertFalse(self.root.exists())
        self.finish()
        files = self.cli("verify", self.work)["verified"]
        sent = {name: (self.root / name).read_bytes() for name in files}
        self.assertEqual(sent[NATIVE], CONTENT)
        self.assertIn(b"Reject", sent[PRIMARY])
        self.assertNotIn(OPTIONAL, sent)
        (self.root / NATIVE).write_text("{}")
        self.cli("verify", self.work, fail=True)
        self.discard(self.work)
        self.assertFalse(self.work.exists())
        self.assertTrue((self.root / PRIMARY).exists())

    def test_condition_must_be_decided_and_selected_files_must_exist(self):
        plan = self.prepare()
        self.assertEqual(plan["pending"], [OPTIONAL])
        self.fill()
        self.assertIn("unresolved condition", self.finish(fail=True)["error"])
        self.prepare("--include", OPTIONAL)
        self.fill()
        self.assertIn(OPTIONAL, self.finish(fail=True)["error"])
        (self.stage / OPTIONAL).write_text("Check readers before disabling the old format.")
        self.assertEqual(self.finish()["saved"], [PRIMARY, NATIVE, OPTIONAL])

    def test_save_draft_resume_and_finish_with_existing_companion(self):
        self.prepare("--include", OPTIONAL)
        (self.stage / PRIMARY).write_text("---\nstatus: draft\n---\n## Decision\n<!-- open -->")
        (self.stage / NATIVE).write_bytes(CONTENT)
        self.cli("save", self.work, "--draft")
        self.cli("verify", self.work, fail=True)
        self.discard(self.work)
        result = self.prepare("--include", OPTIONAL, intent="resume")
        self.assertEqual(result["read_only"], [NATIVE])
        (self.stage / NATIVE).write_text("{}")
        self.cli("save", self.work, "--draft", fail=True)
        self.discard(self.work)
        self.prepare("--include", OPTIONAL, "--edit", NATIVE, intent="resume")
        self.assertIn("<!-- open -->", (self.stage / PRIMARY).read_text())
        self.assertEqual((self.stage / NATIVE).read_bytes(), CONTENT)
        self.fill()
        (self.stage / OPTIONAL).write_text("Coexist for one release.")
        self.finish()
        self.prepare("--include", OPTIONAL, "--edit", NATIVE, "--edit", OPTIONAL, intent="resume", fail=True)

    def test_create_collisions_and_declined_resume_never_overwrite(self):
        for name in [PRIMARY, NATIVE, OPTIONAL]:
            with self.subTest(name=name):
                path = self.root / name
                path.parent.mkdir(exist_ok=True, parents=True)
                for status in ("final", "draft"):
                    original = f"---\nstatus: {status}\n---\nExisting."
                    path.write_text(original)
                    self.prepare("--include", OPTIONAL, fail=True)
                    self.assertEqual(path.read_text(), original)
                path.unlink()

    def test_update_protects_final_against_draft_and_concurrent_edits(self):
        self.root.mkdir()
        source = self.root / PRIMARY
        source.write_text("---\nstatus: final\n---\nOriginal.")
        self.prepare("--exclude", OPTIONAL, intent="update")
        (self.stage / PRIMARY).write_text("---\nstatus: draft\n---\nChange.")
        self.cli("save", self.work, "--draft", fail=True)
        self.assertIn("Original", source.read_text())
        self.fill()
        source.write_text("Another person's edit.")
        self.finish(fail=True)
        self.assertFalse((self.root / NATIVE).exists())
        self.assertEqual(source.read_text(), "Another person's edit.")

    def test_invalid_native_formats_and_missing_definitions(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        for invalid in (b"{", b"NaN", b"---\nstatus: draft\n---\n{}", b"\xff", b" "):
            with self.subTest(invalid=invalid):
                (self.stage / NATIVE).write_bytes(invalid)
                self.assertIn(NATIVE, self.finish(fail=True)["error"])
        self.fill()
        (self.folder / "schema.md").unlink()
        self.assertIn("definition", self.finish(fail=True)["error"])
        self.assertFalse(self.root.exists())

    def test_unresolved_content_and_mismatched_inventory_block_final_save(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        for content in (
            "# Title",
            "<!-- open: reason -->",
            "<!-- settled out: optional -->",
            "---\nstatus: draft\n---",
            "---\nartifacts: [other.md]\n---",
            "---\ninvalid: [\n---",
        ):
            with self.subTest(content=content):
                (self.stage / PRIMARY).write_text(content + "\n" + ("Other." if content != "# Title" else ""))
                self.finish(fail=True)
                self.assertFalse(self.root.exists())

    def test_native_primary_needs_no_sidecar_and_projection_requires_a_check(self):
        self.cli("inspect", self.root, "--primary", "data.json", "--add", "view.html", "--prepare", "create")
        (self.stage / "data.json").write_bytes(CONTENT)
        (self.stage / "view.html").write_text("<p>Example</p>")
        self.finish(fail=True)
        self.finish("--checked", "view.html")
        self.assertEqual({p.name for p in self.root.iterdir()}, {"view.html", "data.json"})
        self.assertEqual((self.root / "data.json").read_bytes(), CONTENT)

    def test_bad_paths_collisions_and_unknown_choices_fail_before_staging(self):
        for arg in ["../outside", "/etc", "a\\b", "x/./y", "schema", "schema/event.json/more", "CONTRACT.md"]:
            with self.subTest(arg=arg):
                self.prepare("--add", arg, fail=True)
        self.prepare("--exclude", NATIVE, fail=True)
        self.prepare("--include", OPTIONAL, "--exclude", OPTIONAL, fail=True)
        self.assertFalse(self.root.exists())

    def test_symlink_escape_and_destination_created_during_review(self):
        self.prepare("--include", OPTIONAL)
        self.fill()
        (self.stage / OPTIONAL).write_text("Coexist.")
        self.root.mkdir()
        (self.root / OPTIONAL).write_text("Another run.")
        self.finish(fail=True)
        self.assertFalse((self.root / NATIVE).exists())
        try:
            (self.root / "schema").symlink_to(self.folder, target_is_directory=True)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.prepare("--exclude", OPTIONAL, fail=True)

    def test_pipe_from_resolver_and_template_authoring_preserve_example_metadata(self):
        template = "---\ntemplate: author\ncompanions: ['{id}-{slug}-notes.md']\n---\nCreate a template."
        with patch("sys.stdin", io.StringIO(json.dumps({"resolved": {"markdown": template}}))):
            plan = self.cli(
                "inspect",
                self.root,
                "--primary",
                "author-help.md",
                "--template",
                "-",
                "--prepare",
                "create",
                "--authoring",
            )
        self.assertEqual(plan["selected"], ["author-help.md", "author-help-notes.md"])
        self.assertEqual((self.work / "template.md").read_text(), template)
        (self.stage / "author-help.md").write_text(
            "---\ntemplate: help\ndescription: Coach a response.\nstatus: draft\n---\n## Body\n<!-- Write. -->"
        )
        (self.stage / "author-help-notes.md").write_text("Notes.")
        self.finish("--checked", "author-help.md")
        self.assertIn("status: draft", (self.root / "author-help.md").read_text())

    def test_saved_selection_drives_resume_and_existing_companions_stay_read_only(self):
        self.root.mkdir()
        (self.root / PRIMARY).write_text(
            "---\nstatus: draft\nartifacts: [contract.md, schema/event.json, rollout.md]\n---\nOld."
        )
        (self.root / OPTIONAL).write_text("Rollout.")
        (self.root / "schema").mkdir()
        (self.root / NATIVE).write_bytes(CONTENT)
        selected = [PRIMARY, NATIVE, OPTIONAL]
        self.assertEqual(self.cli("inspect", self.root, "--primary", PRIMARY)["selected"], selected)
        self.assertEqual(self.prepare(intent="resume")["selected"], selected)
        (self.stage / PRIMARY).write_text(
            "---\nstatus: final\nartifacts: [contract.md, schema/event.json, rollout.md]\n---\nNew."
        )
        self.finish()
        self.assertEqual((self.root / OPTIONAL).read_text(), "Rollout.")
        self.assertEqual((self.root / NATIVE).read_bytes(), CONTENT)

    def test_named_primary_mismatch_blocks_preparation(self):
        self.prepare("--primary", "different.md", fail=True)
        self.assertFalse(self.root.exists())

    def test_existing_unmarked_work_is_protected_from_draft_save(self):
        self.root.mkdir()
        for name, initial, edited in [("report.json", "{}", "[]"), ("memo.md", "Decision.", "Revision.")]:
            with self.subTest(name=name):
                source = self.root / name
                source.write_text(initial)
                self.cli("inspect", self.root, "--primary", name, "--prepare", "update")
                (self.stage / name).write_text(edited)
                self.cli("save", self.work, "--draft", fail=True)
                self.assertEqual(source.read_text(), initial)
                self.finish()
                self.assertEqual(source.read_text(), edited)

    def outcome(self, goal, *args, status, artifact="none", send=False, hook=False):
        report = self.cli("result", goal, *args)
        self.assertEqual(report["status"], status)
        self.assertEqual(report["artifact_status"], artifact)
        self.assertEqual(report["handoff_ready"], send)
        self.assertEqual(report["hook_ready"], hook)
        return report

    def test_response_and_validation_use_the_requested_scope_without_files(self):
        with patch("outputs.tempfile.mkdtemp", side_effect=AssertionError):
            for goal in ("response", "validate"):
                with self.subTest(goal=goal):
                    self.outcome(goal, "--gap", status="blocked")
                    self.outcome(goal, "--usable", "--gap", status="partial")
                    report = self.outcome(goal, "--usable", status="complete")
                    self.assertNotIn("document", report)
                    self.assertNotIn("companions", report)
                    self.cli("result", goal, "--usable", "--delivery", "pending", fail=True)
        self.assertFalse(self.root.exists())

    def test_collision_or_unavailable_input_cannot_claim_existing_files(self):
        self.root.mkdir()
        existing = self.root / PRIMARY
        existing.write_text("---\nstatus: final\n---\nPrior decision.")
        self.prepare("--exclude", OPTIONAL, fail=True)
        for goal in ("draft", "final"):
            with self.subTest(goal=goal):
                self.outcome(goal, status="blocked")
                report = self.outcome(goal, "--usable", status="partial")
                self.assertNotIn("document", report)
                self.assertNotIn("companions", report)
        self.prepare("--exclude", OPTIONAL, intent="update")
        self.assertIn("Protect", self.cli("save", self.work, "--draft", fail=True)["error"])
        self.cli("result", "final", "--work", self.work, fail=True)
        self.cli("result", "draft", "--work", self.work, "--usable", fail=True)
        self.assertIn("Prior decision.", existing.read_text())

    def test_saved_draft_can_fulfill_a_draft_request_only(self):
        self.prepare("--include", OPTIONAL)
        (self.stage / PRIMARY).write_text("---\nstatus: draft\n---\nTrial: ten seats.\n<!-- open: approval -->")
        self.cli("save", self.work, "--draft")
        args = ("--work", self.work, "--usable")
        report = self.outcome("draft", *args, status="complete", artifact="draft")
        self.assertEqual(Path(report["document"]), (self.root / PRIMARY).resolve())
        self.assertEqual(report["companions"], [])
        self.outcome("draft", *args, "--gap", status="partial", artifact="draft")
        self.outcome("final", *args, status="partial", artifact="draft")
        self.cli("result", "final", *args, "--delivery", "pending", fail=True)
        self.cli("result", "validate", *args, fail=True)
        (self.root / PRIMARY).write_text("Someone corrected the trial.")
        self.cli("result", "draft", *args, fail=True)

    def test_handoff_and_hook_depend_on_the_same_verified_result(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        self.finish()
        args = ("--work", self.work)
        self.cli("result", "draft", *args, fail=True)
        self.outcome("final", *args, status="complete", artifact="final", hook=True)
        pending = (*args, "--delivery", "sent", "--delivery", "pending")
        report = self.outcome("final", *pending, status="partial", artifact="final", send=True)
        self.assertEqual(Path(report["document"]), (self.root / PRIMARY).resolve())
        self.assertEqual(report["companions"], [str((self.root / NATIVE).resolve())])
        self.outcome("final", *pending, "--gap", status="partial", artifact="final")
        self.outcome("final", *pending, "--delivery", "failed", status="partial", artifact="final")
        self.outcome("final", *args, "--delivery", "failed", status="partial", artifact="final")
        self.outcome("final", *args, "--delivery", "sent", "--gap", status="partial", artifact="final")
        self.outcome("final", *args, "--delivery", "sent", status="complete", artifact="final", hook=True)
        for folder in (self.root, self.stage):
            with self.subTest(folder=folder):
                (folder / NATIVE).write_text("{}")
                self.cli("result", "final", *pending, fail=True)
                self.cli("result", "final", *args, fail=True)
                (folder / NATIVE).write_bytes(CONTENT)

    def test_read_only_validation_can_identify_an_unusable_deliverable(self):
        self.root.mkdir()
        source = self.root / PRIMARY
        source.write_text("---\nstatus: draft\n---\nEstimate only.\n<!-- open -->")
        original = source.read_bytes()
        inspection = self.cli(*self.base, "--include", OPTIONAL)
        self.assertIn(f"{OPTIONAL}: missing", inspection["findings"])
        self.outcome("validate", "--usable", status="complete")
        self.outcome("validate", "--usable", "--gap", status="partial")
        self.assertEqual(list(self.root.iterdir()), [source])
        self.assertEqual(source.read_bytes(), original)

    def test_unpublished_template_resumes_its_own_decisions_and_can_pause_again(self):
        draft = "---\ntemplate: practice\ndescription: Practice a reply.\n---\n## Character\nPlay the host.\n"
        source = "template-practice.draft.md"
        flags = ("inspect", self.root, "--primary", source, "--authoring", "--prepare")
        self.cli(*flags, "create")
        for question in ("Decide when to step out of character", "Try a changed fact"):
            with self.subTest(question=question):
                (self.stage / source).write_text(draft + f"<!-- open: {question} -->")
                self.assertEqual(self.check()["documents"][source]["open"], [question])
                self.finish("--checked", source, fail=True)
                self.cli("save", self.work, "--draft")
                self.discard(self.work)
                resumed = self.cli(*flags, "resume")
                self.assertEqual(resumed["documents"][source]["open"], [question])
                self.assertNotIn("total", resumed["documents"][source])
        self.discard(self.work)
        # Publish to a separate library. Its output outline belongs to a future session.
        library = self.folder / "facilitate-templates"
        published = "template-practice.md"
        active = ("inspect", library, "--primary", published, "--authoring", "--prepare")
        self.cli(*active, "create")
        (self.stage / published).write_bytes((self.root / source).read_bytes())
        self.assertIn(".draft.md", self.cli("save", self.work, "--draft", fail=True)["error"])
        self.assertFalse(library.exists())
        (self.stage / published).write_text(draft + "## Output\n```markdown\n## Feedback\n<!-- open -->\n```")
        self.finish(fail=True)
        self.finish("--checked", published)
        self.cli(*active, "resume", fail=True)
        self.assertIn("changed fact", (self.root / source).read_text())
        self.assertNotIn("changed fact", (library / published).read_text())

    def test_authoring_requires_a_named_pause_and_a_resolvable_base(self):
        self.cli("inspect", self.root, "--primary", "data.json", "--authoring", fail=True)
        self.cli("inspect", self.root, "--primary", PRIMARY, "--authoring", "--prepare", "create")
        for bad in (
            "A note.",
            "---\ntemplate: item\n---\nCoach them.",
            "---\ntemplate: item\ndescription: Help\n---\n",
        ):
            with self.subTest(bad=bad):
                (self.stage / PRIMARY).write_text(bad)
                self.assertIn("description", self.finish("--checked", PRIMARY, fail=True)["error"])
        self.cli("inspect", self.root, "--primary", "practice.draft.md", "--authoring", "--prepare", "create")
        (self.stage / "practice.draft.md").write_text("<!-- open -->")
        self.assertIn("Name the next", self.cli("save", self.work, "--draft", fail=True)["error"])
        self.assertFalse(self.root.exists())

    def test_shared_exercise_is_checked_without_becoming_a_deliverable(self):
        self.root.mkdir()
        shared = self.root / "shared.md"
        shared.write_text("Ask about a counterexample.")
        original = shared.stat().st_mtime_ns
        for name in ("first.md", "second.md"):
            self.cli(
                "inspect", self.root, "--primary", name, "--authoring", "--reuse", shared.name, "--prepare", "create"
            )
            self.assertEqual(self.selected, [name])
            (self.stage / name).write_text(
                f"---\ntemplate: {Path(name).stem}\ndescription: Test a claim.\nguidance: shared.md\n---\nFind a claim."
            )
            staged = self.stage / shared.name
            self.assertEqual(staged.read_bytes(), shared.read_bytes())
            fingerprint = self.check()["fingerprint"]
            staged.write_text("A different exercise.")
            self.cli("save", self.work, "--final", fingerprint, "--checked", name, fail=True)
            staged.write_bytes(shared.read_bytes())
            result = self.finish("--checked", name)
            self.assertEqual(result["saved"], [name])
            self.assertEqual(shared.stat().st_mtime_ns, original)
        shared.write_text("A later edit.")
        self.cli("result", "final", "--work", self.work, fail=True)
        for resource in ("missing.md", "FIRST.md", "../escape.md", "shared.md/sub"):
            with self.subTest(resource=resource):
                self.cli("inspect", self.root, "--primary", "first.md", "--authoring", "--reuse", resource, fail=True)

    def test_revise_exercise_in_a_fresh_draft_folder_preserving_the_first_pause(self):
        primary, exercise = "practice.draft.md", "exercises/try.md"
        for folder, question in ((self.root, "Who noticed?"), (self.folder / "revised", "What did they notice?")):
            self.cli("inspect", folder, "--primary", primary, "--authoring", "--add", exercise, "--prepare", "create")
            (self.stage / primary).write_text(
                "---\ntemplate: practice\ndescription: Practice.\n---\n[Try](exercises/try.md)\n<!-- open: Trial -->"
            )
            (self.stage / exercise).write_text(question)
            self.cli("save", self.work, "--draft")
            self.discard(self.work)
            self.cli("inspect", folder, "--primary", primary, "--authoring", "--add", exercise, "--prepare", "resume")
            self.assertEqual((self.stage / exercise).read_text(), question)
            self.assertEqual((self.root / exercise).read_text(), "Who noticed?")
            self.discard(self.work)

    def update_primary(self, text="Revised."):
        self.root.mkdir(exist_ok=True)
        path = self.root / PRIMARY
        if not path.exists():
            path.write_text("Original.")
        self.cli("inspect", self.root, "--primary", PRIMARY, "--prepare", "update")
        (self.stage / PRIMARY).write_text(text)
        return path

    def test_unsupported_hard_links_leave_original_at_destination(self):
        path = self.update_primary()
        before = path.stat()
        with patch("outputs.os.link", side_effect=OSError("Hard links unavailable")):
            error = self.finish(fail=True)["error"]
        self.assertIn("Hard links unavailable", error)
        self.assertEqual(path.read_text(), "Original.")
        self.assertTrue(os.path.samestat(before, path.stat()))
        self.assertFalse((path.parent / ".bmad-save.lock").exists())
        self.cli("verify", self.work, fail=True)

    def test_external_replacement_at_publication_survives(self):
        path = self.update_primary()
        incoming = self.folder / "editor.md"
        incoming.write_text("From the editor.")
        editor = incoming.stat()
        replace = os.replace

        def race(src, dst):
            if path.resolve() in (Path(src), Path(dst)) and incoming.exists():
                replace(incoming, path)
            replace(src, dst)

        with patch("outputs.os.replace", race):
            self.finish(fail=True)
        self.assertTrue(os.path.samestat(editor, path.stat()))
        self.assertEqual(path.read_text(), "From the editor.")
        self.cli("verify", self.work, fail=True)

    def test_editor_recreates_destination_during_update(self):
        path = self.update_primary()
        link = os.link

        def race(src, dst):
            if Path(dst) == path.resolve():
                with path.open("x") as editor:
                    editor.write("Concurrent change.")
            link(src, dst)

        with patch("outputs.os.link", race):
            error = self.finish(fail=True)["error"]
        self.assertEqual(path.read_text(), "Concurrent change.")
        backup = path.parent / ".bmad-save.lock" / "0"
        self.assertIn(str(backup.resolve()), error)
        self.assertEqual(backup.read_text(), "Original.")

    def test_interruption_before_install_restores_displaced_file(self):
        path = self.update_primary()
        original = path.stat()
        replace = os.replace

        def cancel(src, dst):
            replace(src, dst)
            if Path(src) == path.resolve():
                raise KeyboardInterrupt

        with patch("outputs.os.replace", cancel), self.assertRaises(KeyboardInterrupt):
            self.finish()
        self.assertTrue(os.path.samestat(original, path.stat()))
        self.assertEqual(path.read_text(), "Original.")
        self.finish()

    def test_rollback_preserves_editor_replacement_after_inspection(self):
        path = self.update_primary()
        incoming = self.folder / "editor.md"
        incoming.write_text("Concurrent edit.")
        replace = os.replace

        def race(src, dst):
            if Path(dst).suffix == ".rollback":
                replace(incoming, src)
            replace(src, dst)

        with patch("outputs.write_state", side_effect=OSError), patch("outputs.os.replace", race):
            error = self.finish(fail=True)["error"]
        self.assertIn("changed during rollback", error)
        self.assertEqual(path.read_text(), "Concurrent edit.")
        self.assertEqual((path.parent / ".bmad-save.lock" / "0").read_text(), "Original.")

    def test_competing_save_at_publication_cannot_win_too(self):
        path = self.update_primary("First.")
        other, fingerprint = self.work, self.check()["fingerprint"]
        self.update_primary("Second.")
        link = os.link
        results = []

        def race(src, dst):
            if Path(dst) == path.resolve():
                results.append(
                    subprocess.run(
                        [sys.executable, str(SCRIPTS / "outputs.py"), "save", str(other), "--final", fingerprint],
                        capture_output=True,
                        text=True,
                        timeout=10,
                        check=False,
                    )
                )
            link(src, dst)

        with patch("outputs.os.link", race):
            self.finish()
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].returncode, 1, results[0])
        self.assertIn("error", json.loads(results[0].stdout))
        self.assertEqual(path.read_text(), "Second.")
        self.cli("save", other, "--final", fingerprint, fail=True)

    def test_native_draft_change_counts_at_first_final_only(self):
        self.cli("inspect", self.root, "--primary", "data.json", "--prepare", "create")
        (self.stage / "data.json").write_bytes(CONTENT)
        self.cli("save", self.work, "--draft")
        self.cli("save", self.work, "--draft")
        self.outcome("draft", "--work", self.work, "--usable", status="complete", artifact="draft")
        self.assertEqual(self.finish()["changed"], [])
        self.outcome("final", "--work", self.work, status="complete", artifact="final", hook=True)
        self.assertEqual(self.finish()["changed"], [])
        self.outcome("final", "--work", self.work, status="complete", artifact="final", hook=False)

    def test_unchanged_update_can_be_reviewed_without_enabling_hooks(self):
        path = self.update_primary("Original.")
        before = path.stat()
        self.assertEqual(self.finish()["changed"], [])
        self.cli("verify", self.work)
        self.outcome("final", "--work", self.work, status="complete", artifact="final", hook=False)
        self.outcome("final", "--work", self.work, "--gap", status="partial", artifact="final", hook=False)
        self.assertTrue(os.path.samestat(before, path.stat()))
        self.outcome("validate", "--usable", status="complete")

    def test_native_resume_without_receipt_reports_required_action_gap(self):
        self.cli("inspect", self.root, "--primary", "data.json", "--prepare", "create")
        (self.stage / "data.json").write_bytes(CONTENT)
        self.cli("save", self.work, "--draft")
        self.discard(self.work)
        self.cli("inspect", self.root, "--primary", "data.json", "--prepare", "resume")
        self.assertEqual(self.finish()["changed"], [])
        self.outcome("final", "--work", self.work, "--gap", status="partial", artifact="final", hook=False)

    def test_read_only_update(self):
        self.root.mkdir()
        path = self.root / PRIMARY
        path.write_text("Original.")
        path.chmod(0o444)
        self.addCleanup(path.chmod, 0o600)
        self.update_primary()
        self.finish(fail=True)
        self.assertEqual(path.read_text(), "Original.")

    def test_identical_replacement_and_hard_links_are_protected(self):
        path = self.update_primary()
        other = self.folder / "other"
        other.write_bytes(path.read_bytes())
        other.replace(path)
        self.finish(fail=True)
        other.hardlink_to(path)
        self.update_primary()
        self.finish(fail=True)
        self.assertTrue(other.samefile(path))

    def test_second_publish_failure_restores_first_companion(self):
        native = self.root / NATIVE
        native.parent.mkdir(parents=True)
        native.write_text("{}")
        original = native.stat()
        (self.root / PRIMARY).write_text("Original.")
        self.prepare("--include", OPTIONAL, "--edit", NATIVE, intent="update")
        self.fill()
        (self.stage / OPTIONAL).write_text("Rollout.")
        publish = outputs.publish
        calls = []

        def interrupt(path, *args, **kwargs):
            calls.append(path)
            if len(calls) == 2:
                self.assertEqual(native.read_bytes(), CONTENT)
                raise OSError("injected failure")
            return publish(path, *args, **kwargs)

        with patch("outputs.publish", interrupt):
            error = self.finish(fail=True)["error"]
        self.assertEqual(calls, [native.resolve(), (self.root / OPTIONAL).resolve()])
        self.assertIn(NATIVE, error)
        self.assertIn(OPTIONAL, error)
        self.assertEqual(native.read_text(), "{}")
        self.assertTrue(os.path.samestat(original, native.stat()))
        self.assertFalse((self.root / OPTIONAL).exists())
        self.assertEqual((self.root / PRIMARY).read_text(), "Original.")
        self.cli("verify", self.work, fail=True)
        self.cli("result", "final", "--work", self.work, fail=True)
        self.finish()

    @unittest.skipUnless(os.name == "posix", "POSIX owner and mode")
    def test_owner_mismatch_fails_closed_and_normal_mode_survives(self):
        path = self.update_primary()
        path.chmod(0o640)
        self.update_primary()
        before = path.stat()
        with patch("outputs.os.geteuid", return_value=before.st_uid + 1):
            self.finish(fail=True)
        self.assertEqual(path.read_text(), "Original.")
        self.finish()
        after = path.stat()
        self.assertEqual((after.st_uid, after.st_gid, after.st_mode), (before.st_uid, before.st_gid, before.st_mode))

    def test_rollback_does_not_remove_an_intervening_creation(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        native = self.root / NATIVE
        publish = outputs.publish

        def interrupt(path, *args):
            if path.name == PRIMARY:
                replacement = self.folder / "new"
                replacement.write_bytes(CONTENT)
                replacement.replace(native)
                raise OSError("interrupted")
            return publish(path, *args)

        with patch("outputs.publish", interrupt):
            error = self.finish(fail=True)["error"]
        self.assertIn("changed during save", error)
        self.assertEqual(native.read_bytes(), CONTENT)
        self.assertFalse((self.root / PRIMARY).exists())

    def test_competing_create_at_link_rolls_back_new_companion(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        link = os.link

        def compete(src, dst):
            if Path(dst).name == PRIMARY:
                Path(dst).write_text("Other work.", encoding="utf-8")
            link(src, dst)

        with patch("outputs.os.link", compete):
            self.finish(fail=True)
        self.assertEqual((self.root / PRIMARY).read_text(), "Other work.")
        self.assertFalse((self.root / NATIVE).exists())

    def test_resume_keeps_recorded_versions_on_primary_and_editable_companion(self):
        self.tpl.write_text(
            "---\ntemplate: event\nversion: 2.0.0\noutputs: [{path: contract.md}, {path: rollout.md}]\n---\n"
        )
        self.root.mkdir()
        versions = {PRIMARY: "1.0.0", OPTIONAL: "1.1.0"}
        for name, version in versions.items():
            meta = dict(
                template="event",
                template_version=version,
                title="Orders",
                status="draft",
                sources=[],
                updated="2026-12-21",
            )
            if name == PRIMARY:
                meta["artifacts"] = list(versions)
            (self.root / name).write_text(outputs.progress.frontmatter.dump(meta) + "Old.")
        plan = self.prepare("--managed", "--edit", OPTIONAL, intent="resume")
        for name, version in versions.items():
            self.assertEqual(plan["managed"][name]["template_version"], version)
            self.assertEqual(plan["version_drift"][name], {"recorded": version, "current": "2.0.0"})
            (self.stage / name).write_text((self.root / name).read_text().replace("Old.", "Revised."))
        self.cli("save", self.work, "--draft")
        for name in versions:
            self.assertEqual((self.root / name).read_text(), (self.stage / name).read_text())
        path = self.stage / PRIMARY
        path.write_text(path.read_text().replace("1.0.0", "9.0.0"))
        self.cli("save", self.work, "--draft", fail=True)

    def test_primary_update_reports_protected_companion_version_drift(self):
        self.tpl.write_text(
            "---\ntemplate: event\nversion: 2.0.0\noutputs:\n- path: contract.md\n- path: rollout.md\n---\n"
        )
        self.root.mkdir()
        header = (
            "---\ntitle: Orders\ntemplate: event\nstatus: final\nsources: []\nupdated: 2026-12-21\ntemplate_version: "
        )
        primary = header + "1.0.0\nartifacts: [contract.md, rollout.md]\n---\nOriginal."
        (self.root / PRIMARY).write_text(primary)
        companion = self.root / OPTIONAL
        companion.write_text(header + "1.0.0\n---\nKeep this.")
        original = companion.read_bytes()
        self.prepare("--managed", intent="update")
        (self.stage / PRIMARY).write_text(primary.replace("1.0.0", "2.0.0").replace("Original.", "Revised."))
        report = self.check()
        self.assertFalse(report["invalid"])
        self.assertEqual(report["version_drift"], {OPTIONAL: {"recorded": "1.0.0", "current": "2.0.0"}})
        (self.stage / OPTIONAL).write_text(header + "2.0.0\n---\nKeep this.")
        self.assertIn("read-only", self.cli("check", self.work, fail=True)["error"])
        self.cli("save", self.work, "--final", report["fingerprint"], fail=True)
        (self.stage / OPTIONAL).write_bytes(original)
        self.finish()
        self.cli("verify", self.work)
        self.assertEqual(companion.read_bytes(), original)
        self.assertIn("Revised.", (self.root / PRIMARY).read_text())

    def test_existing_layout_validate_and_resume_with_explicit_companions(self):
        self.root.mkdir()
        names = ["website-design-shop.md", "DESIGN.md", "EXPERIENCE.md"]
        for name in names:
            (self.root / name).write_text("---\nstatus: draft\n---\nPrior work.")
        self.tpl.write_text("---\ntemplate: website-design\noutputs:\n- path: DESIGN.md\n---\n")
        self.cli(*self.base, "--primary", names[0], fail=True)
        args = ["inspect", self.root, "--primary", names[0], "--add", names[1], "--add", names[2]]
        with patch("outputs.tempfile.mkdtemp", side_effect=AssertionError):
            report = self.cli(*args)
        self.assertEqual(report["selected"], names)
        self.assertFalse(report["invalid"])
        prepared = self.cli(*args, "--prepare", "resume")
        self.assertEqual(prepared["read_only"], names[1:])
        for name in names:
            self.assertEqual((self.stage / name).read_bytes(), (self.root / name).read_bytes())
        self.assertIn("draft", self.finish(fail=True)["error"])
        self.cli(*args, "--prepare", "resume", "--edit", names[1], "--edit", names[2])
        for name in names:
            (self.stage / name).write_text("---\nstatus: final\n---\nPrior work.")
        self.finish()
        self.assertEqual(list(self.cli("verify", self.work)["verified"]), names)

    def test_legacy_resume_can_finalize_without_rewriting_version(self):
        self.root.mkdir()
        path = self.root / PRIMARY
        draft = "---\nversion: 1.2.0\nstatus: draft\n---\nApproved text."
        path.write_text(draft)
        self.cli("inspect", self.root, "--primary", PRIMARY, "--prepare", "resume")
        self.assertIn("draft", self.finish(fail=True)["error"])
        (self.stage / PRIMARY).write_text(draft.replace("draft", "final"))
        self.finish()
        self.cli("verify", self.work)
        self.assertEqual(path.read_text(), draft.replace("draft", "final"))

    def test_nested_primary_and_companion_agree_on_save_progress_and_resume(self):
        self.tpl.write_text("---\ntemplate: event\noutputs: [{path: docs/index.md}]\ncompanions: [guide.md]\n---\n")
        self.prepare()
        self.assertEqual(self.selected, ["docs/index.md", "docs/guide.md"])
        for name in self.selected:
            (self.stage / name).write_text("Verified.")
        self.finish()
        self.cli("verify", self.work)
        doc = self.root / "docs/index.md"
        report = outputs.progress.progress(doc.read_text(), self.tpl.read_text(), doc)
        self.assertEqual(report["companions"]["present"], ["guide.md"])
        self.assertEqual(self.prepare(intent="update")["read_only"], ["docs/guide.md"])
        self.tpl.write_text(self.tpl.read_text().replace("guide.md", "../outside.md"))
        self.prepare(intent="update", fail=True)

    def test_exact_selection_required_for_managed_save_and_reopening(self):
        pin = {"template_source": "team/event.md", "template_extensions": ["team/rules.md"]}
        data = {"resolved": {"markdown": SPEC}, "pin": pin}
        args = ["inspect", self.root, "--template", "-", "--managed", "--exclude", OPTIONAL]
        with patch("sys.stdin", io.StringIO(json.dumps(data))):
            plan = self.cli(*args, "--prepare", "create")
        fields = plan["managed"][PRIMARY]
        self.assertEqual(fields, {"template": "event", **pin})
        header = dict(
            fields, title="Release", updated="2026-12-24", status="draft", sources=[], artifacts=self.selected
        )
        path = self.stage / PRIMARY
        for key in pin:
            path.write_text(outputs.progress.frontmatter.dump({k: v for k, v in header.items() if k != key}) + "Text.")
            self.cli("save", self.work, "--draft", fail=True)
        path.write_text(outputs.progress.frontmatter.dump(header) + "Text.")
        self.cli("save", self.work, "--draft")
        for intent in ["resume", "update"]:
            with patch("outputs.tempfile.mkdtemp", side_effect=AssertionError):
                self.cli("inspect", self.root, "--primary", PRIMARY, "--prepare", intent, fail=True)
                for other in [{}, dict(pin, template_source="other.md"), dict(pin, template_extensions=[])]:
                    with patch("sys.stdin", io.StringIO(json.dumps(dict(data, pin=other)))):
                        self.cli(*args, "--prepare", intent, fail=True)
            with patch("sys.stdin", io.StringIO(json.dumps(data))):
                self.cli(*args, "--prepare", intent)

        project = self.root.parent
        old = dict(
            header,
            template_source=(project / "team/event.md").as_posix(),
            template_extensions=[(project / "team/rules.md").as_posix()],
        )
        (self.root / PRIMARY).write_text(outputs.progress.frontmatter.dump(old) + "Text.")
        with patch("sys.stdin", io.StringIO(json.dumps(dict(data, pin_root=project.as_posix())))):
            report = self.cli(*args)
        self.assertEqual(report["managed"][PRIMARY]["template_source"], old["template_source"])
        self.assertFalse(any("fix managed frontmatter" in issue for issue in report["findings"]))
        with patch("sys.stdin", io.StringIO(json.dumps(dict(data, pin_root=project.as_posix())))):
            plan = self.cli(*args, "--prepare", "resume")
        for key in pin:
            self.assertEqual(plan["managed"][PRIMARY][key], old[key])
        with patch("sys.stdin", io.StringIO(json.dumps(dict(data, pin_root=self.root.as_posix())))):
            self.cli(*args, "--prepare", "resume", fail=True)

    def test_receipt_unavailable_after_publish_restores_original_and_removes_new_files(self):
        self.root.mkdir()
        primary = self.root / PRIMARY
        primary.write_text("Original.")
        original = primary.stat()
        self.prepare("--exclude", OPTIONAL, intent="update")
        self.fill()

        def unavailable(work, state):
            work.rename(self.folder / "offline")
            raise OSError("workspace unavailable")

        with patch("outputs.write_state", side_effect=unavailable):
            error = self.finish(fail=True)["error"]
        self.assertIn("workspace unavailable", error)
        self.assertEqual(primary.read_text(), "Original.")
        self.assertTrue(os.path.samestat(original, primary.stat()))
        self.assertFalse((self.root / NATIVE).exists())
        self.assertFalse(list(self.root.rglob(".bmad-save.lock")))

    def test_state_failure_rolls_back_new_files(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        with patch("outputs.write_state", side_effect=OSError("full disk")):
            self.finish(fail=True)
        self.assertFalse((self.root / PRIMARY).exists())
        self.assertFalse((self.root / NATIVE).exists())
        self.cli("verify", self.work, fail=True)

    @unittest.skipUnless(os.name == "posix", "POSIX groups")
    def test_different_group_is_preserved_or_update_refused(self):
        path = self.update_primary()
        group = next((gid for gid in os.getgroups() if gid != path.stat().st_gid), None)
        if group is None:
            self.skipTest("No supplementary group")
        os.chown(path, -1, group)
        self.update_primary()
        with patch("outputs.os.chown", side_effect=PermissionError):
            self.finish(fail=True)
        self.assertEqual(path.read_text(), "Original.")
        self.finish()
        self.assertEqual(path.stat().st_gid, group)

    def test_intervening_update_keeps_original_for_recovery(self):
        path = self.update_primary()
        original = path.stat()

        def intervene(*args):
            path.write_text("External edit.")
            raise OSError("state unavailable")

        with patch("outputs.write_state", intervene):
            error = self.finish(fail=True)["error"]
        self.assertEqual(path.read_text(), "External edit.")
        backup = self.root / ".bmad-save.lock" / "0"
        self.assertIn(str(backup.resolve()), error)
        self.assertTrue(os.path.samestat(original, backup.stat()))
        self.assertEqual(backup.read_text(), "Original.")
        self.cli("result", "final", "--work", self.work, fail=True)

    def prepare_pair(self):
        native = self.root / NATIVE
        native.parent.mkdir(parents=True)
        native.write_text("{}")
        (self.root / PRIMARY).write_text("Original.")
        self.prepare("--exclude", OPTIONAL, "--edit", NATIVE, intent="update")
        self.fill()
        return native

    def test_cancel_before_second_publish_restores_first(self):
        native = self.prepare_pair()
        original = native.stat()
        publish = outputs.publish

        def cancel(path, *args):
            if path.name == PRIMARY:
                raise KeyboardInterrupt
            return publish(path, *args)

        with patch("outputs.publish", cancel), self.assertRaises(KeyboardInterrupt):
            self.finish()
        self.assertTrue(os.path.samestat(original, native.stat()))
        self.assertEqual(native.read_text(), "{}")
        self.finish()

    def test_cancel_after_publication_restores_both(self):
        native = self.prepare_pair()
        primary = self.root / PRIMARY
        originals = [p.stat() for p in (native, primary)]
        link = os.link

        def cancel(src, dst, **kwargs):
            link(src, dst, **kwargs)
            if Path(dst).name == PRIMARY and Path(src).suffix == ".new":
                raise SystemExit(7)

        with patch("outputs.os.link", cancel), self.assertRaises(SystemExit) as caught:
            self.finish()
        self.assertEqual(caught.exception.code, 7)
        for path, original in zip((native, primary), originals, strict=True):
            self.assertTrue(os.path.samestat(original, path.stat()))
        self.finish()

    def test_cancel_after_state_replace_keeps_verified_save_retryable(self):
        self.prepare_pair()
        replace = os.replace

        def cancel(src, dst):
            replace(src, dst)
            if Path(dst) == self.work / "state.json":
                raise KeyboardInterrupt

        with patch("outputs.os.replace", cancel), self.assertRaises(KeyboardInterrupt):
            self.finish()
        self.cli("verify", self.work)
        self.outcome("final", "--work", self.work, status="complete", artifact="final", hook=True)
        self.assertEqual(self.finish()["changed"], [])
        self.outcome("final", "--work", self.work, status="complete", artifact="final", hook=False)
        for parent in (self.root, (self.root / NATIVE).parent):
            self.assertFalse((parent / ".bmad-save.lock").exists())

    def test_cleanup_failure_after_link_removes_creation(self):
        self.prepare("--exclude", OPTIONAL)
        self.fill()
        unlink = Path.unlink

        def fail(path, *args, **kwargs):
            if path.suffix == ".new":
                raise OSError("cleanup failed")
            unlink(path, *args, **kwargs)

        with patch.object(Path, "unlink", fail):
            error = self.finish(fail=True)["error"]
        self.assertIn(".bmad-save.lock", error)
        self.assertFalse((self.root / NATIVE).exists())

    def test_identical_replacement_during_save_preserves_intervening_inode_and_backup(self):
        native = self.prepare_pair()
        original = native.stat()
        other = self.folder / "other"
        other.write_bytes(CONTENT)
        intervening = other.stat()
        publish = outputs.publish

        def swap(path, *args):
            if path.name == PRIMARY:
                other.replace(native)
            return publish(path, *args)

        with patch("outputs.publish", swap):
            error = self.finish(fail=True)["error"]
        self.assertTrue(os.path.samestat(intervening, native.stat()))
        backup = native.parent / ".bmad-save.lock" / "0"
        self.assertIn(str(backup.resolve()), error)
        self.assertTrue(os.path.samestat(original, backup.stat()))
        self.assertEqual(backup.read_text(), "{}")
        self.assertEqual((self.root / PRIMARY).read_text(), "Original.")

    def test_identical_replacement_after_save_blocks_handoff(self):
        native = self.prepare_pair()
        self.finish()
        self.cli("verify", self.work)
        other = self.folder / "other"
        other.write_bytes(native.read_bytes())
        other.replace(native)
        self.cli("verify", self.work, fail=True)
        for delivery in ((), ("--delivery", "pending")):
            self.cli("result", "final", "--work", self.work, *delivery, fail=True)

    def test_cancel_with_failed_restore_reports_original_and_continues(self):
        native = self.prepare_pair()
        primary = self.root / PRIMARY
        original = primary.stat()
        link = os.link

        def fail(path, dst, **kwargs):
            if Path(dst).name == PRIMARY and Path(path).suffix != ".new":
                raise PermissionError("restore denied")
            return link(path, dst, **kwargs)

        err = io.StringIO()
        with (
            patch("outputs.write_state", side_effect=KeyboardInterrupt),
            patch("outputs.os.link", fail),
            contextlib.redirect_stderr(err),
            self.assertRaises(KeyboardInterrupt),
        ):
            self.finish()
        backup = self.root / ".bmad-save.lock" / "1"
        self.assertIn(str(backup.resolve()), err.getvalue())
        self.assertTrue(os.path.samestat(original, backup.stat()))
        self.assertEqual(backup.read_text(), "Original.")
        self.assertEqual(native.read_text(), "{}")
        self.cli("verify", self.work, fail=True)

    def test_early_draft_survives_correction_and_cold_resume_with_missing_companion(self):
        self.tpl.write_text("---\ntemplate: event\nversion: 1.0\ncompanions: [guide.md]\n---\n## Facts\n")
        plan = self.prepare("--slug", "desk")
        name = plan["primary"]
        root = Path(plan["root"])
        meta = dict(
            plan["managed"][name],
            title="Pickup",
            updated="2026-12-24",
            status="draft",
            sources=[],
            artifacts=plan["selected"],
        )
        for count in (3, 2):
            content = outputs.progress.frontmatter.dump(meta) + f"## Facts\n{count} of 40\n<!-- open -->"
            (self.stage / name).write_text(content)
            save = self.cli("save", self.work, "--draft")
            self.assertEqual(save["changed"], [name])
            self.assertIn("guide.md: missing", save["findings"])
            result = self.cli("result", "draft", "--work", self.work, "--usable", "--gap")
            self.assertEqual(result["companions"], [])
            self.assertFalse(result["hook_ready"])
            self.assertEqual((root / name).read_text(), content)
        self.discard(self.work)
        self.cli("inspect", root, "--primary", name, "--prepare", "resume")
        self.assertEqual(self.selected, [name, "guide.md"])
        self.assertEqual((self.stage / name).read_text(), content)
        self.assertIn("guide.md: missing", self.finish(fail=True)["error"])
