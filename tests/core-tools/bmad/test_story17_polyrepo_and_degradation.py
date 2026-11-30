"""Deterministic tests for Story 17: scattered polyrepo linking, root stacking, Obeya decoupling, and no-_bmad degradation."""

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

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL = REPO_ROOT / "skills" / "core-tools" / "bmad"
BMAD_SCRIPTS = BMAD_SKILL / "scripts"
TICKETS_SCRIPT = REPO_ROOT / "skills" / "method" / "bmod-method" / "scripts" / "tickets.py"
READ_STORE_SCRIPT = REPO_ROOT / "skills" / "method" / "bmad-agent-po" / "scripts" / "read_store.py"
EVAL_COMMON_SCRIPT = REPO_ROOT / "skills" / "toolsmith" / "bmad-eval" / "scripts" / "eval_common.py"
CUSTOMIZE_LIST_SCRIPT = (
    REPO_ROOT / "skills" / "core-tools" / "bmad-customize" / "scripts" / "list_customizable_skills.py"
)
RESOLVE_PARTY_SCRIPT = REPO_ROOT / "skills" / "core-tools" / "bmad-party-mode" / "scripts" / "resolve_party.py"
RESOLVE_PERSONAS_SCRIPT = REPO_ROOT / "skills" / "core-tools" / "bmad-forge-idea" / "scripts" / "resolve_personas.py"
FOUNDER_NUMBERS_SCRIPT = (
    REPO_ROOT / "skills" / "founder" / "bmad-founder-agent-advisor" / "scripts" / "founder_numbers.py"
)
CREATIVE_LINT_SCRIPT = (
    REPO_ROOT / "skills" / "creative" / "bmad-creative-agent-director" / "scripts" / "creative_lint.py"
)

if str(BMAD_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(BMAD_SCRIPTS))

import config_utils  # noqa: E402

_GIT_ENV_STRIP = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
    "GIT_SUPER_PREFIX",
    "GIT_CONFIG_PARAMETERS",
    "GIT_CONFIG_COUNT",
    "GIT_CEILING_DIRECTORIES",
)


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


