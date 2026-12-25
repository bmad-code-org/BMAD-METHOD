import importlib.util
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import tomllib
import unittest
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[3]
BMAD_SKILL_SRC = REPO_ROOT / "skills/core-tools/bmad"
SCRIPTS_SRC = BMAD_SKILL_SRC / "scripts"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


setup = _load_module("bmad_setup_for_startup_tests", SCRIPTS_SRC / "setup.py")
startup_check = _load_module("bmad_startup_check", SCRIPTS_SRC / "startup_check.py")


def _write_bmod(folder: Path, text: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "bmod.toml").write_text(text, encoding="utf-8")


def _make_workspace(root: Path, *, with_bmad: bool = True, gitignore: str | None = "*.user.toml\n"):
    project = root / "project"
    skills = project / ".claude" / "skills"
    bmad_skill = skills / "bmad"
    shutil.copytree(BMAD_SKILL_SRC, bmad_skill)

    remote = root / "remote"
    remote.mkdir(parents=True)

    _write_bmod(
        skills / "bmod-core-tools",
        f"""
[bmod]
code = "core-tools"
version = "1.0.0"
update_source = "file:{(remote / "core-tools").as_posix()}"
skills = ["bmad"]
""",
    )
    _write_bmod(
        remote / "core-tools" / "bmod-core-tools",
        """
[bmod]
code = "core-tools"
version = "1.0.0"
update_source = "github:bmad-code-org/BMAD-METHOD/skills/core-tools"
""",
    )
    _write_bmod(
        skills / "bmod-alpha",
        f"""
[bmod]
code = "alpha"
version = "1.0.0"
update_source = "file:{(remote / "alpha").as_posix()}"
skills = ["alpha-one"]
""",
    )
    _write_bmod(
        skills / "alpha-one",
        """
[skill]
bmod = "bmod-alpha"
source = "github:example/alpha"
""",
    )
    _write_bmod(
        remote / "alpha" / "bmod-alpha",
        """
[bmod]
code = "alpha"
version = "1.0.0"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
    )

    if with_bmad:
        setup.setup(project, bmad_skill, roots=(skills,))
        gi = project / "_bmad" / "custom" / ".gitignore"
        if gitignore is None:
            if gi.exists():
                gi.unlink()
        else:
            gi.write_text(gitignore, encoding="utf-8")

    return project, skills, bmad_skill, remote


class StartupCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.cache = self.root / "xdg-cache"
        self.cache.mkdir()
        self._env = mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.cache)})
        self._env.start()
        self.addCleanup(self._env.stop)

    def _startup(self, project, *flags):
        skills = project / ".claude" / "skills"
        args = ["--project-root", str(project), "--skill", str(skills / "bmad"), "--root", str(skills), "--no-network"]
        with mock.patch.object(startup_check._setup, "print_json") as output:
            self.assertEqual(startup_check.main([*args, *flags]), 0)
        return output.call_args.args[0]

    def test_upgrade_language_offer_is_optional_and_once_per_user_across_projects(self):
        project, skills, bmad, _ = _make_workspace(self.root / "a")
        other, *_ = _make_workspace(self.root / "b")
        startup_check.mark_onboarded(project)
        startup_check.mark_star_prompted(project)
        custom = project / "_bmad" / "custom"
        team = custom / "config.toml"
        original = '[core]\ncommunication_language = "Italian"\ndocument_output_language = "French"\n'
        team.write_text(original, encoding="utf-8")

        self.assertEqual(setup.list_config_questions(project, bmad, roots=(skills,)), [])
        report = self._startup(project)
        self.assertFalse(report["action_needed"])
        self.assertTrue(report["language_offer"])
        self.assertIn("French", report["language_guidance"])
        self.assertNotIn("Italian", report["language_guidance"])
        self.assertTrue(self._startup(project)["language_offer"])  # Checking alone never acknowledges the offer.
        self.assertTrue(self._startup(project, "--mark-language-offered")["persisted"])
        self.assertNotIn("language_offer", self._startup(project))
        self.assertNotIn("language_offer", self._startup(other))
        self.assertTrue(self._startup(other)["first_run"])
        self.assertTrue(startup_check.load_user_state()["star_prompted"])
        self.assertEqual(team.read_text(encoding="utf-8"), original)
        self.assertFalse((custom / "config.user.toml").exists())
        with mock.patch.dict(os.environ, {"XDG_CACHE_HOME": str(self.root / "another-user")}):
            self.assertTrue(self._startup(project)["language_offer"])

    def test_language_offer_after_external_update_and_after_repair(self):
        project, skills, bmad, _ = _make_workspace(self.root)
        custom = project / "_bmad" / "custom"
        startup_check.mark_onboarded(project)
        (project / "_bmad" / "scripts" / "resolve_config.py").write_text("# old version\n", encoding="utf-8")
        stale = self._startup(project)
        self.assertTrue(stale["language_offer"])
        self.assertIn("stale_shared_scripts", [issue["kind"] for issue in stale["local_issues"]])
        setup.setup(project, bmad, roots=(skills,))
        (custom / "config.user.toml").write_text('[core]\ncommunication_language = "German"\n', encoding="utf-8")
        partial = self._startup(project)
        self.assertTrue(partial["language_offer"])
        self.assertIn("German", partial["language_guidance"])
        (custom / "config.toml").write_text('[core]\ndocument_output_language = "French"\n', encoding="utf-8")
        self.assertNotIn("language_offer", self._startup(project))

    def test_first_setup_review_and_project_fallback_survive_other_onboarding_writes(self):
        project, skills, bmad, _ = _make_workspace(self.root, with_bmad=False)
        self.assertNotIn("language_offer", self._startup(project))
        setup.setup(project, bmad, roots=(skills,))
        with mock.patch.object(startup_check, "save_user_state", return_value=(None, "unwritable")):
            self.assertEqual(self._startup(project, "--mark-language-offered")["storage"], "project")
            startup_check.mark_star_prompted(project)
        startup_check.mark_onboarded(project)
        startup_check.dismiss_versions(project, {"alpha": "1.2.0"})
        self.assertNotIn("language_offer", self._startup(project))
        self.assertTrue(startup_check.load_state(project)["language_offered"])

    def test_minimal_payload_when_clean_and_onboarded(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        first = startup_check.run_check(project, bmad_skill, roots=(skills,))
        self.assertTrue(first["action_needed"])
        self.assertTrue(first["first_run"])
        self.assertEqual(first["updates"], [])
        self.assertEqual(first["local_issues"], [])

        marked = startup_check.mark_onboarded(project)
        self.assertTrue(marked["persisted"])
        self.assertEqual(marked["storage"], "project")
        self.assertTrue((project / "_bmad" / "custom" / "bmad-state.user.toml").is_file())

        second = startup_check.run_check(project, bmad_skill, roots=(skills,))
        self.assertEqual(second, {"action_needed": False})

    def test_missing_bmad_flags_blocker_and_never_persists_first_run(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root, with_bmad=False)
        report = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
        self.assertTrue(report["action_needed"])
        self.assertFalse(report["first_run"])
        self.assertEqual([item["kind"] for item in report["local_issues"]], ["missing_bmad"])

        marked = startup_check.mark_onboarded(project)
        self.assertFalse(marked["persisted"])
        self.assertEqual(marked["reason"], "missing_bmad")

        # After setup runs, first_run must still be offered.
        setup.setup(project, bmad_skill, roots=(skills,))
        after = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
        self.assertTrue(after["action_needed"])
        self.assertTrue(after["first_run"])
        self.assertEqual(after["local_issues"], [])

    def test_stale_scripts_flagged_while_optional_questions_stay_quiet(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        # Add an unanswered optional question to bmod-alpha: startup_check must NOT nag on it.
        _write_bmod(
            skills / "bmod-alpha",
            f"""
[bmod]
code = "alpha"
version = "1.0.0"
update_source = "file:{(self.root / "remote" / "alpha").as_posix()}"
skills = ["alpha-one"]

[[bmod.config_questions]]
key = "optional_note"
prompt = "Optional note?"
default = ""
""",
        )
        clean = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
        self.assertEqual(clean, {"action_needed": False})

        # Corrupt a shared script -> stale_shared_scripts must be flagged.
        (project / "_bmad" / "scripts" / "resolve_config.py").write_text("# stale\n", encoding="utf-8")
        stale = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
        self.assertTrue(stale["action_needed"])
        self.assertEqual([item["kind"] for item in stale["local_issues"]], ["stale_shared_scripts"])

    def test_dismiss_suppresses_equal_or_older_and_reoffers_strictly_newer(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            """
[bmod]
code = "alpha"
version = "1.1.0"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
        )

        offered = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1000.0)
        self.assertTrue(offered["action_needed"])
        self.assertFalse(offered["cache_hit"])
        self.assertEqual(len(offered["updates"]), 1)
        self.assertEqual(offered["updates"][0]["module"], "alpha")
        self.assertEqual(offered["updates"][0]["available"], "1.1.0")
        self.assertEqual(offered["updates"][0]["changelog_url"], "https://example.com/alpha/changelog")

        # Dismiss 1.1.0 -> silent both on cache hit and after 24h expiry.
        startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        cached_quiet = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1010.0)
        self.assertEqual(cached_quiet, {"action_needed": False})
        expired_quiet = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1000.0 + 90000.0)
        self.assertEqual(expired_quiet, {"action_needed": False})

        # Ship 1.1.1 -> automatically re-offered after cache expires.
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            """
[bmod]
code = "alpha"
version = "1.1.1"
update_source = "github:example/alpha"
changelog_url = "https://example.com/alpha/changelog"
""",
        )
        reoffered = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1000.0 + 200000.0)
        self.assertTrue(reoffered["action_needed"])
        self.assertEqual(reoffered["updates"][0]["available"], "1.1.1")

    def test_never_proactively_offers_ahead_next_unordered_or_plugin_managed(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)

        # ahead (installed 2.0.0, remote 1.0.0), -next prerelease, unordered -dev, plugin-managed
        _write_bmod(
            skills / "bmod-ahead",
            f'[bmod]\ncode = "ahead"\nversion = "2.0.0"\nupdate_source = "file:{(remote / "ahead").as_posix()}"\nskills = []\n',
        )
        _write_bmod(
            remote / "ahead" / "bmod-ahead",
            '[bmod]\ncode = "ahead"\nversion = "1.0.0"\nupdate_source = "github:example/ahead"\n',
        )
        _write_bmod(
            skills / "bmod-nextmod",
            f'[bmod]\ncode = "nextmod"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "nextmod").as_posix()}"\nskills = []\n',
        )
        _write_bmod(
            remote / "nextmod" / "bmod-nextmod",
            '[bmod]\ncode = "nextmod"\nversion = "1.1.0-next"\nupdate_source = "github:example/nextmod"\n',
        )
        _write_bmod(
            skills / "bmod-unord",
            f'[bmod]\ncode = "unord"\nversion = "1.0.0"\nupdate_source = "file:{(remote / "unord").as_posix()}"\nskills = []\n',
        )
        _write_bmod(
            remote / "unord" / "bmod-unord",
            '[bmod]\ncode = "unord"\nversion = "1.1.0-dev"\nupdate_source = "github:example/unord"\n',
        )
        _write_bmod(
            skills / "bmod-plug",
            '[bmod]\ncode = "plug"\nversion = "1.0.0"\nupdate_source = "plugin:acme-marketplace"\nskills = []\n',
        )
        setup.setup(project, bmad_skill, roots=(skills,))

        result = startup_check.run_check(project, bmad_skill, roots=(skills,))
        self.assertEqual(result, {"action_needed": False})

    def test_pinned_update_is_offered_and_dismissible(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            '[bmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        (project / "skills-lock.json").write_text(
            json.dumps({"skills": {"bmod-alpha": {"source": "example/alpha", "ref": "v1.0.0"}}}),
            encoding="utf-8",
        )
        offered = startup_check.run_check(project, bmad_skill, roots=(skills,))
        self.assertTrue(offered["action_needed"])
        self.assertEqual(offered["updates"][0]["state"], "pinned")
        self.assertIn("instruction", offered["updates"][0])

        startup_check.dismiss_versions(project, {"alpha": "1.2.0"})
        self.assertEqual(startup_check.run_check(project, bmad_skill, roots=(skills,)), {"action_needed": False})

    def test_unprotected_gitignore_falls_back_to_os_cache_without_dirtying_project(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root, gitignore="# empty\n")
        res = startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertFalse((project / "_bmad" / "custom" / "bmad-state.user.toml").exists())
        loaded = startup_check.load_state(project)
        self.assertEqual(loaded["dismissed_versions"], {"alpha": "1.1.0"})

    def test_cache_hit_and_status_bypass_and_parallel_execution(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        for idx in range(3):
            code = f"m{idx}"
            _write_bmod(
                skills / f"bmod-{code}",
                f'[bmod]\ncode = "{code}"\nversion = "1.0.0"\nupdate_source = "file:{(remote / code).as_posix()}"\nskills = []\n',
            )
            _write_bmod(
                remote / code / f"bmod-{code}",
                f'[bmod]\ncode = "{code}"\nversion = "1.0.0"\nupdate_source = "github:example/{code}"\n',
            )
        setup.setup(project, bmad_skill, roots=(skills,))

        active = 0
        peak = 0
        lock = threading.Lock()
        real_report = startup_check._setup.module_update_report

        def slow_report(proj, inst, *, timeout=10):
            nonlocal active, peak
            with lock:
                active += 1
                peak = max(peak, active)
            time.sleep(0.08)
            try:
                return real_report(proj, inst, timeout=timeout)
            finally:
                with lock:
                    active -= 1

        with mock.patch.object(startup_check._setup, "module_update_report", side_effect=slow_report) as patched:
            first = startup_check.run_check(project, bmad_skill, roots=(skills,), now=5000.0)
            self.assertEqual(first, {"action_needed": False})
            self.assertGreaterEqual(peak, 2, "expected concurrent module update checks")
            first_calls = patched.call_count

            # Second call within TTL hits cache -> zero extra module_update_report calls.
            second = startup_check.run_check(project, bmad_skill, roots=(skills,), now=5100.0)
            self.assertEqual(second, {"action_needed": False})
            self.assertEqual(patched.call_count, first_calls)

        # Explicit setup.status_report always bypasses cache and sees live bump.
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            '[bmod]\ncode = "alpha"\nversion = "1.5.0"\nupdate_source = "github:example/alpha"\n',
        )
        status = setup.status_report(project, bmad_skill, roots=(skills,))
        alpha = next(m for m in status["modules"] if m["module"] == "alpha")
        self.assertEqual(alpha["update"]["state"], "newer-available")
        self.assertEqual(alpha["update"]["source_version"], "1.5.0")

    def test_offline_error_fails_silently_without_blocking(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        with mock.patch.object(startup_check._setup, "read_source_file", side_effect=OSError("network unreachable")):
            res = startup_check.run_check(project, bmad_skill, roots=(skills,))
        self.assertEqual(res, {"action_needed": False})

    def test_cli_dismiss_multiple_modules_atomically(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        rc = startup_check.main(
            [
                "--project-root",
                str(project),
                "--skill",
                str(bmad_skill),
                "--dismiss",
                "alpha=1.1.0",
                "beta=2.3.4",
            ]
        )
        self.assertEqual(rc, 0)
        data = tomllib.loads((project / "_bmad" / "custom" / "bmad-state.user.toml").read_text(encoding="utf-8"))
        self.assertEqual(data["dismissed_versions"], {"alpha": "1.1.0", "beta": "2.3.4"})

    def test_gitignore_with_only_config_user_toml_uses_cache_fallback(self):
        project, _skills, _bmad_skill, _remote = _make_workspace(self.root, gitignore="config.user.toml\n")
        self.assertFalse(startup_check.can_write_project_state(project))
        res = startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertFalse((project / "_bmad" / "custom" / "bmad-state.user.toml").exists())

        # A later negation like !bmad-state.user.toml must also prevent project-state writes.
        (project / "_bmad" / "custom" / ".gitignore").write_text(
            "*.user.toml\n!bmad-state.user.toml\n", encoding="utf-8"
        )
        self.assertFalse(startup_check.can_write_project_state(project))

    def test_dismiss_versions_does_not_downgrade_higher_stored_version(self):
        project, _skills, _bmad_skill, _remote = _make_workspace(self.root)
        startup_check.dismiss_versions(project, {"alpha": "2.0.0"})
        startup_check.dismiss_versions(project, {"alpha": "1.5.0"})
        self.assertEqual(startup_check.load_state(project)["dismissed_versions"], {"alpha": "2.0.0"})

    def test_fallback_cache_is_per_user_and_rejects_symlink_targets(self):
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("XDG_CACHE_HOME", None)
            default_dir = startup_check.cache_dir()
            self.assertNotEqual(default_dir.parent, Path(tempfile.gettempdir()))

        project, _skills, _bmad_skill, _remote = _make_workspace(self.root, gitignore="# empty\n")
        victim = self.root / "victim.txt"
        victim.write_text("untouched", encoding="utf-8")
        state_path = startup_check.fallback_state_path(project)
        state_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            state_path.symlink_to(victim)
        except OSError:
            self.skipTest("symlinks unavailable on this platform")

        saved_path, storage = startup_check.save_state(project, {"first_run_offered": True})
        self.assertIsNone(saved_path)
        self.assertEqual(storage, "unwritable")
        self.assertEqual(victim.read_text(encoding="utf-8"), "untouched")

    def test_newer_fallback_dismissal_survives_older_project_state(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        self.assertTrue((project / "_bmad" / "custom" / "bmad-state.user.toml").is_file())

        # Drop .gitignore protection so the next dismissal goes to fallback cache.
        (project / "_bmad" / "custom" / ".gitignore").write_text("# empty\n", encoding="utf-8")
        res = startup_check.dismiss_versions(project, {"alpha": "1.2.0"})
        self.assertEqual(res["storage"], "cache")
        self.assertEqual(startup_check.load_state(project)["dismissed_versions"], {"alpha": "1.2.0"})

        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            '[bmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        self.assertEqual(startup_check.run_check(project, bmad_skill, roots=(skills,)), {"action_needed": False})

    def test_update_cache_invalidates_when_lock_pin_changes(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root)
        startup_check.mark_onboarded(project)
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            '[bmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        unpinned = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1000.0)
        self.assertEqual(unpinned["updates"][0]["state"], "newer-available")
        self.assertNotIn("instruction", unpinned["updates"][0])

        # Pin in skills-lock.json -> must NOT reuse stale unpinned cache entry within TTL.
        (project / "skills-lock.json").write_text(
            json.dumps({"skills": {"bmod-alpha": {"source": "example/alpha", "ref": "v1.0.0"}}}),
            encoding="utf-8",
        )
        offline = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1010.0, no_network=True)
        self.assertEqual(offline, {"action_needed": False})

        pinned = startup_check.run_check(project, bmad_skill, roots=(skills,), now=1010.0)
        self.assertFalse(pinned["cache_hit"])
        self.assertEqual(pinned["updates"][0]["state"], "pinned")
        self.assertIn("instruction", pinned["updates"][0])

    def test_cli_returns_nonzero_when_state_is_unwritable(self):
        project, skills, bmad_skill, remote = _make_workspace(self.root, gitignore="# empty\n")
        _write_bmod(
            remote / "alpha" / "bmod-alpha",
            '[bmod]\ncode = "alpha"\nversion = "1.2.0"\nupdate_source = "github:example/alpha"\n',
        )
        with mock.patch.object(startup_check, "save_state", return_value=(None, "unwritable")):
            self.assertEqual(
                startup_check.main(["--project-root", str(project), "--skill", str(bmad_skill), "--mark-onboarded"]),
                1,
            )
            self.assertEqual(
                startup_check.main(
                    ["--project-root", str(project), "--skill", str(bmad_skill), "--dismiss", "alpha=1.2.0"]
                ),
                1,
            )
            self.assertEqual(
                startup_check.main(
                    [
                        "--project-root",
                        str(project),
                        "--skill",
                        str(bmad_skill),
                        "--root",
                        str(skills),
                        "--dismiss-all",
                    ]
                ),
                1,
            )

    def test_star_prompt_persists_globally_across_projects(self):
        project_a, skills_a, bmad_a, _remote_a = _make_workspace(self.root / "a")
        first_a = startup_check.run_check(project_a, bmad_a, roots=(skills_a,), no_network=True)
        self.assertTrue(first_a["first_run"])
        self.assertTrue(first_a["star_prompt"])

        rc = startup_check.main(
            [
                "--project-root",
                str(project_a),
                "--skill",
                str(bmad_a),
                "--mark-onboarded",
                "--mark-star-prompted",
            ]
        )
        self.assertEqual(rc, 0)
        user_state_file = startup_check.cache_dir() / "user-state.toml"
        self.assertTrue(user_state_file.is_file())
        self.assertEqual(tomllib.loads(user_state_file.read_text(encoding="utf-8")), {"star_prompted": True})
        self.assertEqual(
            startup_check.run_check(project_a, bmad_a, roots=(skills_a,), no_network=True),
            {"action_needed": False},
        )

        project_b, skills_b, bmad_b, _remote_b = _make_workspace(self.root / "b")
        first_b = startup_check.run_check(project_b, bmad_b, roots=(skills_b,), no_network=True)
        self.assertTrue(first_b["action_needed"])
        self.assertTrue(first_b["first_run"])
        self.assertFalse(first_b["star_prompt"])

    def test_star_prompt_falls_back_to_project_state_and_is_preserved(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        with mock.patch.object(startup_check, "save_user_state", return_value=(None, "unwritable")):
            marked = startup_check.mark_star_prompted(project)
        self.assertTrue(marked["persisted"])
        self.assertEqual(marked["storage"], "project")
        state_file = project / "_bmad" / "custom" / "bmad-state.user.toml"
        self.assertTrue(tomllib.loads(state_file.read_text(encoding="utf-8")).get("star_prompted"))

        after_star = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
        self.assertTrue(after_star["first_run"])
        self.assertFalse(after_star["star_prompt"])

        # Subsequent project-state writes must preserve star_prompted.
        startup_check.mark_onboarded(project)
        startup_check.dismiss_versions(project, {"alpha": "1.1.0"})
        saved = tomllib.loads(state_file.read_text(encoding="utf-8"))
        self.assertTrue(saved.get("first_run_offered"))
        self.assertTrue(saved.get("star_prompted"))
        self.assertEqual(saved.get("dismissed_versions"), {"alpha": "1.1.0"})

    def test_mark_star_prompted_requires_bmad_dir(self):
        project, _skills, bmad_skill, _remote = _make_workspace(self.root, with_bmad=False)
        res = startup_check.mark_star_prompted(project)
        self.assertEqual(res, {"mode": "mark-star-prompted", "persisted": False, "reason": "missing_bmad"})
        self.assertEqual(
            startup_check.main(["--project-root", str(project), "--skill", str(bmad_skill), "--mark-star-prompted"]),
            1,
        )
        self.assertEqual(
            startup_check.main(
                [
                    "--project-root",
                    str(project),
                    "--skill",
                    str(bmad_skill),
                    "--mark-onboarded",
                    "--mark-star-prompted",
                ]
            ),
            1,
        )
        self.assertFalse(startup_check.user_state_path().exists())

    def test_user_state_rejects_symlink_targets(self):
        victim = self.root / "victim-user.txt"
        victim.write_text("untouched", encoding="utf-8")
        user_path = startup_check.user_state_path()
        user_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            user_path.symlink_to(victim)
        except OSError:
            self.skipTest("symlinks unavailable on this platform")

        saved_path, storage = startup_check.save_user_state({"star_prompted": True})
        self.assertIsNone(saved_path)
        self.assertEqual(storage, "unwritable")
        self.assertEqual(victim.read_text(encoding="utf-8"), "untouched")

    def test_cli_mark_star_prompted_returns_nonzero_when_unwritable(self):
        project, _skills, bmad_skill, _remote = _make_workspace(self.root, gitignore="# empty\n")
        with (
            mock.patch.object(startup_check, "save_user_state", return_value=(None, "unwritable")),
            mock.patch.object(startup_check, "save_state", return_value=(None, "unwritable")),
        ):
            self.assertEqual(
                startup_check.main(
                    ["--project-root", str(project), "--skill", str(bmad_skill), "--mark-star-prompted"]
                ),
                1,
            )
            self.assertEqual(
                startup_check.main(
                    [
                        "--project-root",
                        str(project),
                        "--skill",
                        str(bmad_skill),
                        "--mark-onboarded",
                        "--mark-star-prompted",
                    ]
                ),
                1,
            )

    def test_hostile_home_unresolvable_and_chmod_000_succeeds(self):
        project, skills, bmad_skill, _remote = _make_workspace(self.root)
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("XDG_CACHE_HOME", None)
            os.environ.pop("LOCALAPPDATA", None)
            with mock.patch("pathlib.Path.home", side_effect=RuntimeError("no home")):
                self.assertIsNone(startup_check.cache_dir())
                first = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
                self.assertTrue(first["action_needed"])
                self.assertTrue(first["first_run"])
                marked = startup_check.mark_onboarded(project)
                self.assertTrue(marked["persisted"])
                self.assertEqual(marked["storage"], "project")
                self.assertEqual(
                    startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True),
                    {"action_needed": False},
                )
                # Without protected .gitignore, cache fallback unavailable degrades cleanly to unwritable.
                (project / "_bmad" / "custom" / ".gitignore").write_text("# empty\n", encoding="utf-8")
                self.assertEqual(startup_check.save_state(project, {"first_run_offered": True}), (None, "unwritable"))

            if sys.platform != "win32" and (not hasattr(os, "geteuid") or os.geteuid() != 0):
                (project / "_bmad" / "custom" / ".gitignore").write_text("*.user.toml\n", encoding="utf-8")
                state_file = project / "_bmad" / "custom" / "bmad-state.user.toml"
                if state_file.exists():
                    state_file.unlink()
                locked_home = self.root / "locked-home"
                locked_home.mkdir()
                with mock.patch.dict(os.environ, {"HOME": str(locked_home), "USERPROFILE": str(locked_home)}):
                    try:
                        os.chmod(locked_home, 0o000)
                        with mock.patch("pathlib.Path.home", return_value=locked_home):
                            res = startup_check.run_check(project, bmad_skill, roots=(skills,), no_network=True)
                            self.assertTrue(res["first_run"])
                            self.assertEqual(startup_check.mark_onboarded(project)["storage"], "project")
                    finally:
                        os.chmod(locked_home, 0o700)


if __name__ == "__main__":
    unittest.main()
