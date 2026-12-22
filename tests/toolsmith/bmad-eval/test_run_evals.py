"""run_evals.py against the fake harness: staging, containment, exit codes, run folders."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

import eval_common  # noqa: E402
import run_evals  # noqa: E402

RUNNER = SCRIPTS_DIR / "run_evals.py"
FAKE = Path(__file__).resolve().parent / "fake_harness.py"
RESOLVER = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_project(root: Path, command: list[str] | None = None) -> tuple[Path, Path, Path]:
    """A project with a skill, a cases file, a fixture and a harness file. Returns (skill, cases, harness)."""
    skill = root / "skills" / "greet"
    write(skill / "SKILL.md", "---\nname: greet\ndescription: Greets. Use when greeting.\n---\nSay hi.\n")
    write(skill / "scripts" / "__pycache__" / "x.pyc", "")
    write(skill / "evals" / "cases.json", "[]")
    write(skill / "assets" / "evals" / "kept.md", "")
    write(root / "fixtures" / "notes.md", "fixture\n")
    cases = root / "evals" / "cases.json"
    write(
        cases,
        json.dumps(
            [
                {"id": "c1", "input": "yes hello", "rubric": ["says hi"], "files": ["fixtures/notes.md"]},
                {"id": "../escape", "input": "hello", "rubric": ["x"]},
            ]
        ),
    )
    harness = root / "harness.json"
    write(
        harness,
        json.dumps(
            {
                "command": command or [sys.executable, str(FAKE), "{prompt}", "{cwd}"],
                "skill_dir": ".agents/skills",
                "env": {"FAKE_CONFIG_DIR": "~/.fake", "FORWARDED": "", "ABSENT": ""},
                "home_files": [".fake/auth.json"],
            }
        ),
    )
    return skill, cases, harness


def run(*args: str, host_home: Path | None = None) -> subprocess.CompletedProcess:
    """Run the runner with a host secret set and, when given, a fake host home holding a login file."""
    env = {**os.environ, "HOST_SECRET": "must-not-leak", "FORWARDED": "yes"}
    env.pop("ABSENT", None)
    if host_home is not None:
        (host_home / ".fake").mkdir(parents=True, exist_ok=True)
        (host_home / ".fake" / "auth.json").write_text("{}", encoding="utf-8")
        env.update(HOME=str(host_home), USERPROFILE=str(host_home))
    return subprocess.run([sys.executable, str(RUNNER), *args], capture_output=True, encoding="utf-8", env=env)


class RunEvalsTest(unittest.TestCase):
    def test_baseline_stages_a_copy_and_contains_the_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            out = root / "out"
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(out),
                "--mode", "baseline", "--project-root", str(root), "--harness", str(harness), "--quiet",
                host_home=root / "host-home",
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            summary = json.loads(res.stdout)
            self.assertEqual(summary["executed"], 4)
            run_dir = Path(summary["run_dir"])
            staged = run_dir / "skill" / "c1" / "cwd" / ".agents" / "skills" / "greet"
            self.assertTrue(staged.is_dir() and not staged.is_symlink(), "the skill is copied, not linked")
            self.assertFalse((staged / "scripts" / "__pycache__").exists())
            self.assertFalse((staged / "evals").exists(), "the skill's own cases stay out of the run")
            self.assertTrue(
                (staged / "assets" / "evals" / "kept.md").is_file(), "only the top-level evals/ is left out"
            )
            self.assertFalse((run_dir / "bare" / "c1" / "cwd" / ".agents").exists(), "bare config stages nothing")
            self.assertEqual((run_dir / "skill" / "c1" / "cwd" / "fixtures" / "notes.md").read_text(), "fixture\n")
            case = run_dir / "skill" / "c1"
            self.assertTrue((case / "cwd" / "made.txt").is_file(), "the workspace comes back as cwd/")
            self.assertFalse((case / "cwd" / ".git").exists())
            where = Path((case / "cwd" / "where.txt").read_text())
            self.assertNotIn(run_dir.resolve(), where.parents, "the run happened outside the project")
            self.assertEqual((case / "cwd" / "login.txt").read_text(), "True", "home_files brought the login over")
            seen = json.loads((case / "cwd" / "env.json").read_text())
            self.assertEqual(seen["FORWARDED"], "yes", "an empty value forwards the host's")
            self.assertNotIn("ABSENT", seen, "a var the host lacks is left out")
            self.assertTrue(
                seen["FAKE_CONFIG_DIR"].endswith(".fake") and Path(seen["FAKE_CONFIG_DIR"]).is_absolute(), "~ expands"
            )
            for name in ("prompt.txt", "transcript.jsonl", "stderr.txt", "timing.json", "case.json"):
                self.assertTrue((case / name).is_file(), name)
            # the id with `..` stays inside the run folder
            self.assertTrue((run_dir / "skill" / "_escape").is_dir())
            self.assertFalse((out / "escape").exists())
            timing = json.loads((run_dir / "skill" / "c1" / "timing.json").read_text())
            self.assertEqual(timing["status"], "ok")
            self.assertEqual(timing["total_tokens"], 15)
            self.assertTrue(timing["tokens_reported"])
            run_json = json.loads((run_dir / "run.json").read_text())
            self.assertEqual(run_json["command"][2], "{prompt}")

    def test_edit_in_a_run_does_not_touch_the_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(cases, json.dumps([{"id": "e", "input": "edit-me", "rubric": ["x"]}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("name: greet", (skill / "SKILL.md").read_text())

    def test_nested_output_patterns_only_allow_new_files_under_the_prefix(self):
        changes = eval_common.unexpected_changes
        pattern = ["reports/*/**"]
        self.assertEqual(changes({}, {"reports/release/sub/answer.md": "new"}, pattern), [])
        self.assertEqual(changes({}, {"reports/release/answer.md": "new"}, pattern), [])
        for name in ("elsewhere/release/answer.md", "_bmad/release/answer.md", "reports/answer.md"):
            self.assertEqual(changes({}, {name: "new"}, pattern), [name])
        path = "reports/release/answer.md"
        self.assertEqual(changes({path: "before"}, {path: "after"}, pattern), [path])

    def test_fixture_escaping_the_workspace_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(root / "secret.txt", "s\n")
            out = root / "out"
            for files in (["../../secret.txt"], [{"from": "../../secret.txt", "to": "safe.txt"}]):
                write(cases, json.dumps([{"id": "f", "input": "hello", "rubric": ["x"], "files": files}]))
                res = run(
                    "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(out),
                    "--project-root", str(root / "evals" / "deep"), "--harness", str(harness), "--quiet",
                )  # fmt: skip
                self.assertEqual(res.returncode, 2, files)
                self.assertIn("..", res.stderr)
                self.assertFalse(out.exists())
            # Defense-in-depth: stage_fixtures still rejects destination traversal directly.
            with self.assertRaisesRegex(ValueError, "escapes"):
                run_evals.stage_fixtures([(root / "secret.txt", "../../escape.txt")], root / "cwd")

    def test_runs_zero_and_malformed_cases_exit_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--runs", "0", "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("at least 1", res.stderr)

            write(cases, "{not valid json")
            res_bad = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res_bad.returncode, 2)
            self.assertIn("invalid cases file", res_bad.stderr)

    def test_failures_exit_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(cases, json.dumps([{"id": "k", "input": "crash", "rubric": ["x"]}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 1)
            self.assertEqual(json.loads(res.stdout)["failures"], 1)

    def test_missing_command_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root, command=["no-such-harness-xyz", "{prompt}"])
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 1)
            self.assertEqual({r["status"] for r in json.loads(res.stdout)["results"]}, {"harness-missing"})

    def test_no_harness_stages_only_and_exits_3(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, _ = make_project(root)
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 3, res.stderr)
            summary = json.loads(res.stdout)
            self.assertEqual(summary["skipped"], 2)
            self.assertIn("BMad is not set up", summary["harness"])

    def test_absolute_or_missing_fixture_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            absolute = str(root / "fixtures" / "notes.md")
            two = ["https://github.com/o/r/blob/abc/before/notes.md", "https://github.com/o/r/blob/abc/after/notes.md"]
            for files, said in (
                ([absolute], "absolute paths"),
                (["~/notes.md"], "absolute paths"),
                (["gone.md"], "not found"),
                (two, "one would replace the other"),
                (["https://github.com/o/r/blob/abc/../../../escape.md"], "cannot contain '..'"),
            ):
                write(cases, json.dumps([{"id": "f", "input": "hello", "rubric": ["x"], "files": files}]))
                res = run(
                    "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                    "--project-root", str(root), "--harness", str(harness), "--quiet",
                )  # fmt: skip
                self.assertEqual(res.returncode, 2, files)
                self.assertIn(said, res.stderr)
                self.assertFalse((root / "out").exists())

    def test_renamed_fixture_lands_at_its_to_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            files = [{"from": "fixtures/notes.md", "to": "_bmad/config.toml"}]
            write(cases, json.dumps([{"id": "r", "input": "hello", "rubric": ["x"], "files": files}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            cwd = Path(json.loads(res.stdout)["run_dir"]) / "skill" / "r" / "cwd"
            self.assertEqual((cwd / "_bmad" / "config.toml").read_text(), "fixture\n")
            self.assertFalse((cwd / "fixtures" / "notes.md").exists())

    def test_bad_renamed_fixture_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            for entry, said in (
                ({"from": "fixtures/notes.md"}, "needs both"),
                ({"from": "fixtures/notes.md", "to": None}, "needs both"),
                ({"from": None, "to": "x.md"}, "needs both"),
                ({"from": "fixtures/notes.md", "to": "../out.md"}, "inside the workspace"),
                ({"from": "fixtures/notes.md", "to": "/tmp/out.md"}, "inside the workspace"),
                ({"from": "fixtures/notes.md", "to": "\\tmp\\out.md"}, "inside the workspace"),
                ({"from": "fixtures/notes.md", "to": "C:\\out.md"}, "inside the workspace"),
                ({"from": "fixtures/notes.md", "to": "~/out.md"}, "inside the workspace"),
            ):
                write(cases, json.dumps([{"id": "b", "input": "hello", "rubric": ["x"], "files": [entry]}]))
                res = run(
                    "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                    "--project-root", str(root), "--harness", str(harness), "--quiet",
                )  # fmt: skip
                self.assertEqual(res.returncode, 2, entry)
                self.assertIn(said, res.stderr)

    def test_normalized_duplicate_fixture_dest_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            files = ["fixtures/notes.md", {"from": "fixtures/notes.md", "to": "./fixtures//notes.md"}]
            write(cases, json.dumps([{"id": "d", "input": "hello", "rubric": ["x"], "files": files}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("one would replace the other", res.stderr)
            self.assertFalse((root / "out").exists())

    def test_companion_skills_stage_beside_the_skill_but_not_in_bare(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(root / "skills" / "engine" / "SKILL.md", "---\nname: engine\ndescription: Runs.\n---\n")
            write(cases, json.dumps([{"id": "s", "input": "hello", "rubric": ["x"], "skills": ["skills/engine"]}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--mode", "baseline", "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            run_dir = Path(json.loads(res.stdout)["run_dir"])
            staged = run_dir / "skill" / "s" / "cwd" / ".agents" / "skills"
            self.assertTrue((staged / "engine" / "SKILL.md").is_file())
            self.assertTrue((staged / "greet" / "SKILL.md").is_file())
            self.assertFalse((run_dir / "bare" / "s" / "cwd" / ".agents" / "skills" / "engine").exists())

    def test_missing_companion_skill_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(cases, json.dumps([{"id": "m", "input": "hello", "rubric": ["x"], "skills": ["skills/gone"]}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("no SKILL.md", res.stderr)
            self.assertFalse((root / "out").exists())

    def test_companion_skill_traversal_and_collision_stop_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(root / "a" / "helper" / "SKILL.md", "---\nname: helper\ndescription: A.\n---\n")
            write(root / "b" / "helper" / "SKILL.md", "---\nname: helper\ndescription: B.\n---\n")
            write(root / "other" / "greet" / "SKILL.md", "---\nname: greet\ndescription: Shadow.\n---\n")
            for skills, said in (
                (["../skills/engine"], "relative to the project root"),
                (["a/helper", "b/helper"], "collides"),
                (["other/greet"], "collides"),
            ):
                write(cases, json.dumps([{"id": "c", "input": "hello", "rubric": ["x"], "skills": skills}]))
                res = run(
                    "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                    "--project-root", str(root), "--harness", str(harness), "--quiet",
                )  # fmt: skip
                self.assertEqual(res.returncode, 2, skills)
                self.assertIn(said, res.stderr)
                self.assertFalse((root / "out").exists())

    def test_companion_skill_colliding_with_variant_stops_before_any_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            variant = root / "variants" / "greet-v1"
            write(variant / "SKILL.md", "---\nname: greet\ndescription: Variant.\n---\n")
            write(root / "other" / "greet-v1" / "SKILL.md", "---\nname: greet-v1\ndescription: Shadow.\n---\n")
            write(root / "skills" / "engine" / "SKILL.md", "---\nname: engine\ndescription: Runs.\n---\n")
            write(cases, json.dumps([{"id": "v", "input": "hello", "rubric": ["x"], "skills": ["other/greet-v1"]}]))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--mode", "variant", "--variant-path", str(variant),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("collides", res.stderr)
            self.assertFalse((root / "out").exists())

            write(cases, json.dumps([{"id": "ok", "input": "hello", "rubric": ["x"], "skills": ["skills/engine"]}]))
            res_ok = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--mode", "variant", "--variant-path", str(variant),
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res_ok.returncode, 0, res_ok.stderr)

    @unittest.skipIf(os.name == "nt", "the fake gh is a shell script")
    def test_github_fixture_is_fetched_at_its_ref_and_staged_by_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            bin_dir = root / "bin"
            write(bin_dir / "gh", '#!/bin/sh\necho "$@" > "$(dirname "$0")/args"\necho fetched\n')
            (bin_dir / "gh").chmod(0o755)
            url = "https://github.com/o/r/blob/abc123/shardtest/my%20doc.md"
            write(cases, json.dumps([{"id": "g", "input": "hello", "rubric": ["x"], "files": [url]}]))
            env = {**os.environ, "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}
            res = subprocess.run(
                [sys.executable, str(RUNNER), "--cases", str(cases), "--skill-path", str(skill),
                 "--output-dir", str(root / "out"), "--project-root", str(root), "--harness", str(harness), "--quiet"],
                capture_output=True, text=True, env=env,
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("repos/o/r/contents/shardtest/my%20doc.md?ref=abc123", (bin_dir / "args").read_text())
            run_dir = Path(json.loads(res.stdout)["run_dir"])
            self.assertEqual((run_dir / "skill" / "g" / "cwd" / "my doc.md").read_text(), "fetched\n")

    def test_invalid_harness_is_a_usage_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(harness, json.dumps({"command": ["claude", "-p"]}))
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 2)
            self.assertIn("{prompt}", res.stderr)

    def test_run_folders_never_collide(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            fixed_now = datetime(2026, 12, 20, 5, 0, 0)
            with mock.patch.object(eval_common, "datetime") as mock_dt:
                mock_dt.now.return_value = fixed_now
                a_id, a_dir = eval_common.make_run_dir(out, "x")
                b_id, b_dir = eval_common.make_run_dir(out, "x")
            self.assertNotEqual(a_dir, b_dir)
            self.assertTrue(a_dir.is_dir() and b_dir.is_dir())
            self.assertEqual(b_id, f"{a_id}-2")

    def test_eval_results_folder_ignores_itself(self):
        with tempfile.TemporaryDirectory() as tmp:
            results = Path(tmp) / "skill" / ".eval-results"
            eval_common.make_run_dir(results, "x")
            self.assertEqual((results / ".gitignore").read_bytes(), b"*\n")
            (results / ".gitignore").write_text("custom\n")
            eval_common.make_run_dir(results, "y")
            self.assertEqual((results / ".gitignore").read_text(), "custom\n", "an existing file is kept")
            eval_common.make_run_dir(Path(tmp) / "elsewhere", "x")
            self.assertFalse((Path(tmp) / "elsewhere" / ".gitignore").exists())

    def test_default_output_is_the_skills_eval_results_and_never_staged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(skill / ".eval-results" / "old-run" / "report.md", "earlier report\n")
            write(skill / "nested" / ".eval-results" / "report.md", "nested report\n")
            self.assertEqual(eval_common.results_dir_for(skill), skill / ".eval-results")
            res = run(
                "--cases", str(cases), "--skill-path", str(skill), "--mode", "quality",
                "--project-root", str(root), "--harness", str(harness), "--quiet",
            )  # fmt: skip
            self.assertEqual(res.returncode, 0, res.stderr)
            run_dir = Path(json.loads(res.stdout)["run_dir"])
            self.assertEqual(run_dir.parent, (skill / ".eval-results").resolve())
            self.assertEqual((skill / ".eval-results" / ".gitignore").read_text(), "*\n")
            staged = run_dir / "skill" / "c1" / "cwd" / ".agents" / "skills" / "greet"
            self.assertTrue((staged / "SKILL.md").is_file())
            self.assertFalse((staged / ".eval-results").exists(), "earlier reports never reach the clean room")
            self.assertFalse((staged / "nested" / ".eval-results").exists())
            self.assertTrue((skill / ".eval-results" / "old-run" / "report.md").is_file(), "the source is untouched")

    def test_contained_and_safe_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(eval_common.contained(root, "a/b.txt"), (root / "a" / "b.txt").resolve())
            with self.assertRaises(ValueError):
                eval_common.contained(root, "../b.txt")
            with self.assertRaises(ValueError):
                eval_common.contained(root, "/etc/passwd")
        self.assertEqual(eval_common.safe_name("../escape"), "_escape")
        self.assertEqual(eval_common.safe_name(".."), "unnamed")
        self.assertEqual(eval_common.safe_name("Case 1/B"), "Case_1_B")

    def test_read_only_pools_home_uv_cache_reuses_sandbox_and_cleans_mutations(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            spy = root / "spy.py"
            write(
                spy,
                (
                    "import json, os, pathlib, sys\n"
                    "prompt = sys.argv[1]\n"
                    "cwd = pathlib.Path.cwd()\n"
                    "marker = cwd / '.seen'\n"
                    "if 'mutate' in prompt:\n"
                    "    (cwd / 'dirty.txt').write_text('oops', encoding='utf-8')\n"
                    "print(json.dumps({'home': os.environ['HOME'], 'uv_cache': os.environ.get('UV_CACHE_DIR'), "
                    "'cwd': str(cwd), 'had_dirty': (cwd / 'dirty.txt').exists()}))\n"
                ),
            )
            skill, cases, harness = make_project(root, command=[sys.executable, str(spy), "{prompt}"])
            write(
                cases,
                json.dumps(
                    [
                        {"id": "q1-mutate", "input": "mutate", "rubric": ["x"], "files": ["fixtures/notes.md"]},
                        {"id": "q2-clean", "input": "clean", "rubric": ["x"], "files": ["fixtures/notes.md"]},
                        {"id": "q3-other", "input": "clean", "rubric": ["x"]},
                    ]
                ),
            )
            res = subprocess.run(
                [
                    sys.executable,
                    str(RUNNER),
                    "--cases",
                    str(cases),
                    "--skill-path",
                    str(skill),
                    "--output-dir",
                    str(root / "out"),
                    "--project-root",
                    str(root),
                    "--harness",
                    str(harness),
                    "--workers",
                    "1",
                    "--read-only",
                    "--quiet",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, res.stderr)
            run_dir = Path(json.loads(res.stdout)["run_dir"])
            t1 = json.loads((run_dir / "skill" / "q1-mutate" / "timing.json").read_text())
            t2 = json.loads((run_dir / "skill" / "q2-clean" / "timing.json").read_text())
            self.assertEqual(t1["workspace_mutations"], ["dirty.txt"])
            self.assertEqual(t2["workspace_mutations"], [])
            # Mutated file was saved for q1, cleaned before q2, and clean q2 avoided copying cwd
            self.assertTrue((run_dir / "skill" / "q1-mutate" / "cwd" / "dirty.txt").is_file())
            self.assertFalse((run_dir / "skill" / "q2-clean" / "cwd").exists())

            d1 = json.loads((run_dir / "skill" / "q1-mutate" / "transcript.jsonl").read_text())
            d2 = json.loads((run_dir / "skill" / "q2-clean" / "transcript.jsonl").read_text())
            d3 = json.loads((run_dir / "skill" / "q3-other" / "transcript.jsonl").read_text())
            self.assertEqual(d1["home"], d2["home"])
            self.assertEqual(d1["home"], d3["home"])
            self.assertTrue(d1["uv_cache"])
            self.assertEqual(d1["cwd"], d2["cwd"])
            self.assertNotEqual(d2["cwd"], d3["cwd"])
            self.assertFalse(d2["had_dirty"])

    def test_resume_skips_ok_trials_and_reruns_failed_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            calls_log = root / "calls.jsonl"
            flaky_flag = root / "fail_once.flag"
            write(flaky_flag, "1")
            spy = root / "resume_spy.py"
            write(
                spy,
                (
                    "import json, pathlib, sys\n"
                    "prompt = sys.argv[1]\n"
                    f"log = pathlib.Path({str(calls_log)!r})\n"
                    f"flag = pathlib.Path({str(flaky_flag)!r})\n"
                    "with log.open('a', encoding='utf-8') as fh:\n"
                    "    fh.write(json.dumps({'prompt': prompt}) + '\\n')\n"
                    "if 'flaky' in prompt and flag.is_file():\n"
                    "    flag.unlink()\n"
                    "    (pathlib.Path.cwd() / 'stale.txt').write_text('stale', encoding='utf-8')\n"
                    "    print('transient error', file=sys.stderr)\n"
                    "    sys.exit(1)\n"
                    "(pathlib.Path.cwd() / 'fresh.txt').write_text('ok:' + prompt, encoding='utf-8')\n"
                    "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'ok'}]}}))\n"
                    "print(json.dumps({'type': 'result', 'usage': {'input_tokens': 5, 'output_tokens': 5}}))\n"
                ),
            )
            skill, cases, harness = make_project(root, command=[sys.executable, str(spy), "{prompt}"])
            write(
                cases,
                json.dumps(
                    [
                        {"id": "ok-case", "input": "stable", "rubric": ["x"]},
                        {"id": "flaky-case", "input": "flaky", "rubric": ["x"]},
                    ]
                ),
            )
            res1 = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--workers", "1", "--quiet",
            )  # fmt: skip
            self.assertEqual(res1.returncode, 1)
            sum1 = json.loads(res1.stdout)
            run_dir = Path(sum1["run_dir"])
            self.assertEqual((sum1["executed"], sum1["failures"]), (1, 1))
            ok_timing_before = (run_dir / "skill" / "ok-case" / "timing.json").read_text(encoding="utf-8")
            self.assertTrue((run_dir / "skill" / "flaky-case" / "cwd" / "stale.txt").is_file())

            # Resume using ONLY --resume (inferring --cases/--skill-path/--mode/--runs from run.json)
            res2 = run("--resume", str(run_dir), "--project-root", str(root), "--harness", str(harness), "--quiet")
            self.assertEqual(res2.returncode, 0, res2.stderr)
            sum2 = json.loads(res2.stdout)
            self.assertEqual(sum2["run_dir"], str(run_dir))
            self.assertTrue(sum2["resumed"])
            self.assertEqual((sum2["total"], sum2["executed"], sum2["failures"]), (2, 2, 0))
            self.assertEqual((sum2["preserved"], sum2["rerun"]), (1, 1))
            # ok-case was never touched again; flaky-case cleaned stale.txt and succeeded
            self.assertEqual(
                (run_dir / "skill" / "ok-case" / "timing.json").read_text(encoding="utf-8"), ok_timing_before
            )
            self.assertFalse((run_dir / "skill" / "flaky-case" / "cwd" / "stale.txt").exists())
            self.assertTrue((run_dir / "skill" / "flaky-case" / "cwd" / "fresh.txt").is_file())
            calls = [json.loads(ln)["prompt"] for ln in calls_log.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(calls.count("stable"), 1, "ok-case must not be rerun on --resume")
            self.assertEqual(calls.count("flaky"), 2, "flaky-case should run once initially and once on --resume")

            # execution-summary.json on disk reflects both preserved and rerun trials
            disk_summary = json.loads((run_dir / "execution-summary.json").read_text(encoding="utf-8"))
            self.assertEqual(disk_summary["executed"], 2)
            self.assertEqual(len(disk_summary["results"]), 2)

    def test_resume_multi_run_reruns_only_failed_attempt_and_missing_dir_exits_2(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill, cases, harness = make_project(root)
            write(cases, json.dumps([{"id": "c1", "input": "hello", "rubric": ["x"]}]))
            res1 = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(root), "--harness", str(harness), "--runs", "2", "--quiet",
            )  # fmt: skip
            self.assertEqual(res1.returncode, 0, res1.stderr)
            run_dir = Path(json.loads(res1.stdout)["run_dir"])
            run1_before = (run_dir / "skill" / "c1" / "run-1" / "timing.json").read_text(encoding="utf-8")
            # Simulate run-2 timing out
            write(
                run_dir / "skill" / "c1" / "run-2" / "timing.json",
                json.dumps({"case_id": "c1", "config": "skill", "status": "timeout"}),
            )
            res2 = run("--resume", str(run_dir), "--project-root", str(root), "--harness", str(harness), "--quiet")
            self.assertEqual(res2.returncode, 0, res2.stderr)
            sum2 = json.loads(res2.stdout)
            self.assertEqual((sum2["preserved"], sum2["rerun"], sum2["executed"]), (1, 1, 2))
            self.assertEqual(
                (run_dir / "skill" / "c1" / "run-1" / "timing.json").read_text(encoding="utf-8"), run1_before
            )
            t2 = json.loads((run_dir / "skill" / "c1" / "run-2" / "timing.json").read_text(encoding="utf-8"))
            self.assertEqual(t2["status"], "ok")

            # Missing --resume directory exits 2
            bad = run("--resume", str(root / "does-not-exist"), "--harness", str(harness), "--quiet")
            self.assertEqual(bad.returncode, 2)
            self.assertIn("resume directory not found", bad.stderr)

    def test_resume_deletes_stale_grading_and_preserves_harness_name_and_case_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            project = root / "project"
            (project / "_bmad" / "scripts").mkdir(parents=True)
            for name in ("resolve_customization.py", "config_utils.py"):
                (project / "_bmad" / "scripts" / name).write_bytes((RESOLVER / name).read_bytes())

            flaky_flag = root / "fail_once.flag"
            write(flaky_flag, "1")
            named_spy = root / "named_spy.py"
            write(
                named_spy,
                (
                    "import json, pathlib, sys\n"
                    "prompt = sys.argv[1]\n"
                    f"flag = pathlib.Path({str(flaky_flag)!r})\n"
                    "if 'flaky' in prompt and flag.is_file():\n"
                    "    flag.unlink()\n"
                    "    sys.exit(1)\n"
                    "print(json.dumps({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'NAMED:' + prompt}]}}))\n"
                ),
            )
            default_cmd = json.dumps([sys.executable, "-c", "import sys; sys.exit(9)", "{prompt}"])
            named_cmd = json.dumps([sys.executable, str(named_spy), "{prompt}"])
            write(
                project / "_bmad" / "custom" / "bmad-eval.user.toml",
                f"[workflow.harness]\ncommand = {default_cmd}\n\n"
                f'[workflow.harnesses.named]\ncommand = {named_cmd}\nskill_dir = ".custom/skills"\n',
            )
            skill = project / "skills" / "greet"
            write(skill / "SKILL.md", "---\nname: greet\ndescription: Greets. Use when greeting.\n---\nHi.\n")
            cases = project / "evals" / "cases.json"
            write(
                cases,
                json.dumps(
                    [
                        {"id": "ok-case", "input": "stable", "rubric": ["x"]},
                        {"id": "flaky-case", "input": "flaky", "rubric": ["x"]},
                        {"id": "unselected-case", "input": "never", "rubric": ["x"]},
                    ]
                ),
            )

            res1 = run(
                "--cases", str(cases), "--skill-path", str(skill), "--output-dir", str(root / "out"),
                "--project-root", str(project), "--harness-name", "named",
                "--case-ids", "ok-case,flaky-case", "--workers", "1", "--quiet",
            )  # fmt: skip
            self.assertEqual(res1.returncode, 1)
            run_dir = Path(json.loads(res1.stdout)["run_dir"])
            run_meta = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
            self.assertEqual(run_meta["skill_dir"], ".custom/skills")
            self.assertEqual(run_meta["harness_name"], "named")
            self.assertEqual(run_meta["case_ids"], ["ok-case", "flaky-case"])

            # Plant grading.json on both ok-case (preserved) and flaky-case (stale from failed attempt).
            ok_grading = run_dir / "skill" / "ok-case" / "grading.json"
            stale_grading = run_dir / "skill" / "flaky-case" / "grading.json"
            write(ok_grading, json.dumps({"case_id": "ok-case", "expectations": []}))
            write(stale_grading, json.dumps({"case_id": "flaky-case", "expectations": []}))

            # Resume without --harness-name or --case-ids: must restore both from run.json and purge stale grading.
            res2 = run("--resume", str(run_dir), "--project-root", str(project), "--workers", "1", "--quiet")
            self.assertEqual(res2.returncode, 0, res2.stderr)
            sum2 = json.loads(res2.stdout)
            self.assertEqual(sum2["harness"], "customization workflow.harnesses.named")
            self.assertEqual((sum2["total"], sum2["preserved"], sum2["rerun"]), (2, 1, 1))
            self.assertTrue(ok_grading.is_file(), "preserved ok attempt keeps its grading.json")
            self.assertFalse(stale_grading.exists(), "rerun failed attempt deletes stale grading.json")
            self.assertFalse((run_dir / "skill" / "unselected-case").exists(), "case_ids filter preserved on --resume")


if __name__ == "__main__":
    unittest.main()