tickets_mod = _load_module("bmod_method_tickets_story17", TICKETS_SCRIPT)
eval_common = _load_module("bmad_eval_common_story17", EVAL_COMMON_SCRIPT)
read_store_mod = _load_module("bmad_read_store_story17", READ_STORE_SCRIPT)


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _isolated_env(home_dir: Path | None = None) -> dict[str, str]:
    env = dict(os.environ)
    for var in _GIT_ENV_STRIP:
        env.pop(var, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    if home_dir is not None:
        env["HOME"] = str(home_dir)
        env["USERPROFILE"] = str(home_dir)
    return env


def _git(cwd: Path, *args: str) -> str:
    res = subprocess.run(
        ["git", *args],
        cwd=str(cwd),
        env=_isolated_env(),
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"git {' '.join(args)} failed: {res.stderr or res.stdout}")
    return res.stdout.strip()


def _run(
    script: Path,
    args: list[str],
    *,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(cwd),
        env=env or _isolated_env(),
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=False,
    )


def _install_bmad_runtime(root: Path, *, project_name: str, output_folder: str = "{project-root}/_bmad-output") -> None:
    bmad_dir = root / "_bmad"
    _write(
        bmad_dir / "config.toml",
        f"[core]\nproject_name = {json.dumps(project_name, ensure_ascii=False)}\n"
        f"output_folder = {json.dumps(output_folder, ensure_ascii=False)}\n",
    )
    _write(bmad_dir / "custom" / ".gitignore", "*.user.toml\n")
    shutil.copytree(BMAD_SCRIPTS, bmad_dir / "scripts", dirs_exist_ok=True)


def _init_git_repo(repo: Path, message: str = "init") -> None:
    repo.mkdir(parents=True, exist_ok=True)
    _write(repo / "README.md", f"# {repo.name}\n")
    _git(repo, "init", "-b", "main")
    _git(repo, "config", "user.email", "test@example.com")
    _git(repo, "config", "user.name", "Test User")
    _git(repo, "add", "-A")
    _git(repo, "commit", "--no-verify", "-m", message)


class Story17PolyrepoAndDegradationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.empty_home = self.root / "empty-home"
        self.empty_home.mkdir()
        self.env = _isolated_env(self.empty_home)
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

    def test_req1_scattered_git_config_workspace_formats_worktrees_submodules_and_diagnostics(self):
        # 1. Scattered workspace linked via absolute, relative, spaced/quoted, and trailing /_bmad paths.
        ws = self.root / "scattered ws"
        _install_bmad_runtime(ws, project_name="scattered-ws", output_folder="{project-root}/_bmad-obeya")

        repo_abs = self.root / "repo-abs"
        _init_git_repo(repo_abs)
        _git(repo_abs, "config", "bmad.workspace", str(ws))
        self.assertEqual(config_utils.find_project_root(repo_abs), ws)
        self.assertEqual(tickets_mod.find_project_root(repo_abs), ws)
        self.assertEqual(eval_common.find_bmad_root(repo_abs), ws)
        self.assertEqual(config_utils.workspace_link_diagnostics(repo_abs)["status"], "ok")

        # Trailing /_bmad normalizes cleanly to workspace root; inline #/; comments outside quotes strip cleanly.
        repo_rel = self.root / "nested" / "repo-rel"
        _init_git_repo(repo_rel)
        config_file = repo_rel / ".git" / "config"
        config_file.write_text(
            config_file.read_text(encoding="utf-8")
            + '[bmad]\n\tworkspace = "../../wrong-first"\n\tworkspace = "../../scattered ws/_bmad" # trailing comment\n',
            encoding="utf-8",
        )
        self.assertEqual(config_utils.find_project_root(repo_rel), ws)
        self.assertEqual(tickets_mod.find_project_root(repo_rel), ws)

        # Linked worktree of a scattered repo inherits common git config bmad.workspace.
        wt = self.root / "wt-scattered"
        _git(repo_abs, "worktree", "add", str(wt), "-b", "wt-branch")
        wt_sub = wt / "src"
        wt_sub.mkdir()
        self.assertEqual(config_utils.find_project_root(wt_sub), ws)
        self.assertEqual(tickets_mod.find_project_root(wt_sub), ws)
        self.assertEqual(eval_common.find_bmad_root(wt_sub), ws)

        # Submodule without its own bmad.workspace falls through to superproject's bmad.workspace.
        super_repo = self.root / "super"
        _init_git_repo(super_repo)
        _git(super_repo, "config", "bmad.workspace", str(ws))
        sub_seed = self.root / "sub-seed"
        _init_git_repo(sub_seed)
        subprocess.run(
            ["git", "-c", "protocol.file.allow=always", "submodule", "add", str(sub_seed), "mods/sub"],
            cwd=str(super_repo),
            env=_isolated_env(),
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=True,
        )
        sub_dir = super_repo / "mods" / "sub"
        self.assertEqual(config_utils.find_project_root(sub_dir), ws)

        # Broken / missing / uninitialized / unreadable bmad.workspace degrades gracefully and surfaces diagnostics.
        broken_repo = self.root / "broken-ws-repo"
        _init_git_repo(broken_repo)
        missing_target = self.root / "does-not-exist"
        _git(broken_repo, "config", "bmad.workspace", str(missing_target))
        self.assertIsNone(config_utils.find_project_root(broken_repo))
        self.assertIsNone(tickets_mod.find_project_root(broken_repo))
        self.assertEqual(config_utils.workspace_link_diagnostics(broken_repo)["status"], "missing")

        no_bmad_dir = self.root / "plain-empty-dir"
        no_bmad_dir.mkdir()
        _git(broken_repo, "config", "bmad.workspace", str(no_bmad_dir))
        self.assertIsNone(config_utils.find_project_root(broken_repo))
        self.assertEqual(config_utils.workspace_link_diagnostics(broken_repo)["status"], "missing_bmad")

        # Install bmad skill and check resolve_config --check & setup --status report broken link safely.
        _install_bmad_runtime(broken_repo, project_name="broken-inner")
        check_broken = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(broken_repo), "--check"],
            cwd=broken_repo,
            env=self.env,
        )
        self.assertEqual(check_broken.returncode, 0, check_broken.stderr)
        check_data = json.loads(check_broken.stdout)
        self.assertEqual([w["kind"] for w in check_data["warnings"]], ["broken-workspace-link"])

        # Cross-platform PermissionError / unreadable target degradation via mock.patch + POSIX chmod 000.
        orig_stat = Path.stat

        def _deny_target(self_path: Path, *args, **kwargs):
            if self_path == no_bmad_dir:
                raise PermissionError("access denied")
            return orig_stat(self_path, *args, **kwargs)

        with mock.patch.object(Path, "stat", _deny_target):
            diag = config_utils.workspace_link_diagnostics(broken_repo)
            self.assertIsNotNone(diag)
            assert diag is not None
            self.assertEqual(diag["status"], "unreadable")
            self.assertIsNone(config_utils.find_linked_workspace_root(broken_repo))

        if sys.platform != "win32" and not (hasattr(os, "geteuid") and os.geteuid() == 0):
            locked_ws = self.root / "locked-ws"
            _install_bmad_runtime(locked_ws, project_name="locked")
            locked_ws.chmod(0o000)
            self.addCleanup(lambda: locked_ws.chmod(0o755) if locked_ws.exists() else None)
            _git(broken_repo, "config", "bmad.workspace", str(locked_ws))
            diag_chmod = config_utils.workspace_link_diagnostics(broken_repo)
            self.assertIsNotNone(diag_chmod)
            assert diag_chmod is not None
            self.assertEqual(diag_chmod["status"], "unreadable")

    def test_req2_workspace_repo_stacking_path_anchoring_standalone_and_write_protection(self):
        ws = self.root / "ws-stack"
        _install_bmad_runtime(ws, project_name="ws-team", output_folder="{project-root}/_bmad-obeya")
        _write(ws / "docs" / "ws-standard.md", "workspace rule doc\n")
        _write(
            ws / "_bmad" / "custom" / "config.toml",
            '[core]\noutput_folder = "{project-root}/_bmad-obeya"\n'
            '[core.knowledge_sources.ws_docs]\nkind = "path"\ntarget = "{project-root}/docs/ws-standard.md"\n'
            '[core.artifact_destinations.ws_out]\nkind = "path"\ntarget = "exports"\nfor = ["document"]\n'
            '[modules.demo]\nteam_key = "ws-team"\nshared_override = "ws-team"\n',
        )
        _write(
            ws / "_bmad" / "custom" / "config.user.toml",
            '[core]\nactive_initiative = "ws-init"\n[modules.demo]\nuser_stack = "ws-user"\n',
        )
        _write(
            ws / "_bmad" / "custom" / "rules.toml",
            '[[rules]]\nid = "ws-facts"\nmatch = "demo-*"\n'
            '[rules.workflow]\npersistent_facts = ["ws-fact", "file:docs/ws-standard.md"]\n',
        )
        _write(
            ws / "_bmad" / "custom" / "demo-skill.toml",
            '[workflow]\npersistent_facts = ["ws-skill-team"]\nws_dir = "{project-root}/ws-artifacts"\n',
        )

        # Scattered repo linked via git config bmad.workspace (with its own _bmad/).
        repo = self.root / "scattered-app"
        _init_git_repo(repo)
        _git(repo, "config", "bmad.workspace", str(ws))
        _install_bmad_runtime(repo, project_name="app-team", output_folder="{project-root}/_bmad-output")
        _write(repo / "docs" / "repo-standard.md", "repo rule doc\n")
        _write(
            repo / "_bmad" / "custom" / "config.toml",
            '[core]\noutput_folder = "{project-root}/app-out"\n'
            '[modules.demo]\nshared_override = "repo-team"\nrepo_only = "repo-team"\n',
        )
        _write(
            repo / "_bmad" / "custom" / "config.user.toml",
            '[modules.demo]\nuser_stack = "repo-user"\nws_only_user = "repo-user"\n',
        )
        _write(
            repo / "_bmad" / "custom" / "demo-skill.toml",
            '[workflow]\npersistent_facts = ["repo-skill-team", "file:docs/repo-standard.md"]\n',
        )

        skills = repo / ".agents" / "skills"
        skill_dir = self._stage_skill(
            skills,
            "demo-skill",
            '[workflow]\npersistent_facts = ["shipped"]\nws_dir = "{project-root}/default-ws"\n',
        )
        _write(
            skill_dir / "workflow.md",
            "PROJ={{ config.core.project_name }}|INIT={{ config.core.active_initiative }}"
            "|TEAM={{ config.modules.demo.shared_override }}|FACTS={{ workflow.persistent_facts | join(',') }}\n",
        )

        # 1. Stacked resolve_config merges workspace team < repo team < workspace personal < repo personal.
        res_cfg = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            [
                "--project-root",
                str(repo),
                "--key",
                "core.project_name",
                "--key",
                "core.active_initiative",
                "--key",
                "core.output_folder",
                "--key",
                "modules.demo",
                "--resolve-sources",
                "--resolve-destinations",
            ],
            cwd=repo,
            env=self.env,
        )
        self.assertEqual(res_cfg.returncode, 0, res_cfg.stderr)
        cfg_data = json.loads(res_cfg.stdout)
        self.assertEqual(cfg_data["core.project_name"], "app-team")
        self.assertEqual(cfg_data["core.active_initiative"], "ws-init")
        self.assertEqual(
            cfg_data["modules.demo"],
            {
                "team_key": "ws-team",
                "shared_override": "repo-team",
                "repo_only": "repo-team",
                "user_stack": "repo-user",
                "ws_only_user": "repo-user",
            },
        )
        # Outer workspace knowledge source & artifact destination anchored against workspace_root (ws), not repo!
        ks_targets = {s["id"]: s["resolved_target"] for s in cfg_data["knowledge_sources"]["sources"]}
        ad_targets = {d["id"]: d["resolved_target"] for d in cfg_data["artifact_destinations"]["destinations"]}
        self.assertEqual(ks_targets["ws_docs"], (ws / "docs" / "ws-standard.md").as_posix())
        self.assertEqual(ad_targets["ws_out"], (ws / "exports").as_posix())

        # 2. Stacked resolve_customization + per-layer file: ref anchoring + render_skill.
        res_cust = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(repo), "--key", "workflow"],
            cwd=repo,
            env=self.env,
        )
        self.assertEqual(res_cust.returncode, 0, res_cust.stderr)
        wf = json.loads(res_cust.stdout)["workflow"]
        self.assertEqual(
            wf["persistent_facts"],
            [
                "shipped",
                "ws-fact",
                f"file:{(ws / 'docs' / 'ws-standard.md').as_posix()}",
                "ws-skill-team",
                "repo-skill-team",
                "file:docs/repo-standard.md",
            ],
        )
        self.assertEqual(wf["ws_dir"], (ws / "ws-artifacts").as_posix())

        res_render = _run(
            BMAD_SCRIPTS / "render_skill.py",
            ["--skill", str(skill_dir), "--project-root", str(repo)],
            cwd=repo,
            env=self.env,
        )
        self.assertEqual(res_render.returncode, 0, res_render.stdout + res_render.stderr)
        self.assertIn("PROJ=app-team|INIT=ws-init|TEAM=repo-team|FACTS=shipped,ws-fact,", res_render.stdout)
        self.assertTrue((repo / "_bmad" / "render" / "demo-skill").is_dir())
        self.assertFalse((ws / "_bmad" / "render").exists())

        # 3. --no-workspace isolates repo completely across resolve_config, resolve_customization, and render_skill.
        res_no_ws = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(repo), "--no-workspace", "--key", "modules.demo", "--key", "core.active_initiative"],
            cwd=repo,
            env=self.env,
        )
        self.assertEqual(res_no_ws.returncode, 0, res_no_ws.stderr)
        no_ws_data = json.loads(res_no_ws.stdout)
        self.assertNotIn("core.active_initiative", no_ws_data)
        self.assertNotIn("team_key", no_ws_data["modules.demo"])

        res_cust_no_ws = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(skill_dir), "--project-root", str(repo), "--no-workspace", "--key", "workflow"],
            cwd=repo,
            env=self.env,
        )
        self.assertEqual(
            json.loads(res_cust_no_ws.stdout)["workflow"]["persistent_facts"],
            ["shipped", "repo-skill-team", "file:docs/repo-standard.md"],
        )

        # 4. core.standalone = true blocks outer workspace in config.toml, custom/config.toml, or config.user.toml,
        # and higher-layer standalone = false re-enables it.
        _write(repo / "_bmad" / "custom" / "config.toml", "[core]\nstandalone = true\n")
        self.assertEqual(config_utils.find_bmad_roots(repo), (repo,))
        _write(repo / "_bmad" / "custom" / "config.user.toml", "[core]\nstandalone = false\n")
        self.assertEqual(config_utils.find_bmad_roots(repo), (ws, repo))
        _write(repo / "_bmad" / "custom" / "config.user.toml", "[core]\nstandalone = true\n")
        self.assertEqual(config_utils.find_bmad_roots(repo), (repo,))

        # 5. Write-safety: mutating setup / startup_check in a repo without local _bmad/ refuses to mutate outer ws.
        repo_no_bmad = self.root / "repo-unsetup"
        _init_git_repo(repo_no_bmad)
        _git(repo_no_bmad, "config", "bmad.workspace", str(ws))
        startup_res = _run(
            BMAD_SCRIPTS / "startup_check.py",
            ["--skill", str(BMAD_SKILL), "--mark-onboarded"],
            cwd=repo_no_bmad,
            env=self.env,
        )
        self.assertEqual(startup_res.returncode, 1)
        self.assertIn("outside the current repository", startup_res.stderr)
        self.assertFalse((ws / "_bmad" / "custom" / "bmad-state.user.toml").exists())

        setup_res = _run(
            BMAD_SCRIPTS / "setup.py",
            ["--skill", str(BMAD_SKILL)],
            cwd=repo_no_bmad,
            env=self.env,
        )
        self.assertEqual(setup_res.returncode, 1)
        self.assertIn("outside the current repository", setup_res.stderr)

    def test_req3_decoupled_obeya_tickets_and_store_stacking(self):
        ws = self.root / "obeya-ws"
        _install_bmad_runtime(ws, project_name="obeya-ws", output_folder="{project-root}/_bmad-obeya")
        _write(
            ws / "_bmad" / "custom" / "config.user.toml",
            '[core]\nactive_initiative = "epic-alpha"\n',
        )
        _write(
            ws / "_bmad" / "custom" / "ticketing-store-config.toml",
            '[tickets]\nstore = "jira"\n[tickets.extra]\nteam_id = "WS-1"\noverride_me = "ws"\n',
        )
        init_dir = ws / "_bmad-obeya" / "epic-alpha"
        _write(
            init_dir / "epic-alpha.md",
            "---\nid: epic-alpha\ntitle: Alpha\nstatus: in-progress\ntype: epic\n---\n\nAlpha body.\n",
        )
        _write(
            init_dir / "tickets" / "tickets.toml",
            'title = "Alpha"\nstatus = "in-progress"\nnext_id = 2\n'
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "First"\nrefine = false\n',
        )
        _write(
            init_dir / "tickets" / "story-1.md",
            '---\nid: 1\ntitle: "First"\nparent: epic-alpha\nstatus: ready-for-dev\nrefined: true\ntype: story\n---\n\nStory body.\n',
        )

        # Repo with NO _bmad/ linked via bmad.workspace reads workspace Obeya store seamlessly.
        repo = self.root / "code-repo"
        _init_git_repo(repo)
        _git(repo, "config", "bmad.workspace", str(ws))

        res_status = _run(TICKETS_SCRIPT, ["status"], cwd=repo, env=self.env)
        self.assertEqual(res_status.returncode, 0, res_status.stderr)
        status_payload = json.loads(res_status.stdout)
        self.assertEqual(status_payload["store"], "jira")
        self.assertEqual(status_payload["counts"]["total"], 1)

        res_unsynced = _run(TICKETS_SCRIPT, ["next"], cwd=repo, env=self.env)
        self.assertEqual(res_unsynced.returncode, 2)
        self.assertIn("store is jira", res_unsynced.stderr)

        res_next = _run(TICKETS_SCRIPT, ["next", "--synced"], cwd=repo, env=self.env)
        self.assertEqual(res_next.returncode, 0, res_next.stderr)
        next_payload = json.loads(res_next.stdout)
        self.assertEqual(next_payload["store"], "jira")
        self.assertEqual([t["file"] for t in next_payload["ready_to_start"]], ["story-1.md"])

        # Shared-parent / stacked repo inheriting workspace output_folder while overriding ticketing-store-config.
        repo_child = ws / "services" / "api"
        _init_git_repo(repo_child)
        _write(
            ws / "_bmad" / "config.toml",
            '[core]\nproject_name = "obeya-ws"\noutput_folder = "{project-root}/_bmad-obeya"\n\n'
            '[modules.demo]\nteam_ans = "ws-team"\n',
        )
        _write(
            ws / "_bmad" / "custom" / "config.user.toml",
            '[core]\nactive_initiative = "epic-alpha"\n\n[modules.demo]\nuser_ans = "ws-user"\n',
        )
        skills_root = self.root / "installed-skills"
        shutil.copytree(BMAD_SKILL, skills_root / "bmad")
        _write(skills_root / "bmad-demo" / "SKILL.md", "---\nname: bmad-demo\ndescription: demo\n---\n\n# Demo\n")
        _write(
            skills_root / "bmad-demo" / "bmod.toml",
            '[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "github:example/demo"\n\n'
            '[[bmod.config_questions]]\nkey = "team_ans"\nprompt = "Team?"\ndefault = "repo-default"\n\n'
            '[[bmod.config_questions]]\nkey = "user_ans"\nprompt = "User?"\ndefault = "user-default"\nscope = "user"\n',
        )
        # Workspace answers satisfy both questions so `setup.py` neither re-asks nor creates repo `_bmad-output`.
        q_before = _run(
            BMAD_SCRIPTS / "setup.py",
            [
                "--project-root",
                str(repo_child),
                "--skill",
                str(skills_root / "bmad"),
                "--root",
                str(skills_root),
                "--list-config-questions",
            ],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(q_before.returncode, 0, q_before.stderr)
        self.assertEqual(json.loads(q_before.stdout), [])

        setup_res1 = _run(
            BMAD_SCRIPTS / "setup.py",
            ["--project-root", str(repo_child), "--skill", str(skills_root / "bmad"), "--root", str(skills_root)],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(setup_res1.returncode, 0, setup_res1.stderr)
        setup_payload1 = json.loads(setup_res1.stdout)
        self.assertEqual(setup_payload1["pending_questions"], [])
        self.assertEqual(setup_payload1["answers_added"], [])
        self.assertIn("demo", {m["module"] for m in setup_payload1["modules"]})
        self.assertNotIn("output_folder", (repo_child / "_bmad" / "config.toml").read_text(encoding="utf-8"))
        self.assertFalse((repo_child / "_bmad-output").exists())

        setup_res2 = _run(
            BMAD_SCRIPTS / "setup.py",
            ["--project-root", str(repo_child), "--skill", str(skills_root / "bmad"), "--root", str(skills_root)],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(setup_res2.returncode, 0, setup_res2.stderr)
        self.assertEqual(json.loads(setup_res2.stdout)["status"], "current")
        self.assertFalse(json.loads(setup_res2.stdout)["changed"])

        rc_out = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(repo_child), "--key", "core.output_folder"],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(rc_out.returncode, 0, rc_out.stderr)
        self.assertEqual(json.loads(rc_out.stdout)["core.output_folder"], (ws / "_bmad-obeya").resolve().as_posix())

        _write(
            repo_child / "_bmad" / "custom" / "ticketing-store-config.toml",
            '[tickets]\n[tickets.extra]\noverride_me = "repo"\nrepo_tag = "API"\n',
        )
        self.assertEqual(tickets_mod.tickets_root(repo_child), (ws / "_bmad-obeya").resolve())
        merged_store = tickets_mod.store_config(repo_child)
        self.assertEqual(merged_store["store"], "jira")
        self.assertEqual(merged_store["extra"], {"team_id": "WS-1", "override_me": "repo", "repo_tag": "API"})

        # --no-workspace works identically on tickets.py and read_store.py.
        t_iso = _run(
            TICKETS_SCRIPT,
            ["--project-root", str(repo_child), "--no-workspace", "status", str(init_dir)],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(t_iso.returncode, 0, t_iso.stderr)
        self.assertEqual(json.loads(t_iso.stdout)["store"], "repo")

        # Linked repo without local _bmad/ refuses workspace resolution under --no-workspace.
        t_linked_iso = _run(TICKETS_SCRIPT, ["--no-workspace", "status"], cwd=repo, env=self.env)
        self.assertEqual(t_linked_iso.returncode, 1)
        self.assertIn("no project root found", t_linked_iso.stderr)

        res_read_store = _run(
            READ_STORE_SCRIPT,
            ["--project-root", str(repo_child), "-k", "tickets.store", "-k", "tickets.extra.team_id"],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(res_read_store.returncode, 0, res_read_store.stderr)
        self.assertEqual(
            json.loads(res_read_store.stdout),
            {"tickets.store": "jira", "tickets.extra.team_id": "WS-1"},
        )

        res_read_store_iso = _run(
            READ_STORE_SCRIPT,
            ["--project-root", str(repo_child), "--no-workspace", "-k", "tickets.store"],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(res_read_store_iso.returncode, 0, res_read_store_iso.stderr)
        self.assertEqual(res_read_store_iso.stdout.strip(), "repo")

        # Enabling core.standalone = true restores standalone setup output_folder without touching workspace.
        _write(repo_child / "_bmad" / "custom" / "config.toml", "[core]\nstandalone = true\n")
        setup_standalone = _run(
            BMAD_SCRIPTS / "setup.py",
            [
                "--project-root",
                str(repo_child),
                "--skill",
                str(skills_root / "bmad"),
                "--root",
                str(skills_root),
                "--module-answers",
                "-",
            ],
            cwd=repo_child,
            env=self.env,
        )
        # Expect JSON answers prompt error (now module questions ARE pending again locally!) or supply answers:
        self.assertNotEqual(setup_standalone.returncode, 0)
        q_list = _run(
            BMAD_SCRIPTS / "setup.py",
            [
                "--project-root",
                str(repo_child),
                "--skill",
                str(skills_root / "bmad"),
                "--root",
                str(skills_root),
                "--list-config-questions",
            ],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(q_list.returncode, 0, q_list.stderr)
        self.assertEqual({q["key"] for q in json.loads(q_list.stdout)}, {"team_ans", "user_ans"})

        answers_file = self.root / "standalone-answers.toml"
        _write(answers_file, '[modules.demo]\nteam_ans = "solo"\nuser_ans = "solo-u"\n')
        setup_standalone_ok = _run(
            BMAD_SCRIPTS / "setup.py",
            [
                "--project-root",
                str(repo_child),
                "--skill",
                str(skills_root / "bmad"),
                "--root",
                str(skills_root),
                "--module-answers",
                str(answers_file),
            ],
            cwd=repo_child,
            env=self.env,
        )
        self.assertEqual(setup_standalone_ok.returncode, 0, setup_standalone_ok.stderr)
        self.assertIn("output_folder", (repo_child / "_bmad" / "config.toml").read_text(encoding="utf-8"))
        self.assertTrue((repo_child / "_bmad-output").is_dir())

        # Without any _bmad/ root, tickets.py halts cleanly with JSON setup error and zero traceback.
        bare_dir = self.root / "bare-tickets" / "epic-solo"
        _write(bare_dir / "epic-solo.md", "---\nid: epic-solo\ntitle: Solo\nstatus: in-progress\ntype: epic\n---\n")
        _write(
            bare_dir / "tickets" / "tickets.toml",
            'title = "Solo"\nstatus = "in-progress"\nnext_id = 2\n'
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Leaf"\nrefine = false\n',
        )
        _write(
            bare_dir / "tickets" / "story-1.md",
            '---\nid: 1\ntitle: "Leaf"\nparent: epic-solo\nstatus: ready-for-dev\nrefined: true\ntype: story\n---\n',
        )
        res_explicit = _run(TICKETS_SCRIPT, ["status", str(bare_dir)], cwd=self.root, env=self.env)
        self.assertEqual(res_explicit.returncode, 1)
        self.assertNotIn("Traceback", res_explicit.stderr)
        self.assertIn("pass --project-root", json.loads(res_explicit.stderr)["error"])

        # Passing --project-root pointing to ws supplies runtime/store cleanly even for external ticket dirs.
        res_with_ws = _run(
            TICKETS_SCRIPT,
            ["--project-root", str(ws), "status", str(bare_dir)],
            cwd=self.root,
            env=self.env,
        )
        self.assertEqual(res_with_ws.returncode, 0, res_with_ws.stderr)
        self.assertEqual(json.loads(res_with_ws.stdout)["counts"]["total"], 1)

    def test_req4_no_bmad_degradation_matrix(self):
        bare = self.root / "no-bmad-workspace"
        bare.mkdir()
        draft = bare / "draft.md"
        _write(draft, "# Draft\n\nPlain clear writing without invented claims.\n")

        # 1. resolve_customization falls back cleanly to shipped defaults without _bmad/.
        rc = _run(
            BMAD_SCRIPTS / "resolve_customization.py",
            ["--skill", str(REPO_ROOT / "skills" / "core-tools" / "bmad-review"), "--key", "workflow"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(rc.returncode, 0, rc.stderr)
        self.assertNotIn("Traceback", rc.stderr)
        self.assertIn("workflow", json.loads(rc.stdout))

        # 2. knowledge --digest works without _bmad/.
        kn = _run(
            BMAD_SCRIPTS / "knowledge.py",
            ["--root", str(REPO_ROOT / "skills" / "core-tools"), "--digest"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(kn.returncode, 0, kn.stderr)
        self.assertNotIn("Traceback", kn.stderr)
        self.assertIn("BMad Knowledge Digest", kn.stdout)

        # 3. list_templates works without _bmad/.
        lt = _run(
            BMAD_SCRIPTS / "list_templates.py",
            ["--root", str(REPO_ROOT / "skills" / "core-tools"), "--brief"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(lt.returncode, 0, lt.stderr)
        self.assertNotIn("Traceback", lt.stderr)

        # 4. roster works without _bmad/.
        rst = _run(
            BMAD_SCRIPTS / "roster.py",
            ["--root", str(REPO_ROOT / "skills" / "core-tools"), "--brief"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(rst.returncode, 0, rst.stderr)
        self.assertNotIn("Traceback", rst.stderr)
        self.assertIn("agents", json.loads(rst.stdout))

        # 5. detect_env scan works without _bmad/.
        de = _run(BMAD_SCRIPTS / "detect_env.py", ["scan"], cwd=bare, env=self.env)
        self.assertEqual(de.returncode, 0, de.stderr)
        self.assertNotIn("Traceback", de.stderr)
        self.assertIsNone(json.loads(de.stdout)["target_paths"]["project_user_config"])

        # 6. startup_check --no-network works without _bmad/.
        sc = _run(
            BMAD_SCRIPTS / "startup_check.py",
            ["--skill", str(BMAD_SKILL), "--no-network"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(sc.returncode, 0, sc.stderr)
        self.assertNotIn("Traceback", sc.stderr)

        # 7. list_customizable_skills works without _bmad/.
        lcs = _run(
            CUSTOMIZE_LIST_SCRIPT,
            ["--project-root", str(bare), "--skills-root", str(REPO_ROOT / "skills" / "core-tools")],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(lcs.returncode, 0, lcs.stderr)
        self.assertNotIn("Traceback", lcs.stderr)
        self.assertFalse(json.loads(lcs.stdout)["central_config"]["has_setup_config"])

        # 8. resolve_party and resolve_personas fall back cleanly without _bmad/.
        rp = _run(
            RESOLVE_PARTY_SCRIPT,
            [
                "--project-root",
                str(bare),
                "--skill",
                str(REPO_ROOT / "skills" / "core-tools" / "bmad-party-mode"),
                "--list-groups",
            ],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(rp.returncode, 0, rp.stderr)
        self.assertNotIn("Traceback", rp.stderr)

        rpers = _run(
            RESOLVE_PERSONAS_SCRIPT,
            ["--project-root", str(bare), "--skill", str(REPO_ROOT / "skills" / "core-tools" / "bmad-forge-idea")],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(rpers.returncode, 0, rpers.stderr)
        self.assertNotIn("Traceback", rpers.stderr)

        # 9. read_store without _bmad/ uses shipped repo starter cleanly.
        rs = _run(
            READ_STORE_SCRIPT,
            ["--project-root", str(bare), "-k", "tickets.store"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(rs.returncode, 0, rs.stderr)
        self.assertEqual(rs.stdout.strip(), "repo")

        # 10. resolve_config & tickets without dir fail cleanly with actionable error and zero traceback.
        rcfg = _run(BMAD_SCRIPTS / "resolve_config.py", ["--key", "core.output_folder"], cwd=bare, env=self.env)
        self.assertEqual(rcfg.returncode, 1)
        self.assertNotIn("Traceback", rcfg.stderr)
        self.assertIn("_bmad", rcfg.stderr)

        t_nodir = _run(TICKETS_SCRIPT, ["status"], cwd=bare, env=self.env)
        self.assertNotEqual(t_nodir.returncode, 0)
        self.assertNotIn("Traceback", t_nodir.stderr)
        self.assertIn("_bmad", t_nodir.stdout + t_nodir.stderr)

        # 11. founder_numbers, creative_lint, and eval_common require zero _bmad/.
        fn = _run(
            FOUNDER_NUMBERS_SCRIPT,
            ["runway", "--cash", "100000", "--costs", "10000"],
            cwd=bare,
            env=self.env,
        )
        self.assertEqual(fn.returncode, 0, fn.stderr)
        cl = _run(CREATIVE_LINT_SCRIPT, ["metrics", str(draft)], cwd=bare, env=self.env)
        self.assertEqual(cl.returncode, 0, cl.stderr)
        self.assertIsNone(eval_common.find_bmad_root(bare))

    def test_review_edge_cases_parser_setup_no_workspace_and_checks(self):
        # 1. Git-config parser escape, quoting, continuation, and bare-key parity against real `git config --get`.
        cfg = self.root / "test-git-config"
        git_env = {k: v for k, v in self.env.items() if k not in _GIT_ENV_STRIP}
        git_env["GIT_CONFIG_NOSYSTEM"] = "1"
        git_env["GIT_CONFIG_GLOBAL"] = os.devnull

        cases = [
            ("[bmad]\n\tworkspace = C:\\\\Users\\\\me\\\\ws\n", "C:\\Users\\me\\ws"),
            ("[bmad]\n\tworkspace = \\\\\\\\server\\\\share\\\\ws\n", "\\\\server\\share\\ws"),
            ('[bmad]\n\tworkspace = /tmp/q\\"uote\n', '/tmp/q"uote'),
            ("[bmad]\n\tworkspace = /tmp/back\\\\slash\n", "/tmp/back\\slash"),
            ('[bmad]\n\tworkspace = " /lead"\n', " /lead"),
            ('[bmad]\n\tworkspace = "trail "  # comment\n', "trail "),
            ("[bmad]\n\tworkspace = line1\\\nline2\n", "line1line2"),
            ('[bmad]\n\tworkspace = "q1\\\nq2"\n', "q1q2"),
            ("[bmad]\n# see C:\\dir\\\n\tworkspace = /ws\n", "/ws"),
            ("[bmad]\n\tworkspace\n", ""),
        ]
        for content, expected in cases:
            cfg.write_text(content, encoding="utf-8")
            git_res = subprocess.run(
                ["git", "config", "--file", str(cfg), "--get", "bmad.workspace"],
                env=git_env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            git_val = git_res.stdout[:-1] if git_res.stdout.endswith("\n") else git_res.stdout
            self.assertEqual(git_val, expected, f"git mismatch for {content!r}")
            self.assertEqual(config_utils._read_raw_git_config_bmad_workspace(cfg), expected)
            self.assertEqual(tickets_mod._read_raw_git_config_bmad_workspace(cfg), expected)
            self.assertEqual(eval_common._read_raw_git_config_bmad_workspace(cfg), expected)

        # Bare key `[bmad]\n\tworkspace` produces invalid diagnostic without crashing.
        bare_repo = self.root / "bare-key-repo"
        _init_git_repo(bare_repo)
        (bare_repo / ".git" / "config").write_text(
            (bare_repo / ".git" / "config").read_text(encoding="utf-8") + "\n[bmad]\n\tworkspace\n",
            encoding="utf-8",
        )
        diag = config_utils.workspace_link_diagnostics(bare_repo)
        self.assertIsNotNone(diag)
        assert diag is not None
        self.assertEqual(diag["status"], "invalid")

        # 2. `resolve_config.py --check` flags non-bool `core.standalone` in `_bmad/config.toml`.
        bad_standalone = self.root / "bad-standalone"
        _install_bmad_runtime(bad_standalone, project_name="bad-standalone")
        _write(bad_standalone / "_bmad" / "config.toml", '[core]\nproject_name = "bad"\nstandalone = "true"\n')
        chk = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(bad_standalone), "--check"],
            cwd=bad_standalone,
            env=self.env,
        )
        self.assertEqual(chk.returncode, 1)
        chk_payload = json.loads(chk.stdout)
        self.assertFalse(chk_payload["ok"])
        self.assertTrue(
            any(e["kind"] == "type-mismatch" and e["key"] == "core.standalone" for e in chk_payload["errors"])
        )

        # 3. Outer `file:` ref anchoring with spaces in workspace path re-parses cleanly via `_FILE_REF_RE`.
        ws_spaces = self.root / "my ws root"
        _install_bmad_runtime(ws_spaces, project_name="ws-spaces")
        _write(ws_spaces / "docs" / "guide.md", "# Guide\n")
        _write(
            ws_spaces / "_bmad" / "custom" / "bmad-review.toml",
            '[workflow]\npersistent_facts = ["Read file:{project-root}/docs/guide.md before reviewing."]\n',
        )
        child_spaces = ws_spaces / "app"
        _install_bmad_runtime(child_spaces, project_name="app-spaces")
        merged_custom = config_utils.load_customization_for_roots(
            (ws_spaces.resolve(), child_spaces.resolve()),
            REPO_ROOT / "skills" / "core-tools" / "bmad-review",
        )
        fact = merged_custom["workflow"]["persistent_facts"][0]
        self.assertIn('file:"', fact)
        parsed_refs = config_utils._extract_concrete_file_refs(merged_custom)
        self.assertEqual(parsed_refs, [(ws_spaces / "docs" / "guide.md").resolve().as_posix()])

        # 4. Linked worktree pointing to `bmad.workspace` reports `(via bmad.workspace)` on mutating refusal.
        ws_target = self.root / "wt-linked-ws"
        _install_bmad_runtime(ws_target, project_name="wt-linked-ws")
        src_repo = self.root / "wt-linked-src"
        _init_git_repo(src_repo)
        _git(src_repo, "config", "bmad.workspace", str(ws_target))
        src_wt = self.root / "wt-linked-worktree"
        _git(src_repo, "worktree", "add", "-b", "feat/ws-link", str(src_wt))

        sc_mut = _run(BMAD_SCRIPTS / "startup_check.py", ["--mark-onboarded"], cwd=src_wt, env=self.env)
        self.assertEqual(sc_mut.returncode, 1)
        self.assertIn("outside the current repository (via bmad.workspace)", sc_mut.stderr)
        self.assertNotIn("via linked git worktree", sc_mut.stderr)

        su_mut = _run(BMAD_SCRIPTS / "setup.py", ["--skill", str(BMAD_SKILL)], cwd=src_wt, env=self.env)
        self.assertEqual(su_mut.returncode, 1)
        self.assertIn("outside the current repository (via bmad.workspace)", su_mut.stderr)
        self.assertNotIn("via linked git worktree", su_mut.stderr)

        # 5. Isolated `resolve_party.py` and `resolve_personas.py` without `_bmad/` or sibling `bmad/` avoid raw file errors.
        isolated_skills = self.root / "isolated-skills"
        shutil.copytree(REPO_ROOT / "skills" / "core-tools" / "bmad-party-mode", isolated_skills / "bmad-party-mode")
        shutil.copytree(REPO_ROOT / "skills" / "core-tools" / "bmad-forge-idea", isolated_skills / "bmad-forge-idea")
        empty_ws = self.root / "empty-ws"
        empty_ws.mkdir()

        iso_rp = _run(
            isolated_skills / "bmad-party-mode" / "scripts" / "resolve_party.py",
            ["--project-root", str(empty_ws), "--skill", str(isolated_skills / "bmad-party-mode"), "--list-groups"],
            cwd=empty_ws,
            env=self.env,
        )
        self.assertEqual(iso_rp.returncode, 0, iso_rp.stderr)
        self.assertNotIn("can't open file", iso_rp.stdout + iso_rp.stderr)

        iso_pi = _run(
            isolated_skills / "bmad-forge-idea" / "scripts" / "resolve_personas.py",
            ["--project-root", str(empty_ws), "--skill", str(isolated_skills / "bmad-forge-idea")],
            cwd=empty_ws,
            env=self.env,
        )
        self.assertEqual(iso_pi.returncode, 0, iso_pi.stderr)
        self.assertNotIn("can't open file", iso_pi.stdout + iso_pi.stderr)

        # 6. `--no-workspace` without `--project-root` in a linked/shared repo with no local `_bmad/`
        # isolates cleanly (never inherits the workspace root).
        child_no_bmad = ws_target / "no-bmad-child"
        _init_git_repo(child_no_bmad)
        for target_dir in (src_repo, child_no_bmad):
            rc_iso = _run(
                BMAD_SCRIPTS / "resolve_config.py",
                ["--no-workspace", "--key", "core.project_name"],
                cwd=target_dir,
                env=self.env,
            )
            self.assertEqual(rc_iso.returncode, 1)
            self.assertIn("project root not found", rc_iso.stderr)

            rs_iso = _run(
                BMAD_SCRIPTS / "render_skill.py",
                ["--no-workspace", "--skill", str(REPO_ROOT / "skills" / "core-tools" / "bmad-review")],
                cwd=target_dir,
                env=self.env,
            )
            self.assertEqual(rs_iso.returncode, 1)
            self.assertIn("project root not found", rs_iso.stdout)

            cust_iso = _run(
                BMAD_SCRIPTS / "resolve_customization.py",
                ["--no-workspace", "--skill", str(REPO_ROOT / "skills" / "core-tools" / "bmad-review")],
                cwd=target_dir,
                env=self.env,
            )
            self.assertEqual(cust_iso.returncode, 0, cust_iso.stderr)

        # 7. Sparse outer personal override of `knowledge_sources.<id>.target` / `artifact_destinations.<id>.target`
        # resolves relative paths against the workspace root using inherited `kind = "path"`.
        ws_sparse = self.root / "sparse-ws"
        _install_bmad_runtime(ws_sparse, project_name="sparse-ws")
        _write(
            ws_sparse / "_bmad" / "custom" / "config.toml",
            '[core.knowledge_sources.docs]\nkind = "path"\ntarget = "team-docs"\n\n'
            '[core.knowledge_sources.wiki]\nkind = "path"\ntarget = "team-wiki"\n\n'
            '[core.artifact_destinations.site]\nkind = "path"\ntarget = "team-out"\nfor = ["*"]\n\n'
            '[core.artifact_destinations.portal]\nkind = "path"\ntarget = "team-portal"\nfor = ["*"]\n',
        )
        _write(
            ws_sparse / "_bmad" / "custom" / "config.user.toml",
            '[core.knowledge_sources.docs]\ntarget = "personal-docs"\n\n'
            '[core.knowledge_sources.wiki]\ntarget = "space=Docs"\n\n'
            '[core.artifact_destinations.site]\ntarget = "personal-out"\n\n'
            '[core.artifact_destinations.portal]\ntarget = "space=Portal"\n',
        )
        _write(ws_sparse / "personal-docs" / "note.md", "# Personal\n")
        _write(ws_sparse / "personal-out" / ".keep", "")
        inner_sparse = ws_sparse / "services" / "web"
        _init_git_repo(inner_sparse)
        _install_bmad_runtime(inner_sparse, project_name="web")
        _write(
            inner_sparse / "_bmad" / "custom" / "config.toml",
            '[core.knowledge_sources.wiki]\nkind = "mcp"\ntool = "atlassian"\n\n'
            '[core.artifact_destinations.portal]\nkind = "mcp"\ntool = "atlassian"\n',
        )
        rs_sparse = _run(
            BMAD_SCRIPTS / "resolve_config.py",
            ["--project-root", str(inner_sparse), "--resolve-sources", "--resolve-destinations"],
            cwd=inner_sparse,
            env=self.env,
        )
        self.assertEqual(rs_sparse.returncode, 0, rs_sparse.stderr)
        sparse_payload = json.loads(rs_sparse.stdout)
        sources_by_id = {s["id"]: s for s in sparse_payload["knowledge_sources"]["sources"]}
        dests_by_id = {d["id"]: d for d in sparse_payload["artifact_destinations"]["destinations"]}
        self.assertEqual(
            sources_by_id["docs"]["target"],
            (ws_sparse / "personal-docs").resolve().as_posix(),
        )
        self.assertEqual(sources_by_id["wiki"]["kind"], "mcp")
        self.assertEqual(sources_by_id["wiki"]["target"], "space=Docs")
        self.assertEqual(
            dests_by_id["site"]["target"],
            (ws_sparse / "personal-out").resolve().as_posix(),
        )
        self.assertEqual(dests_by_id["portal"]["kind"], "mcp")
        self.assertEqual(dests_by_id["portal"]["target"], "space=Portal")


if __name__ == "__main__":
    unittest.main()
