"""Deterministic tests for Story 4 Phase 2: `[bmod.config_defaults]`, `_bmad/custom/rules*.toml`, and unified customization tools."""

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

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SCRIPTS = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts"
CUSTOMIZE_SCRIPT = REPO_ROOT / "skills" / "core-tools" / "bmad-customize" / "scripts" / "list_customizable_skills.py"
CHECK_SKILL_SCRIPT = REPO_ROOT / "skills" / "toolsmith" / "bmad-toolsmith" / "scripts" / "check_skill.py"

if str(BMAD_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(BMAD_SCRIPTS))

import bmod_utils  # noqa: E402
import config_utils  # noqa: E402
import migrate_v6  # noqa: E402
import render_skill  # noqa: E402
import setup as bmad_setup  # noqa: E402
import setup_check  # noqa: E402
import validate_manifests  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


list_customizable_skills = _load_module("list_customizable_skills_phase2", CUSTOMIZE_SCRIPT)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _run(
    script: Path, args: list[str], *, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )


def _isolated_home_env(home_dir: Path) -> dict[str, str]:
    env = dict(os.environ)
    env["HOME"] = str(home_dir)
    env["USERPROFILE"] = str(home_dir)
    return env


_GIT_ENV_STRIP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
    "GIT_SUPER_PREFIX",
)


