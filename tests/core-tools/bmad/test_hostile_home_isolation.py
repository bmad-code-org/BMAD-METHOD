"""Deterministic isolation tests proving core scripts ignore `~/.bmad/` and survive hostile `HOME`."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from helpers import chmod

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_SRC = REPO_ROOT / "skills/core-tools/bmad"
SCRIPTS_DIR = BMAD_SKILL_SRC / "scripts"
CORE_TOOLS_DIR = REPO_ROOT / "skills/core-tools"
CONFIG_TEMPLATE = (BMAD_SKILL_SRC / "assets" / "config.template.toml").read_text(encoding="utf-8")

if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import config_utils  # noqa: E402
import detect_env  # noqa: E402
import knowledge  # noqa: E402
import setup as bmad_setup  # noqa: E402
import startup_check  # noqa: E402


def _load_script(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


render_skill = _load_script("render_skill_for_isolation", SCRIPTS_DIR / "render_skill.py")


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _build_sandbox_project(root: Path) -> tuple[Path, Path, Path]:
    """Build a self-contained temp project with `_bmad/`, skills, templates, and a rendered skill."""
    skills_dir = root / ".agents" / "skills"
    source_root = root / "module-source"
    source_toml = json.dumps(f"file:{source_root.as_posix()}", ensure_ascii=False)
    bmad_skill = skills_dir / "bmad"
    shutil.copytree(BMAD_SKILL_SRC, bmad_skill, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    _write(
        bmad_skill / "bmod.toml",
        f'[skill]\nbmod = "bmod-core-tools"\nsource = {source_toml}\n\n'
        '[skill.help]\nphase = "anytime"\nwhen = "Setup, status, updates, migrations, module help"\n',
    )

    for skill_name in ("bmad-facilitate", "bmad-ingest"):
        dst = skills_dir / skill_name
        shutil.copytree(CORE_TOOLS_DIR / skill_name, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        bmod_text = (dst / "bmod.toml").read_text(encoding="utf-8")
        bmod_text = re.sub(r'^source\s*=\s*"[^"]+"', lambda _: f"source = {source_toml}", bmod_text, flags=re.M)
        (dst / "bmod.toml").write_text(bmod_text, encoding="utf-8")

    core_rec = skills_dir / "bmod-core-tools"
    shutil.copytree(
        CORE_TOOLS_DIR / "bmod-core-tools",
        core_rec,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    _write(
        core_rec / "bmod.toml",
        f'[bmod]\ncode = "core-tools"\nversion = "7.0.1-next"\nupdate_source = {source_toml}\n'
        'skills = ["bmad", "bmad-facilitate", "bmad-ingest"]\n'
        'required_skills = ["bmad"]\npre_install_message = ""\npost_install_message = ""\n',
    )
    shutil.copytree(core_rec, source_root / "bmod-core-tools")

    # Copy SHARED_SCRIPTS + SHARED_HOOK_SCRIPTS into `_bmad/scripts/` as real `bmad setup` does.
    bmad_scripts = root / "_bmad" / "scripts"
    bmad_scripts.mkdir(parents=True, exist_ok=True)
    for name in sorted(bmad_setup.SHARED_SCRIPTS):
        shutil.copy2(SCRIPTS_DIR / name, bmad_scripts / name)
    hooks_src = SCRIPTS_DIR / "hooks"
    if hooks_src.is_dir():
        hooks_dst = bmad_scripts / "hooks"
        hooks_dst.mkdir(parents=True, exist_ok=True)
        for name in sorted(bmad_setup.SHARED_HOOK_SCRIPTS):
            shutil.copy2(hooks_src / name, hooks_dst / name)

    _write(root / "_bmad" / "custom" / ".gitignore", "*.user.toml\n")
    _write(
        root / "_bmad" / "config.toml",
        CONFIG_TEMPLATE.replace("{directory_name}", root.name)
        + '\n[core.knowledge_sources.project-doc]\nkind = "path"\ntarget = "docs"\nscope = ["general"]\n',
    )
    _write(
        root / "_bmad" / "custom" / "config.toml",
        '[core]\nteam_marker = "from-team"\n\n'
        "[core.artifact_destinations.team-export]\n"
        'kind = "path"\n'
        'target = "{project-root}/exports"\n'
        'for = ["*"]\n',
    )
    _write(
        root / "_bmad" / "custom" / "config.user.toml",
        '[core]\nuser_marker = "from-user"\n\n[core.models]\nquick = ["gemini-4-hydrogen"]\n',
    )
    _write(
        root / "_bmad" / "custom" / "knowledge" / "local-guide.md",
        '---\ntitle: "Local Guide"\nwhen: "project local knowledge check"\ntags: [local]\n---\n\n# Local\nBody.\n',
    )
    _write(
        root / "_bmad" / "custom" / "facilitate-templates" / "template-local-tpl.md",
        '---\ntemplate: local-tpl\ndescription: "Local project template"\n---\n\n# {title}\n\n## Overview\n',
    )
    _write(
        root / "_bmad" / "custom" / "ingest-templates" / "template-local-ingest.md",
        '---\ntemplate: local-ingest\ncategory: general\ndescription: "Local project ingest template"\n---\n\n'
        "# {title}\n\n## Summary\n",
    )

    # Local offline module record (`file:` update_source avoids network calls in unit tests).
    rec = skills_dir / "bmod-demo"
    _write(
        rec / "bmod.toml",
        f'[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = {source_toml}\n'
        'skills = ["demo-skill", "demo-rendered"]\npre_install_message = ""\npost_install_message = ""\n',
    )
    _write(
        rec / "SKILL.md",
        "---\nname: bmod-demo\ndescription: 'Required bmod metadata. Never invoke this skill.'\n---\n\nStub.\n",
    )
    _write(
        rec / "help" / "routing.toml",
        '[module]\nrole = "Demo module."\n[[routes]]\nkind = "entry"\nwhen = "Demo"\nrecommend = "demo-skill"\nwhy = "Test."\n',
    )
    _write(
        rec / "doc-templates" / "template-shipped-doc.md",
        '---\ntemplate: shipped-doc\ndescription: "Shipped doc template"\n---\n\n# {title}\n\n## Details\n',
    )
    shutil.copytree(rec, source_root / "bmod-demo")

    # Plain customizable skill.
    demo_skill = skills_dir / "demo-skill"
    _write(
        demo_skill / "SKILL.md", "---\nname: demo-skill\ndescription: 'Demo skill. Use when testing.'\n---\n\nBody.\n"
    )
    _write(demo_skill / "bmod.toml", f'[skill]\nbmod = "bmod-demo"\nsource = {source_toml}\n')
    _write(demo_skill / "customize.toml", '[workflow]\nmode = "default"\n')
    _write(root / "_bmad" / "custom" / "demo-skill.user.toml", '[workflow]\nmode = "custom-user"\n')

    # Rendered skill fixture for `render_skill.py`.
    rendered_skill = skills_dir / "demo-rendered"
    _write(
        rendered_skill / "SKILL.md",
        "---\nname: demo-rendered\ndescription: 'Rendered demo. Use when testing.'\n---\n\n"
        '`uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py" --project-root "{project-root}" --skill "{skill-root}" --require-version 2`\n',
    )
    _write(rendered_skill / "bmod.toml", f'[skill]\nbmod = "bmod-demo"\nsource = {source_toml}\n')
    _write(rendered_skill / "customize.toml", '[workflow]\ngreeting = "shipped"\n')
    _write(rendered_skill / "workflow.md", "Marker: {{ config.core.user_marker }} | {{ workflow.greeting }}\n")
    _write(root / "_bmad" / "custom" / "demo-rendered.toml", '[workflow]\ngreeting = "team-rendered"\n')

    return skills_dir, bmad_skill, rendered_skill


def _poison_home(home_dir: Path) -> None:
    """Populate a fake `~/.bmad/` tree with valid sentinels AND malformed files that must be ignored."""
    bmad_home = home_dir / ".bmad"
    _write(
        bmad_home / "config.toml",
        '[core]\npoison_key = "LEAKED_FROM_GLOBAL"\nuser_marker = "POISONED"\n\n'
        '[core.models]\nquick = ["poison-global-model"]\n\n'
        '[core.knowledge_sources.poison-src]\nkind = "url"\ntarget = "https://poison.invalid"\n',
    )
    _write(bmad_home / "knowledge" / "poison-topic.md", '---\ntitle: "Poison"\nwhen: "poison"\n---\n# Poison\n')
    _write(bmad_home / "knowledge" / "broken.md", "---\nnot: [valid\n---\n")
    _write(
        bmad_home / "facilitate-templates" / "template-poison-tpl.md",
        '---\ntemplate: poison-tpl\ndescription: "Poison template"\n---\n# {title}\n',
    )
    _write(
        bmad_home / "ingest-templates" / "template-poison-ingest.md",
        '---\ntemplate: poison-ingest\ndescription: "Poison ingest"\n---\n# {title}\n',
    )


def _hostile_env(home_value: str | None = None, *, extra_pythonpath: str | None = None) -> dict[str, str]:
    env = os.environ.copy()
    env.pop("XDG_CACHE_HOME", None)
    env.pop("LOCALAPPDATA", None)
    env.pop("HOMEDRIVE", None)
    env.pop("HOMEPATH", None)
    if home_value is None:
        env.pop("HOME", None)
        env.pop("USERPROFILE", None)
    else:
        env["HOME"] = home_value
        env["USERPROFILE"] = home_value
    if extra_pythonpath is not None:
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = f"{extra_pythonpath}{os.pathsep}{existing}" if existing else extra_pythonpath
    return env


def _install_unresolvable_home_trap(site_dir: Path) -> None:
    """Inject sitecustomize.py so child Python subprocesses cannot resolve `~` via POSIX pwd or Windows fallback."""
    _write(
        site_dir / "sitecustomize.py",
        "import os\n"
        "from pathlib import Path\n\n"
        "def _no_home(*args, **kwargs):\n"
        '    raise RuntimeError("Could not determine home directory.")\n\n'
        "def _is_tilde(path):\n"
        "    raw = os.fspath(path)\n"
        '    return raw.startswith(b"~") if isinstance(raw, bytes) else raw.startswith("~")\n\n'
        "Path.home = classmethod(_no_home)\n"
        "_real_expanduser = os.path.expanduser\n\n"
        "def _unexpanded_tilde(path):\n"
        "    if _is_tilde(path):\n"
        "        return os.fspath(path)\n"
        "    return _real_expanduser(path)\n\n"
        "def _fail_path_expanduser(self):\n"
        "    if _is_tilde(self):\n"
        '        raise RuntimeError("Could not determine home directory.")\n'
        "    return self\n\n"
        "os.path.expanduser = _unexpanded_tilde\n"
        "Path.expanduser = _fail_path_expanduser\n",
    )


class HostileHomeIsolationTests(unittest.TestCase):
    def _run_all_scripts(self, project: Path, skills_dir: Path, bmad_skill: Path, env: dict[str, str]) -> None:
        shared_scripts = project / "_bmad" / "scripts"
        bmad_scripts = bmad_skill / "scripts"

        # 1. config_utils.py (in-process under patched Path.home / env)
        layers = config_utils.central_config_layers(project)
        self.assertEqual(len(layers), 3)
        merged = config_utils.load_central_config(project)
        self.assertNotIn("poison_key", merged.get("core", {}))
        self.assertEqual(merged["core"]["user_marker"], "from-user")
        models = config_utils.resolve_models(layers, harness="antigravity")
        self.assertEqual(models["tiers"]["quick"], [{"model": "gemini-4-hydrogen"}])
        caps = config_utils.resolve_capabilities(merged, harness="antigravity")
        self.assertIn("capabilities", caps)
        sources = config_utils.resolve_knowledge_sources(layers, project_root=project)
        self.assertEqual([s["id"] for s in sources["sources"]], ["project-doc"])
        dests = config_utils.resolve_artifact_destinations(layers, project_root=project)
        self.assertEqual([d["id"] for d in dests["destinations"]], ["team-export"])
        cust = config_utils.load_customization(project, skills_dir / "demo-skill")
        self.assertEqual(cust["workflow"]["mode"], "custom-user")

        def run_cli(
            scripts_dir: Path, script_name: str, *args: str, stdin_text: str | None = None
        ) -> subprocess.CompletedProcess[str]:
            return subprocess.run(
                [sys.executable, str(scripts_dir / script_name), *args],
                input=stdin_text,
                text=True,
                capture_output=True,
                env=env,
                check=False,
            )

        # 2. detect_env.py from bmad skill scripts (scan, classify-models, write)
        scan = run_cli(bmad_scripts, "detect_env.py", "scan", "--project-root", str(project), "--root", str(skills_dir))
        self.assertEqual(scan.returncode, 0, msg=scan.stderr)
        scan_data = json.loads(scan.stdout)
        self.assertNotIn("global_config", scan_data["target_paths"])
        self.assertEqual(scan_data["existing"]["tiers"]["quick"], [{"model": "gemini-4-hydrogen"}])
        self.assertNotIn("poison-src", {s["id"] for s in scan_data["existing"]["knowledge_sources"]})

        classify = run_cli(
            bmad_scripts,
            "detect_env.py",
            "classify-models",
            "--skill",
            str(bmad_skill),
            "--harness",
            "antigravity",
            "--project-root",
            str(project),
            "--models-json",
            '["gemini-4-neon"]',
        )
        self.assertEqual(classify.returncode, 0, msg=classify.stderr)
        self.assertEqual(json.loads(classify.stdout)["classified"][0]["suggested_tier"], "standard")

        write = run_cli(
            bmad_scripts,
            "detect_env.py",
            "write",
            "--scope",
            "project",
            "--project-root",
            str(project),
            "--input",
            "-",
            stdin_text=json.dumps({"capabilities": {"subagents": True}}),
        )
        self.assertEqual(write.returncode, 0, msg=write.stderr)
        self.assertEqual(json.loads(write.stdout)["scope"], "project")

        # 3. resolve_config.py
        res_cfg = run_cli(
            shared_scripts, "resolve_config.py", "--project-root", str(project), "--resolve-models", "--resolve-sources"
        )
        self.assertEqual(res_cfg.returncode, 0, msg=res_cfg.stderr)
        cfg_data = json.loads(res_cfg.stdout)
        self.assertEqual(cfg_data["models"]["tiers"]["quick"], [{"model": "gemini-4-hydrogen"}])
        self.assertEqual([s["id"] for s in cfg_data["knowledge_sources"]["sources"]], ["project-doc"])

        # 4. resolve_customization.py
        res_cust = run_cli(
            shared_scripts,
            "resolve_customization.py",
            "--skill",
            str(skills_dir / "demo-skill"),
            "--project-root",
            str(project),
            "--root",
            str(skills_dir),
            "--key",
            "workflow",
        )
        self.assertEqual(res_cust.returncode, 0, msg=res_cust.stderr)
        self.assertEqual(json.loads(res_cust.stdout), {"workflow": {"mode": "custom-user"}})

        # 5. render_skill.py (explicit path and skill-name resolution)
        for target_arg in (str(skills_dir / "demo-rendered"), "demo-rendered"):
            rendered = run_cli(
                shared_scripts,
                "render_skill.py",
                "--project-root",
                str(project),
                "--skill",
                target_arg,
                "--root",
                str(skills_dir),
                "--require-version",
                "2",
            )
            self.assertEqual(rendered.returncode, 0, msg=rendered.stderr + rendered.stdout)
            self.assertEqual(rendered.stdout, "Marker: from-user | team-rendered\n")

        # 6. knowledge.py (--digest, --templates, --json, --search)
        digest = run_cli(
            shared_scripts, "knowledge.py", "--project-root", str(project), "--root", str(skills_dir), "--digest"
        )
        self.assertEqual(digest.returncode, 0, msg=digest.stderr)
        self.assertIn("`custom/local-guide`", digest.stdout)
        self.assertIn("Custom project templates: local-tpl", digest.stdout)
        self.assertNotIn("poison", digest.stdout)

        tpls = run_cli(
            shared_scripts, "knowledge.py", "--project-root", str(project), "--root", str(skills_dir), "--templates"
        )
        self.assertEqual(tpls.returncode, 0, msg=tpls.stderr)
        self.assertIn("`local-tpl`", tpls.stdout)
        self.assertIn("`shipped-doc`", tpls.stdout)
        self.assertNotIn("poison-tpl", tpls.stdout)

        k_json = run_cli(
            shared_scripts, "knowledge.py", "--project-root", str(project), "--root", str(skills_dir), "--json"
        )
        self.assertEqual(k_json.returncode, 0, msg=k_json.stderr)
        k_data = json.loads(k_json.stdout)
        self.assertEqual(k_data["problems"], [])
        self.assertIn("demo-skill", {s["skill"] for s in k_data["skills"]})

        k_search = run_cli(
            shared_scripts,
            "knowledge.py",
            "--project-root",
            str(project),
            "--root",
            str(skills_dir),
            "--search",
            "poison",
        )
        self.assertEqual(k_search.returncode, 0, msg=k_search.stderr)
        self.assertIn("No matches", k_search.stdout)

        # 7. list_templates.py via real --libraries-of for bmad-facilitate and bmad-ingest
        fac_listed = run_cli(
            shared_scripts,
            "list_templates.py",
            "--libraries-of",
            str(skills_dir / "bmad-facilitate"),
            "--project-root",
            str(project),
            "--root",
            str(skills_dir),
            "--brief",
        )
        self.assertEqual(fac_listed.returncode, 0, msg=fac_listed.stderr)
        fac_data = json.loads(fac_listed.stdout)
        fac_ids = {t["id"] for t in fac_data["templates"]}
        self.assertEqual(fac_ids, {"local-tpl", "shipped-doc"})
        self.assertEqual(fac_data["missing"], [])
        self.assertEqual(fac_data["unreachable"], [])

        ingest_listed = run_cli(
            shared_scripts,
            "list_templates.py",
            "--libraries-of",
            str(skills_dir / "bmad-ingest"),
            "--folder",
            "ingest-templates",
            "--project-root",
            str(project),
            "--root",
            str(skills_dir),
            "--brief",
        )
        self.assertEqual(ingest_listed.returncode, 0, msg=ingest_listed.stderr)
        ingest_data = json.loads(ingest_listed.stdout)
        ingest_ids = {t["id"] for t in ingest_data["templates"]}
        self.assertIn("local-ingest", ingest_ids)
        self.assertIn("meeting", ingest_ids)
        self.assertNotIn("poison-ingest", ingest_ids)
        self.assertEqual(ingest_data["missing"], [])
        self.assertEqual(ingest_data["unreachable"], [])

        # 8. setup.py --status (from bmad skill scripts, checking SHARED_SCRIPTS = current)
        status = run_cli(
            bmad_scripts,
            "setup.py",
            "--project-root",
            str(project),
            "--skill",
            str(bmad_skill),
            "--root",
            str(skills_dir),
            "--status",
        )
        self.assertEqual(status.returncode, 0, msg=status.stderr)
        status_data = json.loads(status.stdout)
        self.assertTrue(status_data["bmad_exists"])
        self.assertEqual(status_data["shared_scripts"], "current")
        self.assertEqual(status_data["problems"], [])

        # 9. startup_check.py --no-network and --mark-onboarded
        sc = run_cli(
            bmad_scripts,
            "startup_check.py",
            "--project-root",
            str(project),
            "--skill",
            str(bmad_skill),
            "--root",
            str(skills_dir),
            "--no-network",
        )
        self.assertEqual(sc.returncode, 0, msg=sc.stderr)
        sc_data = json.loads(sc.stdout)
        self.assertIn("action_needed", sc_data)
        self.assertEqual(
            [issue for issue in sc_data.get("local_issues", []) if issue.get("kind") == "stale_shared_scripts"],
            [],
        )

        sc_mark = run_cli(
            bmad_scripts,
            "startup_check.py",
            "--project-root",
            str(project),
            "--skill",
            str(bmad_skill),
            "--mark-onboarded",
        )
        self.assertEqual(sc_mark.returncode, 0, msg=sc_mark.stderr)
        self.assertEqual(json.loads(sc_mark.stdout)["storage"], "project")

    def test_poisoned_dot_bmad_home_is_ignored_even_with_malformed_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp = Path(temp_dir)
            project = tmp / "project"
            skills_dir, bmad_skill, _ = _build_sandbox_project(project)
            poison_home = tmp / "poison-home"
            _poison_home(poison_home)

            env = _hostile_env(str(poison_home))
            with mock.patch("pathlib.Path.home", return_value=poison_home):
                self._run_all_scripts(project, skills_dir, bmad_skill, env)

            # Corrupt global TOML must also be ignored
            _write(poison_home / ".bmad" / "config.toml", "[broken\n")
            with mock.patch("pathlib.Path.home", return_value=poison_home):
                self._run_all_scripts(project, skills_dir, bmad_skill, env)

    def test_unset_and_nonexistent_home_succeed_across_all_scripts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp = Path(temp_dir)
            project = tmp / "project"
            skills_dir, bmad_skill, _ = _build_sandbox_project(project)
            trap_dir = tmp / "site-trap"
            _install_unresolvable_home_trap(trap_dir)

            unset_env = _hostile_env(None, extra_pythonpath=str(trap_dir))
            for snippet in (
                "from pathlib import Path; Path.home()",
                "from pathlib import Path; Path('~').expanduser()",
            ):
                probe = subprocess.run(
                    [sys.executable, "-c", snippet],
                    env=unset_env,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(probe.returncode, 0)
                self.assertIn("RuntimeError", probe.stderr)

            temp_probe = subprocess.run(
                [
                    sys.executable,
                    "-c",
                    "import os, tempfile; assert os.path.expanduser('~') == '~'; tempfile.gettempdir()",
                ],
                env=unset_env,
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(temp_probe.returncode, 0, msg=temp_probe.stderr)

            with mock.patch("pathlib.Path.home", side_effect=RuntimeError("Could not determine home directory.")):
                self._run_all_scripts(project, skills_dir, bmad_skill, unset_env)

            missing_home = tmp / "nonexistent-sandbox-home"
            missing_env = _hostile_env(str(missing_home))
            with mock.patch("pathlib.Path.home", return_value=missing_home):
                self._run_all_scripts(project, skills_dir, bmad_skill, missing_env)
            self.assertFalse(missing_home.exists())

    @unittest.skipIf(
        sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0), "POSIX non-root chmod 000"
    )
    def test_unreadable_chmod_000_home_succeeds_across_all_scripts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp = Path(temp_dir)
            project = tmp / "project"
            skills_dir, bmad_skill, _ = _build_sandbox_project(project)
            locked_home = tmp / "locked-home"
            locked_home.mkdir()
            env = _hostile_env(str(locked_home))
            try:
                chmod(locked_home, 0o000)
                with mock.patch("pathlib.Path.home", return_value=locked_home):
                    self._run_all_scripts(project, skills_dir, bmad_skill, env)
            finally:
                chmod(locked_home, 0o700)

    def test_in_process_runtime_error_branches(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            tmp = Path(temp_dir).resolve()
            project = tmp / "project"
            skills_dir, bmad_skill, _ = _build_sandbox_project(project)
            external_skills = tmp / "external-roots" / "skills"
            shutil.copytree(skills_dir, external_skills, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            ext_bmad = external_skills / "bmad"

            with mock.patch.dict(os.environ, {}, clear=False):
                os.environ.pop("XDG_CACHE_HOME", None)
                os.environ.pop("LOCALAPPDATA", None)
                with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
                    self.assertEqual(bmad_setup.shown_path(ext_bmad, project), ext_bmad.as_posix())
                    ext_status = bmad_setup.status_report(project, ext_bmad, roots=(external_skills,))
                    self.assertTrue(ext_status["bmad_exists"])
                    self.assertEqual(ext_status["shared_scripts"], "current")
                    self.assertEqual(ext_status["problems"], [])

                    resolved_dir = render_skill._resolve_skill_dir("demo-rendered", project)
                    self.assertEqual(resolved_dir.resolve(), (skills_dir / "demo-rendered").resolve())
                    with self.assertRaisesRegex(render_skill.RenderError, "skill directory not found"):
                        render_skill._resolve_skill_dir("no-such-skill", project)

                    idx = knowledge.build_index([skills_dir], project_root=project)
                    self.assertEqual(idx["problems"], [])
                    custom_tpls = knowledge.collect_custom_templates(project)
                    self.assertEqual([t["id"] for t in custom_tpls], ["local-tpl"])

                    sc_res = startup_check.run_check(project, bmad_skill, roots=(skills_dir,), no_network=True)
                    self.assertTrue(sc_res["first_run"])
                    self.assertEqual(startup_check.mark_onboarded(project)["storage"], "project")

                    scan_res = detect_env.scan_environment(project_root=project, roots=(skills_dir,))
                    self.assertIn("project_user_config", scan_res["target_paths"])
                    team_code, team_res = detect_env.write_profile(
                        {"knowledge_sources": {"team-doc": {"kind": "url", "target": "https://example.com"}}},
                        scope="team",
                        project_root=project,
                    )
                    self.assertEqual(team_code, 0)
                    self.assertEqual(team_res["scope"], "team")
                    proj_code, proj_res = detect_env.write_profile(
                        {"capabilities": {"subagents": True}},
                        scope="project",
                        project_root=project,
                    )
                    self.assertEqual(proj_code, 0)
                    self.assertEqual(proj_res["scope"], "project")


if __name__ == "__main__":
    unittest.main()
