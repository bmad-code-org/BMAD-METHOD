import importlib.util
import shutil
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_SRC = REPO_ROOT / "skills/core-tools/bmad"
SCRIPTS_SRC = BMAD_SKILL_SRC / "scripts"
CUSTOMIZE_SCRIPT = REPO_ROOT / "skills/core-tools/bmad-customize/scripts/list_customizable_skills.py"
VALIDATE_SKILLS = REPO_ROOT / "tools/validate_skills.py"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


config_utils = _load_module("bmad_config_utils_lifecycle", SCRIPTS_SRC / "config_utils.py")
setup = _load_module("bmad_setup_lifecycle", SCRIPTS_SRC / "setup.py")
migrate_v6 = _load_module("bmad_migrate_v6_lifecycle", SCRIPTS_SRC / "migrate_v6.py")
list_customizable = _load_module("bmad_list_customizable_lifecycle", CUSTOMIZE_SCRIPT)
bmod_utils = _load_module("lifecycle_bmod_utils", SCRIPTS_SRC / "bmod_utils.py")
validate_skills = _load_module("bmad_validate_skills_lifecycle", VALIDATE_SKILLS)


def _write_bmod(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "bmod.toml").write_text(text, encoding="utf-8")


class SetupLifecycleEnhancementTests(unittest.TestCase):
    def test_guidance_is_checked_in_place_on_initial_install_and_update(self):
        local = self.root / "skills"
        record = local / "bmod-demo"
        _write_bmod(record, '[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="file:local"\nguidance="demo.md"\n')
        guide = record / "demo.md"
        for content, broken in ((None, True), ("First version", False), (" ", True), ("Updated", False)):
            if content is not None:
                guide.write_text(content, encoding="utf-8")
            result = setup.discover_installation(local / "bmad", (local,))
            self.assertEqual([m.module for m in result.modules], ["demo"])
            self.assertEqual(any(p["kind"] == "guidance" for p in result.problems), broken)

    def test_guidance_winner_uses_root_order_before_folder_name(self):
        local, shared = self.root / "local", self.root / "shared"
        for path in (local / "z-module", shared / "a-module"):
            _write_bmod(
                path, '[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="file:local"\nguidance="guide.md"\n[skill]\n'
            )
            (path / "SKILL.md").write_text(f"---\nname: {path.name}\ndescription: Demo\n---\n")
        (local / "z-module/guide.md").write_text("Local guide")
        for roots, missing in (((local, shared), False), ((shared, local), True)):
            found = setup.discover_installation(local / "bmad", roots)
            self.assertEqual(any(problem["kind"] == "guidance" for problem in found.problems), missing)
            active = bmod_utils.scan(list(roots)).modules[0]
            self.assertEqual(active.folder.name, found.modules[0].folder)
            self.assertEqual("problem" in bmod_utils.module_guidance(active), missing)

        _write_bmod(
            local / "z-module",
            '[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="file:local"\nguidance="../bad.md"\n',
        )
        result = setup.discover_installation(local / "bmad", (local, shared))
        self.assertEqual(result.modules[0].folder, "z-module")
        self.assertTrue(any(problem["kind"] == "guidance" for problem in result.problems))

    def test_setup_reads_personal_settings_after_taking_the_writer_lock(self):
        project = self.root / "project"
        skills = self.root / "skills"
        skill = skills / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, skill)
        setup.setup(project, skill, roots=(skills,))
        target = config_utils.project_user_config_path(project)
        target.parent.mkdir(parents=True, exist_ok=True)
        record = skills / "bmod-core-tools"
        _write_bmod(
            record,
            '[bmod]\ncode="core-tools"\nversion="1.0.0"\nupdate_source="file:local"\nskills=["bmad"]\n'
            '[[bmod.config_questions]]\nkey="style"\nscope="user"\nprompt="Style?"\ndefault="short"\n',
        )
        for latest in (None, "New"):
            target.write_text('[core]\nworking_preferences="Forgotten"\n')

            @contextmanager
            def edit_before_lock(path, seed, latest=latest):
                self.assertEqual(path, target)
                self.assertIsNone(seed)
                target.write_text("[core]\n" if latest is None else f'[core]\nworking_preferences="{latest}"\n')
                yield

            with patch.object(setup, "config_lock", side_effect=edit_before_lock) as lock:
                setup.setup(project, skill, roots=(skills,), module_answers={("core-tools", "style"): "short"})
                lock.assert_called_once()
            values = config_utils.load_toml(target)
            self.assertEqual(values["core"].get("working_preferences"), latest)
            self.assertEqual(values["modules"]["core-tools"]["style"], "short")

    def test_explicit_release_tree_names_parent_of_skill(self):
        folder = "acme-agent-sentinel"
        self.assertEqual(
            setup.source_file_location(Path.cwd(), "github:acme-corp/acme-skills/skills", folder),
            "https://raw.githubusercontent.com/acme-corp/acme-skills/main/skills/acme-agent-sentinel/bmod.toml",
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "release" / folder / "bmod.toml"
            source.parent.mkdir(parents=True)
            source.write_text('[bmod]\ncode="sentinel"\nversion="2.0.0"\n', encoding="utf-8")
            location = setup.source_file_location(root, "file:release", folder)
            self.assertEqual(Path(location), source.resolve())
            self.assertEqual(setup.read_source_file(location, "file:release"), source.read_bytes())

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def test_sentinel_upgrade_keeps_personal_and_team_layers_over_a_shadowed_copy(self):
        project = self.root / "project"
        local = project / ".agents" / "skills"
        shared = self.root / "shared"
        release = self.root / "release"
        name = "acme-agent-sentinel"
        skill = local / name

        def stage(base, version, style):
            folder = base / name
            _write_bmod(
                folder,
                f'[bmod]\ncode="sentinel"\nversion="{version}"\nupdate_source="file:{release.as_posix()}"\n[skill]\n',
            )
            (folder / "SKILL.md").touch()
            (folder / "customize.toml").write_text(
                f'[agent]\ncommunication_style="{style}"\npersistent_facts=[]\n', encoding="utf-8"
            )

        stage(shared, "0.5.0", "global")
        stage(local, "1.0.0", "original")
        stage(release, "2.0.0", "new")
        custom = project / "_bmad" / "custom"
        custom.mkdir(parents=True)
        team = custom / f"{name}.toml"
        personal = custom / f"{name}.user.toml"
        team.write_text('[agent]\npersistent_facts=["Owner required"]\n', encoding="utf-8")
        personal.write_text('[agent]\ncommunication_style="compact"\n', encoding="utf-8")
        saved = (team.read_bytes(), personal.read_bytes())

        def check(version, state):
            found = setup.discover_installation(local / "bmad", (local, shared))
            self.assertEqual(found.folders[name], skill)
            self.assertTrue(found.duplicates)
            active = next(m for m in found.modules if m.module == "sentinel")
            self.assertEqual(active.parsed.version, version)
            self.assertEqual(setup.module_update_report(project, active)["state"], state)
            agent = config_utils.load_customization_for_roots((project,), skill)["agent"]
            self.assertEqual(agent, {"communication_style": "compact", "persistent_facts": ["Owner required"]})
            self.assertEqual((team.read_bytes(), personal.read_bytes()), saved)

        check("1.0.0", "newer-available")
        shutil.rmtree(skill)
        shutil.copytree(release / name, skill)
        check("2.0.0", "current")

    def test_reserved_custom_files_shared_and_preserved_by_migrate_v6(self):
        self.assertEqual(
            config_utils.RESERVED_CUSTOM_FILES,
            frozenset(
                {
                    "config.toml",
                    "config.user.toml",
                    "rules.toml",
                    "rules.user.toml",
                    "bmad-state.user.toml",
                }
            ),
        )
        self.assertEqual(setup.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)
        self.assertEqual(migrate_v6.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)

        project = self.root / "project"
        skills = project / ".claude" / "skills"
        bmad_skill = skills / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, bmad_skill)
        _write_bmod(
            skills / "bmod-core-tools",
            """
[bmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
skills = ["bmad"]
""",
        )
        setup.setup(project, bmad_skill, roots=(skills,))
        custom = project / "_bmad" / "custom"
        state_file = custom / "bmad-state.user.toml"
        state_file.write_text("first_run_offered = true\n", encoding="utf-8")
        rules_file = custom / "rules.toml"
        rules_file.write_text(
            '[[rules]]\nid = "team"\nmatch = "bmad-*"\n\n[rules.workflow]\npersistent_facts = ["Check docs"]\n',
            encoding="utf-8",
        )
        rules_user_file = custom / "rules.user.toml"
        rules_user_file.write_text(
            '[[rules]]\nid = "personal"\nmatch = "bmad-*"\n\n[rules.workflow]\npersistent_facts = ["Check docs"]\n',
            encoding="utf-8",
        )
        stray_file = custom / "bmad-nonexistent.toml"
        stray_file.write_text('[workflow]\na = "b"\n', encoding="utf-8")

        installation = setup.discover_installation(bmad_skill, (skills,))
        retirement = setup.retirement_report(project, bmad_skill, installation, ())
        unused = migrate_v6.unused_customizations(project, installation, retirement)
        self.assertNotIn("bmad-state.user.toml", unused)
        self.assertNotIn("rules.toml", unused)
        self.assertNotIn("rules.user.toml", unused)
        self.assertIn("bmad-nonexistent.toml", unused)

        cleaned = migrate_v6.clean(project, bmad_skill, roots=(skills,))
        self.assertTrue(state_file.is_file())
        self.assertTrue(rules_file.is_file())
        self.assertTrue(rules_user_file.is_file())
        self.assertFalse(stray_file.exists())
        self.assertEqual(cleaned["removed_customizations"], ["_bmad/custom/bmad-nonexistent.toml"])
        self.assertEqual(list_customizable.RESERVED_CUSTOM_FILES, config_utils.RESERVED_CUSTOM_FILES)

        # Listing customizable skills must never execute project _bmad/scripts/config_utils.py.
        (skills / "sample-custom").mkdir()
        (skills / "sample-custom" / "customize.toml").write_text("[workflow]\n", encoding="utf-8")
        (project / "_bmad" / "scripts" / "config_utils.py").write_text(
            'raise RuntimeError("untrusted project code executed")\n',
            encoding="utf-8",
        )
        scan = list_customizable.scan_skills([skills], project)
        self.assertEqual(scan["errors"], [])
        self.assertEqual([w["name"] for w in scan["workflows"]], ["sample-custom"])

    def test_full_setup_includes_core_answers_and_respects_custom_layers(self):
        project = self.root / "my-app"
        skills = project / ".claude" / "skills"
        bmad_skill = skills / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, bmad_skill)
        _write_bmod(
            skills / "bmod-core-tools",
            """
[bmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
skills = ["bmad"]
""",
        )

        report = setup.setup(project, bmad_skill, roots=(skills,))
        self.assertIn("core", report["answers"])
        core_by_key = {item["key"]: item for item in report["answers"]["core"]}
        self.assertEqual(core_by_key["project_name"]["value"], "my-app")
        self.assertEqual(core_by_key["output_folder"]["value"], "{project-root}/_bmad-output")
        self.assertEqual(core_by_key["output_folder"]["file"], "_bmad/config.toml")

        # Custom layer override surfaces the winning file.
        (project / "_bmad" / "custom" / "config.toml").write_text(
            '[core]\noutput_folder = "../shared-output"\n', encoding="utf-8"
        )
        report2 = setup.setup(project, bmad_skill, roots=(skills,))
        core_by_key2 = {item["key"]: item for item in report2["answers"]["core"]}
        self.assertEqual(core_by_key2["output_folder"]["value"], "../shared-output")
        self.assertEqual(core_by_key2["output_folder"]["file"], "_bmad/custom/config.toml")

        # Module-scoped setup does not inject core answers.
        scoped = setup.setup(project, bmad_skill, module="core-tools", roots=(skills,))
        self.assertNotIn("core", scoped["answers"])

    def test_status_reports_changelog_url_and_mixed_scope_warning(self):
        project = self.root / "project"
        project_skills = project / ".claude" / "skills"
        global_skills = self.root / "global-skills"
        remote = self.root / "remote"
        bmad_skill = project_skills / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, bmad_skill)

        _write_bmod(
            project_skills / "bmod-core-tools",
            f'[bmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "core").as_posix()}"\nskills = ["bmad"]\n',
        )
        _write_bmod(
            remote / "core" / "bmod-core-tools",
            '[bmod]\ncode = "core-tools"\nversion = "1.1.0"\nupdate_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"\nchangelog_url = "https://github.com/bmad-code-org/BMAD-METHOD/releases"\n',
        )
        _write_bmod(
            global_skills / "bmod-ext",
            f'[bmod]\ncode = "ext"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "ext").as_posix()}"\nskills = []\n',
        )
        _write_bmod(
            remote / "ext" / "bmod-ext",
            '[bmod]\ncode = "ext"\nversion = "1.0.0"\nupdate_source = "github:example/ext"\n',
        )

        status = setup.status_report(project, bmad_skill, roots=(project_skills, global_skills))
        self.assertTrue(status["scopes"]["mixed"])
        self.assertIn("scope_warning", status)
        core = next(m for m in status["modules"] if m["module"] == "core-tools")
        self.assertEqual(core["update"]["state"], "newer-available")
        self.assertEqual(
            core["update"]["changelog_url"],
            "https://github.com/bmad-code-org/BMAD-METHOD/releases",
        )
        # Derived github releases URL when no explicit changelog_url is set.
        self.assertEqual(
            setup.module_changelog_url("github:bmad-code-org/BMAD-METHOD/skills/method"),
            "https://github.com/bmad-code-org/BMAD-METHOD/releases",
        )

    def test_validate_skills_catalog_parity(self):
        bmad_dir = str(REPO_ROOT / "skills/core-tools/bmad")
        src_dir = str(REPO_ROOT / "skills")
        self.assertEqual(validate_skills.validate_module_catalog(bmad_dir, src_dir), [])

        # Missing bundled module must fail CATALOG-01.
        fake_src = self.root / "fake-skills"
        fake_bmad = fake_src / "core-tools" / "bmad"
        (fake_bmad / "assets").mkdir(parents=True)
        (fake_bmad / "assets" / "modules.toml").write_text(
            """
[[modules]]
code = "core-tools"
name = "Core Tools"
summary = "Core"
best_for = "Everyone"
source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
record_folder = "bmod-core-tools"
docs_url = "https://docs.bmad-method.org/"
tier = "core"
""",
            encoding="utf-8",
        )
        _write_bmod(
            fake_src / "core-tools" / "bmod-core-tools",
            '[bmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"\n',
        )
        _write_bmod(
            fake_src / "extra" / "bmod-extra",
            '[bmod]\ncode = "extra"\nversion = "1.0.0"\nupdate_source = "github:bmad-code-org/BMAD-METHOD/skills/extra"\n',
        )
        findings = validate_skills.validate_module_catalog(str(fake_bmad), str(fake_src))
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "CATALOG-01")
        self.assertIn("extra", findings[0]["detail"])

        # Duplicate bundled module codes must report both the duplicate and any earlier record mismatch.
        _write_bmod(
            fake_src / "aaa-dup" / "bmod-wrong",
            '[bmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:example/wrong"\n',
        )
        dup_findings = validate_skills.validate_module_catalog(str(fake_bmad), str(fake_src))
        dup_titles = {f["title"] for f in dup_findings}
        self.assertIn("Duplicate Bundled Module Code", dup_titles)
        self.assertIn("Bundled Module Catalog Source Mismatch", dup_titles)
        self.assertIn("Bundled Module Catalog Record Folder Mismatch", dup_titles)

    def test_pycache_and_pyc_never_copied_or_flagged_stale(self):
        project = self.root / "pycache-app"
        skills = project / ".claude" / "skills"
        bmad_skill = skills / "bmad"
        shutil.copytree(BMAD_SKILL_SRC, bmad_skill)
        _write_bmod(
            skills / "bmod-core-tools",
            '[bmod]\ncode = "core-tools"\nversion = "1.0.0"\nupdate_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"\nskills = ["bmad"]\n',
        )
        # Plant __pycache__/*.pyc in the source skill scripts folder
        src_cache = bmad_skill / "scripts" / "__pycache__"
        src_cache.mkdir(exist_ok=True)
        (src_cache / "frontmatter.cpython-311.pyc").write_bytes(b"pyc-bytes")

        setup.setup(project, bmad_skill, roots=(skills,))
        dest_scripts = project / "_bmad" / "scripts"
        self.assertFalse((dest_scripts / "__pycache__").exists())

        # Even if Python later drops a __pycache__ in _bmad/scripts/, tree_state stays current.
        dest_cache = dest_scripts / "__pycache__"
        dest_cache.mkdir()
        (dest_cache / "frontmatter.cpython-311.pyc").write_bytes(b"pyc-bytes")
        self.assertEqual(
            setup.tree_state(dest_scripts, setup.shared_scripts_tree(bmad_skill / "scripts")),
            "current",
        )

    def test_roster_brief_emits_compact_intros_and_groups(self):
        roster = _load_module("bmad_roster_brief_test", SCRIPTS_SRC / "roster.py")
        skills = self.root / "roster-skills"
        shutil.copytree(REPO_ROOT / "skills/method/bmod-method", skills / "bmod-method")
        shutil.copytree(REPO_ROOT / "skills/method/bmad-agent-pm", skills / "bmad-agent-pm")
        full = roster.collect([skills])
        brief = roster.brief_report(full)
        self.assertEqual(len(brief["agents"]), 1)
        john = brief["agents"][0]
        self.assertEqual(john["name"], "John")
        self.assertIn("Product Manager", john["intro"])
        self.assertNotIn("persona", john)
        self.assertEqual(brief["groups"], [{"id": "product-team", "name": "The Product Team", "module": "method"}])


if __name__ == "__main__":
    unittest.main()
