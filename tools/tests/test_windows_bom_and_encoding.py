"""Behavioral cross-platform tests for UTF-8 BOM inputs and Windows `cp1252` stdout pipes.

Exercises real entry points end-to-end (including git snapshots and subprocesses) so multi-step
read->parse chains and stdout writes are verified by deterministic runtime outcomes rather than
source inspection alone.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[2]
BOM = b"\xef\xbb\xbf"


def _load_module(name: str, rel_path: str):
    path = REPO_ROOT / rel_path
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _run_as_windows_cp1252(script: Path, args: list[str], *, cwd: Path | None = None) -> subprocess.CompletedProcess:
    """Run a script's `__main__` block under a forced `cp1252` stdout pipe and `sys.platform == 'win32'`."""
    runner = (
        "import runpy, sys; "
        "sys.platform = 'win32'; "
        "sys.argv = [sys.argv[1], *sys.argv[2:]]; "
        "runpy.run_path(sys.argv[0], run_name='__main__')"
    )
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    return subprocess.run(
        [sys.executable, "-c", runner, str(script), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
    )


class Utf8BomBehaviorTests(unittest.TestCase):
    def test_bmod_utils_and_stamp_release_parse_bom_prefixed_bmod_toml(self):
        bmod_utils = _load_module("_bom_test_bmod_utils", "skills/core-tools/bmad/scripts/bmod_utils.py")
        stamp_release = _load_module("_bom_test_stamp_release", "skills/core-tools/bmad/scripts/stamp_release.py")
        content = (
            '[bmod]\ncode = "demo"\nversion = "1.0.0"\n'
            'update_source = "github:org/repo/skills/demo"\nskills = ["demo-skill"]\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bmod.toml"
            path.write_bytes(BOM + content.encode("utf-8"))
            parsed = bmod_utils.read_bmod_file(path)
            self.assertIsNotNone(parsed)
            self.assertEqual(parsed.bmod.code, "demo")
            _text, data = stamp_release.read_toml(path, "bmod.toml")
            self.assertEqual(data["bmod"]["version"], "1.0.0")

    def test_check_help_freshness_reads_bom_toml_from_disk_and_git_snapshot(self):
        freshness = _load_module("_bom_test_help_freshness", "tools/check_help_freshness.py")
        content = '[skill]\nbmod = "bmod-demo"\n\n[skill.help]\nphase = "plan"\nwhen = "testing"\n'
        git_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        git_env["GIT_CONFIG_GLOBAL"] = os.devnull
        git_env["GIT_CONFIG_NOSYSTEM"] = "1"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.dict(os.environ, git_env, clear=True):
            repo = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True)
            bmod = repo / "bmod.toml"
            bmod.write_bytes(BOM + content.encode("utf-8"))
            subprocess.run(["git", "add", "bmod.toml"], cwd=repo, check=True)
            subprocess.run(
                [
                    "git",
                    "-c",
                    "core.hooksPath=.git/hooks",
                    "-c",
                    "commit.gpgsign=false",
                    "commit",
                    "-q",
                    "-m",
                    "add bom bmod",
                ],
                cwd=repo,
                check=True,
            )

            disk = freshness._read_toml_snapshot(repo, "bmod.toml", None)
            staged = freshness._read_toml_snapshot(repo, "bmod.toml", ":0")
            head = freshness._read_toml_snapshot(repo, "bmod.toml", "HEAD")
            for label, snapshot in (("disk", disk), ("staged", staged), ("HEAD", head)):
                self.assertIsNotNone(snapshot, f"{label} failed to parse BOM-prefixed bmod.toml")
                self.assertEqual(snapshot["skill"]["help"]["phase"], "plan")

    def test_customize_party_and_founder_scripts_accept_bom_inputs(self):
        list_cust = _load_module(
            "_bom_test_list_cust", "skills/core-tools/bmad-customize/scripts/list_customizable_skills.py"
        )
        resolve_party = _load_module(
            "_bom_test_resolve_party", "skills/core-tools/bmad-party-mode/scripts/resolve_party.py"
        )
        founder_script = REPO_ROOT / "skills/founder/bmad-founder-agent-advisor/scripts/founder_numbers.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cust = root / "customize.toml"
            cust.write_bytes(BOM + b'[workflow]\nmode = "demo"\n')
            self.assertEqual(list_cust.load_customize(cust), {"workflow": {"mode": "demo"}})

            # Exercise resolve_party fallback reading customize.toml directly when resolver is absent.
            party_cfg = resolve_party.load_workflow(root / "no-project", root)
            self.assertEqual(party_cfg, {"mode": "demo"})

            cap = root / "cap-table.json"
            cap_data = {
                "holders": [{"name": "Alice", "shares": 8_000_000}],
                "options_pool": {"unallocated": 1_000_000},
                "safes": [{"name": "Seed", "amount": 500_000, "cap": 5_000_000}],
            }
            cap.write_bytes(BOM + json.dumps(cap_data).encode("utf-8"))
            res = subprocess.run(
                [sys.executable, str(founder_script), "safes", "--cap-table", str(cap)],
                capture_output=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertEqual(json.loads(res.stdout)["safes"][0]["name"], "Seed")

    def test_knowledge_and_roster_parse_bom_prefixed_routing_help_and_roster(self):
        knowledge = _load_module("_bom_test_knowledge", "skills/core-tools/bmad/scripts/knowledge.py")
        roster = _load_module("_bom_test_roster", "skills/core-tools/bmad/scripts/roster.py")
        with tempfile.TemporaryDirectory() as tmp:
            mod_dir = Path(tmp) / "bmod-demo"
            (mod_dir / "help").mkdir(parents=True)
            (mod_dir / "help" / "routing.toml").write_bytes(
                BOM + b'[module]\nrole = "Demo"\nrules = ["Always check BOMs"]\n'
            )
            (mod_dir / "help" / "guide.md").write_bytes(
                BOM + b"---\ntitle: BOM Guide\nwhen: testing BOM\ntags: [bom]\n---\n\n# Guide\n"
            )
            (mod_dir / "roster.toml").write_bytes(
                BOM + b'[[members]]\nid = "a"\nname = "Ada"\ntitle = "Guide"\nskill = "demo-a"\n'
            )

            mod = knowledge.Module(code="demo", folder=mod_dir, table={}, skills=["demo-a"])
            problems: list[dict[str, object]] = []
            routing = knowledge.parse_routing(mod, problems)
            self.assertEqual(problems, [])
            self.assertEqual(routing["rules"], ["Always check BOMs"])

            topics = knowledge.module_topics(mod, problems)
            self.assertEqual(problems, [])
            self.assertEqual([t["topic"] for t in topics], ["guide"])
            guide_meta = knowledge.read_fields((mod_dir / "help" / "guide.md").read_bytes().decode("utf-8-sig"))
            self.assertEqual(guide_meta.get("title"), "BOM Guide")

            roster_problems: list[dict[str, object]] = []
            roster_files: dict[tuple[str, str], dict[str, object]] = {}
            roster.record_file(roster_files, roster_problems, mod)
            self.assertEqual(roster_problems, [])
            self.assertEqual(roster_files[("demo", "roster.toml")]["data"]["members"][0]["name"], "Ada")

    def test_brain_icons_and_setup_bom_edge_cases(self):
        brain = _load_module("brain_bom_test", REPO_ROOT / "skills/core-tools/bmad-brainstorming/scripts/brain.py")
        setup = _load_module("setup_bom_test", REPO_ROOT / "skills/core-tools/bmad/scripts/setup.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_icons = root / "icons-array.json"
            bad_icons.write_bytes(BOM + b"[]\n")
            self.assertEqual(brain._load_icons(bad_icons), ({}, {}))

            good_icons = root / "icons-dict.json"
            good_icons.write_bytes(BOM + b'{"categories": {"core": {"hue": 200}}, "techniques": {"a": "<svg/>"}}\n')
            cats, techs = brain._load_icons(good_icons)
            self.assertEqual(cats["core"]["hue"], 200)
            self.assertEqual(techs["a"], "<svg/>")

            retired_dir = root / "mod"
            retired_dir.mkdir()
            (retired_dir / "retired.toml").write_bytes(BOM + b'removed = ["bmad-old"]\n')
            retired = setup.read_retired_file(retired_dir)
            self.assertEqual(retired.removed, ("bmad-old",))

            version, msg, url = setup.parse_source_record_details(
                "remote/bmod.toml",
                BOM + b'[bmod]\nversion = "7.2.0"\npre_install_message = "Hi"\nchangelog_url = "https://example.com"\n',
            )
            self.assertEqual((version, msg, url), ("7.2.0", "Hi", "https://example.com"))

    def test_atomic_writes_clean_up_temp_file_on_replace_failure(self):
        from unittest.mock import patch

        ideas = _load_module("ideas_cleanup_test", REPO_ROOT / "skills/core-tools/bmad-brainstorming/scripts/ideas.py")
        memlog = _load_module("memlog_cleanup_test", REPO_ROOT / "skills/method/bmad-agent-po/scripts/memlog.py")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("os.replace", side_effect=OSError("simulated replace failure")):
                with self.assertRaises(OSError):
                    ideas.write(root / "ideas.md", {"topic": "test"}, "- idea")
                with self.assertRaises(OSError):
                    memlog.write_atomic(root / "memlog.md", "hello\n")
            self.assertEqual(list(root.iterdir()), [])


class WindowsCp1252StdoutTests(unittest.TestCase):
    def test_scripts_emit_non_ascii_json_under_cp1252_pipe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 1. progress.py with em-dash and curly quotes in headings
            doc = root / "doc.md"
            doc.write_text(
                "# Plan — “Phase 1” Café\n\n## Goals — Overview\n\n<!-- open -->\n", encoding="utf-8", newline="\n"
            )
            res = _run_as_windows_cp1252(
                REPO_ROOT / "skills/core-tools/bmad-facilitate/scripts/progress.py", [str(doc)]
            )
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
            self.assertIn("Goals — Overview", res.stdout.decode("utf-8"))

            # 2. shard_tool.py outline with em-dash heading
            res = _run_as_windows_cp1252(
                REPO_ROOT / "skills/core-tools/bmad-shard-pro/scripts/shard_tool.py", ["outline", str(doc)]
            )
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
            self.assertIn("Goals — Overview", res.stdout.decode("utf-8"))

            # 3. convert_cases.py writing non-ASCII JSON to stdout
            evals = root / "evals.json"
            evals.write_text(
                json.dumps({"evals": [{"id": 1, "prompt": "Explain — “café”", "expected_output": "Clear"}]}),
                encoding="utf-8",
                newline="\n",
            )
            res = _run_as_windows_cp1252(
                REPO_ROOT / "skills/toolsmith/bmad-eval/scripts/convert_cases.py", [str(evals), "--to", "runner"]
            )
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
            self.assertIn("Explain — “café”", res.stdout.decode("utf-8"))

            # 4. script-template.py scaffold
            unicode_file = root / "café — note.txt"
            unicode_file.write_text("ok\n", encoding="utf-8", newline="\n")
            res = _run_as_windows_cp1252(
                REPO_ROOT / "skills/toolsmith/bmad-toolsmith/shapes/script-utility/assets/script-template.py",
                [str(unicode_file)],
            )
            self.assertEqual(res.returncode, 0, res.stderr.decode("utf-8", errors="replace"))
            self.assertIn("café — note.txt", res.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