def _git(cwd: Path, *args: str) -> str:
    env = dict(os.environ)
    for var in _GIT_ENV_STRIP:
        env.pop(var, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {res.stderr or res.stdout}")
    return res.stdout.strip()


class ModuleDefaultsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.empty_home = self.root / "empty-home"
        patcher = mock.patch("pathlib.Path.home", return_value=self.empty_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_bmod_defaults_validation_and_question_collision_rejection(self):
        path = self.root / "bmod-acme" / "bmod.toml"
        _write(
            path,
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[bmod.config_defaults]\ntimeout_seconds = 30\n[bmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        parsed = bmod_utils.read_bmod_file(path)
        self.assertIsNotNone(parsed)
        assert parsed is not None and parsed.bmod is not None
        self.assertEqual(
            parsed.bmod.config_defaults,
            (
                bmod_utils.ConfigDefault("acme", "timeout_seconds", 30),
                bmod_utils.ConfigDefault("acme", "thresholds.max_retries", 2),
            ),
        )

        # Collision with config_questions fails loudly.
        _write(
            path,
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            '[bmod.config_defaults.thresholds]\nmode = "slow"\n',
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            bmod_utils.read_bmod_file(path)

        # Nesting own module code fails loudly.
        _write(
            path,
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[bmod.config_defaults.acme]\nfoo = 1\n",
        )
        with self.assertRaisesRegex(Exception, "must not start with module 'acme'"):
            bmod_utils.read_bmod_file(path)

        # Empty nested tables fail loudly.
        _write(
            path,
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            "[bmod.config_defaults.empty]\n",
        )
        with self.assertRaisesRegex(Exception, "must not be an empty table"):
            bmod_utils.read_bmod_file(path)

    def test_validate_manifests_and_check_skill_config_reads_accept_bmod_defaults(self):
        repo = self.root / "repo"
        src = "github:acme/mods/skills"
        _write(
            repo / "skills" / "bmod-acme" / "bmod.toml",
            f'[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "{src}"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "asked_key"\nprompt = "Asked?"\ndefault = "yes"\n'
            '[bmod.config_defaults]\ndefault_depth = "deep"\n[bmod.config_defaults.limits]\nmax_items = 5\n',
        )
        _write(
            repo / "skills" / "bmod-acme" / "SKILL.md",
            "---\nname: bmod-acme\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup acme.\n",
        )
        _write(repo / "skills" / "bmod-acme" / "help" / "help.md", "# Help\n\nAcme help.\n")
        _write(
            repo / "skills" / "acme-run" / "bmod.toml",
            f'[skill]\nbmod = "bmod-acme"\nsource = "{src}"\n',
        )
        _write(
            repo / "skills" / "acme-run" / "SKILL.md",
            "---\nname: acme-run\ndescription: 'Run. Use when testing.'\n---\n\n"
            'Run `uv run "{project-root}/_bmad/scripts/resolve_config.py" --key modules.acme.asked_key '
            "--key modules.acme.default_depth --key modules.acme.limits`.\n",
        )
        report = validate_manifests.check_repo(repo)
        self.assertEqual(report.problems, ())

        scan_res = _run(CHECK_SKILL_SCRIPT, [str(repo / "skills"), "--outside-bmad"], cwd=repo)
        self.assertEqual(scan_res.returncode, 0, scan_res.stderr or scan_res.stdout)
        scan_data = json.loads(scan_res.stdout)["config_reads"]
        self.assertEqual(scan_data["unasked"], [])
        self.assertEqual(scan_data["unread"], [])
        self.assertEqual(scan_data["records"][0]["defaults"], ["default_depth", "limits.max_items"])

    def test_four_layer_precedence_and_config_defaults_setup_plus_runtime_fallback(self):
        project = self.root / "project"
        skills = project / ".agents" / "skills"
        src = f"file:{(self.root / 'src').as_posix()}"
        _write(
            skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local"\n'
            'skills = ["bmad"]\npre_install_message = ""\npost_install_message = ""\n',
        )
        _write(
            skills / "bmod-core-tools" / "SKILL.md",
            "---\nname: bmod-core-tools\ndescription: 'Core. Use when testing.'\n---\n",
        )
        shutil_files = list(BMAD_SCRIPTS.parent.rglob("*"))
        for src_path in shutil_files:
            if src_path.is_file() and "__pycache__" not in src_path.parts:
                rel = src_path.relative_to(BMAD_SCRIPTS.parent)
                dst = skills / "bmad" / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                dst.write_bytes(src_path.read_bytes())

        _write(
            skills / "bmod-tea" / "bmod.toml",
            f'[bmod]\ncode = "tea"\nversion = "1.0.0"\nupdate_source = {json.dumps(src, ensure_ascii=False)}\n'
            'skills = ["tea-check"]\nrequired_skills = ["bmad"]\n'
            'pre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\na = "shipped"\nb = "shipped"\nc = "shipped"\nd = "shipped"\n'
            '[bmod.config_defaults.nested]\nkeep = true\noverride = "shipped"\n',
        )
        _write(
            skills / "bmod-tea" / "SKILL.md",
            "---\nname: bmod-tea\ndescription: 'Tea. Use when testing.'\n---\n",
        )
        _write(
            skills / "tea-check" / "bmod.toml",
            f'[skill]\nbmod = "bmod-tea"\nsource = {json.dumps(src, ensure_ascii=False)}\n',
        )
        _write(
            skills / "tea-check" / "SKILL.md",
            "---\nname: tea-check\ndescription: 'Check. Use when testing.'\n---\n",
        )
        _write(
            skills / "tea-check" / "workflow.md",
            "A={{ config.modules.tea.a }}|B={{ config.modules.tea.b }}|C={{ config.modules.tea.c }}|D={{ config.modules.tea.d }}\n",
        )

        # Run setup: silently seeds [bmod.config_defaults] into _bmad/config.toml with 0 pending questions.
        setup_res = bmad_setup.setup(project, skills / "bmad", roots=(skills,))
        self.assertEqual(setup_res["pending_questions"], [])
        raw_team_cfg = (project / "_bmad" / "config.toml").read_text(encoding="utf-8")
        self.assertIn("[modules.tea]", raw_team_cfg)
        self.assertEqual(setup_check.owed(skills / "tea-check", project, (skills,)), [])

        # Strip `modules.tea` from _bmad/config.toml and keep only `b`/`c`/`d` overrides across layers so
        # `a` and `nested.keep` prove runtime Priority 4 fallback still supplies new/unseeded defaults.
        minimal_core = raw_team_cfg.split("[modules.tea]")[0].rstrip()
        _write(
            project / "_bmad" / "config.toml",
            minimal_core + '\n\n[modules.tea]\nb = "config"\nc = "config"\nd = "config"\n',
        )
        _write(
            project / "_bmad" / "custom" / "config.toml",
            '[modules.tea]\nc = "custom-team"\nd = "custom-team"\n[modules.tea.nested]\noverride = "team"\n',
        )
        _write(
            project / "_bmad" / "custom" / "config.user.toml",
            '[modules.tea]\nd = "custom-user"\n',
        )

        merged = config_utils.load_central_config(project)
        self.assertEqual(
            merged["modules"]["tea"],
            {
                "a": "shipped",
                "b": "config",
                "c": "custom-team",
                "d": "custom-user",
                "nested": {"keep": True, "override": "team"},
            },
        )

        cli_cfg = _run(BMAD_SCRIPTS / "resolve_config.py", ["--key", "modules.tea"], cwd=project)
        self.assertEqual(cli_cfg.returncode, 0, cli_cfg.stderr)
        self.assertEqual(json.loads(cli_cfg.stdout)["modules.tea"]["a"], "shipped")
        self.assertEqual(json.loads(cli_cfg.stdout)["modules.tea"]["d"], "custom-user")

        rendered_path = render_skill.render(project, skills / "tea-check")
        self.assertEqual(
            rendered_path.read_text(encoding="utf-8").strip(), "A=shipped|B=config|C=custom-team|D=custom-user"
        )


class CrossSkillRulesAndCustomizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.empty_home = self.root / "empty-home"
        patcher = mock.patch("pathlib.Path.home", return_value=self.empty_home)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _stage_skill(self, parent: Path, name: str, customize_toml: str) -> Path:
        skill_dir = parent / name
        _write(skill_dir / "customize.toml", customize_toml)
        _write(
            skill_dir / "SKILL.md",
            f"---\nname: {name}\ndescription: 'Skill {name}. Use when testing.'\n---\n\nBody.\n",
        )
        return skill_dir

    def test_rules_matching_filtering_open_tables_and_five_layer_precedence(self):
        project = self.root / "proj"
        ws = self.root / "ws"
        skills = project / ".agents" / "skills"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "p"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(
            ws / "_bmad" / "config.toml", '[core]\nproject_name = "w"\noutput_folder = "{project-root}/_bmad-output"\n'
        )
        _write(project / "docs" / "team.md", "team standard\n")

        eval_skill = self._stage_skill(
            skills,
            "bmad-eval",
            '[workflow]\npersistent_facts = ["shipped"]\non_complete = ""\nreports_folder = "{skill-path}/.eval-results"\n'
            "[workflow.harnesses]\n",
        )
        agent_skill = self._stage_skill(
            skills,
            "bmad-agent-sample",
            '[agent]\nname = "Sample"\nrole = "base"\npersistent_facts = ["shipped-agent"]\n',
        )

        _write(
            project / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "all-facts"\nmatch = "bmad-*"\n[rules.workflow]\npersistent_facts = ["team-rule", "file:docs/team.md"]\n'
            'nonexistent_field = "silently-ignored"\n'
            '[rules.workflow.harnesses.codex]\ncommand = ["codex", "{prompt}"]\n'
            '[rules.agent]\npersistent_facts = ["agent-team-rule"]\n'
            '[[rules]]\nmatch = ["bmad-eval"]\nsurface = "workflow"\n[rules.workflow]\non_complete = "rule-complete"\n',
        )
        _write(
            project / "_bmad" / "custom" / "bmad-eval.toml",
            '[workflow]\npersistent_facts = ["team-skill"]\non_complete = "skill-complete"\n',
        )
        _write(
            project / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "bmad-eval"\n[rules.workflow]\npersistent_facts = ["user-rule"]\n',
        )
        _write(
            project / "_bmad" / "custom" / "bmad-eval.user.toml",
            '[workflow]\npersistent_facts = ["user-skill"]\n',
        )

        merged_eval = config_utils.load_customization(project, eval_skill)
        self.assertEqual(
            merged_eval["workflow"]["persistent_facts"],
            ["shipped", "team-rule", "file:docs/team.md", "team-skill", "user-rule", "user-skill"],
        )
        self.assertEqual(merged_eval["workflow"]["on_complete"], "skill-complete")
        self.assertEqual(merged_eval["workflow"]["harnesses"], {"codex": {"command": ["codex", "{prompt}"]}})
        self.assertNotIn("nonexistent_field", merged_eval["workflow"])

        merged_agent = config_utils.load_customization(project, agent_skill)
        self.assertEqual(merged_agent["agent"]["persistent_facts"], ["shipped-agent", "agent-team-rule"])
        self.assertNotIn("workflow", merged_agent)

        # Ordered multi-root stacking: ws team rule < ws team skill < repo team rule < repo team skill < ws user < repo user.
        _write(
            ws / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "bmad-eval"\n[rules.workflow]\npersistent_facts = ["ws-team-rule"]\n',
        )
        _write(ws / "_bmad" / "custom" / "bmad-eval.toml", '[workflow]\npersistent_facts = ["ws-team-skill"]\n')
        _write(
            ws / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "bmad-eval"\n[rules.workflow]\npersistent_facts = ["ws-user-rule"]\n',
        )
        _write(ws / "_bmad" / "custom" / "bmad-eval.user.toml", '[workflow]\npersistent_facts = ["ws-user-skill"]\n')

        stacked = config_utils.load_customization_for_roots([ws, project], eval_skill)
        self.assertEqual(
            stacked["workflow"]["persistent_facts"],
            [
                "shipped",
                "ws-team-rule",
                "ws-team-skill",
                "team-rule",
                "file:docs/team.md",
                "team-skill",
                "ws-user-rule",
                "ws-user-skill",
                "user-rule",
                "user-skill",
            ],
        )

    def test_rules_validation_and_rendered_skill_integration(self):
        project = self.root / "proj-render"
        skills = project / ".agents" / "skills"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "pr"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        skill_dir = self._stage_skill(
            skills,
            "bmad-demo",
            '[workflow]\npersistent_facts = ["base"]\n[workflow.harnesses]\n',
        )
        _write(
            skill_dir / "workflow.md",
            "FACTS={{ workflow.persistent_facts | join(',') }}\n",
        )
        _write(
            project / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "bmad-*"\n[rules.workflow]\npersistent_facts = ["shared"]\n',
        )
        _write(
            project / "_bmad" / "custom" / "bmad-demo.toml",
            '[workflow.harnesses.custom]\ncommand = ["echo", "{prompt}"]\n',
        )
        out = render_skill.render(project, skill_dir).read_text(encoding="utf-8")
        self.assertEqual(out.strip(), "FACTS=base,shared")

        # Incompatible field types in a rule skip safely and surface a warning via check_customization.
        _write(
            project / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nmatch = "bmad-*"\n[rules.workflow]\npersistent_facts = "not-a-list"\n',
        )
        merged_after_mismatch = config_utils.load_customization(project, skill_dir)
        self.assertEqual(merged_after_mismatch["workflow"]["persistent_facts"], ["base"])
        mismatch_chk = config_utils.check_customization((project,), skill_dir)
        self.assertTrue(mismatch_chk["ok"])
        self.assertEqual([w["kind"] for w in mismatch_chk["warnings"]], ["rule-type-mismatch"])

    def test_resolve_customization_check_and_reserved_custom_files(self):
        self.assertIn("rules.toml", config_utils.RESERVED_CUSTOM_FILES)
        self.assertIn("rules.user.toml", config_utils.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, bmad_setup.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, migrate_v6.RESERVED_CUSTOM_FILES)
        self.assertEqual(config_utils.RESERVED_CUSTOM_FILES, list_customizable_skills.RESERVED_CUSTOM_FILES)

        project = self.root / "check-proj"
        skills = project / ".agents" / "skills"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "c"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(project / "docs" / "real.md", "ok\n")
        skill_dir = self._stage_skill(
            skills,
            "bmad-sample",
            '[workflow]\npersistent_facts = ["base"]\non_complete = ""\n[workflow.harnesses]\n',
        )
        _write(
            project / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "r1"\nmatch = "bmad-*"\n[rules.workflow]\n'
            'persistent_facts = ["file:docs/real.md", "file:{output_folder}/skip.md", "file:docs/*.md"]\n'
            'other_skill_only = "ignored-with-warning"\n',
        )
        _write(
            project / "_bmad" / "custom" / "bmad-sample.toml",
            '[workflow]\npersistent_facts = ["ok"]\n[workflow.harnesses.local]\ncommand = ["echo"]\n',
        )

        # Warnings only -> exit 0, ok=True.
        ok_res = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stderr)
        ok_data = json.loads(ok_res.stdout)
        self.assertTrue(ok_data["ok"])
        self.assertEqual(ok_data["errors"], [])
        self.assertEqual(len(ok_data["warnings"]), 1)

        # Per-skill typo and broken concrete file: ref -> exit 1 with structured errors.
        _write(
            project / "_bmad" / "custom" / "bmad-sample.toml",
            '[workflow]\non_compelte = "typo"\npersistent_facts = ["file:docs/missing.md"]\n',
        )
        bad_res = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(bad_res.returncode, 1)
        bad_data = json.loads(bad_res.stdout)
        self.assertFalse(bad_data["ok"])
        kinds = {err["kind"] for err in bad_data["errors"]}
        self.assertEqual(kinds, {"unknown-key", "missing-file-ref"})

        # migrate_v6.unused_customizations never flags rules.toml / rules.user.toml as unused.
        _write(
            project / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "*"\n[rules.workflow]\npersistent_facts = ["u"]\n',
        )
        fake_bmad_skill = skills / "bmad"
        _write(fake_bmad_skill / "SKILL.md", "---\nname: bmad\ndescription: 'BMad. Use when testing.'\n---\n")
        _write(
            skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local"\n'
            'skills = ["bmad", "bmad-sample"]\npre_install_message = ""\npost_install_message = ""\n',
        )
        _write(
            skills / "bmod-core-tools" / "SKILL.md",
            "---\nname: bmod-core-tools\ndescription: 'Core. Use when testing.'\n---\n",
        )
        _write(skill_dir / "bmod.toml", '[skill]\nbmod = "bmod-core-tools"\nsource = "plugin:local"\n')
        _write(fake_bmad_skill / "bmod.toml", '[skill]\nbmod = "bmod-core-tools"\nsource = "plugin:local"\n')
        installation = bmad_setup.discover_installation(fake_bmad_skill, (skills,))
        retirement = bmad_setup.retirement_report(project, fake_bmad_skill, installation, ())
        self.assertEqual(migrate_v6.unused_customizations(project, installation, retirement), [])

    def test_list_customizable_skills_surfaces_central_config_rules_and_modules(self):
        project = self.root / "cust-list"
        skills = project / ".agents" / "skills"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "c"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(project / "_bmad" / "custom" / "config.toml", '[core]\noutput_folder = "out"\n')
        _write(
            project / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nmatch = "*"\n[rules.workflow]\npersistent_facts = ["x"]\n',
        )
        _write(
            skills / "bmod-demo" / "bmod.toml",
            '[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["demo-flow"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "workspace_dir"\nprompt = "Where?"\ndefault = "ws"\n'
            '[bmod.config_defaults]\ndefault_depth = "standard"\n',
        )
        self._stage_skill(skills, "demo-flow", "[workflow]\npersistent_facts = []\n")

        res = _run(CUSTOMIZE_SCRIPT, ["--project-root", str(project), "--skills-root", str(skills)], cwd=project)
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["central_config"]["has_setup_config"])
        self.assertTrue(data["central_config"]["has_team_override"])
        self.assertFalse(data["central_config"]["has_user_override"])
        self.assertEqual(data["central_config"]["setup_owned_files"], ["_bmad/config.toml"])
        self.assertFalse(data["rules"]["has_team_rules"])
        self.assertTrue(data["rules"]["has_user_rules"])
        self.assertEqual(len(data["modules"]), 1)
        self.assertEqual(data["modules"][0]["code"], "demo")
        self.assertEqual(data["modules"][0]["defaults"], {"default_depth": "standard"})
        self.assertEqual(data["modules"][0]["question_keys"], ["workspace_dir"])

    def test_empty_library_and_review_defaults_still_validate_items(self):
        for name, key, invalid in (
            ("bmad-review", "lenses", '["prose"]'),
            ("bmad-review", "lenses", '[{code="prose", instruction=""}, {code="other", instruction=false}]'),
            ("bmad-review", "lenses", '[{code=" ", instruction="Check spelling"}]'),
            ("bmad-review", "lens_folders", "[5]"),
            ("bmad-artifact", "preset_folders", '["shared", false]'),
            ("bmad-facilitate", "doc_standards", "[7]"),
        ):
            with self.subTest(skill=name, key=key, invalid=invalid), tempfile.TemporaryDirectory(dir=self.root) as tmp:
                skill = REPO_ROOT / "skills" / "core-tools" / name
                project = Path(tmp)
                custom = project / "_bmad" / "custom"
                _write(
                    custom / "rules.toml",
                    f'[[rules]]\nid = "shared"\nmatch = "{name}"\n[rules.workflow]\n{key} = {invalid}\n',
                )
                check = config_utils.check_customization((project,), skill)
                self.assertEqual([w["kind"] for w in check["warnings"]], ["rule-type-mismatch"])
                if key != "doc_standards":
                    args = ["--skill", str(skill), "--project-root", str(project), "--with-guidance", "--key"]
                    lookup = _run(BMAD_SCRIPTS / "resolve_customization.py", [*args, f"workflow.{key}"], cwd=project)
                    self.assertNotEqual(lookup.returncode, 0)
                    self.assertIn(f"workflow.{key}", lookup.stderr)
                    self.assertEqual(lookup.stdout, "")
                    ordinary = _run(
                        BMAD_SCRIPTS / "resolve_customization.py", [*args, "workflow.output_preferences"], cwd=project
                    )
                    self.assertEqual(ordinary.returncode, 0, ordinary.stderr)
                    self.assertIn("workflow.output_preferences", json.loads(ordinary.stdout))
                else:
                    self.assertEqual(config_utils.load_customization(project, skill)["workflow"][key], [])
                _write(custom / f"{name}.toml", f"[workflow]\n{key} = {invalid}\n")
                check = config_utils.check_customization((project,), skill)
                self.assertEqual([e["kind"] for e in check["errors"]], ["type-mismatch"])
                installation = mock.Mock(folders={name: skill})
                issues = bmad_setup.incompatible_customizations(project, installation)
                self.assertEqual(issues[0]["invalid_values"][0]["key"], f"workflow.{key}")

    def test_unrelated_skills_define_their_own_lenses_and_folders(self):
        skill = self._stage_skill(self.root, "photography", "[workflow]\nlenses = []\npreset_folders = []\n")
        custom = self.root / "_bmad" / "custom"
        _write(custom / "photography.toml", '[workflow]\nlenses = ["macro"]\n')
        _write(custom / "rules.toml", '[[rules]]\nmatch="photography"\n[rules.workflow]\npreset_folders=[7]\n')
        check = config_utils.check_customization((self.root,), skill)
        self.assertEqual((check["errors"], check["warnings"]), ([], []))
        self.assertEqual(
            config_utils.load_customization(self.root, skill)["workflow"], {"lenses": ["macro"], "preset_folders": [7]}
        )

    def test_review_defaults_and_explicit_overrides(self):
        core = REPO_ROOT / "skills" / "core-tools"
        custom = self.root / "_bmad" / "custom"
        facilitator = core / "bmad-facilitate"
        self.assertEqual(config_utils.load_customization(self.root, facilitator)["workflow"]["doc_standards"], [])
        standards = ["Use short dates", "file:style.md", "skill:bmad-review lenses=prose"]
        _write(custom / "bmad-facilitate.toml", f"[workflow]\ndoc_standards = {json.dumps(standards)}\n")
        self.assertEqual(
            config_utils.load_customization(self.root, facilitator)["workflow"]["doc_standards"], standards
        )

        skill = core / "bmad-review"
        self.assertEqual(config_utils.load_customization(self.root, skill)["workflow"]["output_format"], "markdown")
        _write(
            custom / "bmad-review.toml",
            '[workflow]\noutput_format = "both"\n[[workflow.lenses]]\ncode = "prose"\ninstruction = "Check tone"\n',
        )
        _write(custom / "bmad-review.user.toml", '[[workflow.lenses]]\ncode = "prose"\ninstruction = ""\n')
        self.assertTrue(config_utils.check_customization((self.root,), skill)["ok"])
        workflow = config_utils.load_customization(self.root, skill)["workflow"]
        self.assertEqual(workflow["lenses"], [{"code": "prose", "instruction": ""}])
        self.assertEqual(workflow["output_format"], "both")

    def test_heterogeneous_cross_skill_rule_skips_incompatible_types_and_warns_in_check(self):
        project = self.root / "hetero"
        skills = project / ".agents" / "skills"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "h"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        skill_str = self._stage_skill(
            skills,
            "bmad-str-skill",
            '[workflow]\non_complete = ""\npersistent_facts = ["str-base"]\n',
        )
        skill_list = self._stage_skill(
            skills,
            "bmad-list-skill",
            '[workflow]\non_complete = []\npersistent_facts = ["list-base"]\n',
        )
        _write(
            project / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "shared-finish"\nmatch = "bmad-*"\n\n[rules.workflow]\n'
            'on_complete = "Publish summary"\npersistent_facts = ["shared-fact"]\n',
        )

        # String-typed skill receives both fields; list-typed skill skips incompatible `on_complete` cleanly.
        merged_str = config_utils.load_customization(project, skill_str)
        self.assertEqual(merged_str["workflow"]["on_complete"], "Publish summary")
        self.assertEqual(merged_str["workflow"]["persistent_facts"], ["str-base", "shared-fact"])

        merged_list = config_utils.load_customization(project, skill_list)
        self.assertEqual(merged_list["workflow"]["on_complete"], [])
        self.assertEqual(merged_list["workflow"]["persistent_facts"], ["list-base", "shared-fact"])

        cli_list = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_list), "--project-root", str(project)],
            cwd=project,
        )
        self.assertEqual(cli_list.returncode, 0, cli_list.stderr)

        chk = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_list), "--project-root", str(project), "--check"],
            cwd=project,
        )
        self.assertEqual(chk.returncode, 0, chk.stderr)
        report = json.loads(chk.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["errors"], [])
        self.assertEqual([w["kind"] for w in report["warnings"]], ["rule-type-mismatch"])

    def test_home_installed_module_defaults_resolved_without_explicit_root_and_degrades_on_unresolvable_home(self):
        project = self.root / "home-proj"
        _write(
            project / "_bmad" / "config.toml",
            '[core]\nproject_name = "hp"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        fake_home = self.root / "fake-home"
        _write(
            fake_home / ".agents" / "skills" / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\ndepth = "deep"\nregion = "us"\n',
        )

        # Home-installed module default resolves with no --root flag.
        res_home = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--key", "modules.acme"],
            cwd=project,
            env=_isolated_home_env(fake_home),
        )
        self.assertEqual(res_home.returncode, 0, res_home.stderr)
        self.assertEqual(json.loads(res_home.stdout)["modules.acme"], {"depth": "deep", "region": "us"})

        # Project-local install takes precedence over home install.
        _write(
            project / ".claude" / "skills" / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.1.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\ndepth = "project-shallow"\n',
        )
        res_proj = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--key", "modules.acme.depth"],
            cwd=project,
            env=_isolated_home_env(fake_home),
        )
        self.assertEqual(res_proj.returncode, 0, res_proj.stderr)
        self.assertEqual(json.loads(res_proj.stdout)["modules.acme.depth"], "project-shallow")

        # Also verify documented folders like `.agent/skills` and `.cline/skills` discover defaults automatically.
        for extra_rel in (".agent/skills", ".cline/skills"):
            extra_proj = self.root / f"proj-{extra_rel.split('/')[0].lstrip('.')}"
            _write(
                extra_proj / "_bmad" / "config.toml",
                '[core]\nproject_name = "ep"\noutput_folder = "{project-root}/_bmad-output"\n',
            )
            _write(
                extra_proj / extra_rel / "bmod-docdir" / "bmod.toml",
                '[bmod]\ncode = "docdir"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
                'skills = ["docdir-run"]\npre_install_message = ""\npost_install_message = ""\n'
                '[bmod.config_defaults]\ntool_dir = "discovered"\n',
            )
            res_extra = _run(
                BMAD_SCRIPTS / "resolve_config.py",
                ["--project-root", str(extra_proj), "--key", "modules.docdir.tool_dir"],
                cwd=extra_proj,
                env=_isolated_home_env(self.empty_home),
            )
            self.assertEqual(res_extra.returncode, 0, res_extra.stderr)
            self.assertEqual(json.loads(res_extra.stdout)["modules.docdir.tool_dir"], "discovered")

        # Unresolvable Path.home degrades without error.
        with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
            layers = config_utils.central_config_layers(project)
        self.assertEqual(config_utils.merge_layers(layers)["modules"]["acme"]["depth"], "project-shallow")

    def test_linked_worktree_fallback_for_rules_user_and_skill_user(self):
        main_repo = self.root / "wt-main"
        wt = self.root / "wt-linked"
        skills = main_repo / ".agents" / "skills"
        self._stage_skill(
            skills,
            "bmad-wt-skill",
            '[workflow]\npersistent_facts = ["shipped"]\non_complete = "shipped"\n',
        )
        _write(
            main_repo / ".gitignore",
            "_bmad/custom/*.user.toml\n",
        )
        _write(
            main_repo / "_bmad" / "config.toml",
            '[core]\nproject_name = "wt"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(
            main_repo / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "team-rule"\nmatch = "bmad-*"\n[rules.workflow]\npersistent_facts = ["team-rule"]\n',
        )
        _git(main_repo, "init", "-b", "main")
        _git(main_repo, "config", "user.email", "test@example.com")
        _git(main_repo, "config", "user.name", "Test User")
        _git(main_repo, "add", "-A")
        _git(main_repo, "commit", "--no-verify", "-m", "init")
        _git(main_repo, "worktree", "add", "-b", "feature", str(wt))

        # Gitignored personal files live only in main checkout.
        _write(
            main_repo / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nid = "personal-rule"\nmatch = "bmad-*"\n'
            '[rules.workflow]\npersistent_facts = ["main-user-rule"]\non_complete = "main-user-rule"\n',
        )
        _write(
            main_repo / "_bmad" / "custom" / "bmad-wt-skill.user.toml",
            '[workflow]\npersistent_facts = ["main-user-skill"]\n',
        )

        # Fresh linked worktree inherits both read-only without copying into wt.
        wt_skill = wt / ".agents" / "skills" / "bmad-wt-skill"
        wt_merged = config_utils.load_customization(wt, wt_skill)
        self.assertEqual(
            wt_merged["workflow"]["persistent_facts"],
            ["shipped", "team-rule", "main-user-rule", "main-user-skill"],
        )
        self.assertEqual(wt_merged["workflow"]["on_complete"], "main-user-rule")
        self.assertFalse((wt / "_bmad" / "custom" / "rules.user.toml").exists())
        self.assertFalse((wt / "_bmad" / "custom" / "bmad-wt-skill.user.toml").exists())

        chk_res = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(wt_skill), "--project-root", str(wt), "--check"],
            cwd=wt,
        )
        self.assertEqual(chk_res.returncode, 0, chk_res.stderr)
        chk_data = json.loads(chk_res.stdout)
        self.assertTrue(chk_data["ok"])
        self.assertTrue(any("rules.user.toml" in p for p in chk_data["checked_files"]))
        self.assertTrue(any("bmad-wt-skill.user.toml" in p for p in chk_data["checked_files"]))

        # Creating worktree-local rules.user.toml shadows main checkout rules.user.toml cleanly.
        _write(
            wt / "_bmad" / "custom" / "rules.user.toml",
            '[[rules]]\nid = "wt-rule"\nmatch = "bmad-*"\n[rules.workflow]\non_complete = "wt-local"\n',
        )
        wt_shadowed = config_utils.load_customization(wt, wt_skill)
        self.assertEqual(wt_shadowed["workflow"]["on_complete"], "wt-local")
        self.assertNotIn("main-user-rule", wt_shadowed["workflow"]["persistent_facts"])
        self.assertIn("main-user-skill", wt_shadowed["workflow"]["persistent_facts"])

    def test_resolve_config_check_validates_central_overrides_and_open_default_tables(self):
        project = self.root / "central-check"
        skills = project / ".agents" / "skills"
        _write(
            skills / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "workspace_dir"\nprompt = "Dir?"\ndefault = "ws"\n'
            '[bmod.config_defaults]\ndepth = "deep"\n[bmod.config_defaults.hooks]\npost_run = ""\n',
        )
        setup_text = '[core]\nproject_name = "cc"\noutput_folder = "{project-root}/_bmad-output"\n'
        _write(project / "_bmad" / "config.toml", setup_text)
        _write(
            project / "_bmad" / "custom" / "config.toml",
            '[core]\noutput_folder = "team-out"\n[modules.acme]\ndepth = "custom"\n'
            '[modules.acme.hooks]\npost_run = "echo ok"\n',
        )
        _write(
            project / "_bmad" / "custom" / "config.user.toml",
            '[core]\nactive_initiative = "init-1"\n[modules.acme]\nworkspace_dir = "mine"\n',
        )

        ok_res = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(ok_res.returncode, 0, ok_res.stderr)
        ok_data = json.loads(ok_res.stdout)
        self.assertTrue(ok_data["ok"])
        self.assertEqual((project / "_bmad" / "config.toml").read_text(encoding="utf-8"), setup_text)

        # --check cannot combine with --key.
        combo = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check", "--key", "core"],
            cwd=project,
        )
        self.assertNotEqual(combo.returncode, 0)

        # Typo in [core] and typo in [modules.acme] both fail loudly.
        _write(project / "_bmad" / "custom" / "config.toml", '[core]\noutput_foldr = "typo"\n')
        _write(project / "_bmad" / "custom" / "config.user.toml", '[modules.acme]\ndpth = "typo"\n')
        bad_res = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(bad_res.returncode, 1)
        bad_data = json.loads(bad_res.stdout)
        self.assertEqual({e["kind"] for e in bad_data["errors"]}, {"unknown-core-key", "unknown-module-key"})

        # Unknown module and malformed [core.knowledge_sources] fail loudly.
        _write(project / "_bmad" / "custom" / "config.toml", "[modules.bogus]\nx = 1\n")
        _write(
            project / "_bmad" / "custom" / "config.user.toml",
            '[core.knowledge_sources.bad]\nkind = "path"\n',
        )
        bad_mod = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(project), "--check"],
            cwd=project,
            env=_isolated_home_env(self.empty_home),
        )
        self.assertEqual(bad_mod.returncode, 1)
        bad_mod_kinds = {e["kind"] for e in json.loads(bad_mod.stdout)["errors"]}
        self.assertEqual(bad_mod_kinds, {"unknown-module", "invalid-core-block"})

    def test_multi_root_central_config_layer_precedence(self):
        outer = self.root / "outer"
        inner = self.root / "inner"
        _write(
            inner / ".agents" / "skills" / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\ndefault_only = "d"\nouter_beats_default = "d"\n',
        )
        _write(outer / "_bmad" / "config.toml", '[core]\nshared = "outer-team"\npers_vs_team = "outer-team"\n')
        _write(outer / "_bmad" / "custom" / "config.user.toml", '[core]\npers_vs_team = "outer-user"\n')
        _write(
            inner / "_bmad" / "config.toml",
            '[core]\nshared = "inner-team"\npers_vs_team = "inner-team"\n[modules.acme]\nouter_beats_default = "t"\n',
        )
        _write(inner / "_bmad" / "custom" / "config.user.toml", '[core]\ninner_user = "iu"\n')

        layers = config_utils.central_config_layers_for_roots((outer, inner))
        merged = config_utils.merge_layers(layers)
        # All team layers across roots come before all personal layers across roots.
        self.assertEqual(merged["core"]["shared"], "inner-team")
        self.assertEqual(merged["core"]["pers_vs_team"], "outer-user")
        self.assertEqual(merged["core"]["inner_user"], "iu")
        self.assertEqual(merged["modules"]["acme"], {"default_only": "d", "outer_beats_default": "t"})

    def test_edge_cases_prefix_collision_scan_reads_duplicate_rule_id_scalar_types(self):
        # 1. bmod_utils.parse_defaults rejects prefix collisions and empty nested tables.
        bmod_path = self.root / "bmod-edge" / "bmod.toml"
        _write(
            bmod_path,
            '[bmod]\ncode = "edge"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["edge-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            '[bmod.config_defaults]\nthresholds = "flat"\n',
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            bmod_utils.read_bmod_file(bmod_path)

        # 2. check_skill config-read check accepts dotted-prefix and leaf reads under [bmod.config_defaults], flagging unknown keys.
        scan_repo = self.root / "scan-open"
        _write(
            scan_repo / "skills" / "bmod-open" / "bmod.toml",
            '[bmod]\ncode = "open"\nversion = "1.0.0"\nupdate_source = "github:acme/mods/skills"\n'
            'skills = ["open-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults.hooks]\npre_step = ""\n',
        )
        _write(
            scan_repo / "skills" / "bmod-open" / "SKILL.md",
            "---\nname: bmod-open\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nRun bmad setup open.\n",
        )
        _write(
            scan_repo / "skills" / "open-run" / "bmod.toml",
            '[skill]\nbmod = "bmod-open"\nsource = "github:acme/mods/skills"\n',
        )
        _write(
            scan_repo / "skills" / "open-run" / "SKILL.md",
            "---\nname: open-run\ndescription: 'Run. Use when testing.'\n---\n\n"
            '`uv run "{project-root}/_bmad/scripts/resolve_config.py" --key modules.open.hooks '
            "--key modules.open.hooks.pre_step --key modules.open.undeclared_key`\n",
        )
        scan_res = _run(CHECK_SKILL_SCRIPT, [str(scan_repo / "skills"), "--outside-bmad"], cwd=scan_repo)
        self.assertEqual(scan_res.returncode, 1, scan_res.stderr)
        scan_payload = json.loads(scan_res.stdout)["config_reads"]
        self.assertEqual([u["key"] for u in scan_payload["unasked"]], ["modules.open.undeclared_key"])

        # 3. Duplicate rule ids, scalar int-vs-str per-skill mismatch, --check --key, no-root warning, malformed defaults.
        proj = self.root / "edge-proj"
        skills = proj / ".agents" / "skills"
        skill_dir = self._stage_skill(skills, "bmad-edge", "[workflow]\nretries = 2\n")
        _write(
            proj / "_bmad" / "config.toml",
            '[core]\nproject_name = "e"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(
            proj / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "dup"\nmatch = "*"\n[rules.workflow]\nretries = 1\n'
            '[[rules]]\nid = "dup"\nmatch = "*"\n[rules.workflow]\nretries = 3\n',
        )
        _write(proj / "_bmad" / "custom" / "bmad-edge.toml", '[workflow]\nretries = "bad"\n')

        chk = config_utils.check_customization((proj,), skill_dir)
        self.assertFalse(chk["ok"])
        self.assertEqual({e["kind"] for e in chk["errors"]}, {"type-mismatch", "invalid-rules"})

        combo = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(proj), "--check", "--key", "workflow"],
            cwd=proj,
        )
        self.assertNotEqual(combo.returncode, 0)

        no_root = config_utils.check_customization((), skill_dir)
        self.assertTrue(no_root["ok"])
        self.assertEqual([w["kind"] for w in no_root["warnings"]], ["no-project-root"])

        _write(
            skills / "bmod-bad" / "bmod.toml",
            '[bmod]\ncode = "bad"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["bmad-edge"]\npre_install_message = ""\npost_install_message = ""\n'
            'config_defaults = "not-a-table"\n',
        )
        # Normal central_config_layers skips bad defaults cleanly; check_central_config surfaces the manifest error.
        self.assertGreaterEqual(len(config_utils.central_config_layers(proj)), 1)
        central_chk = config_utils.check_central_config((proj,))
        self.assertFalse(central_chk["ok"])
        self.assertIn("invalid-module-defaults", {e["kind"] for e in central_chk["errors"]})

    def test_render_roots_sibling_defaults_list_elements_and_harness_checks(self):
        # 1. render() honors explicit skill_roots before home skill_dir.parent.
        proj = self.root / "render-prio"
        proj_skills = proj / ".claude" / "skills"
        home_skills = self.root / "home-skills"
        _write(
            proj / "_bmad" / "config.toml",
            '[core]\nproject_name = "rp"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(
            proj_skills / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-home"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\ndepth = "from-project"\n',
        )
        _write(
            home_skills / "bmod-acme" / "bmod.toml",
            '[bmod]\ncode = "acme"\nversion = "1.0.0"\nupdate_source = "plugin:local"\n'
            'skills = ["acme-home"]\npre_install_message = ""\npost_install_message = ""\n'
            '[bmod.config_defaults]\ndepth = "from-home"\n',
        )
        _write(
            home_skills / "acme-home" / "SKILL.md",
            "---\nname: acme-home\ndescription: 'Home. Use when testing.'\n---\n",
        )
        _write(
            home_skills / "acme-home" / "workflow.md",
            "DEPTH={{ config.modules.acme.depth }}\n",
        )
        rendered = render_skill.render(
            proj,
            home_skills / "acme-home",
            skill_roots=(proj_skills, home_skills),
        )
        self.assertEqual(rendered.read_text(encoding="utf-8").strip(), "DEPTH=from-project")

        # 2. bmod_utils.parse_defaults allows populated table siblings alongside a question, still rejects exact collision.
        sib_bmod = self.root / "bmod-sib" / "bmod.toml"
        _write(
            sib_bmod,
            '[bmod]\ncode = "sib"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["sib-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "thresholds.mode"\nprompt = "Mode?"\ndefault = "fast"\n'
            "[bmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        sib_parsed = bmod_utils.read_bmod_file(sib_bmod)
        assert sib_parsed is not None and sib_parsed.bmod is not None
        self.assertEqual(
            sib_parsed.bmod.config_defaults,
            (bmod_utils.ConfigDefault("sib", "thresholds.max_retries", 2),),
        )

        exact_bmod = self.root / "bmod-exact" / "bmod.toml"
        _write(
            exact_bmod,
            '[bmod]\ncode = "exact"\nversion = "1.0.0"\nupdate_source = "github:acme/mods"\n'
            'skills = ["exact-run"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "thresholds"\nprompt = "Thresholds?"\ndefault = "all"\n'
            "[bmod.config_defaults.thresholds]\nmax_retries = 2\n",
        )
        with self.assertRaisesRegex(Exception, "conflicts with config question"):
            bmod_utils.read_bmod_file(exact_bmod)

        # 3. Rule list elements validate item types (skip with warning in rules; fail in per-skill overrides).
        skill_list = self._stage_skill(proj_skills, "bmad-list-check", '[workflow]\npersistent_facts = ["ok"]\n')
        _write(
            proj / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "bad-elem"\nmatch = "*"\n[rules.workflow]\npersistent_facts = [1]\n',
        )
        loaded_rule_list = config_utils.load_customization(proj, skill_list)
        self.assertEqual(loaded_rule_list["workflow"]["persistent_facts"], ["ok"])
        chk_rule_list = config_utils.check_customization((proj,), skill_list)
        self.assertTrue(chk_rule_list["ok"])
        self.assertEqual([w["kind"] for w in chk_rule_list["warnings"]], ["rule-type-mismatch"])

        _write(proj / "_bmad" / "custom" / "bmad-list-check.toml", "[workflow]\npersistent_facts = [1]\n")
        chk_override_list = config_utils.check_customization((proj,), skill_list)
        self.assertFalse(chk_override_list["ok"])
        self.assertEqual([e["kind"] for e in chk_override_list["errors"]], ["type-mismatch"])

        # 4. check_central_config validates per-harness models and capabilities subtables.
        _write(
            proj / "_bmad" / "custom" / "config.user.toml",
            '[core.models.claude]\nstandard = 42\n[core.capabilities.claude]\nsubagents = "yes"\n',
        )
        harness_chk = config_utils.check_central_config((proj,))
        self.assertFalse(harness_chk["ok"])
        self.assertEqual({e["key"] for e in harness_chk["errors"]}, {"core.models.claude", "core.capabilities.claude"})


if __name__ == "__main__":
    unittest.main()
