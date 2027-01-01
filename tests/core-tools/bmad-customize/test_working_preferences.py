"""Writes to a personal note never use a team file, a tracked path or the fallback checkout."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest.mock import patch

CORE = Path(__file__).resolve().parents[3] / "skills/core-tools"
WRITER = CORE / "bmad-customize/scripts/working_preferences.py"


class WorkingPreferenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name).resolve() / "project"
        scripts = self.project / "_bmad/scripts"
        scripts.mkdir(parents=True)
        shutil.copy2(CORE / "bmad/scripts/config_utils.py", scripts)
        (scripts.parent / "config.toml").write_text("[core]\n", encoding="utf-8")
        self.custom = scripts.parent / "custom"
        self.custom.mkdir()
        self.file = self.custom / "config.user.toml"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        self.env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.project, env=self.env, check=True, capture_output=True)

    def save(self, previous, value, ok=True, *, saved=True):
        result = subprocess.run(
            [sys.executable, "-B", WRITER, "--project-root", self.project],
            input=json.dumps({"previous": previous, "value": value}),
            cwd=self.project,
            env=self.env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)
        self.assertNotIn("Private", result.stdout + result.stderr)
        if ok:
            outcome = json.loads(result.stdout)
            self.assertEqual(outcome["saved"], saved)
            return outcome
        return result.stderr

    def test_save_replace_and_clear_preserve_other_fields_and_comments(self):
        self.git("init")
        (self.custom / ".gitignore").write_text("*.user.toml\n")
        team = self.custom / "config.toml"
        team.write_text('[core]\nworking_preferences="Shared"\n')
        original = b'# Mine\r\n[core]\r\ncommunication_language = "English" # keep\r\nactive_initiative = "desk"\r\n'
        self.file.write_bytes(original)
        note = 'Private "draft first" \U0001f31e\nAsk before changing scope.'
        self.save(None, note)
        saved = self.file.read_bytes()
        self.assertTrue(saved.startswith(original))
        self.assertEqual(tomllib.loads(saved.decode())["core"]["working_preferences"], note)
        self.save(None, "Private stale edit", ok=False)
        self.assertEqual(self.file.read_bytes(), saved)
        self.save(note, "Private update")
        self.save("Private update", None)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(team.read_text(), '[core]\nworking_preferences="Shared"\n')

    def test_forgetting_keeps_an_inherited_note_and_reports_its_scope(self):
        workspace = self.project.parent / "_bmad"
        (workspace / "custom").mkdir(parents=True)
        (workspace / "config.toml").write_text("[core]\n")
        outer = workspace / "custom/config.user.toml"
        initial = '[core]\nworking_preferences="Private inherited"\n'
        outer.write_text(initial)
        inherited = self.save("Private inherited", None, saved=False)
        self.assertEqual(inherited, {"saved": False, "removed": False, "effective_source": "workspace"})
        self.assertFalse(self.file.exists())
        self.save("Private inherited", "Private local")
        cleared = self.save("Private local", None)
        self.assertEqual(cleared, {"saved": True, "removed": True, "effective_source": "workspace"})
        self.assertEqual(outer.read_text(), initial)
        self.assertNotIn("working_preferences", self.file.read_text())

    def test_ignore_protects_staged_bytes_and_nan_survives(self):
        self.git("init")
        spec = importlib.util.spec_from_file_location("preference_writer", WRITER)
        writer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(writer)
        original_replace = os.replace

        def publish(stage, target):
            self.assertIn("Private", stage.read_text())
            visible = subprocess.check_output(
                ["git", "ls-files", "--others", "--exclude-standard"], cwd=self.project, env=self.env, text=True
            )
            self.assertNotIn(stage.name, visible)
            original_replace(stage, target)

        for pattern in ("*.user.toml", "config.user.toml"):
            (self.custom / ".gitignore").write_text(pattern + "\n")
            self.file.write_text("[other]\nvalues=[nan, {score=nan}]\n")
            with (
                patch.object(sys, "path", sys.path.copy()),
                patch("pathlib.Path.cwd", return_value=self.project),
                patch.object(os, "replace", side_effect=publish) as replace,
            ):
                writer.save(self.project, None, "Private")
                replace.assert_called_once()
            self.assertIn("values=[nan, {score=nan}]", self.file.read_text())

    def test_preserve_markdown_and_windows_newlines(self):
        header = b"\xef\xbb\xbf[core]\r\n# Keep this line\r\n"
        self.file.write_bytes(header)
        note = 'Private "example"\r\n- Path C:\\work\\app\r\n- Show """ literally.'
        self.save(None, note)
        result = self.file.read_bytes()
        self.assertTrue(result.startswith(header))
        self.assertEqual(tomllib.loads(result.decode("utf-8-sig"))["core"]["working_preferences"], note)

    def test_unprotected_and_tracked_paths_fail_without_writing(self):
        self.git("init")
        self.assertIn("ignored", self.save(None, "Private", ok=False))
        self.assertFalse(self.file.exists())
        self.file.write_text("[core]\n")
        self.git("add", "_bmad/custom/config.user.toml")
        (self.custom / ".gitignore").write_text("*.user.toml\n")
        self.assertIn("index", self.save(None, "Private", ok=False))
        self.assertEqual(self.file.read_text(), "[core]\n")

    def test_nongit_install_rejects_invalid_settings_and_linked_file(self):
        self.file.write_text("[core]\ninvalid toml\n")
        self.save(None, "Private", ok=False)
        self.assertEqual(self.file.read_text(), "[core]\ninvalid toml\n")
        self.file.unlink()
        self.save(None, "Private")
        target = self.project / "shared.toml"
        self.file.rename(target)
        try:
            self.file.symlink_to(target)
        except OSError as error:
            self.skipTest(str(error))
        self.save("Private", "Private update", ok=False)
        self.assertEqual(tomllib.loads(target.read_text())["core"]["working_preferences"], "Private")

    def test_concurrent_edit_is_not_overwritten(self):
        spec = importlib.util.spec_from_file_location("preference_writer", WRITER)
        writer = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(writer)
        self.file.write_text("[core]\n")
        edited = writer.edited

        def also_edit(data, value, **kwargs):
            self.file.write_text("[core]\n# newer\n")
            return edited(data, value, **kwargs)

        with patch.object(writer, "edited", also_edit), patch.object(sys, "path", sys.path.copy()):
            with patch("pathlib.Path.cwd", return_value=self.project):
                with self.assertRaisesRegex(SystemExit, "changed"):
                    writer.save(self.project, None, "Private")
        self.assertEqual(self.file.read_text(), "[core]\n# newer\n")
        self.assertEqual(list(self.custom.iterdir()), [self.file])
