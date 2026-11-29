import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts/resolve_config.py"


class ResolveConfigCliTests(unittest.TestCase):
    def test_missing_tomllib_exits_with_actionable_version_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            scripts = Path(temp_dir)
            shutil.copy2(SCRIPT, scripts / SCRIPT.name)
            shutil.copy2(SCRIPT.parent / "config_utils.py", scripts / "config_utils.py")
            (scripts / "tomllib.py").write_text(
                'raise ModuleNotFoundError("No module named tomllib", name="tomllib")\n',
                encoding="utf-8",
            )

            result = subprocess.run(
                [sys.executable, str(scripts / SCRIPT.name), "--help"],
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(result.returncode, 3)
            self.assertEqual(
                result.stderr,
                "error: Python 3.11+ is required (stdlib `tomllib` not found).\n",
            )
            self.assertNotIn("Traceback", result.stderr)

    def test_full_and_repeated_key_output_follow_layer_precedence(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\nname = "base"\nkeep = "yes"\n', encoding="utf-8")
            (root / "_bmad" / "config.user.toml").write_text(
                '[core]\nname = "base-user"\nstray = "ignored"\n', encoding="utf-8"
            )
            (custom / "config.toml").write_text('[core]\nname = "team"\n', encoding="utf-8")
            (custom / "config.user.toml").write_text('[core]\nname = "user"\n', encoding="utf-8")

            full = self._run(root)
            self.assertEqual(full.returncode, 0, msg=full.stderr)
            # _bmad/config.user.toml is old-installer debris, not a layer:
            # its `stray` key never reaches the merge.
            self.assertEqual(json.loads(full.stdout)["core"], {"name": "user", "keep": "yes"})

            keyed = self._run(root, "--key", "core.name", "--key", "missing")
            self.assertEqual(keyed.returncode, 0, msg=keyed.stderr)
            self.assertEqual(json.loads(keyed.stdout), {"core.name": "user"})

    def test_malformed_present_layer_fails(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text("[core]\nvalid = true\n", encoding="utf-8")
            (custom / "config.toml").write_text("[broken\n", encoding="utf-8")

            result = self._run(root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("failed to parse", result.stderr)

    def test_writes_emoji_json_when_stdout_encoding_is_cp1252(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "_bmad").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text(
                '[agents]\nname = "Analyst"\nicon = "📊"\n',
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "cp1252"
            result = subprocess.run(
                [sys.executable, str(SCRIPT), "--project-root", str(root)],
                capture_output=True,
                env=env,
                check=False,
            )

            stderr = result.stderr.decode("utf-8", errors="replace")
            self.assertEqual(result.returncode, 0, msg=stderr)

            output = result.stdout.decode("utf-8")
            self.assertIn("📊", output)
            resolved = json.loads(output)
            self.assertEqual(resolved["agents"]["icon"], "📊")

    def test_write_json_stdout_preserves_stream_error_handler(self):
        spec = importlib.util.spec_from_file_location("resolve_config", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            spec.loader.exec_module(module)
        raw = io.BytesIO()
        stream = io.TextIOWrapper(raw, encoding="ascii", errors="surrogateescape")
        with mock.patch.object(sys, "stdout", stream):
            module.write_json_stdout({"path": "bad\udc80name"})
        stream.flush()
        self.assertEqual(stream.encoding, "utf-8")
        self.assertEqual(stream.errors, "surrogateescape")
        self.assertIn(b"bad\x80name", raw.getvalue())

    def test_resolve_models_and_capabilities_cli_modes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            fake_home = Path(temp_dir) / "home"
            (root / "_bmad" / "custom").mkdir(parents=True)
            (fake_home / ".bmad").mkdir(parents=True)

            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")
            (fake_home / ".bmad" / "config.toml").write_text(
                "[core.models]\n"
                'quick = ["hydrogen high", "local-fast"]\n'
                'deep = "neon orchestrator high | opus 5.5"\n'
                "\n"
                "[core.capabilities]\n"
                "subagents = true\n"
                "inline_visuals = false\n"
                "\n"
                "[core.capabilities.antigravity]\n"
                "inline_visuals = true\n"
                "\n"
                "[core.tooling.preferred]\n"
                'image = "image-generator"\n',
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["HOME"] = str(fake_home)
            env["USERPROFILE"] = str(fake_home)

            models_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--resolve-models",
                    "--harness",
                    "antigravity",
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(models_res.returncode, 0, msg=models_res.stderr)
            models_data = json.loads(models_res.stdout)
            self.assertEqual(
                models_data["tiers"]["deep"],
                [{"model": "neon orchestrator high"}, {"model": "opus 5.5"}],
            )
            self.assertEqual(models_data["tiers"]["standard"], [])

            tier_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--resolve-models",
                    "--tier",
                    "quick",
                    "--harness",
                    "antigravity",
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(tier_res.returncode, 0, msg=tier_res.stderr)
            self.assertEqual(
                json.loads(tier_res.stdout),
                {
                    "harness": "antigravity",
                    "tier": "quick",
                    "models": [{"model": "hydrogen high"}, {"model": "local-fast"}],
                },
            )

            combined_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--key",
                    "core.output_folder",
                    "--resolve-models",
                    "--resolve-capabilities",
                    "--harness",
                    "antigravity",
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(combined_res.returncode, 0, msg=combined_res.stderr)
            combined = json.loads(combined_res.stdout)
            self.assertEqual(combined["core.output_folder"], "out")
            self.assertEqual(
                combined["models"]["tiers"]["deep"],
                [{"model": "neon orchestrator high"}, {"model": "opus 5.5"}],
            )
            self.assertTrue(combined["capabilities"]["capabilities"]["inline_visuals"])
            self.assertEqual(combined["capabilities"]["tooling"]["preferred"]["image"], "image-generator")

            bad_tier = self._run(root, "--tier", "deep")
            self.assertNotEqual(bad_tier.returncode, 0)

    @staticmethod
    def _run(root: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--project-root", str(root), *args],
            text=True,
            capture_output=True,
            check=False,
        )


if __name__ == "__main__":
    unittest.main()
