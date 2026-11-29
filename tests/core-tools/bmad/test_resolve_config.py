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

    def test_resolve_sources_and_destinations_cli_modes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            fake_home = Path(temp_dir) / "home"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (fake_home / ".bmad").mkdir(parents=True)

            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")
            (fake_home / ".bmad" / "config.toml").write_text(
                "[core.knowledge_sources.personal-vault]\n"
                'kind = "mcp"\n'
                'tool = "vault-brain"\n'
                'target = "vault=main"\n'
                'scope = ["research"]\n',
                encoding="utf-8",
            )
            (custom / "config.toml").write_text(
                "[core.knowledge_sources.team-wiki]\n"
                'kind = "url"\n'
                'target = "https://wiki.example.com"\n\n'
                "[core.artifact_destinations.team-confluence]\n"
                'kind = "mcp"\n'
                'tool = "atlassian"\n'
                'target = "space=PRODUCT"\n'
                'for = ["prd", "architecture"]\n\n'
                "[core.artifact_destinations.preview-host]\n"
                'kind = "host"\n'
                'tool = "gh"\n'
                'target = "gh-pages"\n'
                'for = ["html-preview"]\n',
                encoding="utf-8",
            )
            (custom / "config.user.toml").write_text(
                '[core.artifact_destinations.team-confluence]\nmode = "auto"\n',
                encoding="utf-8",
            )

            env = os.environ.copy()
            env["HOME"] = str(fake_home)
            env["USERPROFILE"] = str(fake_home)

            # Standalone --resolve-sources with --scope and --legacy-external-sources
            src_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--resolve-sources",
                    "--scope",
                    "research",
                    "--legacy-external-sources",
                    json.dumps(["Legacy MCP rule"]),
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(src_res.returncode, 0, msg=src_res.stderr)
            src_data = json.loads(src_res.stdout)
            self.assertEqual([s["id"] for s in src_data["sources"]], ["personal-vault", "team-wiki"])
            self.assertEqual(len(src_data["combined"]), 3)
            self.assertEqual(src_data["combined"][-1], {"origin": "legacy", "directive": "Legacy MCP rule"})

            # Standalone --resolve-destinations filtered by --for and --format
            dst_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--resolve-destinations",
                    "--for",
                    "prd",
                    "--format",
                    "markdown",
                    "--legacy-external-handoffs",
                    json.dumps(["Legacy upload"]),
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(dst_res.returncode, 0, msg=dst_res.stderr)
            dst_data = json.loads(dst_res.stdout)
            self.assertEqual([d["id"] for d in dst_data["destinations"]], ["team-confluence"])
            self.assertEqual(dst_data["destinations"][0]["mode"], "auto")
            self.assertEqual(len(dst_data["combined"]), 2)

            # Combined single-call invocation with --key + --resolve-sources + --resolve-destinations
            combo_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--key",
                    "core.output_folder",
                    "--resolve-sources",
                    "--scope",
                    "research",
                    "--no-general",
                    "--resolve-destinations",
                    "--for",
                    "html-preview",
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(combo_res.returncode, 0, msg=combo_res.stderr)
            combo = json.loads(combo_res.stdout)
            self.assertEqual(combo["core.output_folder"], "out")
            self.assertEqual([s["id"] for s in combo["knowledge_sources"]["sources"]], ["personal-vault"])
            self.assertEqual([d["id"] for d in combo["artifact_destinations"]["destinations"]], ["preview-host"])

            # Guardrails on dependent flags
            self.assertNotEqual(self._run(root, "--scope", "research").returncode, 0)
            self.assertNotEqual(self._run(root, "--for", "prd").returncode, 0)
            self.assertNotEqual(self._run(root, "--format", "html").returncode, 0)
            self.assertNotEqual(self._run(root, "--mode", "ask").returncode, 0)
            self.assertNotEqual(self._run(root, "--include-disabled").returncode, 0)
            self.assertNotEqual(self._run(root, "--resolve-sources", "--no-general").returncode, 0)
            self.assertNotEqual(self._run(root, "--legacy-external-sources", "").returncode, 0)
            self.assertNotEqual(self._run(root, "--legacy-external-handoffs", "").returncode, 0)
            self.assertNotEqual(
                self._run(
                    root,
                    "--resolve-sources",
                    "--legacy-external-sources",
                    "-",
                    "--resolve-destinations",
                    "--legacy-external-handoffs",
                    "-",
                ).returncode,
                0,
            )
            # Blank filter tag rejects cleanly rather than failing open
            blank_for = self._run(root, "--resolve-destinations", "--for", "")
            self.assertNotEqual(blank_for.returncode, 0)
            self.assertIn("non-empty tag", blank_for.stderr)

            # Non-UTF-8 legacy file exits cleanly with error message (no traceback)
            bad_legacy = Path(temp_dir) / "bad-utf8.json"
            bad_legacy.write_bytes(b"\xff\xfe[]")
            bad_utf8_res = self._run(root, "--resolve-sources", "--legacy-external-sources", str(bad_legacy))
            self.assertNotEqual(bad_utf8_res.returncode, 0)
            self.assertNotIn("Traceback", bad_utf8_res.stderr)

            # Valid file path for --legacy-external-sources works
            good_legacy = Path(temp_dir) / "legacy.json"
            good_legacy.write_text(json.dumps(["From file"]), encoding="utf-8")
            file_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--project-root",
                    str(root),
                    "--resolve-sources",
                    "--legacy-external-sources",
                    str(good_legacy),
                ],
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )
            self.assertEqual(file_res.returncode, 0, msg=file_res.stderr)
            self.assertEqual(
                json.loads(file_res.stdout)["combined"][-1], {"origin": "legacy", "directive": "From file"}
            )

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
