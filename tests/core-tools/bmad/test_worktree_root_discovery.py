"""Deterministic tests for git-worktree-aware `_bmad/` root discovery, path fallback, and user config fallback."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import chmod

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_SRC = REPO_ROOT / "skills" / "core-tools" / "bmad"
SCRIPTS_DIR = BMAD_SKILL_SRC / "scripts"
TICKETS_SCRIPT = REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "tickets.py"
CONFIG_TEMPLATE = (BMAD_SKILL_SRC / "assets" / "config.template.toml").read_text(encoding="utf-8")

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import config_utils  # noqa: E402
import detect_env  # noqa: E402


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


bmad_setup = _load_module("bmad_setup_worktree_tests", SCRIPTS_DIR / "setup.py")
tickets_mod = _load_module("bmad_tickets_worktree_tests", TICKETS_SCRIPT)

_GIT_ENV_STRIP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
)


def _git_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    for var in _GIT_ENV_STRIP:
        env.pop(var, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    if extra:
        env.update(extra)
    return env


def _git(args: list[str], *, cwd: Path | None = None) -> str:
    cmd = [
        "git",
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.com",
        "-c",
        "commit.gpgsign=false",
        *args,
    ]
    res = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd is not None else None,
        env=_git_env(),
        text=True,
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"git command failed ({' '.join(cmd)}):\n{res.stdout}\n{res.stderr}")
    return res.stdout.strip()


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _install_shared_scripts(bmad_dir: Path) -> None:
    scripts_dir = bmad_dir / "scripts"
    scripts_dir.mkdir(parents=True, exist_ok=True)
    for name in sorted(bmad_setup.SHARED_SCRIPTS):
        shutil.copy2(SCRIPTS_DIR / name, scripts_dir / name)


def _install_skills_tree(skills_dir: Path) -> Path:
    """Populate a standalone skills tree (`bmad`, `bmod-core-tools`, `demo-skill`, `demo-rendered`)."""
    bmad_skill = skills_dir / "bmad"
    shutil.copytree(BMAD_SKILL_SRC, bmad_skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    _write(
        bmad_skill / "bmod.toml",
        '[skill]\nbmod = "bmod-core-tools"\nsource = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"\n\n'
        '[skill.help]\nphase = "anytime"\nwhen = "Setup and help"\n',
    )
    bmod_core = skills_dir / "bmod-core-tools"
    shutil.copytree(
        BMAD_SKILL_SRC.parent / "bmod-core-tools",
        bmod_core,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    _write(
        bmod_core / "bmod.toml",
        '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\nskills = ["bmad"]\n',
    )

    demo_skill = skills_dir / "demo-skill"
    _write(demo_skill / "SKILL.md", "---\nname: demo-skill\ndescription: 'Demo. Use when testing.'\n---\nBody.\n")
    _write(demo_skill / "customize.toml", '[workflow]\npersistent_facts = ["shipped"]\n')

    rendered_skill = skills_dir / "demo-rendered"
    _write(
        rendered_skill / "SKILL.md", "---\nname: demo-rendered\ndescription: 'Rendered. Use when testing.'\n---\nRun.\n"
    )
    _write(rendered_skill / "customize.toml", '[workflow]\ngreeting = "hi"\n')
    _write(
        rendered_skill / "workflow.md",
        "OUT={{ config.core.output_folder }}|USER={{ config.core.user_marker }}|GREET={{ workflow.greeting }}\n",
    )
    return skills_dir


def _make_full_bmad_fixture(
    project_root: Path, *, name: str = "demo", output_folder: str = "{project-root}/_bmad-output"
) -> Path:
    """Create a complete `_bmad/` tree + skill fixtures suitable for all 7 core-tools CLI scripts."""
    bmad_dir = project_root / "_bmad"
    _install_shared_scripts(bmad_dir)
    _write(bmad_dir / "custom" / ".gitignore", "*.user.toml\n")
    _write(
        bmad_dir / "config.toml",
        f'[core]\nproject_name = "{name}"\noutput_folder = "{output_folder}"\n',
    )
    _write(bmad_dir / "custom" / "config.toml", f'[core]\nteam_marker = "{name}-team"\n')
    _write(bmad_dir / "custom" / "config.user.toml", f'[core]\nuser_marker = "{name}-user"\n')
    _write(bmad_dir / "custom" / "demo-skill.toml", f'[workflow]\npersistent_facts = ["{name}-override"]\n')
    return _install_skills_tree(project_root / ".agents" / "skills")


def _run_py(
    script: Path, args: list[str], *, cwd: Path, env: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=_git_env(env),
        text=True,
        capture_output=True,
        check=False,
    )


class WorktreeRootDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()

    def _init_repo(self, repo_dir: Path, files: dict[str, str] | None = None) -> None:
        repo_dir.mkdir(parents=True, exist_ok=True)
        _git(["init", "-b", "main"], cwd=repo_dir)
        for rel, content in (files or {"README.md": "hello\n"}).items():
            _write(repo_dir / rel, content)
        _git(["add", "."], cwd=repo_dir)
        _git(["commit", "-m", "init"], cwd=repo_dir)

    def test_working_preferences_use_readonly_fallback_until_a_local_file_exists(self):
        main, linked = self.root / "repo", self.root / "checkout"
        self._init_repo(main)
        _git(["worktree", "add", "-b", "topic", str(linked)], cwd=main)
        _make_full_bmad_fixture(main)
        _make_full_bmad_fixture(linked)
        local = config_utils.project_user_config_path(linked)
        original = config_utils.project_user_config_path(main)
        initial = '[core]\nactive_initiative="original"\ncommunication_language="French"\nworking_preferences="Main"\n'
        _write(original, initial)
        self.assertIsNone(config_utils.working_preferences((linked,)))
        local.unlink()
        _git(["add", "-f", str(original)], cwd=main)
        self.assertIsNone(config_utils.working_preferences((linked,)))
        _git(["reset", "--", str(original)], cwd=main)
        self.assertEqual(config_utils.working_preferences((linked,)), "Main")
        script = REPO_ROOT / "skills/core-tools/bmad-customize/scripts/working_preferences.py"
        for destination in (main, linked):
            result = subprocess.run(
                [sys.executable, "-B", script, "--project-root", destination],
                cwd=linked,
                env=_git_env(),
                input='{"previous":"Main","value":"Local"}',
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode == 0, destination == linked, result.stderr)
            self.assertEqual(original.read_text(), initial)
        self.assertEqual(config_utils.working_preferences((linked,)), "Local")
        self.assertNotIn("active_initiative", config_utils.load_toml(local)["core"])
        self.assertEqual(config_utils.load_toml(local)["core"]["communication_language"], "French")

    def test_denied_private_staging_stops_on_first_attempt(self):
        with mock.patch.object(Path, "mkdir", side_effect=PermissionError("denied")) as create:
            with self.assertRaises(PermissionError), config_utils.staging_path(self.root / "config.user.toml"):
                self.fail("staging unexpectedly succeeded")
            create.assert_called_once()

    def test_interrupted_personal_writes_never_stage_visible_settings(self):
        repo = self.root / "interrupted"
        self._init_repo(repo)
        custom = repo / "_bmad/custom"
        target = custom / "config.user.toml"
        original = '[core]\nworking_preferences="Private"\n'
        _write(target, original)

        def interrupt(stage, destination):
            self.assertEqual(destination, target)
            self.assertIn("Private", stage.read_text())
            self.assertNotIn("user.toml", _git(["ls-files", "--others", "--exclude-standard"], cwd=repo))
            raise OSError("Interrupted")

        for pattern in ("*.user.toml", "config.user.toml", "/config.user.toml"):
            _write(custom / ".gitignore", pattern + "\n")
            for writer in (bmad_setup.write_force, detect_env._atomic_write_text):
                with mock.patch("os.replace", side_effect=interrupt), self.assertRaisesRegex(OSError, "Interrupted"):
                    writer(target, original + "# replacement\n", private=True)
                self.assertEqual(target.read_text(), original)
                self.assertEqual(set(custom.iterdir()), {target, custom / ".gitignore"})

    def test_switch_initiative_seeds_personal_settings_and_stays_local(self):
        main, linked = self.root / "main", self.root / "linked"
        self._init_repo(main)
        _git(["worktree", "add", "-b", "topic", str(linked)], cwd=main)
        for path in (main, linked):
            _make_full_bmad_fixture(path)
        local = config_utils.project_user_config_path(linked)
        local.unlink()
        original = config_utils.project_user_config_path(main)
        initial = '# Keep\n[core]\ncommunication_language="French" # preference\nworking_preferences="Private"\n'
        _write(original, initial)

        def change(name, target=linked, scope="project"):
            args = [
                "write",
                "--project-root",
                str(target),
                "--scope",
                scope,
                "--input",
                json.dumps({"active_initiative": name}),
            ]
            return _run_py(SCRIPTS_DIR / "detect_env.py", args, cwd=linked)

        self.assertNotEqual(change("new", target=main).returncode, 0)
        self.assertNotEqual(change("new", scope="team").returncode, 0)
        for bad in ("", "../main", "/outside", "C:\\foo", 7):
            self.assertNotEqual(change(bad).returncode, 0)
        self.assertFalse(local.exists())
        try:
            alias = linked / "_bmad-output/initiative-link"
            alias.parent.mkdir(exist_ok=True)
            alias.symlink_to(main, target_is_directory=True)
        except OSError:
            pass
        else:
            self.assertIn("outside the output folder", change("initiative-link").stderr)
            real = alias.parent / "initiative-real"
            real.mkdir()
            (alias.parent / "alias").symlink_to(real, target_is_directory=True)
            self.assertIn("link", change("alias").stderr)
            self.assertFalse(local.exists())
        _write(linked / "_bmad-output/intent.md", "One request")
        self.assertNotEqual(change("intent.md").returncode, 0)
        self.assertFalse(local.exists())
        for name in ("program-a/tickets/initiative-b", None):
            result = change(name)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("Private", result.stdout)
            core = config_utils.load_toml(local)["core"]
            self.assertEqual(core.get("active_initiative"), name)
            self.assertTrue(local.read_text().startswith(initial))
            self.assertEqual(core["working_preferences"], "Private")
            self.assertEqual(core["communication_language"], "French")
            self.assertEqual(original.read_text(), initial)

    def test_two_worktrees_share_preferences_and_documents_but_keep_separate_selections(self):
        main = self.root / "main"
        self._init_repo(main)
        shared = self.root / "shared"
        config = f'[core]\noutput_folder="{shared.as_posix()}"\n'
        _write(main / "_bmad/config.toml", config)
        _write(main / "_bmad/custom/.gitignore", "*.user.toml\n")
        original = config_utils.project_user_config_path(main)
        initial = '[core]\ncommunication_language="French"\nactive_initiative="desk"\n'
        _write(original, initial)
        for slug in ("desk", "orders"):
            _write(shared / slug / f"{slug}.md", "# Delivery")

        def current(root, *options):
            result = _run_py(TICKETS_SCRIPT, [*options, "context"], cwd=root)
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)

        def choose(root, name):
            result = _run_py(
                SCRIPTS_DIR / "detect_env.py",
                [
                    "write",
                    "--scope",
                    "project",
                    "--project-root",
                    str(root),
                    "--input",
                    json.dumps({"active_initiative": name}),
                ],
                cwd=root,
            )
            self.assertEqual(result.returncode, 0, result.stderr)

        one, two = self.root / "one", self.root / "two"
        for linked in (one, two):
            _git(["worktree", "add", "-b", linked.name, str(linked)], cwd=main)
            self.assertEqual(current(linked)["scope"], "unselected")
            for cwd in (main, linked):
                for options in ([], ["--no-workspace"]):
                    flags = ["--project-root", str(linked), *options]
                    lookup = current(cwd, *flags)
                    self.assertEqual(lookup["scope"], "unselected")
                    self.assertEqual(lookup["output_folder"], str(shared))
                    settings = _run_py(SCRIPTS_DIR / "resolve_config.py", flags, cwd=cwd)
                    self.assertEqual(settings.returncode, 0, settings.stderr)
                    core = json.loads(settings.stdout)["core"]
                    self.assertEqual(core["communication_language"], "French")
                    self.assertNotIn("active_initiative", core)
            _write(linked / "_bmad/config.toml", config)
            _write(linked / "_bmad/custom/.gitignore", "*.user.toml\n")
            self.assertEqual(current(linked)["scope"], "unselected")
            local = config_utils.load_central_config(linked)["core"]
            self.assertEqual(local["communication_language"], "French")
            self.assertNotIn("active_initiative", local)
            self.assertFalse(config_utils.project_user_config_path(linked).exists())

        choose(one, "orders")
        self.assertEqual(current(main, "--project-root", str(one))["target"], str(shared / "orders"))
        self.assertEqual(current(two)["scope"], "unselected")
        choose(two, "desk")
        self.assertEqual(current(one)["target"], str((shared / "orders").resolve()))
        choose(two, None)
        self.assertEqual(current(two)["scope"], "unselected")
        self.assertEqual(current(main)["target"], str((shared / "desk").resolve()))
        (shared / "orders").rename(shared / "moved")
        self.assertEqual(current(one)["scope"], "stale")
        self.assertEqual(original.read_text(), initial)

    def check_output_location(self, value, physical):
        project = self.root / "app"
        home = self.root / "home"
        config = f"[core]\noutput_folder={json.dumps(value)}\n"
        _write(project / "_bmad/config.toml", config)
        _write(project / "_bmad/custom/.gitignore", "*.user.toml\n")
        self._init_repo(project)
        skill = project / ".agents/skills/demo"
        _write(skill / "workflow.md", "OUT={{ config.core.output_folder }}\n")
        _write(physical / "desk", "This is a file, not an initiative.")
        with mock.patch.dict(os.environ, HOME=str(home), USERPROFILE=str(home)):
            self.assertEqual(bmad_setup.output_folder(config, project).resolve(), physical)
            self.assertEqual(tickets_mod.tickets_root(project).resolve(), physical)
            rendered = _run_py(SCRIPTS_DIR / "render_skill.py", ["--skill", str(skill)], cwd=project)
            self.assertEqual(rendered.returncode, 0, rendered.stderr)
            path = rendered.stdout.strip().removeprefix("OUT=")
            self.assertEqual((project / path).resolve(), physical)
            result = _run_py(
                SCRIPTS_DIR / "detect_env.py",
                [
                    "write",
                    "--scope",
                    "project",
                    "--project-root",
                    str(project),
                    "--input",
                    '{"active_initiative":"desk"}',
                ],
                cwd=project,
            )
            self.assertIn("Select a folder", result.stderr)
            self.assertFalse(config_utils.project_user_config_path(project).exists())

    def test_output_location_expands_home_and_trims_padding(self):
        self.check_output_location("  ~/out  ", self.root / "home/out")

    def test_output_location_matches_native_link_and_parent_traversal(self):
        target = self.root / "another/folder"
        target.mkdir(parents=True)
        project = self.root / "app"
        project.mkdir()
        try:
            (project / "via").symlink_to(target, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        # Windows collapses ".." before following the link. POSIX follows the link first.
        self.check_output_location("via/../out", (project / "via/../out").resolve())

    def test_rendering_honors_original_checkout_when_workspace_is_disabled(self):
        workspace = self.root / "workspace"
        main, linked = self.root / "main", workspace / "linked"
        self._init_repo(main)
        workspace.mkdir()
        _git(["worktree", "add", "-b", "linked", str(linked)], cwd=main)
        for folder, label in ((main, "main"), (workspace, "workspace")):
            _write(folder / "_bmad/config.toml", f'[core]\noutput_folder="{label}"\n')
            _write(config_utils.project_user_config_path(folder), '[core]\nactive_initiative="desk"\n')
        skill = linked / ".agents/skills/demo"
        _write(skill / "workflow.md", "OUT={{ initiative_folder }}\n")
        for args, expected in (([], "workspace"), (["--no-workspace"], "main")):
            result = _run_py(SCRIPTS_DIR / "render_skill.py", ["--skill", str(skill), "--in-memory", *args], cwd=linked)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('"active_initiative": null', result.stdout)
            self.assertTrue(result.stdout.strip().endswith(f"OUT={expected}"), result.stdout)

    def test_workspace_selection_only_applies_in_the_same_output_folder(self):
        outer = self.root / "workspace"
        inner = outer / "app"
        _write(outer / "_bmad/config.toml", '[core]\noutput_folder="out"\n')
        _write(config_utils.project_user_config_path(outer), '[core]\nactive_initiative="desk"\n')
        _write(inner / "_bmad/config.toml", '[core]\noutput_folder="out"\n')
        self.assertNotIn("core.active_initiative", config_utils.activation_config((outer, inner), ()))
        _write(inner / "_bmad/config.toml", '[core]\noutput_folder="../out"\n')
        self.assertEqual(config_utils.activation_config((outer, inner), ())["core.active_initiative"], "desk")

    def test_linked_checkout_with_shared_workspace_store_inherits_only_preferences(self):
        workspace = self.root / "workspace"
        linked = workspace / "linked"
        main = self.root / "main"
        self._init_repo(main)
        workspace.mkdir()
        _git(["worktree", "add", "-b", "linked", str(linked)], cwd=main)
        config = f'[core]\noutput_folder="{(workspace / "shared").as_posix()}"\n'
        _write(workspace / "_bmad/config.toml", config)
        _write(
            config_utils.project_user_config_path(workspace),
            '[core]\ncommunication_language="French"\nactive_initiative="desk"\n',
        )
        for local_setup in (False, True):
            if local_setup:
                _write(linked / "_bmad/config.toml", config)
            for cwd in (main, linked):
                args = ["--project-root", str(linked)]
                result = _run_py(SCRIPTS_DIR / "resolve_config.py", args, cwd=cwd)
                self.assertEqual(result.returncode, 0, result.stderr)
                core = json.loads(result.stdout)["core"]
                self.assertEqual(core["communication_language"], "French")
                self.assertNotIn("active_initiative", core)
                lookup = _run_py(TICKETS_SCRIPT, [*args, "context"], cwd=cwd)
                self.assertEqual(lookup.returncode, 0, lookup.stderr)
                self.assertEqual(json.loads(lookup.stdout)["scope"], "unselected")
        direct = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--no-workspace"], cwd=linked)
        self.assertEqual(direct.returncode, 0, direct.stderr)
        self.assertNotIn("communication_language", json.loads(direct.stdout)["core"])

    def test_setup_and_profile_updates_keep_a_fallback_note_private(self):
        main, linked = self.root / "project", self.root / "linked"
        self._init_repo(main)
        _git(["worktree", "add", "-b", "topic", str(linked)], cwd=main)
        skills = _make_full_bmad_fixture(linked)
        local = config_utils.project_user_config_path(linked)
        local.unlink()
        original = config_utils.project_user_config_path(main)
        initial = '[core]\nworking_preferences="""Private note\nSecond line"""\n'
        _write(original, initial)
        record = skills / "bmod-core-tools/bmod.toml"
        _write(
            record,
            record.read_text()
            + '\n[[bmod.config_questions]]\nkey="style"\nscope="user"\nprompt="Style?"\ndefault="short"\n',
        )
        answers = {("core-tools", "style"): "short"}
        protection = local.parent / ".gitignore"
        _write(protection, "*.backup\n")
        with self.assertRaisesRegex(ValueError, "ignored"):
            bmad_setup.setup(linked, skills / "bmad", roots=(skills,), module_answers=answers)
        profile = [
            "write",
            "--scope",
            "project",
            "--project-root",
            str(linked),
            "--input",
            '{"models":{"quick":["quick"]}}',
        ]
        blocked = _run_py(SCRIPTS_DIR / "detect_env.py", profile, cwd=linked)
        self.assertNotEqual(blocked.returncode, 0)
        self.assertNotIn("Private note", blocked.stdout + blocked.stderr)
        self.assertFalse(local.exists())
        _write(protection, "*.user.toml\n")
        with self.assertRaisesRegex(ValueError, "ignored"):
            bmad_setup.setup(linked, skills / "bmad", roots=(skills,), module_answers=answers)
        self.assertFalse(local.exists())
        _write(original.parent / ".gitignore", "*.user.toml\n")
        with mock.patch.object(config_utils, "_lock_config_file", wraps=config_utils._lock_config_file) as locked:
            applied = bmad_setup.setup(linked, skills / "bmad", roots=(skills,), module_answers=answers)
            self.assertEqual([call.args[0] for call in locked.call_args_list], sorted((original, local)))
        self.assertNotIn("Private note", str(applied))
        self.assertEqual(config_utils.working_preferences((linked,)), "Private note\nSecond line")
        profile_change = _run_py(SCRIPTS_DIR / "detect_env.py", profile, cwd=linked)
        self.assertEqual(profile_change.returncode, 0, profile_change.stderr)
        self.assertNotIn("Private note", profile_change.stdout)
        refresh = bmad_setup.setup(linked, skills / "bmad", roots=(skills,))
        self.assertNotIn("Private note", str(refresh))
        self.assertEqual(config_utils.working_preferences((linked,)), "Private note\nSecond line")
        self.assertEqual(original.read_text(encoding="utf-8"), initial)

    def test_case_01_non_git_parent_walk_up(self):
        ws = self.root / "plain-ws"
        skills_dir = _make_full_bmad_fixture(ws, name="plain")
        deep = ws / "app" / "pkg" / "sub"
        deep.mkdir(parents=True)

        self.assertIsNone(config_utils.find_worktree_main_root(deep))
        self.assertEqual(config_utils.find_project_root(deep), ws)
        self.assertEqual(tickets_mod.find_project_root(deep), ws)

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=deep)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": "plain"})

        cust_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow"],
            cwd=deep,
        )
        self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
        self.assertEqual(json.loads(cust_res.stdout)["workflow"]["persistent_facts"], ["shipped", "plain-override"])

        # Non-git directory with no _bmad anywhere returns None cleanly.
        empty = self.root / "empty-dir" / "nested"
        empty.mkdir(parents=True)
        self.assertIsNone(config_utils.find_project_root(empty))
        self.assertIsNone(config_utils.find_project_root(empty, fallback_to_git=True))
        self.assertIsNone(tickets_mod.find_project_root(empty))
        missing_cfg = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=empty)
        self.assertEqual(missing_cfg.returncode, 1)
        self.assertIn("project root not found", missing_cfg.stderr)

    # 2. Normal repo finding workspace `_bmad/` above it
    def test_case_02_normal_repo_finds_workspace_bmad_above(self):
        ws = self.root / "ws"
        _make_full_bmad_fixture(ws, name="ws-normal")
        repo = ws / "repo"
        self._init_repo(repo)
        nested = repo / "src" / "mod"
        nested.mkdir(parents=True)

        self.assertIsNone(config_utils.find_worktree_main_root(nested))
        self.assertEqual(config_utils.find_project_root(nested), ws)
        self.assertEqual(tickets_mod.find_project_root(nested), ws)

        # Without _bmad above it, fallback_to_git falls back to repo root.
        bare_repo = self.root / "solo-repo"
        self._init_repo(bare_repo)
        self.assertIsNone(config_utils.find_project_root(bare_repo))
        self.assertEqual(config_utils.find_project_root(bare_repo, fallback_to_git=True), bare_repo)

    # 3. In-tree worktree finding workspace `_bmad/`
    def test_case_03_in_tree_worktree_finds_workspace_bmad(self):
        ws = self.root / "ws-intree"
        skills_dir = _make_full_bmad_fixture(ws, name="intree")
        repo = ws / "repo"
        self._init_repo(repo)
        wt = repo / ".worktrees" / "feat"
        _git(["worktree", "add", str(wt), "-b", "feat"], cwd=repo)
        deep = wt / "pkg"
        deep.mkdir(parents=True)

        self.assertEqual(config_utils.find_local_bmad_root(deep), ws)
        self.assertEqual(config_utils.find_project_root(deep), ws)
        self.assertEqual(tickets_mod.find_project_root(deep), ws)

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=deep)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": "intree"})

        cust_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow"],
            cwd=deep,
        )
        self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
        self.assertEqual(json.loads(cust_res.stdout)["workflow"]["persistent_facts"], ["shipped", "intree-override"])

    # 3b. A worktree nested in its main checkout does not inherit that checkout as a workspace
    def test_case_03b_nested_worktree_does_not_stack_its_own_main_checkout(self):
        repo = self.root / "repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "main"\n',
                "_bmad/custom/config.toml": '[core]\nteam_flag = "main"\nlegacy_key = "only-on-main"\n',
                ".gitignore": ".claude/\n",
            },
        )
        wt = repo / ".claude" / "worktrees" / "feat"
        _git(["worktree", "add", str(wt), "-b", "feat"], cwd=repo)
        _write(wt / "_bmad" / "custom" / "config.toml", '[core]\nteam_flag = "feat"\n')

        self.assertEqual(config_utils.find_bmad_roots(wt), (wt,))
        self.assertEqual(tickets_mod.find_bmad_roots(wt), (wt,))
        res = _run_py(
            SCRIPTS_DIR / "resolve_config.py", ["--key", "core.team_flag", "--key", "core.legacy_key"], cwd=wt
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(json.loads(res.stdout), {"core.team_flag": "feat"})

        # A workspace above the main checkout still stacks beneath the nested worktree.
        _write(self.root / "_bmad" / "config.toml", '[core]\nproject_name = "ws"\n')
        self.assertEqual(config_utils.find_bmad_roots(wt), (self.root, wt))
        self.assertEqual(tickets_mod.find_bmad_roots(wt), (self.root, wt))

    # 3c. The folder holding a bare repository is a workspace, not a main checkout, for the worktrees inside it
    def test_case_03c_bare_repository_folder_still_stacks_for_its_worktrees(self):
        src = self.root / "src"
        self._init_repo(src, {"_bmad/config.toml": '[core]\nproject_name = "feat"\n'})
        ws = self.root / "ws"
        _git(["clone", "--bare", str(src), str(ws / ".bare")])
        _write(ws / ".git", "gitdir: ./.bare\n")
        _write(ws / "_bmad" / "config.toml", '[core]\nproject_name = "ws"\n')
        wt = ws / "feat"
        _git(["worktree", "add", str(wt), "main"], cwd=ws)

        self.assertEqual(config_utils.find_bmad_roots(wt), (ws, wt))
        self.assertEqual(tickets_mod.find_bmad_roots(wt), (ws, wt))

    # 4. Out-of-tree linked worktree resolving both workspace one-level-up `_bmad/` and untracked repo-level `_bmad/`
    def test_case_04a_out_of_tree_worktree_resolves_workspace_bmad_across_all_scripts(self):
        ws = self.root / "oss-ws"
        skills_dir = _make_full_bmad_fixture(ws, name="ws-oot")
        repo = ws / "bmad-bmm"
        self._init_repo(repo)
        wt = self.root / "orca" / "workspaces" / "bmad-bmm" / "feat-oot"
        wt.parent.mkdir(parents=True, exist_ok=True)
        _git(["worktree", "add", str(wt), "-b", "feat-oot"], cwd=repo)
        sub = wt / "sub" / "dir"
        sub.mkdir(parents=True)

        self.assertIsNone(config_utils.find_local_bmad_root(sub))
        self.assertEqual(config_utils.find_worktree_main_root(sub), repo)
        self.assertEqual(config_utils.find_project_root(sub), ws)
        self.assertEqual(tickets_mod.find_project_root(sub), ws)

        # Verify all 7 core-tools scripts work from out-of-tree worktree without --project-root.
        cust_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow"],
            cwd=sub,
        )
        self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
        self.assertEqual(json.loads(cust_res.stdout)["workflow"]["persistent_facts"], ["shipped", "ws-oot-override"])

        # Explicit --project-root always takes precedence over automatic discovery.
        other = self.root / "explicit-root"
        _make_full_bmad_fixture(other, name="explicit")
        override_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--project-root", str(other), "--key", "workflow"],
            cwd=sub,
        )
        self.assertEqual(override_res.returncode, 0, override_res.stderr)
        self.assertEqual(
            json.loads(override_res.stdout)["workflow"]["persistent_facts"], ["shipped", "explicit-override"]
        )

        # Separable ordered-root helper layers workspace root < repo root cleanly.
        stacked = config_utils.merge_layers(config_utils.central_config_layers_for_roots([ws, other]))
        self.assertEqual(stacked["core"]["project_name"], "explicit")

        render_res = _run_py(
            SCRIPTS_DIR / "render_skill.py",
            ["--skill", str(skills_dir / "demo-rendered")],
            cwd=sub,
        )
        self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
        self.assertIn(f"OUT={(ws / '_bmad-output').as_posix()}", render_res.stdout)
        self.assertIn("USER=ws-oot-user", render_res.stdout)

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=sub)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": "ws-oot"})

        env_res = _run_py(SCRIPTS_DIR / "detect_env.py", ["scan"], cwd=sub)
        self.assertEqual(env_res.returncode, 0, env_res.stderr)
        self.assertEqual(
            Path(json.loads(env_res.stdout)["target_paths"]["project_user_config"]),
            ws / "_bmad" / "custom" / "config.user.toml",
        )

        status_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(skills_dir / "bmad"), "--status"],
            cwd=sub,
        )
        self.assertEqual(status_res.returncode, 0, status_res.stderr)
        self.assertTrue(json.loads(status_res.stdout)["bmad_exists"])

        startup_res = _run_py(
            SCRIPTS_DIR / "startup_check.py",
            ["--skill", str(skills_dir / "bmad"), "--no-network"],
            cwd=sub,
        )
        self.assertEqual(startup_res.returncode, 0, startup_res.stderr)
        self.assertEqual(json.loads(startup_res.stdout)["local_issues"], [])

        know_res = _run_py(SCRIPTS_DIR / "knowledge.py", ["--digest"], cwd=sub)
        self.assertEqual(know_res.returncode, 0, know_res.stderr)
        self.assertIn("BMad Knowledge Digest", know_res.stdout)

    def test_case_04b_out_of_tree_worktree_resolves_untracked_repo_bmad(self):
        ws = self.root / "ws-both"
        _make_full_bmad_fixture(ws, name="ws-outer")
        repo = ws / "repo"
        self._init_repo(repo)
        # Untracked repo-level _bmad inside main checkout beats workspace _bmad above it.
        skills_dir = _make_full_bmad_fixture(repo, name="repo-untracked")
        wt = self.root / "outside-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-untracked"], cwd=repo)

        self.assertFalse((wt / "_bmad").exists())
        self.assertEqual(config_utils.find_project_root(wt), repo)
        self.assertEqual(tickets_mod.find_project_root(wt), repo)

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=wt)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": "repo-untracked"})

        cust_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow"],
            cwd=wt,
        )
        self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
        self.assertEqual(
            json.loads(cust_res.stdout)["workflow"]["persistent_facts"],
            ["shipped", "ws-outer-override", "repo-untracked-override"],
        )

        cust_isolated = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow", "--no-workspace"],
            cwd=wt,
        )
        self.assertEqual(cust_isolated.returncode, 0, cust_isolated.stderr)
        self.assertEqual(
            json.loads(cust_isolated.stdout)["workflow"]["persistent_facts"],
            ["shipped", "repo-untracked-override"],
        )

    # 5. Bare-repo worktree (`repo.git/` and `.bare/`) resolving `_bmad/`
    def test_case_05_bare_repo_worktrees_resolve_bmad(self):
        seed = self.root / "seed"
        self._init_repo(seed)

        for git_dir_name, label in (("repo.git", "bare-named"), (".bare", "dot-bare")):
            with self.subTest(git_dir_name=git_dir_name):
                ws = self.root / f"ws-{label}"
                skills_dir = _make_full_bmad_fixture(ws, name=label)
                bare_dir = ws / git_dir_name
                _git(["clone", "--bare", str(seed), str(bare_dir)])
                wt = self.root / f"wt-{label}"
                _git(["--git-dir", str(bare_dir), "worktree", "add", str(wt), "-b", f"feat-{label}"])

                self.assertEqual(config_utils.find_worktree_main_root(wt), ws)
                self.assertEqual(config_utils.find_project_root(wt), ws)
                self.assertEqual(tickets_mod.find_project_root(wt), ws)

                cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=wt)
                self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
                self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": label})

                cust_res = _run_py(
                    SCRIPTS_DIR / "resolve_customization.py",
                    ["--skill", str(skills_dir / "demo-skill"), "--key", "workflow"],
                    cwd=wt,
                )
                self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
                self.assertEqual(
                    json.loads(cust_res.stdout)["workflow"]["persistent_facts"], ["shipped", f"{label}-override"]
                )

                render_res = _run_py(
                    SCRIPTS_DIR / "render_skill.py",
                    ["--skill", str(skills_dir / "demo-rendered")],
                    cwd=wt,
                )
                self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
                self.assertIn(f"OUT={(ws / '_bmad-output').as_posix()}", render_res.stdout)

    # 6. Git submodule `.git` file lacking `commondir` not misresolving as a worktree
    def test_case_06_git_submodule_lacking_commondir_does_not_misresolve(self):
        sub_src = self.root / "sub-src"
        self._init_repo(sub_src, {"lib.txt": "sub\n"})

        parent = self.root / "parent-repo"
        self._init_repo(parent, {"root.txt": "parent\n"})
        _git(["-c", "protocol.file.allow=always", "submodule", "add", str(sub_src), "vendor/sub"], cwd=parent)
        _git(["commit", "-m", "add submodule"], cwd=parent)

        # Decoy `_bmad/` inside `.git/modules` must never be selected by submodule `.git` gitfile.
        _write(parent / ".git" / "modules" / "_bmad" / "config.toml", '[core]\nproject_name = "decoy"\n')
        sub_dir = parent / "vendor" / "sub"
        self.assertTrue((sub_dir / ".git").is_file())
        self.assertFalse((parent / ".git" / "modules" / "vendor" / "sub" / "commondir").exists())

        self.assertIsNone(config_utils.find_worktree_main_root(sub_dir))
        self.assertIsNone(config_utils.find_project_root(sub_dir))
        self.assertIsNone(tickets_mod.find_project_root(sub_dir))
        self.assertEqual(config_utils.find_project_root(sub_dir, fallback_to_git=True), sub_dir)

        # Submodule inside an out-of-tree linked worktree skips submodule `.git` and finds workspace `_bmad/`.
        ws = self.root / "ws-with-sub"
        _make_full_bmad_fixture(ws, name="ws-sub")
        hosted_repo = ws / "main-repo"
        self._init_repo(hosted_repo, {"root.txt": "parent\n"})
        _git(["-c", "protocol.file.allow=always", "submodule", "add", str(sub_src), "vendor/sub"], cwd=hosted_repo)
        _git(["commit", "-m", "add submodule"], cwd=hosted_repo)
        wt = self.root / "wt-with-sub"
        _git(["worktree", "add", str(wt), "-b", "wt-sub"], cwd=hosted_repo)
        _git(["-c", "protocol.file.allow=always", "submodule", "update", "--init"], cwd=wt)
        wt_sub = wt / "vendor" / "sub"

        self.assertEqual(config_utils.find_worktree_main_root(wt_sub), hosted_repo)
        self.assertEqual(config_utils.find_project_root(wt_sub), ws)
        self.assertEqual(tickets_mod.find_project_root(wt_sub), ws)

    # 7. Branch-local committed `_bmad/` in a worktree beating main-checkout `_bmad/`
    def test_case_07_branch_local_committed_bmad_beats_main_checkout(self):
        ws = self.root / "ws-committed"
        _make_full_bmad_fixture(ws, name="workspace-outer")
        repo = ws / "repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "main-committed"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/demo-skill.toml": '[workflow]\npersistent_facts = ["main-fact"]\n',
            },
        )
        skills_dir = repo / ".agents" / "skills"
        _write(skills_dir / "demo-skill" / "customize.toml", '[workflow]\npersistent_facts = ["shipped"]\n')
        _write(skills_dir / "demo-rendered" / "workflow.md", "PROJ={{ config.core.project_name }}\n")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "commit bmad"], cwd=repo)

        wt = self.root / "wt-branch-local"
        _git(["worktree", "add", str(wt), "-b", "branch-local"], cwd=repo)
        _write(
            wt / "_bmad" / "config.toml",
            '[core]\nproject_name = "branch-local-bmad"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(wt / "_bmad" / "custom" / "demo-skill.toml", '[workflow]\npersistent_facts = ["branch-fact"]\n')
        _git(["add", "_bmad"], cwd=wt)
        _git(["commit", "-m", "branch local bmad"], cwd=wt)

        nested = wt / "src"
        nested.mkdir()

        self.assertEqual(config_utils.find_project_root(nested), wt)
        self.assertEqual(tickets_mod.find_project_root(nested), wt)

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=nested)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.project_name": "branch-local-bmad"})

        cust_res = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-skill"), "--key", "workflow"],
            cwd=nested,
        )
        self.assertEqual(cust_res.returncode, 0, cust_res.stderr)
        self.assertEqual(
            json.loads(cust_res.stdout)["workflow"]["persistent_facts"],
            ["shipped", "workspace-outer-override", "branch-fact"],
        )

        cust_isolated = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-skill"), "--key", "workflow", "--no-workspace"],
            cwd=nested,
        )
        self.assertEqual(cust_isolated.returncode, 0, cust_isolated.stderr)
        self.assertEqual(json.loads(cust_isolated.stdout)["workflow"]["persistent_facts"], ["shipped", "branch-fact"])

        render_res = _run_py(
            SCRIPTS_DIR / "render_skill.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-rendered")],
            cwd=nested,
        )
        self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
        self.assertEqual(render_res.stdout.strip(), "PROJ=branch-local-bmad")

    # 8. Relative `core.output_folder` (`../_bmad-obeya`) falling back to main checkout when missing at worktree
    def test_case_08_relative_output_folder_fallback_preserves_local_and_absolute(self):
        ws = self.root / "oss-layout"
        main_obeya = ws / "_bmad-obeya"
        main_obeya.mkdir(parents=True)
        abs_target = self.root / "abs-obeya"
        abs_target.mkdir(parents=True)

        repo = ws / "bmad-bmm"
        _install_shared_scripts(repo / "_bmad")
        _write(repo / "_bmad" / "custom" / ".gitignore", "*.user.toml\n")
        _write(
            repo / "_bmad" / "config.toml",
            '[core]\nproject_name = "oss"\noutput_folder = "../_bmad-obeya"\nactive_initiative = "init-one"\n',
        )
        skills_dir = repo / ".agents" / "skills"
        shutil.copytree(BMAD_SKILL_SRC, skills_dir / "bmad", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        _write(
            skills_dir / "demo-rendered" / "workflow.md",
            "OUT={{ config.core.output_folder }}|INIT={{ initiative_folder }}\n",
        )
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": (repo / "_bmad" / "config.toml").read_text(encoding="utf-8"),
                "_bmad/custom/.gitignore": "*.user.toml\n",
                ".agents/skills/demo-rendered/workflow.md": (skills_dir / "demo-rendered" / "workflow.md").read_text(
                    encoding="utf-8"
                ),
            },
        )
        _install_shared_scripts(repo / "_bmad")

        wt_parent = self.root / "orca" / "workspaces" / "bmad-bmm"
        wt_parent.mkdir(parents=True)
        wt = wt_parent / "feat-rel"
        _git(["worktree", "add", str(wt), "-b", "feat-rel"], cwd=repo)
        _install_shared_scripts(wt / "_bmad")
        before_toml = (wt / "_bmad" / "config.toml").read_text(encoding="utf-8")

        # Fallback resolves ../_bmad-obeya and {project-root}/../_bmad-obeya to ws/_bmad-obeya.
        self.assertEqual(config_utils.resolve_worktree_path_fallback("../_bmad-obeya", wt), main_obeya)
        self.assertEqual(config_utils.resolve_worktree_path_fallback("{project-root}/../_bmad-obeya", wt), main_obeya)
        self.assertEqual(config_utils.expand_config_path("../_bmad-obeya", project_root=wt), main_obeya.as_posix())
        self.assertEqual(
            config_utils.expand_config_path("{project-root}/../_bmad-obeya", project_root=wt),
            main_obeya.as_posix(),
        )
        # Repo-internal & absolute paths stay untouched.
        self.assertIsNone(config_utils.resolve_worktree_path_fallback("_bmad-output", wt))
        self.assertIsNone(config_utils.resolve_worktree_path_fallback("{project-root}/_bmad-output", wt))
        self.assertIsNone(config_utils.resolve_worktree_path_fallback(abs_target.as_posix(), wt))
        self.assertEqual(config_utils.expand_config_path(abs_target.as_posix(), project_root=wt), abs_target.as_posix())

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.output_folder"], cwd=wt)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        self.assertEqual(json.loads(cfg_res.stdout), {"core.output_folder": main_obeya.as_posix()})

        render_res = _run_py(
            SCRIPTS_DIR / "render_skill.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-rendered")],
            cwd=wt,
        )
        self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
        self.assertEqual(
            render_res.stdout.strip(),
            f"OUT={main_obeya.as_posix()}|INIT={main_obeya.as_posix()}/init-one",
        )

        self.assertEqual(bmad_setup.output_folder(before_toml, wt), main_obeya)
        self.assertEqual(tickets_mod.tickets_root(wt), main_obeya)

        # Running setup.py on wt never mutates _bmad/config.toml and never creates bogus wt_parent/_bmad-obeya.
        setup_res = _run_py(SCRIPTS_DIR / "setup.py", ["--skill", str(skills_dir / "bmad")], cwd=wt)
        self.assertEqual(setup_res.returncode, 0, setup_res.stderr)
        self.assertFalse((wt_parent / "_bmad-obeya").exists())
        self.assertEqual((wt / "_bmad" / "config.toml").read_text(encoding="utf-8"), before_toml)

        # Once a worktree-local match exists, it wins over main-checkout fallback.
        wt_local_obeya = wt_parent / "_bmad-obeya"
        wt_local_obeya.mkdir()
        self.assertIsNone(config_utils.resolve_worktree_path_fallback("../_bmad-obeya", wt))
        self.assertEqual(config_utils.expand_config_path("../_bmad-obeya", project_root=wt), wt_local_obeya.as_posix())
        cfg_local = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.output_folder"], cwd=wt)
        self.assertEqual(cfg_local.returncode, 0, cfg_local.stderr)
        self.assertEqual(json.loads(cfg_local.stdout), {"core.output_folder": "../_bmad-obeya"})
        self.assertEqual(tickets_mod.tickets_root(wt), wt / "../_bmad-obeya")

        # Absolute path config stays untouched.
        _write(wt / "_bmad" / "config.toml", f'[core]\noutput_folder = "{abs_target.as_posix()}"\n')
        cfg_abs = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.output_folder"], cwd=wt)
        self.assertEqual(cfg_abs.returncode, 0, cfg_abs.stderr)
        self.assertEqual(json.loads(cfg_abs.stdout), {"core.output_folder": abs_target.as_posix()})

    # 9. Committed `_bmad/` loading `<main-checkout>/_bmad/custom/config.user.toml` read-only until local exists
    def test_case_09_readonly_main_checkout_user_config_fallback_and_write_isolation(self):
        repo = self.root / "main-repo"
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n",
                "_bmad/config.toml": (
                    '[core]\na = "base"\nb = "base"\nc = "base"\noutput_folder = "{project-root}/_bmad-output"\n'
                ),
                "_bmad/custom/.gitignore": "*.user.toml\n",
                "_bmad/custom/config.toml": '[core]\nb = "team"\nc = "team"\n',
                ".agents/skills/demo-rendered/workflow.md": (
                    "A={{ config.core.a }}|B={{ config.core.b }}|C={{ config.core.c }}\n"
                ),
            },
        )
        main_user_cfg = repo / "_bmad" / "custom" / "config.user.toml"
        main_user_text = '[core]\ncommunication_language = "Nederlands"\nactive_initiative = "desk"\nc = "main-user"\nmain_only = "from-main"\n\n[core.models]\nquick = ["main-quick"]\n'
        _write(main_user_cfg, main_user_text)

        wt = self.root / "wt-user-fallback"
        _git(["worktree", "add", str(wt), "-b", "feat-user-fallback"], cwd=repo)
        wt_user_cfg = wt / "_bmad" / "custom" / "config.user.toml"
        self.assertFalse(wt_user_cfg.exists())

        # Precedence: _bmad/config.toml < _bmad/custom/config.toml < main-checkout config.user.toml.
        merged = config_utils.load_central_config(wt)
        self.assertEqual(merged["core"]["a"], "base")
        self.assertEqual(merged["core"]["b"], "team")
        self.assertEqual(merged["core"]["c"], "main-user")
        self.assertEqual(merged["core"]["main_only"], "from-main")

        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=wt)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        cfg_data = json.loads(cfg_res.stdout)
        self.assertEqual(cfg_data["core"]["c"], "main-user")
        self.assertEqual(cfg_data["core"]["main_only"], "from-main")
        source = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--resolve-languages"], cwd=wt)
        self.assertEqual(source.returncode, 0, source.stderr)
        chat = json.loads(source.stdout)["communication_language"]
        self.assertEqual(chat["value"], "Nederlands")
        self.assertEqual(Path(chat["file"]), main_user_cfg)

        render_res = _run_py(
            SCRIPTS_DIR / "render_skill.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-rendered")],
            cwd=wt,
        )
        self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
        self.assertEqual(render_res.stdout.strip(), "A=base|B=team|C=main-user")

        scan_res = _run_py(SCRIPTS_DIR / "detect_env.py", ["scan"], cwd=wt)
        self.assertEqual(scan_res.returncode, 0, scan_res.stderr)
        scan_data = json.loads(scan_res.stdout)
        self.assertEqual(scan_data["existing"]["tiers"]["quick"], [{"model": "main-quick"}])
        self.assertEqual(Path(scan_data["target_paths"]["project_user_config"]), wt_user_cfg)

        # Writing to worktree never touches main-checkout config.user.toml.
        write_res = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            [
                "write",
                "--scope",
                "project",
                "--project-root",
                str(wt),
                "--input",
                json.dumps({"models": {"quick": ["wt-quick"]}}),
            ],
            cwd=wt,
        )
        self.assertEqual(write_res.returncode, 0, write_res.stderr)
        self.assertTrue(wt_user_cfg.is_file())
        self.assertNotIn("active_initiative", config_utils.load_toml(wt_user_cfg)["core"])
        self.assertEqual(main_user_cfg.read_text(encoding="utf-8"), main_user_text)
        seeded_after_write = config_utils.load_central_config(wt)
        self.assertEqual(seeded_after_write["core"]["main_only"], "from-main")
        self.assertEqual(seeded_after_write["core"]["models"]["quick"], ["wt-quick"])

        # Once <worktree>/_bmad/custom/config.user.toml exists, it takes full precedence (no partial main leakage).
        _write(wt_user_cfg, '[core]\nc = "wt-user"\n')
        merged_after = config_utils.load_central_config(wt)
        self.assertEqual(merged_after["core"]["c"], "wt-user")
        self.assertNotIn("main_only", merged_after["core"])
        self.assertNotIn("communication_language", merged_after["core"])

        # setup.py without --project-root from an out-of-tree worktree with NO local _bmad never silently mutates main.
        untracked_repo = self.root / "untracked-main"
        self._init_repo(untracked_repo)
        skills_dir = _make_full_bmad_fixture(untracked_repo, name="untracked-main")
        wt_no_bmad = self.root / "wt-no-local-bmad"
        _git(["worktree", "add", str(wt_no_bmad), "-b", "feat-no-local"], cwd=untracked_repo)
        main_cfg_before = (untracked_repo / "_bmad" / "config.toml").read_text(encoding="utf-8")

        refused = _run_py(SCRIPTS_DIR / "setup.py", ["--skill", str(skills_dir / "bmad")], cwd=wt_no_bmad)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("--project-root", refused.stderr)
        self.assertEqual((untracked_repo / "_bmad" / "config.toml").read_text(encoding="utf-8"), main_cfg_before)

        # Explicit --project-root <main-checkout> succeeds.
        explicit_ok = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(skills_dir / "bmad"), "--project-root", str(untracked_repo)],
            cwd=wt_no_bmad,
        )
        self.assertEqual(explicit_ok.returncode, 0, explicit_ok.stderr)

        # Symlinked _bmad/ remains rejected in both setup.py and detect_env.py.
        sym_proj = self.root / "sym-proj"
        sym_proj.mkdir()
        try:
            (sym_proj / "_bmad").symlink_to(untracked_repo / "_bmad", target_is_directory=True)
        except OSError:
            return
        with self.assertRaisesRegex(Exception, "symlink"):
            bmad_setup.reject_unusable_bmad(sym_proj)
        with self.assertRaises(OSError):
            detect_env.write_profile({"models": {"quick": ["x"]}}, scope="project", project_root=sym_proj)

    # 10. Hostile sandbox (`0o000` unreadable `commondir` or main checkout and `HOME=/nonexistent`)
    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root bypasses POSIX permission bits")
    def test_case_10_hostile_sandbox_unreadable_boundaries_and_nonexistent_home(self):
        # Poison a separate fake home to confirm zero ~/.bmad/ access anywhere.
        fake_home = self.root / "poison-home"
        _write(fake_home / ".bmad" / "config.toml", '[core]\nproject_name = "poison-proj"\n')
        _write(fake_home / ".bmad" / "custom" / "demo-skill.toml", '[workflow]\npersistent_facts = ["poison-fact"]\n')
        _write(fake_home / ".bmad" / "custom" / "knowledge" / "poison.md", "# Poison Topic\nPOISON KNOWLEDGE\n")
        poison_home_env = {"HOME": str(fake_home), "USERPROFILE": str(fake_home)}
        no_home_env = {"HOME": "/nonexistent-sandbox-home", "USERPROFILE": "/nonexistent-sandbox-home"}

        # Stage external skills outside `repo` so locking `repo` does not lock `--skill` itself.
        external_skills = _install_skills_tree(self.root / "external-skills")

        # 10a. Unreadable commondir & gitdir (tested with both poisoned HOME and nonexistent HOME)
        repo = self.root / "sandbox-repo"
        self._init_repo(repo)
        skills_dir = _make_full_bmad_fixture(repo, name="sandbox")
        wt = self.root / "sandbox-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-sb"], cwd=repo)

        gitdir_text = (wt / ".git").read_text(encoding="utf-8").split(":", 1)[1].strip()
        gitdir = Path(gitdir_text)
        if not gitdir.is_absolute():
            gitdir = (wt / gitdir).resolve()
        commondir_file = gitdir / "commondir"

        chmod(commondir_file, 0o000, deny="R")
        self.addCleanup(chmod, commondir_file, 0o644)
        self.assertIsNone(config_utils.find_worktree_main_root(wt))
        self.assertIsNone(config_utils.find_project_root(wt))
        self.assertIsNone(tickets_mod.find_project_root(wt))

        original = config_utils.project_user_config_path(repo)
        before = original.read_bytes()
        writer = REPO_ROOT / "skills/core-tools/bmad-customize/scripts/working_preferences.py"
        attempt = subprocess.run(
            [sys.executable, "-B", writer, "--project-root", repo],
            cwd=wt,
            env=_git_env(),
            input='{"previous":null,"value":"New"}',
            capture_output=True,
            text=True,
            check=False,
        )
        switch = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            ["write", "--project-root", str(repo), "--input", '{"active_initiative":"new"}'],
            cwd=wt,
        )
        profile = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            ["write", "--project-root", str(repo), "--input", '{"models":{"quick":["demo"]}}'],
            cwd=wt,
        )
        for result in (attempt, switch, profile):
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("active worktree", result.stderr)
        self.assertEqual(original.read_bytes(), before)

        cfg_10a = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=wt, env=poison_home_env)
        self.assertEqual(cfg_10a.returncode, 1)
        self.assertIn("project root not found", cfg_10a.stderr)
        self.assertNotIn("Traceback", cfg_10a.stdout + cfg_10a.stderr)

        cust_10a = _run_py(
            SCRIPTS_DIR / "resolve_customization.py",
            ["--skill", str(external_skills / "demo-skill"), "--key", "workflow"],
            cwd=wt,
            env=poison_home_env,
        )
        self.assertEqual(cust_10a.returncode, 0, cust_10a.stderr)
        self.assertEqual(json.loads(cust_10a.stdout)["workflow"]["persistent_facts"], ["shipped"])

        scan_10a = _run_py(SCRIPTS_DIR / "detect_env.py", ["scan"], cwd=wt, env=poison_home_env)
        self.assertEqual(scan_10a.returncode, 0, scan_10a.stderr)
        scan_10a_data = json.loads(scan_10a.stdout)
        self.assertFalse(scan_10a_data["existing"]["models_configured"])
        self.assertIsNone(scan_10a_data["target_paths"]["project_user_config"])

        know_10a = _run_py(
            SCRIPTS_DIR / "knowledge.py",
            ["--digest", "--skill", str(external_skills / "bmad")],
            cwd=wt,
            env=poison_home_env,
        )
        self.assertEqual(know_10a.returncode, 0, know_10a.stderr)
        self.assertIn("BMad Knowledge Digest", know_10a.stdout)
        self.assertNotIn("Poison Topic", know_10a.stdout)
        chmod(commondir_file, 0o644)

        # Cross-platform PermissionError probe on commondir/gitfile boundaries.
        orig_read_text = Path.read_text

        def _deny_boundary_read(self_path: Path, *args, **kwargs):
            if self_path.name in ("commondir", ".git") or self_path.name == "config.user.toml":
                raise PermissionError(13, "denied", str(self_path))
            return orig_read_text(self_path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", _deny_boundary_read):
            self.assertIsNone(config_utils.find_worktree_main_root(wt))
            self.assertIsNone(config_utils.find_project_root(wt))
            self.assertIsNone(tickets_mod.find_project_root(wt))

        if os.name != "nt":
            chmod(gitdir, 0o000, deny="R,X")
            self.addCleanup(chmod, gitdir, 0o755)
            self.assertIsNone(config_utils.find_worktree_main_root(wt))
            self.assertIsNone(config_utils.find_project_root(wt))
            chmod(gitdir, 0o755)

        # 10b. Unreadable main checkout + unreadable fallback config.user.toml
        main_user_cfg = repo / "_bmad" / "custom" / "config.user.toml"
        chmod(main_user_cfg, 0o000, deny="R")
        self.addCleanup(chmod, main_user_cfg, 0o644)
        # Committed _bmad in wt still loads config.toml & custom/config.toml cleanly when main config.user.toml is 0o000.
        _write(
            wt / "_bmad" / "config.toml",
            '[core]\nproject_name = "wt-safe"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _write(wt / "_bmad" / "custom" / "config.toml", '[core]\nteam = "ok"\n')
        cfg_res = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=wt, env=no_home_env)
        self.assertEqual(cfg_res.returncode, 0, cfg_res.stderr)
        parsed = json.loads(cfg_res.stdout)
        self.assertEqual(parsed["core"]["project_name"], "wt-safe")
        self.assertEqual(parsed["core"]["team"], "ok")
        chmod(main_user_cfg, 0o644)

        if os.name != "nt":
            # Make entire main repo unreadable (0o000) and verify Phase 2 with readable external skills degrades cleanly.
            (wt / "_bmad" / "config.toml").unlink()
            shutil.rmtree(wt / "_bmad")
            chmod(repo, 0o000, deny="R,X")
            self.addCleanup(chmod, repo, 0o755)
            self.assertIsNone(config_utils.find_project_root(wt))
            self.assertIsNone(tickets_mod.find_project_root(wt))

            cfg_10b = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=wt, env=no_home_env)
            self.assertEqual(cfg_10b.returncode, 1)
            self.assertIn("project root not found", cfg_10b.stderr)
            self.assertNotIn("Traceback", cfg_10b.stdout + cfg_10b.stderr)

            cust_10b = _run_py(
                SCRIPTS_DIR / "resolve_customization.py",
                ["--skill", str(external_skills / "demo-skill"), "--key", "workflow"],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(cust_10b.returncode, 0, cust_10b.stderr)
            self.assertEqual(json.loads(cust_10b.stdout)["workflow"]["persistent_facts"], ["shipped"])

            scan_10b = _run_py(SCRIPTS_DIR / "detect_env.py", ["scan"], cwd=wt, env=no_home_env)
            self.assertEqual(scan_10b.returncode, 0, scan_10b.stderr)
            self.assertIsNone(json.loads(scan_10b.stdout)["target_paths"]["project_user_config"])

            startup_10b = _run_py(
                SCRIPTS_DIR / "startup_check.py",
                ["--skill", str(external_skills / "bmad"), "--no-network"],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(startup_10b.returncode, 0, startup_10b.stderr)
            startup_10b_data = json.loads(startup_10b.stdout)
            self.assertTrue(startup_10b_data["action_needed"])
            self.assertIn("missing_bmad", {issue["kind"] for issue in startup_10b_data["local_issues"]})

            know_10b = _run_py(
                SCRIPTS_DIR / "knowledge.py",
                ["--digest", "--skill", str(external_skills / "bmad")],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(know_10b.returncode, 0, know_10b.stderr)
            self.assertIn("BMad Knowledge Digest", know_10b.stdout)
            chmod(repo, 0o755)

            # Explicit unreadable --project-root under 0o000 parent returns cleanly with zero tracebacks.
            locked_parent = self.root / "locked-parent"
            locked_parent.mkdir()
            chmod(locked_parent, 0o000, deny="R,X")
            self.addCleanup(chmod, locked_parent, 0o755)
            locked_child = locked_parent / "proj"

            for script_name, args, expect_no_writing in (
                ("resolve_config.py", ["--project-root", str(locked_child)], False),
                (
                    "resolve_customization.py",
                    ["--skill", str(external_skills / "demo-skill"), "--project-root", str(locked_child)],
                    False,
                ),
                ("detect_env.py", ["scan", "--project-root", str(locked_child)], True),
                (
                    "setup.py",
                    ["--skill", str(external_skills / "bmad"), "--status", "--project-root", str(locked_child)],
                    True,
                ),
            ):
                res = _run_py(SCRIPTS_DIR / script_name, args, cwd=wt, env=no_home_env)
                self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
                self.assertTrue(res.stderr.startswith("error: "), res.stderr)
                self.assertNotIn("Traceback", res.stdout + res.stderr)
                if expect_no_writing:
                    self.assertNotIn("writing", res.stderr.lower())

        # Unreadable --models-json triggers PermissionError on classify-models with "reading" wording.
        models_file = self.root / "unreadable-models.json"
        _write(models_file, '["claude-sonnet-4"]')
        chmod(models_file, 0o000, deny="R")
        self.addCleanup(chmod, models_file, 0o644)
        classify_denied = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            [
                "classify-models",
                "--skill",
                str(external_skills / "bmad"),
                "--harness",
                "claude",
                "--models-json",
                str(models_file),
            ],
            cwd=wt,
            env=no_home_env,
        )
        self.assertEqual(classify_denied.returncode, 1, classify_denied.stdout + classify_denied.stderr)
        self.assertIn("permission denied reading", classify_denied.stderr.lower())
        self.assertNotIn("writing", classify_denied.stderr.lower())
        self.assertNotIn("Traceback", classify_denied.stderr)
        chmod(models_file, 0o644)

        if os.name != "nt":
            know_locked_with_skill = _run_py(
                SCRIPTS_DIR / "knowledge.py",
                ["--digest", "--skill", str(external_skills / "bmad"), "--project-root", str(locked_child)],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(know_locked_with_skill.returncode, 0, know_locked_with_skill.stderr)
            self.assertIn("BMad Knowledge Digest", know_locked_with_skill.stdout)
            self.assertNotIn("Traceback", know_locked_with_skill.stdout + know_locked_with_skill.stderr)

            know_locked_only = _run_py(
                SCRIPTS_DIR / "knowledge.py",
                ["--digest", "--project-root", str(locked_child)],
                cwd=wt,
                env=no_home_env,
            )
            self.assertNotEqual(know_locked_only.returncode, 0)
            self.assertNotIn("Traceback", know_locked_only.stdout + know_locked_only.stderr)
            chmod(locked_parent, 0o755)

        # 10c. Write-locked target outside sandbox returns actionable error with zero tracebacks.
        locked = self.root / "locked-target"
        locked.mkdir()
        _make_full_bmad_fixture(locked, name="locked")
        chmod(locked / "_bmad" / "custom" / "config.user.toml", 0o444, deny="W")
        self.addCleanup(chmod, locked / "_bmad" / "custom" / "config.user.toml", 0o644)
        if os.name != "nt":
            chmod(locked / "_bmad" / "custom", 0o555, deny="WD,AD")
            self.addCleanup(chmod, locked / "_bmad" / "custom", 0o755)

        write_denied = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            [
                "write",
                "--scope",
                "project",
                "--project-root",
                str(locked),
                "--input",
                json.dumps({"models": {"quick": ["x"]}}),
            ],
            cwd=wt,
            env=no_home_env,
        )
        self.assertEqual(write_denied.returncode, 1)
        self.assertIn("permission denied writing", write_denied.stderr.lower())
        self.assertNotIn("Traceback", write_denied.stderr)

        if os.name != "nt":
            chmod(locked, 0o555, deny="WD,AD")
            self.addCleanup(chmod, locked, 0o755)
            chmod(locked / "_bmad", 0o555, deny="WD,AD")
            self.addCleanup(chmod, locked / "_bmad", 0o755)

            render_denied = _run_py(
                SCRIPTS_DIR / "render_skill.py",
                ["--skill", str(skills_dir / "demo-rendered"), "--project-root", str(locked)],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(render_denied.returncode, 1)
            self.assertTrue(render_denied.stdout.startswith("HALT:"), render_denied.stdout)
            self.assertIn("permission denied", render_denied.stdout.lower())
            self.assertNotIn("Traceback", render_denied.stdout + render_denied.stderr)

            setup_denied = _run_py(
                SCRIPTS_DIR / "setup.py",
                ["--skill", str(skills_dir / "bmad"), "--project-root", str(locked)],
                cwd=wt,
                env=no_home_env,
            )
            self.assertEqual(setup_denied.returncode, 1)
            self.assertTrue(setup_denied.stderr.startswith("error: "))
            self.assertIn("denied", setup_denied.stderr.lower())
            self.assertEqual(len(setup_denied.stderr.splitlines()), 1)
            self.assertNotIn("Traceback", setup_denied.stderr)

    def test_setup_reads_main_checkout_user_config_for_user_questions_without_mutating_main(self):
        repo = self.root / "setup-fallback-repo"
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n_bmad/render/\n",
                "_bmad/config.toml": CONFIG_TEMPLATE.replace("{directory_name}", repo.name),
                "_bmad/custom/.gitignore": "*.user.toml\n",
            },
        )
        skills_dir = _install_skills_tree(repo / ".agents" / "skills")
        # Add a module declaring a scope="user" config question.
        _write(
            skills_dir / "bmod-custommod" / "bmod.toml",
            '[bmod]\ncode = "custommod"\nversion = "1.0.0"\nupdate_source = "plugin:local-test"\nskills = ["custom-agent"]\n\n'
            '[[bmod.config_questions]]\nkey = "personal_pref"\nprompt = "Pref?"\ndefault = "auto"\nscope = "user"\n',
        )
        _write(
            skills_dir / "custom-agent" / "SKILL.md",
            "---\nname: custom-agent\ndescription: 'Custom agent. Use when testing.'\n---\nBody.\n",
        )
        _write(
            skills_dir / "custom-agent" / "bmod.toml",
            '[skill]\nbmod = "bmod-custommod"\nsource = "plugin:local-test"\n\n[skill.help]\nphase = "anytime"\nwhen = "Custom"\n',
        )
        _install_shared_scripts(repo / "_bmad")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "commit bmad + skills"], cwd=repo)

        main_user_cfg = repo / "_bmad" / "custom" / "config.user.toml"
        main_user_text = (
            '[core]\noutput_folder = "{project-root}/_bmad-output"\nactive_initiative = "init-main"\n\n'
            '[modules.custommod]\npersonal_pref = "from-main"\n'
        )
        _write(main_user_cfg, main_user_text)

        wt = self.root / "wt-setup-fallback"
        _git(["worktree", "add", str(wt), "-b", "feat-setup-fallback"], cwd=repo)
        wt_skills = wt / ".agents" / "skills"
        wt_user_cfg = wt / "_bmad" / "custom" / "config.user.toml"
        self.assertFalse(wt_user_cfg.exists())

        setup_check_mod = _load_module("bmad_setup_check_worktree_tests", SCRIPTS_DIR / "setup_check.py")
        self.assertEqual(setup_check_mod.owed(wt_skills / "custom-agent", wt, roots=(wt_skills,)), [])

        list_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt_skills / "bmad"), "--list-config-questions"],
            cwd=wt,
        )
        self.assertEqual(list_res.returncode, 0, list_res.stderr)
        self.assertEqual(json.loads(list_res.stdout), [])

        status_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt_skills / "bmad"), "--status"],
            cwd=wt,
        )
        self.assertEqual(status_res.returncode, 0, status_res.stderr)
        self.assertEqual(json.loads(status_res.stdout)["pending_questions"], [])

        # Running setup repair in wt must neither re-ask personal_pref nor materialize a sparse local config.user.toml.
        repair_res = _run_py(SCRIPTS_DIR / "setup.py", ["--skill", str(wt_skills / "bmad")], cwd=wt)
        self.assertEqual(repair_res.returncode, 0, repair_res.stderr)
        repair_data = json.loads(repair_res.stdout)
        self.assertEqual(repair_data["pending_questions"], [])
        self.assertEqual(repair_data["answers"]["custommod"][0]["value"], "from-main")
        self.assertFalse(wt_user_cfg.exists())
        self.assertEqual(main_user_cfg.read_text(encoding="utf-8"), main_user_text)

    def test_startup_check_refuses_implicit_cross_boundary_writes_and_allows_explicit(self):
        repo = self.root / "startup-untracked-main"
        self._init_repo(repo)
        skills_dir = _make_full_bmad_fixture(repo, name="startup-main")
        wt = self.root / "startup-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-startup"], cwd=repo)

        state_file = repo / "_bmad" / "custom" / "bmad-state.user.toml"
        self.assertFalse(state_file.exists())

        for extra in (["--mark-onboarded"], ["--dismiss", "core-tools=0.0.1"], ["--dismiss-all", "--no-network"]):
            denied = _run_py(
                SCRIPTS_DIR / "startup_check.py",
                ["--skill", str(skills_dir / "bmad"), *extra],
                cwd=wt,
            )
            self.assertEqual(denied.returncode, 1, denied.stdout + denied.stderr)
            self.assertIn("--project-root", denied.stderr)
            self.assertFalse(state_file.exists())

        explicit = _run_py(
            SCRIPTS_DIR / "startup_check.py",
            ["--skill", str(skills_dir / "bmad"), "--project-root", str(repo), "--mark-onboarded"],
            cwd=wt,
        )
        self.assertEqual(explicit.returncode, 0, explicit.stderr)
        self.assertTrue(json.loads(explicit.stdout)["persisted"])
        self.assertTrue(state_file.is_file())

    def test_render_skill_prefers_branch_local_bmad_over_invoked_main_script(self):
        repo = self.root / "render-prec-main"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "main-loses"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/config.user.toml": '[core]\nuser_marker = "main-user"\n',
                ".agents/skills/demo-rendered/SKILL.md": "---\nname: demo-rendered\ndescription: 'R'\n---\n",
                ".agents/skills/demo-rendered/workflow.md": "PROJ={{ config.core.project_name }}\n",
            },
        )
        _install_shared_scripts(repo / "_bmad")

        wt = self.root / "render-prec-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-prec"], cwd=repo)
        _install_shared_scripts(wt / "_bmad")
        _write(
            wt / "_bmad" / "config.toml",
            '[core]\nproject_name = "branch-wins"\noutput_folder = "{project-root}/_bmad-output"\n',
        )
        _git(["add", "_bmad/config.toml"], cwd=wt)
        _git(["commit", "-m", "branch bmad"], cwd=wt)

        # Invoke main checkout's installed render_skill.py from inside wt without --project-root.
        res = _run_py(
            repo / "_bmad" / "scripts" / "render_skill.py",
            ["--skill", str(wt / ".agents" / "skills" / "demo-rendered")],
            cwd=wt,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertEqual(res.stdout.strip(), "PROJ=branch-wins")

    def test_monorepo_subdirectory_preserves_offset_for_path_and_user_config_fallbacks(self):
        repo = self.root / "monorepo"
        shared_obeya = repo / "apps" / "shared-obeya"
        shared_obeya.mkdir(parents=True)
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n**/custom/*.user.toml\n",
                "apps/web/_bmad/config.toml": '[core]\nproject_name = "web"\noutput_folder = "../shared-obeya"\n',
                "apps/web/_bmad/custom/.gitignore": "*.user.toml\n",
            },
        )
        _install_shared_scripts(repo / "apps" / "web" / "_bmad")
        # Root decoy user config must NOT leak into apps/web.
        _write(repo / "_bmad" / "custom" / "config.user.toml", '[core]\nuser_marker = "root-decoy"\n')
        _write(repo / "apps" / "web" / "_bmad" / "custom" / "config.user.toml", '[core]\nuser_marker = "web-user"\n')

        wt = self.root / "monorepo-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-mono"], cwd=repo)
        wt_web = wt / "apps" / "web"
        _install_shared_scripts(wt_web / "_bmad")

        self.assertEqual(config_utils.find_project_root(wt_web), wt_web)
        self.assertEqual(
            config_utils.worktree_fallback_user_config_path(wt_web),
            repo / "apps" / "web" / "_bmad" / "custom" / "config.user.toml",
        )
        self.assertEqual(config_utils.load_central_config(wt_web)["core"]["user_marker"], "web-user")
        self.assertEqual(config_utils.resolve_worktree_path_fallback("../shared-obeya", wt_web), shared_obeya)
        self.assertEqual(tickets_mod.tickets_root(wt_web), shared_obeya)

    def test_gitfile_relative_crlf_and_malformed_edge_cases(self):
        repo = self.root / "edge-repo"
        self._init_repo(repo)
        skills_dir = _make_full_bmad_fixture(repo, name="edge-main")
        wt = self.root / "edge-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-edge"], cwd=repo)

        raw_gitdir = Path((wt / ".git").read_text(encoding="utf-8").split(":", 1)[1].strip())
        gitdir_abs = raw_gitdir if raw_gitdir.is_absolute() else (wt / raw_gitdir).resolve()
        rel_gitdir = os.path.relpath(gitdir_abs, wt)
        # CRLF + leading blank lines + relative gitdir + multiline CRLF commondir.
        # Unlink first so Windows FILE_ATTRIBUTE_HIDDEN on git-created `.git` never raises PermissionError.
        for path in (wt / ".git", gitdir_abs / "commondir"):
            if path.exists():
                os.chmod(path, 0o600)
                path.unlink()
        (wt / ".git").write_bytes(f"\r\n\r\ngitdir: {rel_gitdir}\r\n".encode())
        (gitdir_abs / "commondir").write_bytes(b"\r\n../..\r\nextra-ignored\r\n")

        self.assertEqual(config_utils.find_worktree_main_root(wt), repo)
        self.assertEqual(config_utils.find_project_root(wt), repo)
        self.assertEqual(tickets_mod.find_project_root(wt), repo)

        # Malformed synthetic worktree gitfiles never raise unhandled exceptions.
        for name, dotgit_bytes in (
            ("no-prefix", b"not-gitdir: /tmp/foo\n"),
            ("empty-gitdir", b"gitdir:   \n"),
            ("invalid-utf8", b"\xff\xfe\x00\x00"),
            ("missing-commondir", f"gitdir: {self.root / 'no-common-dir'}\n".encode()),
        ):
            bad_dir = self.root / f"bad-{name}"
            bad_dir.mkdir()
            if name == "missing-commondir":
                (self.root / "no-common-dir").mkdir()
            (bad_dir / ".git").write_bytes(dotgit_bytes)
            self.assertIsNone(config_utils.find_worktree_main_root(bad_dir))
            self.assertIsNone(config_utils.find_project_root(bad_dir))

        # Keep existing skills_dir valid before test exits.
        self.assertTrue((skills_dir / "bmad").is_dir())

    def test_empty_local_user_config_overrides_and_broken_symlink_does_not_fallback(self):
        repo = self.root / "empty-local-repo"
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n",
                "_bmad/config.toml": '[core]\nc = "base"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/.gitignore": "*.user.toml\n",
                "_bmad/custom/config.toml": '[core]\nc = "team"\n',
            },
        )
        _install_skills_tree(repo / ".agents" / "skills")
        _install_shared_scripts(repo / "_bmad")
        _write(repo / "_bmad" / "custom" / "config.user.toml", '[core]\nc = "main-user"\nmain_only = "leak"\n')

        wt = self.root / "empty-local-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-empty-local"], cwd=repo)
        wt_user = wt / "_bmad" / "custom" / "config.user.toml"

        # 0-byte empty local config.user.toml completely shadows main-checkout config.user.toml.
        _write(wt_user, "")
        merged_empty = config_utils.load_central_config(wt)
        self.assertEqual(merged_empty["core"]["c"], "team")
        self.assertNotIn("main_only", merged_empty["core"])
        self.assertIsNone(config_utils.worktree_fallback_user_config_path(wt))

        # Broken symlink at local config.user.toml must never silently fall back to main-checkout.
        wt_user.unlink()
        try:
            wt_user.symlink_to(wt / "_bmad" / "custom" / "nonexistent-target.toml")
        except OSError:
            return
        merged_sym = config_utils.load_central_config(wt)
        self.assertEqual(merged_sym["core"]["c"], "team")
        self.assertNotIn("main_only", merged_sym["core"])
        self.assertIsNone(config_utils.worktree_fallback_user_config_path(wt))
        with self.assertRaisesRegex(Exception, "not a file"):
            bmad_setup.effective_user_config(wt)

    def test_resolve_config_sources_destinations_fallback_and_non_path_fields_preserved(self):
        ws = self.root / "routed-ws"
        main_notes = ws / "shared-notes"
        main_handoffs = ws / "shared-handoffs"
        design_doc = ws / "brand" / "DESIGN.md"
        main_notes.mkdir(parents=True)
        main_handoffs.mkdir(parents=True)
        _write(design_doc, "# Design System\n")

        repo = ws / "repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": (
                    '[core]\nproject_name = "routed"\noutput_folder = "{project-root}/_bmad-output"\n'
                    'desc = "../shared-notes"\n\n'
                    '[modules.core-tools]\ndesign_system = "../brand/DESIGN.md"\n\n'
                    '[core.knowledge_sources.local_notes]\nkind = "path"\ntarget = "../shared-notes"\n\n'
                    '[core.knowledge_sources.web_doc]\nkind = "url"\ntarget = "../shared-notes"\n\n'
                    '[core.artifact_destinations.handoff]\nkind = "path"\ntarget = "../shared-handoffs"\nfor = ["*"]\n'
                ),
            },
        )

        wt_parent = self.root / "isolated" / "worktrees"
        wt_parent.mkdir(parents=True)
        wt = wt_parent / "feat-routed"
        _git(["worktree", "add", str(wt), "-b", "feat-routed"], cwd=repo)

        res = _run_py(
            SCRIPTS_DIR / "resolve_config.py",
            [
                "--resolve-sources",
                "--resolve-destinations",
                "--key",
                "core.desc",
                "--key",
                "modules.core-tools.design_system",
            ],
            cwd=wt,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertEqual(data["core.desc"], "../shared-notes")
        self.assertEqual(data["modules.core-tools.design_system"], design_doc.as_posix())

        src_by_id = {entry["id"]: entry for entry in data["knowledge_sources"]["sources"]}
        self.assertEqual(src_by_id["local_notes"]["resolved_target"], main_notes.as_posix())
        self.assertEqual(src_by_id["web_doc"]["target"], "../shared-notes")
        self.assertNotIn("resolved_target", src_by_id["web_doc"])

        dest_by_id = {entry["id"]: entry for entry in data["artifact_destinations"]["destinations"]}
        self.assertEqual(dest_by_id["handoff"]["resolved_target"], main_handoffs.as_posix())

    def test_detect_env_write_scope_team_isolation_and_submodule_in_normal_parent_repo(self):
        repo = self.root / "team-iso-repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "team-iso"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/config.toml": '[core]\noriginal_team = "keep"\n',
            },
        )
        main_team_before = (repo / "_bmad" / "custom" / "config.toml").read_text(encoding="utf-8")

        wt = self.root / "team-iso-wt"
        _git(["worktree", "add", str(wt), "-b", "feat-team-iso"], cwd=repo)
        shared_dir = self.root / "shared-src"
        shared_dir.mkdir()

        write_team = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            [
                "write",
                "--scope",
                "team",
                "--project-root",
                str(wt),
                "--input",
                json.dumps(
                    {
                        "knowledge_sources": {
                            "team_notes": {"kind": "path", "target": str(shared_dir)},
                        }
                    }
                ),
            ],
            cwd=wt,
        )
        self.assertEqual(write_team.returncode, 0, write_team.stderr)
        self.assertEqual((repo / "_bmad" / "custom" / "config.toml").read_text(encoding="utf-8"), main_team_before)
        self.assertIn("team_notes", (wt / "_bmad" / "custom" / "config.toml").read_text(encoding="utf-8"))

        # Submodule inside a normal repo that HAS parent/_bmad resolves parent via Phase 1.
        sub_src = self.root / "normal-sub-src"
        self._init_repo(sub_src, {"lib.txt": "ok\n"})
        _git(["-c", "protocol.file.allow=always", "submodule", "add", str(sub_src), "vendor/sub"], cwd=repo)
        _git(["commit", "-m", "add sub"], cwd=repo)
        self.assertEqual(config_utils.find_project_root(repo / "vendor" / "sub"), repo)

    def test_tickets_cli_and_sibling_clis_from_out_of_tree_worktree(self):
        # 1) Committed _bmad with relative ../_bmad-obeya resolved end-to-end via tickets.py CLI.
        ws = self.root / "cli-obeya-ws"
        init_dir = ws / "_bmad-obeya" / "init-cli"
        epic_dir = init_dir / "tickets" / "epic-demo"
        (epic_dir / "tickets").mkdir(parents=True)
        _write(init_dir / "init-cli.md", "---\ntype: initiative\n---\n# CLI Init\n")
        _write(epic_dir / "epic-demo.md", "---\ntype: epic\nafter: []\n---\n# Demo\n")
        _write(
            epic_dir / "tickets" / "tickets.toml",
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "S1"\nstatus = "ready-for-dev"\nafter = []\nhitl = false\nrisk = "low"\n',
        )

        repo = ws / "repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "tk"\noutput_folder = "../_bmad-obeya"\nactive_initiative = "init-cli"\n',
                "_bmad/custom/ticketing-store-config.toml": '[tickets]\nstore = "repo"\n',
            },
        )
        _install_shared_scripts(repo / "_bmad")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "init repo"], cwd=repo)

        wt = self.root / "wt-tickets-cli"
        _git(["worktree", "add", str(wt), "-b", "feat-tk-cli"], cwd=repo)
        _install_shared_scripts(wt / "_bmad")

        tk_res = _run_py(TICKETS_SCRIPT, ["status"], cwd=wt)
        self.assertEqual(tk_res.returncode, 0, tk_res.stderr)
        tk_data = json.loads(tk_res.stdout)
        self.assertEqual(tk_data["tickets"][0]["title"], "S1")

        # 2) Workspace _bmad above repo resolved via Phase 2 by tickets.py, modules.py catalog, and roster.py.
        ws2 = self.root / "cli-ws2"
        skills_dir = _make_full_bmad_fixture(ws2, name="ws2")
        _write(
            skills_dir / "bmod-core-tools" / "roster.toml",
            '[[members]]\ncode = "bmad"\nskill = "bmad"\nname = "Guide"\ntitle = "Advisor"\n',
        )
        _write(
            ws2 / "_bmad" / "config.toml",
            '[core]\nproject_name = "ws2"\noutput_folder = "{project-root}/_bmad-output"\n[agents.custom_only]\nname = "LocalCustom"\ntitle = "Custom"\n',
        )
        repo2 = ws2 / "repo2"
        self._init_repo(repo2)
        wt2 = self.root / "wt-sibling-cli"
        _git(["worktree", "add", str(wt2), "-b", "feat-sib"], cwd=repo2)

        mod_res = _run_py(SCRIPTS_DIR / "modules.py", ["catalog", "--skill", str(skills_dir / "bmad")], cwd=wt2)
        self.assertEqual(mod_res.returncode, 0, mod_res.stderr)
        mod_data = json.loads(mod_res.stdout)
        self.assertEqual(mod_data["installed"][0]["scope"], "project")

        ros_res = _run_py(SCRIPTS_DIR / "roster.py", ["--skill", str(skills_dir / "bmad")], cwd=wt2)
        self.assertEqual(ros_res.returncode, 0, ros_res.stderr)
        ros_data = json.loads(ros_res.stdout)
        self.assertIn("custom_only", ros_data["members"])
        self.assertNotIn("custom_only", ros_data["agents"])

    def test_setup_seeds_worktree_user_config_from_main_checkout_fallback(self):
        repo = self.root / "seed-setup-repo"
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n",
                "_bmad/config.toml": '[core]\nproject_name = "seed-setup"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/.gitignore": "*.user.toml\n",
            },
        )
        skills_dir = _install_skills_tree(repo / ".agents" / "skills")
        extra_src_toml = json.dumps(f"file:{(self.root / 'extra-src').as_posix()}", ensure_ascii=False)
        # Add a second module with a user-scope question (`new_user_key`).
        _write(
            skills_dir / "bmod-extra" / "bmod.toml",
            f'[bmod]\ncode = "extra"\nversion = "1.0.0"\nupdate_source = {extra_src_toml}\n'
            'skills = ["extra-skill"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "new_user_key"\nprompt = "Personal key?"\nscope = "user"\ndefault = "default-val"\n',
        )
        _write(
            skills_dir / "extra-skill" / "SKILL.md",
            "---\nname: extra-skill\ndescription: 'Extra. Use when testing.'\n---\n\nBody.\n",
        )
        _write(
            skills_dir / "extra-skill" / "bmod.toml",
            f'[skill]\nbmod = "bmod-extra"\nsource = {extra_src_toml}\n',
        )
        _install_shared_scripts(repo / "_bmad")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "committed bmad with extra user question"], cwd=repo)

        main_user_cfg = repo / "_bmad" / "custom" / "config.user.toml"
        main_user_text = (
            '[core]\nuser_marker = "keep-me"\nactive_initiative = "original"\n\n[core.models]\nquick = ["main-quick"]\n\n'
            '[modules.demo]\nuser_pref = "inherited-pref"\n'
        )
        _write(main_user_cfg, main_user_text)

        wt = self.root / "wt-seed-setup"
        _git(["worktree", "add", str(wt), "-b", "feat-seed-setup"], cwd=repo)
        wt_user_cfg = wt / "_bmad" / "custom" / "config.user.toml"
        self.assertFalse(wt_user_cfg.exists())

        answers_file = self.root / "extra-answers.toml"
        _write(answers_file, '[modules.extra]\nnew_user_key = "custom-wt-val"\n')
        res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt / ".agents" / "skills" / "bmad"), "--module-answers", str(answers_file)],
            cwd=wt,
        )
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertTrue(wt_user_cfg.is_file())
        self.assertNotIn("active_initiative", config_utils.load_toml(wt_user_cfg)["core"])
        self.assertEqual(main_user_cfg.read_text(encoding="utf-8"), main_user_text)

        merged_wt = config_utils.load_central_config(wt)
        self.assertEqual(merged_wt["core"]["user_marker"], "keep-me")
        self.assertEqual(merged_wt["core"]["models"]["quick"], ["main-quick"])
        self.assertEqual(merged_wt["modules"]["demo"]["user_pref"], "inherited-pref")
        self.assertEqual(merged_wt["modules"]["extra"]["new_user_key"], "custom-wt-val")

        wt_detect = self.root / "wt-seed-detect"
        _git(["worktree", "add", str(wt_detect), "-b", "feat-seed-detect"], cwd=repo)
        wt_detect_user_cfg = wt_detect / "_bmad" / "custom" / "config.user.toml"
        self.assertFalse(wt_detect_user_cfg.exists())

        detect_payload = self.root / "detect-payload.json"
        _write(detect_payload, json.dumps({"capabilities": {"subagents": True}}))
        detect_res = _run_py(
            SCRIPTS_DIR / "detect_env.py",
            ["write", "--scope", "project", "--project-root", str(wt_detect), "--input", str(detect_payload)],
            cwd=wt_detect,
        )
        self.assertEqual(detect_res.returncode, 0, detect_res.stdout + detect_res.stderr)
        self.assertTrue(wt_detect_user_cfg.is_file())
        self.assertEqual(main_user_cfg.read_text(encoding="utf-8"), main_user_text)

        self.assertNotIn("active_initiative", config_utils.load_toml(wt_detect_user_cfg)["core"])
        merged_detect = config_utils.load_central_config(wt_detect)
        self.assertEqual(merged_detect["core"]["user_marker"], "keep-me")
        self.assertEqual(merged_detect["core"]["models"]["quick"], ["main-quick"])
        self.assertEqual(merged_detect["modules"]["demo"]["user_pref"], "inherited-pref")
        self.assertIs(merged_detect["core"]["capabilities"]["subagents"], True)

    def test_list_templates_and_load_customization_resolve_worktree_library_fallback(self):
        ws = self.root / "tpl-ws"
        shared_tpl_dir = ws / "shared-templates"
        _write(
            shared_tpl_dir / "template-shared-doc.md",
            '---\ntemplate: shared-doc\ndescription: "Shared sibling template"\n---\n\n# {title}\n\n## Overview\n',
        )

        repo = ws / "repo"
        self._init_repo(
            repo,
            {
                "_bmad/config.toml": '[core]\nproject_name = "tpl-wt"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/bmad-facilitate.toml": '[workflow]\ntemplate_libraries = ["{project-root}/../shared-templates"]\n',
            },
        )
        skill_dir = repo / ".agents" / "skills" / "bmad-facilitate"
        _write(skill_dir / "customize.toml", '[workflow]\ntemplate_libraries = ["{skill-root}/assets"]\n')
        _write(skill_dir / "assets" / ".gitkeep", "")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "init template repo"], cwd=repo)

        wt_parent = self.root / "isolated-tpl-wts"
        wt_parent.mkdir()
        wt = wt_parent / "wt-tpl"
        _git(["worktree", "add", str(wt), "-b", "feat-tpl"], cwd=repo)

        custom = config_utils.load_customization(wt, wt / ".agents" / "skills" / "bmad-facilitate")
        self.assertEqual(custom["workflow"]["template_libraries"], ["{skill-root}/assets", shared_tpl_dir.as_posix()])

        # Works both with explicit `--project-root wt` and when omitted from cwd=wt.
        for args in (
            [
                "--libraries-of",
                str(wt / ".agents" / "skills" / "bmad-facilitate"),
                "--project-root",
                str(wt),
                "--brief",
            ],
            ["--libraries-of", str(wt / ".agents" / "skills" / "bmad-facilitate"), "--brief"],
        ):
            res = _run_py(SCRIPTS_DIR / "list_templates.py", args, cwd=wt)
            self.assertEqual(res.returncode, 0, res.stderr)
            data = json.loads(res.stdout)
            self.assertEqual(data["missing"], [])
            self.assertEqual([t["id"] for t in data["templates"]], ["shared-doc"])

    def test_seed_read_failure_blocks_write_and_setup_creates_private_user_config(self):
        repo = self.root / "strict-seed-repo"
        self._init_repo(
            repo,
            {
                ".gitignore": "_bmad/custom/*.user.toml\n",
                "_bmad/config.toml": '[core]\nproject_name = "strict-seed"\noutput_folder = "{project-root}/_bmad-output"\n',
                "_bmad/custom/.gitignore": "*.user.toml\n",
            },
        )
        skills_dir = _install_skills_tree(repo / ".agents" / "skills")
        extra_src_toml = json.dumps(f"file:{(self.root / 'strict-extra-src').as_posix()}", ensure_ascii=False)
        _write(
            skills_dir / "bmod-extra" / "bmod.toml",
            f'[bmod]\ncode = "extra"\nversion = "1.0.0"\nupdate_source = {extra_src_toml}\n'
            'skills = ["extra-skill"]\npre_install_message = ""\npost_install_message = ""\n'
            '[[bmod.config_questions]]\nkey = "new_user_key"\nprompt = "Personal key?"\nscope = "user"\ndefault = "default-val"\n',
        )
        _write(
            skills_dir / "extra-skill" / "SKILL.md",
            "---\nname: extra-skill\ndescription: 'Extra. Use when testing.'\n---\n\nBody.\n",
        )
        _write(
            skills_dir / "extra-skill" / "bmod.toml",
            f'[skill]\nbmod = "bmod-extra"\nsource = {extra_src_toml}\n',
        )
        _install_shared_scripts(repo / "_bmad")
        _git(["add", "."], cwd=repo)
        _git(["commit", "-m", "committed bmad with user question"], cwd=repo)

        main_user_cfg = repo / "_bmad" / "custom" / "config.user.toml"
        _write(main_user_cfg, '[core]\noutput_folder = "inherited-out"\nuser_marker = "keep-me"\n')

        # 1. Setup inheriting core.output_folder without adding user answers reports main file path, not local.
        wt_inherit = self.root / "wt-inherit-report"
        _git(["worktree", "add", str(wt_inherit), "-b", "feat-inherit-report"], cwd=repo)
        inherit_answers = self.root / "inherit-answers.toml"
        _write(inherit_answers, '[modules.extra]\nnew_user_key = "v"\n')
        # Remove the user question first on wt_inherit by clearing extra module so setup writes nothing to user config.
        _write(
            wt_inherit / ".agents" / "skills" / "bmod-extra" / "bmod.toml",
            f'[bmod]\ncode = "extra"\nversion = "1.0.0"\nupdate_source = {extra_src_toml}\n'
            'skills = ["extra-skill"]\npre_install_message = ""\npost_install_message = ""\n',
        )
        inherit_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt_inherit / ".agents" / "skills" / "bmad")],
            cwd=wt_inherit,
        )
        self.assertEqual(inherit_res.returncode, 0, inherit_res.stdout + inherit_res.stderr)
        self.assertFalse((wt_inherit / "_bmad" / "custom" / "config.user.toml").exists())
        inherit_data = json.loads(inherit_res.stdout)
        out_entry = next(item for item in inherit_data["answers"]["core"] if item["key"] == "output_folder")
        self.assertEqual(out_entry["value"], "inherited-out")
        self.assertNotEqual(out_entry["file"], "_bmad/custom/config.user.toml")
        self.assertIn("config.user.toml", out_entry["file"])

        # 2. On POSIX, setup creates seeded config.user.toml with owner-only mode 0600 (even when main was 0644).
        wt_perm = self.root / "wt-perm-seed"
        _git(["worktree", "add", str(wt_perm), "-b", "feat-perm-seed"], cwd=repo)
        wt_perm_user_cfg = wt_perm / "_bmad" / "custom" / "config.user.toml"
        perm_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt_perm / ".agents" / "skills" / "bmad"), "--module-answers", str(inherit_answers)],
            cwd=wt_perm,
        )
        self.assertEqual(perm_res.returncode, 0, perm_res.stdout + perm_res.stderr)
        if os.name != "nt":
            self.assertEqual(os.stat(wt_perm_user_cfg).st_mode & 0o777, 0o600)

        # 3. Unreadable main seed aborts detect_env write and setup user write without creating partial local config,
        # while read-only resolve_config / detect_env scan stay tolerant.
        wt_blocked = self.root / "wt-blocked-seed"
        _git(["worktree", "add", str(wt_blocked), "-b", "feat-blocked-seed"], cwd=repo)
        wt_blocked_user_cfg = wt_blocked / "_bmad" / "custom" / "config.user.toml"
        answers_file = self.root / "blocked-answers.toml"
        _write(answers_file, '[modules.extra]\nnew_user_key = "override-attempt"\n')
        detect_payload = self.root / "blocked-detect.json"
        _write(detect_payload, json.dumps({"capabilities": {"subagents": True}}))

        orig_read_text = Path.read_text

        def _deny_seed_read(self_path: Path, *args, **kwargs):
            if self_path.resolve() == main_user_cfg.resolve():
                raise PermissionError(13, "denied", str(self_path))
            return orig_read_text(self_path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", _deny_seed_read):
            with self.assertRaises(config_utils.ConfigError):
                detect_env.write_profile(
                    {"capabilities": {"subagents": True}}, scope="project", project_root=wt_blocked
                )
            self.assertFalse(wt_blocked_user_cfg.exists())
            with self.assertRaises(config_utils.ConfigError):
                bmad_setup.load_seed_user_config(wt_blocked)
            self.assertFalse(wt_blocked_user_cfg.exists())
            ro_cfg = config_utils.load_central_config(wt_blocked)
            self.assertEqual(ro_cfg["core"]["project_name"], "strict-seed")

        if os.name != "nt":
            chmod(main_user_cfg, 0o000, deny="R")
            self.addCleanup(chmod, main_user_cfg, 0o644)
            ro_cli = _run_py(SCRIPTS_DIR / "resolve_config.py", [], cwd=wt_blocked)
            self.assertEqual(ro_cli.returncode, 0, ro_cli.stderr)
            scan_cli = _run_py(SCRIPTS_DIR / "detect_env.py", ["scan"], cwd=wt_blocked)
            self.assertEqual(scan_cli.returncode, 0, scan_cli.stderr)

            det_fail = _run_py(
                SCRIPTS_DIR / "detect_env.py",
                ["write", "--scope", "project", "--project-root", str(wt_blocked), "--input", str(detect_payload)],
                cwd=wt_blocked,
            )
            self.assertNotEqual(det_fail.returncode, 0)
            self.assertFalse(wt_blocked_user_cfg.exists())

            setup_fail = _run_py(
                SCRIPTS_DIR / "setup.py",
                ["--skill", str(wt_blocked / ".agents" / "skills" / "bmad"), "--module-answers", str(answers_file)],
                cwd=wt_blocked,
            )
            self.assertNotEqual(setup_fail.returncode, 0)
            self.assertFalse(wt_blocked_user_cfg.exists())
            chmod(main_user_cfg, 0o644)

        # 4. detect_env.py write reports unreadable --input as a read error, not a write error.
        bad_input = self.root / "unreadable-input.json"
        _write(bad_input, json.dumps({"capabilities": {"subagents": True}}))

        def _deny_input_read(self_path: Path, *args, **kwargs):
            if self_path.resolve() == bad_input.resolve():
                raise PermissionError(13, "denied", str(self_path))
            return orig_read_text(self_path, *args, **kwargs)

        with mock.patch.object(Path, "read_text", _deny_input_read):
            stderr_buf = self.root / "detect-err.txt"
            with mock.patch("sys.stderr", stderr_buf.open("w", encoding="utf-8")) as err_stream:
                rc = detect_env.main(
                    ["write", "--scope", "project", "--project-root", str(wt_blocked), "--input", str(bad_input)]
                )
            err_stream.close()
            self.assertEqual(rc, 1)
            err_text = stderr_buf.read_text(encoding="utf-8")
            self.assertIn("permission denied reading", err_text)
            self.assertNotIn("permission denied writing", err_text)

    def test_intree_worktree_refusal_and_worktree_precedence_for_modules_knowledge_templates_startup(self):
        repo = self.root / "intree-repo"
        self._init_repo(repo, {"README.md": "hello\n"})
        skills_main = _make_full_bmad_fixture(repo, name="intree-main")
        _write(
            skills_main / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        _write(skills_main / "bmod-core-tools" / "help" / "help.md", "# Main Copy\n\nMain help.\n")

        # In-tree linked worktree: <repo>/.worktrees/feat without local _bmad/.
        wt = repo / ".worktrees" / "feat"
        wt.parent.mkdir(parents=True)
        _git(["worktree", "add", str(wt), "-b", "feat-intree"], cwd=repo)

        # Populate worktree copy of skills with a distinct help topic and module record.
        wt_skills = _install_skills_tree(wt / ".agents" / "skills")
        _write(
            wt_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        _write(wt_skills / "bmod-core-tools" / "help" / "help.md", "# Worktree Copy\n\nWorktree help.\n")

        startup_mod = _load_module("bmad_startup_worktree_tests", SCRIPTS_DIR / "startup_check.py")

        # 1. Implicit mutating setup and startup_check --mark-onboarded refuse inside in-tree linked worktree.
        setup_refused = _run_py(SCRIPTS_DIR / "setup.py", ["--skill", str(wt_skills / "bmad")], cwd=wt)
        self.assertNotEqual(setup_refused.returncode, 0)
        self.assertIn("via linked git worktree", setup_refused.stderr)
        self.assertFalse((wt / "_bmad").exists())

        mark_refused = _run_py(
            SCRIPTS_DIR / "startup_check.py",
            ["--skill", str(wt_skills / "bmad"), "--mark-onboarded"],
            cwd=wt,
        )
        self.assertNotEqual(mark_refused.returncode, 0)
        self.assertIn("via linked git worktree", mark_refused.stderr)

        # Explicit --project-root <repo> still succeeds.
        setup_ok = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(skills_main / "bmad"), "--project-root", str(repo)],
            cwd=wt,
        )
        self.assertEqual(setup_ok.returncode, 0, setup_ok.stdout + setup_ok.stderr)

        # 2. modules.py catalog keeps install scope rooted at active worktree (never labels <wt>/.agents/skills global).
        sub = wt / "sub"
        sub.mkdir()
        cat_res = _run_py(
            SCRIPTS_DIR / "modules.py",
            ["catalog", "--skill", str(wt_skills / "bmad")],
            cwd=sub,
        )
        self.assertEqual(cat_res.returncode, 0, cat_res.stderr)
        cat_data = json.loads(cat_res.stdout)
        self.assertEqual(cat_data["scopes"]["default_scope"], "project")
        self.assertEqual(cat_data["scopes"]["global"], [])
        self.assertIn("core-tools", cat_data["scopes"]["project"])
        self.assertTrue(all(not item["install"].endswith(" -g") for item in cat_data["available"]))

        wt_oot = self.root / "oot-scope-wt"
        _git(["worktree", "add", str(wt_oot), "-b", "feat-oot-scope"], cwd=repo)
        wt_oot_skills = _install_skills_tree(wt_oot / ".agents" / "skills")
        (wt_oot / "nested").mkdir()
        cat_oot_res = _run_py(
            SCRIPTS_DIR / "modules.py",
            ["catalog", "--skill", str(wt_oot_skills / "bmad")],
            cwd=wt_oot / "nested",
        )
        self.assertEqual(cat_oot_res.returncode, 0, cat_oot_res.stderr)
        cat_oot_data = json.loads(cat_oot_res.stdout)
        self.assertEqual(cat_oot_data["scopes"]["default_scope"], "project")
        self.assertEqual(cat_oot_data["scopes"]["global"], [])
        self.assertIn("core-tools", cat_oot_data["scopes"]["project"])
        self.assertTrue(all(not item["install"].endswith(" -g") for item in cat_oot_data["available"]))

        # 3. knowledge.py --skill <wt-skill> places worktree skills root before main checkout roots.
        know_res = _run_py(
            SCRIPTS_DIR / "knowledge.py",
            ["--skill", str(wt_skills / "bmad"), "--content"],
            cwd=wt,
        )
        self.assertEqual(know_res.returncode, 0, know_res.stderr)
        know_data = json.loads(know_res.stdout)
        self.assertEqual(Path(know_data["roots"][0]).resolve(), wt_skills.resolve())
        doc = next(d for d in know_data["documents"] if d["module"] == "core-tools" and d["path"] == "help/help.md")
        self.assertIn("Worktree Copy", doc["content"])

        # 4. list_templates.py skips worktree fallback when source exists at its cwd-relative path.
        _write(
            wt / "library" / "template-wt-local.md",
            '---\ntemplate: wt-local\ndescription: "Active worktree library template"\n---\n\n# {title}\n',
        )
        _write(
            repo.parent / "library" / "template-main-other.md",
            '---\ntemplate: main-other\ndescription: "Main parent fallback library template"\n---\n\n# {title}\n',
        )
        tpl_res = _run_py(
            SCRIPTS_DIR / "list_templates.py",
            ["../library", "--project-root", str(wt), "--brief"],
            cwd=sub,
        )
        self.assertEqual(tpl_res.returncode, 0, tpl_res.stderr)
        tpl_data = json.loads(tpl_res.stdout)
        self.assertEqual([t["id"] for t in tpl_data["templates"]], ["wt-local"])

        # 5. startup_check.mark_onboarded() returns fs_error and exits 1 when _bmad.is_dir() raises OSError.
        orig_is_dir = Path.is_dir

        def _fail_bmad_is_dir(self_path: Path):
            if self_path == repo / "_bmad":
                raise PermissionError(13, "stat denied", str(self_path))
            return orig_is_dir(self_path)

        with mock.patch.object(Path, "is_dir", _fail_bmad_is_dir):
            res = startup_mod.mark_onboarded(repo)
            self.assertEqual(res["reason"], "fs_error")
            self.assertFalse(res["persisted"])
            with mock.patch("builtins.print"):
                rc = startup_mod.main(["--project-root", str(repo), "--mark-onboarded"])
            self.assertEqual(rc, 1)

    def test_targeted_fixes_monorepo_knowledge_boundary_status_and_render(self):
        # 1. Monorepo subproject `_bmad/` (`main/apps/web/_bmad/`) resolves when `wt/apps/web` lacks local `_bmad/`.
        mono = self.root / "monorepo"
        self._init_repo(mono, {"apps/web/README.md": "web\n", "apps/api/README.md": "api\n"})
        sub_main = mono / "apps" / "web"
        _make_full_bmad_fixture(sub_main, name="mono-web")
        api_main = mono / "apps" / "api"
        _make_full_bmad_fixture(api_main, name="mono-api")

        wt_mono = self.root / "wt-monorepo"
        _git(["worktree", "add", str(wt_mono), "-b", "feat-mono"], cwd=mono)
        sub_wt_deep = wt_mono / "apps" / "web" / "src"
        sub_wt_deep.mkdir(parents=True)
        api_wt_deep = wt_mono / "apps" / "api" / "src"
        api_wt_deep.mkdir(parents=True)

        self.assertEqual(config_utils.find_project_root(sub_wt_deep), sub_main)
        self.assertEqual(tickets_mod.find_project_root(sub_wt_deep), sub_main)
        self.assertEqual(config_utils.find_project_root(api_wt_deep), api_main)

        mono_cfg = _run_py(SCRIPTS_DIR / "resolve_config.py", ["--key", "core.project_name"], cwd=sub_wt_deep)
        self.assertEqual(mono_cfg.returncode, 0, mono_cfg.stderr)
        self.assertEqual(json.loads(mono_cfg.stdout), {"core.project_name": "mono-web"})

        # 2. knowledge.py: global `--skill` never shadows project or worktree skills.
        proj_k = self.root / "know-precedence"
        self._init_repo(proj_k, {"README.md": "hi\n"})
        _make_full_bmad_fixture(proj_k, name="know-main")
        main_skills = proj_k / ".agents" / "skills"
        _write(
            main_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        _write(main_skills / "bmod-core-tools" / "help" / "help.md", "# Project Help\n\nFrom project.\n")

        global_skills = self.root / "global-skills" / ".agents" / "skills"
        _install_skills_tree(global_skills)
        _write(
            global_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        _write(global_skills / "bmod-core-tools" / "help" / "help.md", "# Global Help\n\nShould not shadow.\n")

        k_proj = _run_py(
            SCRIPTS_DIR / "knowledge.py",
            ["--skill", str(global_skills / "bmad"), "--content"],
            cwd=proj_k,
        )
        self.assertEqual(k_proj.returncode, 0, k_proj.stderr)
        k_proj_data = json.loads(k_proj.stdout)
        self.assertEqual(Path(k_proj_data["roots"][0]).resolve(), main_skills.resolve())
        doc = next(d for d in k_proj_data["documents"] if d["module"] == "core-tools" and d["path"] == "help/help.md")
        self.assertIn("From project.", doc["content"])

        wt_k = self.root / "know-wt"
        _git(["worktree", "add", str(wt_k), "-b", "feat-know"], cwd=proj_k)
        wt_k_skills = _install_skills_tree(wt_k / ".agents" / "skills")
        _write(
            wt_k_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        _write(wt_k_skills / "bmod-core-tools" / "help" / "help.md", "# Worktree Help\n\nFrom worktree.\n")

        k_wt = _run_py(
            SCRIPTS_DIR / "knowledge.py",
            ["--skill", str(global_skills / "bmad"), "--content"],
            cwd=wt_k,
        )
        self.assertEqual(k_wt.returncode, 0, k_wt.stderr)
        k_wt_data = json.loads(k_wt.stdout)
        self.assertEqual(Path(k_wt_data["roots"][0]).resolve(), wt_k_skills.resolve())
        doc_wt = next(d for d in k_wt_data["documents"] if d["module"] == "core-tools" and d["path"] == "help/help.md")
        self.assertIn("From worktree.", doc_wt_data := doc_wt["content"])
        self.assertNotIn("From project.", doc_wt_data)

        # 3. Fail-closed boundary when `.git` gitfile in an in-tree worktree is unreadable, plus setup --status scope.
        repo_in = self.root / "in-tree-boundary-repo"
        self._init_repo(repo_in, {"README.md": "hi\n"})
        _make_full_bmad_fixture(repo_in, name="in-tree-main")
        in_main_skills = repo_in / ".agents" / "skills"
        _write(
            in_main_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )
        wt_in = repo_in / ".worktrees" / "feat-boundary"
        wt_in.parent.mkdir(parents=True)
        _git(["worktree", "add", str(wt_in), "-b", "feat-boundary"], cwd=repo_in)
        wt_in_skills = _install_skills_tree(wt_in / ".agents" / "skills")
        _write(
            wt_in_skills / "bmod-core-tools" / "bmod.toml",
            '[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = "plugin:local-test"\n'
            'skills = ["bmad", "demo-skill"]\nrequired_skills = ["bmad"]\n',
        )

        # setup.py --status classifies <wt>/.agents/skills as project scope, never global.
        status_res = _run_py(
            SCRIPTS_DIR / "setup.py",
            ["--skill", str(wt_in_skills / "bmad"), "--status"],
            cwd=wt_in,
        )
        self.assertEqual(status_res.returncode, 0, status_res.stderr)
        status_data = json.loads(status_res.stdout)
        self.assertEqual(status_data["scopes"]["global"], [])
        self.assertEqual(status_data["modules"][0]["scope"], "project")

        # Unreadable `.git` gitfile still triggers fail-closed boundary for mutating setup/startup_check.
        startup_mod = _load_module("bmad_startup_boundary_tests", SCRIPTS_DIR / "startup_check.py")
        orig_read_text = Path.read_text

        def _deny_wt_git(self_path: Path, *args, **kwargs):
            if self_path == wt_in / ".git":
                raise PermissionError(13, "denied", str(self_path))
            return orig_read_text(self_path, *args, **kwargs)

        _write(
            config_utils.project_user_config_path(repo_in),
            '[core]\ncommunication_language="French"\nactive_initiative="desk"\n',
        )
        with mock.patch.object(Path, "read_text", _deny_wt_git):
            self.assertEqual(config_utils.find_worktree_boundary(wt_in), wt_in)
            settings = config_utils.merge_layers(
                config_utils.central_config_layers_for_roots(config_utils.find_bmad_roots(wt_in), start=wt_in)
            )["core"]
            self.assertEqual(settings["communication_language"], "French")
            self.assertNotIn("active_initiative", settings)
            self.assertIsNone(
                config_utils.find_local_bmad_root(wt_in, stop_at=config_utils.find_worktree_boundary(wt_in))
            )
            with mock.patch.object(
                sys, "argv", ["startup_check.py", "--skill", str(wt_in_skills / "bmad"), "--mark-onboarded"]
            ):
                old_cwd = Path.cwd()
                os.chdir(wt_in)
                try:
                    with mock.patch("builtins.print"):
                        res = startup_mod.cli()
                finally:
                    os.chdir(old_cwd)
            self.assertEqual(res, 1)
            self.assertFalse((repo_in / "_bmad" / "custom" / "bmad-state.user.toml").exists())

        # Normal git submodule (readable gitdir with no commondir) does NOT stop find_worktree_boundary prematurely.
        submod = repo_in / "vendor" / "submod"
        submod_gitdir = repo_in / ".git" / "modules" / "submod"
        submod_gitdir.mkdir(parents=True)
        submod.mkdir(parents=True)
        _write(submod / ".git", "gitdir: ../../.git/modules/submod\n")
        self.assertIsNone(config_utils.find_worktree_boundary(submod))

        # 4. render_skill.py leaves non-path scalar `core.desc = "../notes"` literal while resolving path fields,
        # and setup() skips ensure_dir on fallback `output_folder`.
        ws_render = self.root / "ws-render-paths"
        _write(ws_render / "notes" / "readme.txt", "parent notes\n")
        _write(ws_render / "shared-out" / "keep.txt", "shared out\n")
        repo_r = ws_render / "repo"
        self._init_repo(
            repo_r,
            {
                "_bmad/config.toml": (
                    '[core]\nproject_name = "r"\ndesc = "../notes"\noutput_folder = "../shared-out"\n'
                ),
                "_bmad/custom/config.toml": (
                    '[core.knowledge_sources.ext]\nkind = "url"\ntarget = "https://example.com"\nscope = "general"\n'
                    '[core.knowledge_sources.notes_dir]\nkind = "path"\ntarget = "../notes"\nscope = "general"\n'
                ),
                ".agents/skills/demo-r/workflow.md": (
                    "DESC={{ config.core.desc }}|SHORT={{ config.desc }}|OUT={{ config.core.output_folder }}|"
                    "KSRC={{ config.core.knowledge_sources.notes_dir.target }}\n"
                ),
            },
        )
        wt_r_parent = self.root / "isolated-r"
        wt_r_parent.mkdir()
        wt_r = wt_r_parent / "wt-r"
        _git(["worktree", "add", str(wt_r), "-b", "feat-r"], cwd=repo_r)
        render_res = _run_py(
            SCRIPTS_DIR / "render_skill.py",
            ["--skill", str(wt_r / ".agents" / "skills" / "demo-r")],
            cwd=wt_r,
        )
        self.assertEqual(render_res.returncode, 0, render_res.stdout + render_res.stderr)
        rendered_line = render_res.stdout.strip()
        self.assertIn("DESC=../notes|SHORT=../notes|", rendered_line)
        self.assertIn(f"OUT={(ws_render / 'shared-out').as_posix()}|", rendered_line)
        self.assertIn(f"KSRC={(ws_render / 'notes').as_posix()}", rendered_line)

        out_path, is_fb = bmad_setup._output_folder_details((repo_r / "_bmad" / "config.toml").read_text(), wt_r)
        self.assertTrue(is_fb)
        self.assertEqual(out_path, ws_render / "shared-out")

        # 5. payload() reports PermissionError distinctly from missing directory.
        def _deny_payload_stat(self_path: Path, *args, **kwargs):
            if self_path.name == "resolve_config.py":
                raise PermissionError(13, "denied", str(self_path))
            return os.stat(self_path, *args, **kwargs)

        with mock.patch.object(Path, "stat", _deny_payload_stat):
            with self.assertRaisesRegex(Exception, "cannot read file"):
                bmad_setup.payload(BMAD_SKILL_SRC)


if __name__ == "__main__":
    unittest.main()
