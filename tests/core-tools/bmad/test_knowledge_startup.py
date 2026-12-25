"""Test the agent's combined startup and help digest."""

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

import knowledge  # noqa: E402
import startup_check  # noqa: E402


class KnowledgeStartupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.roots = [self.project / name / "skills" for name in (".agents", ".claude")]
        for root in self.roots:
            root.mkdir(parents=True)
        self.args = ["--digest", "--project-root", str(self.project)]
        for root in self.roots:
            self.args.extend(["--root", str(root)])

    def test_opt_in_preserves_digest_and_forwards_roots_once(self):
        with mock.patch.object(startup_check, "run_check", return_value={"action_needed": False}) as check:
            with redirect_stdout(io.StringIO()) as plain:
                self.assertEqual(knowledge.main(self.args), 0)
            check.assert_not_called()
            with redirect_stdout(io.StringIO()) as combined:
                self.assertEqual(knowledge.main([*self.args, "--startup"]), 0)
            check.assert_called_once()
            self.assertEqual(check.call_args.args[0], self.project)
            self.assertEqual(check.call_args.kwargs["roots"], tuple(self.roots))
            first_line, digest = combined.getvalue().split("\n", 1)
            self.assertEqual(json.loads(first_line), {"action_needed": False})
            self.assertEqual(digest, plain.getvalue())
            self.assertIn("--- END DIGEST", digest)

    def test_configured_startup_includes_effective_guidance_without_sources(self):
        custom = self.project / "_bmad" / "custom"
        custom.mkdir(parents=True)
        (custom.parent / "config.toml").write_text("[core]\n", encoding="utf-8")
        (custom / "config.toml").write_text(
            '[core]\ncommunication_language = "Italian"\ndocument_output_language = "French"\n', encoding="utf-8"
        )
        (custom / "config.user.toml").write_text('[core]\ncommunication_language = "German"\n', encoding="utf-8")
        with mock.patch.object(startup_check, "run_check", return_value={"action_needed": False}):
            with redirect_stdout(io.StringIO()) as combined:
                self.assertEqual(knowledge.main([*self.args, "--startup"]), 0)
        report = json.loads(combined.getvalue().splitlines()[0])
        self.assertFalse(report["action_needed"])
        self.assertNotIn("language_offer", report)
        self.assertIn("German", report["language_guidance"])
        self.assertIn("French", report["language_guidance"])
        self.assertNotIn("Italian", str(report))
        self.assertNotIn("config.user.toml", str(report))

    def test_bad_preferences_do_not_hide_startup_or_digest(self):
        custom = self.project / "_bmad" / "custom"
        custom.mkdir(parents=True)
        (custom.parent / "config.toml").write_text("[core]\n", encoding="utf-8")
        (custom / "config.user.toml").write_text("[bad", encoding="utf-8")
        with mock.patch.object(startup_check, "run_check", return_value={"action_needed": True}):
            with redirect_stdout(io.StringIO()) as combined:
                self.assertEqual(knowledge.main([*self.args, "--startup"]), 0)
        first_line, digest = combined.getvalue().split("\n", 1)
        report = json.loads(first_line)
        self.assertTrue(report["action_needed"])
        self.assertIn("language_error", report)
        self.assertNotIn("language_offer", report)
        self.assertIn("--- END DIGEST", digest)

    def test_startup_cannot_modify_other_output_modes(self):
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as error:
            knowledge.main(["--startup", "--search", "help"])
        self.assertEqual(error.exception.code, 2)

    def test_startup_failure_is_not_reported_as_a_successful_digest(self):
        with mock.patch.object(startup_check, "main", return_value=1), redirect_stdout(io.StringIO()) as output:
            self.assertEqual(knowledge.main([*self.args, "--startup"]), 1)
        self.assertEqual(output.getvalue(), "")
