"""Regression tests for vendored frontmatter.py copies inside skills."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CANONICAL = ROOT / "skills" / "core-tools" / "bmad" / "scripts" / "frontmatter.py"

VENDORED_PATHS = (
    ROOT / "skills/core-tools/bmad-brainstorming/scripts/frontmatter.py",
    ROOT / "skills/core-tools/bmad-customize/scripts/frontmatter.py",
    ROOT / "skills/core-tools/bmad-deep-recon/scripts/frontmatter.py",
    ROOT / "skills/core-tools/bmad-facilitate/scripts/frontmatter.py",
    ROOT / "skills/core-tools/bmad-shard-pro/scripts/frontmatter.py",
    ROOT / "skills/creative/bmad-creative-agent-director/scripts/frontmatter.py",
    ROOT / "skills/method/bmad-agent-po/scripts/frontmatter.py",
    ROOT / "skills/method/bmod-method/scripts/frontmatter.py",
    ROOT / "skills/toolsmith/bmad-eval/scripts/frontmatter.py",
    ROOT / "skills/toolsmith/bmad-toolsmith/scripts/frontmatter.py",
    ROOT / "skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/frontmatter-template.py",
)


def _lf(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


class VendoredFrontmatterTest(unittest.TestCase):
    def test_all_vendored_copies_match_canonical(self):
        expected = _lf(CANONICAL)
        for copy in VENDORED_PATHS:
            self.assertTrue(copy.is_file(), f"missing vendored copy: {copy}")
            self.assertEqual(_lf(copy), expected, f"stale vendored copy: {copy}")

    def test_scripts_execute_standalone_without_bmad_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            # ideas.py
            ideas_dir = base / "ideas_pkg"
            ideas_dir.mkdir()
            shutil.copy2(ROOT / "skills/core-tools/bmad-brainstorming/scripts/ideas.py", ideas_dir)
            shutil.copy2(CANONICAL, ideas_dir)
            res = subprocess.run(
                [sys.executable, str(ideas_dir / "ideas.py"), "start", "--folder", str(base / "bs"), "--topic", "demo"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # recon_kit.py
            recon_dir = base / "recon_pkg"
            recon_dir.mkdir()
            shutil.copy2(ROOT / "skills/core-tools/bmad-deep-recon/scripts/recon_kit.py", recon_dir)
            shutil.copy2(CANONICAL, recon_dir)
            res = subprocess.run(
                [sys.executable, str(recon_dir / "recon_kit.py"), "ledger", str(base / "rc"), "--field", "topic=x"],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # progress.py
            prog_dir = base / "prog_pkg"
            prog_dir.mkdir()
            shutil.copy2(ROOT / "skills/core-tools/bmad-facilitate/scripts/progress.py", prog_dir)
            shutil.copy2(CANONICAL, prog_dir)
            doc = base / "doc.md"
            doc.write_text("---\ntitle: D\n---\n\n## One\n\nBody.\n", encoding="utf-8")
            res = subprocess.run(
                [sys.executable, str(prog_dir / "progress.py"), str(doc)], capture_output=True, text=True
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # shard_tool.py
            shard_dir = base / "shard_pkg"
            shard_dir.mkdir()
            shutil.copy2(ROOT / "skills/core-tools/bmad-shard-pro/scripts/shard_tool.py", shard_dir)
            shutil.copy2(CANONICAL, shard_dir)
            res = subprocess.run(
                [sys.executable, str(shard_dir / "shard_tool.py"), "outline", str(doc)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # creative_lint.py
            lint_dir = base / "lint_pkg"
            lint_dir.mkdir()
            shutil.copy2(ROOT / "skills/creative/bmad-creative-agent-director/scripts/creative_lint.py", lint_dir)
            shutil.copy2(CANONICAL, lint_dir)
            res = subprocess.run(
                [sys.executable, str(lint_dir / "creative_lint.py"), "metrics", str(doc)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # memlog.py
            mem_dir = base / "mem_pkg"
            mem_dir.mkdir()
            shutil.copy2(ROOT / "skills/method/bmad-agent-po/scripts/memlog.py", mem_dir)
            shutil.copy2(CANONICAL, mem_dir)
            res = subprocess.run(
                [sys.executable, str(mem_dir / "memlog.py"), "init", "--workspace", str(base / "mem_ws")],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # init_skill.py
            tool_skill = base / "bmad-toolsmith"
            (tool_skill / "scripts").mkdir(parents=True)
            shutil.copy2(ROOT / "skills/toolsmith/bmad-toolsmith/scripts/init_skill.py", tool_skill / "scripts")
            shutil.copy2(CANONICAL, tool_skill / "scripts")
            res = subprocess.run(
                [
                    sys.executable,
                    str(tool_skill / "scripts/init_skill.py"),
                    "--name",
                    "bmad-solo",
                    "--dest",
                    str(base / "out_skills"),
                    "--shape",
                    "plain-skill",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # run_triggers.py --help (verifies sibling import without bmad skill beside it)
            eval_dir = base / "eval_pkg"
            eval_dir.mkdir()
            for name in ("run_triggers.py", "eval_common.py", "frontmatter.py"):
                shutil.copy2(ROOT / "skills/toolsmith/bmad-eval/scripts" / name, eval_dir)
            res = subprocess.run(
                [sys.executable, str(eval_dir / "run_triggers.py"), "--help"], capture_output=True, text=True
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # list_customizable_skills.py (has _bmad/custom but NO _bmad/scripts)
            cust_dir = base / "cust_pkg"
            cust_dir.mkdir()
            shutil.copy2(ROOT / "skills/core-tools/bmad-customize/scripts/list_customizable_skills.py", cust_dir)
            shutil.copy2(CANONICAL, cust_dir)
            cust_proj = base / "cust_proj"
            (cust_proj / "_bmad" / "custom").mkdir(parents=True)
            cust_skills = cust_proj / "skills"
            (cust_skills / "demo-skill").mkdir(parents=True)
            (cust_skills / "demo-skill" / "customize.toml").write_text("[workflow]\n", encoding="utf-8")
            (cust_skills / "demo-skill" / "SKILL.md").write_text(
                "---\nname: demo-skill\ndescription: 'Demo. Use when testing.'\n---\nBody.\n",
                encoding="utf-8",
            )
            res = subprocess.run(
                [
                    sys.executable,
                    str(cust_dir / "list_customizable_skills.py"),
                    "--project-root",
                    str(cust_proj),
                    "--skills-root",
                    str(cust_skills),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

            # wake-template.py (has _bmad/custom only, NO _bmad/scripts)
            mem_skill = base / "mem_agent"
            (mem_skill / "scripts").mkdir(parents=True)
            (mem_skill / "references").mkdir()
            (mem_skill / "references" / "first-breath.md").write_text("birth\n", encoding="utf-8")
            shutil.copy2(
                ROOT / "skills/toolsmith/bmad-toolsmith/shapes/memory-agent/assets/wake-template.py",
                mem_skill / "scripts" / "wake.py",
            )
            shutil.copy2(CANONICAL, mem_skill / "scripts")
            res = subprocess.run(
                [sys.executable, str(mem_skill / "scripts" / "wake.py"), str(cust_proj)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("MODE: FIRST_BREATH", res.stdout)

            # spec_lint.py
            spec_dir = base / "spec_pkg"
            spec_dir.mkdir()
            shutil.copy2(ROOT / "skills/method/bmod-method/scripts/spec_lint.py", spec_dir)
            shutil.copy2(CANONICAL, spec_dir)
            res = subprocess.run(
                [sys.executable, str(spec_dir / "spec_lint.py"), str(doc)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
