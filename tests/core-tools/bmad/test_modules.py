import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_SRC = REPO_ROOT / "skills/core-tools/bmad"
SCRIPTS_SRC = BMAD_SKILL_SRC / "scripts"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = _load_module("bmad_setup_for_modules_tests", SCRIPTS_SRC / "setup.py")
modules = _load_module("bmad_modules_script", SCRIPTS_SRC / "modules.py")


def _write_bmod(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "bmod.toml").write_text(text, encoding="utf-8")


class ModulesScriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def _base_project(self, *, global_core: bool = False):
        project = self.root / "project"
        project_skills = project / ".claude" / "skills"
        global_skills = self.root / "global-skills"
        core_root = global_skills if global_core else project_skills
        bmad_skill = core_root / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, bmad_skill)
        _write_bmod(
            core_root / "bmod-core-tools",
            """
[bmod]
code = "core-tools"
version = "6.13.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
skills = ["bmad"]
""",
        )
        return project, project_skills, global_skills, bmad_skill

    def test_catalog_diffs_installed_vs_available_with_project_and_global_scopes(self):
        project, project_skills, _global_skills, bmad_skill = self._base_project(global_core=False)
        report = modules.catalog_report(project, bmad_skill, roots=(project_skills,))
        self.assertEqual([m["code"] for m in report["installed"]], ["core-tools"])
        avail = {m["code"]: m for m in report["available"]}
        self.assertIn("method", avail)
        self.assertIn("founder", avail)
        self.assertIn("tea", avail)
        self.assertEqual(
            avail["founder"]["install"],
            "npx skills add bmad-code-org/BMAD-METHOD/skills/founder --skill '*'",
        )
        self.assertEqual(avail["founder"]["record_folder"], "bmad-founder-agent-advisor")
        self.assertNotIn("scope_warning", report)

        # Global-only install produces -g commands.
        project_g, _proj_g, global_skills, bmad_skill_g = self._base_project(global_core=True)
        report_g = modules.catalog_report(project_g, bmad_skill_g, roots=(global_skills,))
        avail_g = {m["code"]: m for m in report_g["available"]}
        self.assertEqual(
            avail_g["method"]["install"],
            "npx skills add bmad-code-org/BMAD-METHOD/skills/method --skill '*' -g",
        )
        self.assertEqual(report_g["scopes"]["default_scope"], "global")

    def test_catalog_warns_on_mixed_project_and_global_scopes(self):
        project, project_skills, global_skills, bmad_skill = self._base_project(global_core=False)
        _write_bmod(
            global_skills / "bmod-toolsmith",
            """
[bmod]
code = "toolsmith"
version = "6.13.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith"
skills = ["bmad-toolsmith"]
""",
        )
        _write_bmod(
            global_skills / "bmad-toolsmith",
            '[skill]\nbmod = "bmod-toolsmith"\nsource = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith"\n',
        )
        report = modules.catalog_report(project, bmad_skill, roots=(project_skills, global_skills))
        self.assertTrue(report["scopes"]["mixed"])
        self.assertIn("scope_warning", report)
        self.assertIn("core-tools", report["scopes"]["project"])
        self.assertIn("toolsmith", report["scopes"]["global"])

    def test_remove_dry_run_and_confirm_multi_tool_locks_runtime_and_preserves_custom(self):
        project, project_skills, _global_skills, bmad_skill = self._base_project()
        cursor_skills = project / ".cursor" / "skills"

        # Install toolsmith in both .claude/skills and .cursor/skills.
        for folder in (project_skills, cursor_skills):
            _write_bmod(
                folder / "bmod-toolsmith",
                """
[bmod]
code = "toolsmith"
version = "6.13.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith"
skills = ["bmad-toolsmith", "bmad-eval"]
""",
            )
            _write_bmod(
                folder / "bmad-toolsmith",
                '[skill]\nbmod = "bmod-toolsmith"\nsource = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith"\nscripts = ["scripts/helper.py"]\n',
            )
            (folder / "bmad-toolsmith" / "scripts").mkdir(parents=True, exist_ok=True)
            (folder / "bmad-toolsmith" / "scripts" / "helper.py").write_text("# helper\n", encoding="utf-8")
            _write_bmod(
                folder / "bmad-eval",
                '[skill]\nbmod = "bmod-toolsmith"\nsource = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith"\n',
            )

        # Another module requires bmad-eval -> must produce reverse-dependent warning.
        _write_bmod(
            project_skills / "bmod-dep",
            """
[bmod]
code = "dep"
version = "1.0.0"
update_source = "github:example/dep"
skills = ["dep-skill"]
required_skills = [{ skill = "bmad-eval", source = "github:bmad-code-org/BMAD-METHOD/skills/toolsmith" }]
""",
        )
        _write_bmod(
            project_skills / "dep-skill",
            '[skill]\nbmod = "bmod-dep"\nsource = "github:example/dep"\n',
        )

        setup.setup(project, bmad_skill, roots=(project_skills,))
        custom_override = project / "_bmad" / "custom" / "bmad-toolsmith.toml"
        custom_override.write_text('[workflow]\nnote = "keep me"\n', encoding="utf-8")
        lock_file = project / "skills-lock.json"
        lock_file.write_text(
            json.dumps(
                {
                    "skills": {
                        "bmad": {"source": "bmad-code-org/BMAD-METHOD"},
                        "bmod-toolsmith": {"source": "bmad-code-org/BMAD-METHOD"},
                        "bmad-toolsmith": {"source": "bmad-code-org/BMAD-METHOD"},
                        "bmad-eval": {"source": "bmad-code-org/BMAD-METHOD"},
                    }
                }
            ),
            encoding="utf-8",
        )

        preview, rc = modules.remove_module(project, bmad_skill, "toolsmith", confirm=False, roots=(project_skills,))
        self.assertEqual(rc, 0)
        self.assertEqual(preview["status"], "preview")
        self.assertTrue(preview["dry_run"])
        self.assertEqual(preview["runtime_dir"], "_bmad/toolsmith")
        self.assertIn(".claude/skills/bmad-toolsmith", preview["skill_paths"])
        self.assertIn(".cursor/skills/bmad-toolsmith", preview["skill_paths"])
        self.assertEqual(preview["preserved_custom_files"], ["_bmad/custom/bmad-toolsmith.toml"])
        self.assertEqual(len(preview["reverse_dependents"]), 1)
        self.assertTrue(any("require" in w.lower() for w in preview["warnings"]))
        # Nothing deleted on dry-run.
        self.assertTrue((project_skills / "bmad-toolsmith").exists())
        self.assertTrue((project / "_bmad" / "toolsmith").exists())

        removed, rc = modules.remove_module(project, bmad_skill, "toolsmith", confirm=True, roots=(project_skills,))
        self.assertEqual(rc, 0)
        self.assertEqual(removed["status"], "removed")
        self.assertEqual(removed["removed_runtime_dir"], "_bmad/toolsmith")
        self.assertFalse((project_skills / "bmad-toolsmith").exists())
        self.assertFalse((cursor_skills / "bmad-toolsmith").exists())
        self.assertFalse((project_skills / "bmod-toolsmith").exists())
        self.assertFalse((project / "_bmad" / "toolsmith").exists())
        # _bmad/custom/ override MUST survive untouched.
        self.assertTrue(custom_override.is_file())
        self.assertEqual(custom_override.read_text(encoding="utf-8"), '[workflow]\nnote = "keep me"\n')
        # Lock entries pruned while unrelated entries stay.
        lock_after = json.loads(lock_file.read_text(encoding="utf-8"))
        self.assertEqual(list(lock_after["skills"]), ["bmad"])

    def test_remove_refuses_plugin_managed_and_warns_on_core_tools_and_global(self):
        project, project_skills, global_skills, bmad_skill = self._base_project(global_core=True)
        _write_bmod(
            project_skills / "bmod-plug",
            '[bmod]\ncode = "plug"\nversion = "1.0.0"\nupdate_source = "plugin:acme-hub"\nskills = []\n',
        )

        refused_preview, rc_preview = modules.remove_module(
            project, bmad_skill, "plug", confirm=False, roots=(project_skills, global_skills)
        )
        self.assertEqual(rc_preview, 0)
        self.assertEqual(refused_preview["status"], "refused")
        self.assertEqual(refused_preview["reason"], "plugin-managed")
        self.assertIn("marketplace", refused_preview["instruction"])

        refused_confirm, rc_confirm = modules.remove_module(
            project, bmad_skill, "plug", confirm=True, roots=(project_skills, global_skills)
        )
        self.assertEqual(rc_confirm, 1)
        self.assertEqual(refused_confirm["status"], "refused")
        self.assertTrue((project_skills / "bmod-plug").exists())

        core_preview, rc_core = modules.remove_module(
            project, bmad_skill, "core-tools", confirm=False, roots=(project_skills, global_skills)
        )
        self.assertEqual(rc_core, 0)
        self.assertTrue(core_preview["global"])
        self.assertTrue(any("core-tools" in w for w in core_preview["warnings"]))
        self.assertTrue(any("every project" in w.lower() for w in core_preview["warnings"]))

    def test_catalog_surfaces_module_tour_highlights(self):
        project, project_skills, _global_skills, bmad_skill = self._base_project()
        _write_bmod(
            project_skills / "bmod-core-tools",
            """
[bmod]
code = "core-tools"
version = "6.13.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
skills = ["bmad"]
tour_highlights = ["bmad-customize — tailor any agent or template"]
""",
        )
        report = modules.catalog_report(project, bmad_skill, roots=(project_skills,))
        core = next(m for m in report["installed"] if m["code"] == "core-tools")
        self.assertEqual(core["tour_highlights"], ["bmad-customize — tailor any agent or template"])


if __name__ == "__main__":
    unittest.main()
