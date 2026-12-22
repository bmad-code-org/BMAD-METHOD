"""run_matrix.py against the fake harness: which staged skill loads, scoring, confusion, exit codes."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"
RUNNER = SCRIPTS_DIR / "run_matrix.py"
sys.path.insert(0, str(SCRIPTS_DIR))

from run_matrix import discover, frontmatter, loaded_skills, score, stage_all  # noqa: E402

FAKE = Path(__file__).resolve().parent / "fake_harness.py"
RESOLVER = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def skill(root: Path, name: str, description: str) -> None:
    write(root / name / "SKILL.md", f"---\nname: {name}\ndescription: '{description}'\n---\n\nReal body.\n")


class MatrixTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.skills = self.root / "skills"
        for name in ("alpha", "beta", "gamma"):
            skill(self.skills / "mod", name, f"Does {name} things. Use when the user says {name}.")
        write(self.skills / "mod" / "beta" / "assets" / "sample" / "SKILL.md", "---\nname: sample\n---\n")
        self.harness = self.root / "harness.json"
        write(self.harness, json.dumps({"command": [sys.executable, str(FAKE), "{prompt}", "{cwd}"]}))

    def run_matrix(self, queries, *extra):
        path = self.root / "matrix.json"
        write(path, json.dumps(queries))
        res = subprocess.run(
            [sys.executable, str(RUNNER), "--skills", str(self.skills), "--queries", str(path),
             "--output-dir", str(self.root / "out"), "--harness", str(self.harness), "--quiet", *extra],
            capture_output=True, text=True,
        )  # fmt: skip
        return res.returncode, json.loads(res.stdout) if res.stdout.strip() else None, res.stderr

    def test_scores_each_query_by_the_skills_that_loaded(self):
        code, out, err = self.run_matrix(
            [
                {"query": "route:alpha", "expect": "alpha"},
                {"query": "route:beta", "expect": "alpha"},
                {"query": "hello", "expect": None},
                {"query": "route:beta route:gamma", "expect": "beta", "also_ok": ["gamma"]},
                {"query": "route:gamma", "expect": None},
                {"query": "hello again", "expect": "alpha"},
                {"query": "crash", "expect": "beta"},
                {"query": "quiet", "expect": None, "also_ok": ["gamma"]},
                {"query": "route:gamma again", "expect": None, "also_ok": ["gamma"]},
            ],
            "--runs-per-query", "2",
        )  # fmt: skip
        self.assertEqual(code, 1, err)
        passed = {r["query"]: r["pass"] for r in out["results"]}
        self.assertEqual(
            passed,
            {
                "route:alpha": True,
                "route:beta": False,
                "hello": True,
                "route:beta route:gamma": True,
                "route:gamma": False,
                "hello again": False,
                "crash": None,
                "quiet": True,
                "route:gamma again": True,
            },
        )
        by_query = {r["query"]: r for r in out["results"]}
        self.assertEqual(by_query["route:beta route:gamma"]["loaded"], {"beta": 1.0, "gamma": 1.0})
        self.assertEqual(by_query["crash"]["runs"], 0)
        self.assertEqual(len(by_query["crash"]["errors"]), 2)
        self.assertEqual(out["confusion"], {"alpha": {"beta": 1, "missed": 1}, "(none)": {"gamma": 1}})
        self.assertEqual(out["summary"], {"total": 9, "passed": 5, "failed": 3, "unmeasured": 1})
        self.assertEqual(out["skills"], 3, "a sample inside a skill's assets is not staged")

        attempt = self.root / "out" / out["run_id"] / "queries" / "q000-r0"
        staged = sorted(p.parent.name for p in (attempt / "cwd" / ".agents" / "skills").glob("*/SKILL.md"))
        self.assertEqual(staged, ["alpha", "beta", "gamma"], "every skill is staged under its own name")
        body = (attempt / "cwd" / ".agents" / "skills" / "alpha" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("Does alpha things.", body)
        self.assertNotIn("Real body.", body)
        self.assertEqual(json.loads((attempt / "timing.json").read_text())["loaded"], ["alpha"])

    def test_empty_matrix_and_blank_query_are_usage_errors(self):
        for queries in ([], [{"query": "  ", "expect": None}]):
            with self.subTest(queries=queries):
                self.assertEqual(self.run_matrix(queries)[0], 2)

    def test_a_query_naming_a_skill_that_is_not_staged_is_a_usage_error(self):
        code, _, err = self.run_matrix([{"query": "x", "expect": "delta"}])
        self.assertEqual(code, 2)
        self.assertIn("'delta'", err)

    def test_two_skills_with_one_name_is_a_usage_error(self):
        skill(self.skills / "other", "alpha", "A second alpha.")
        code, _, err = self.run_matrix([{"query": "x", "expect": None}])
        self.assertEqual(code, 2)
        self.assertIn("two skills are named 'alpha'", err)

    def named_project(self) -> Path:
        project = self.root / "project"
        (project / "_bmad" / "scripts").mkdir(parents=True)
        for name in ("resolve_customization.py", "config_utils.py"):
            (project / "_bmad" / "scripts" / name).write_bytes((RESOLVER / name).read_bytes())
        fake = json.dumps([sys.executable, str(FAKE), "{prompt}", "{cwd}"])
        write(
            project / "_bmad" / "custom" / "bmad-eval.user.toml",
            f"[workflow.harnesses.one]\ncommand = {fake}\n\n[workflow.harnesses.two]\ncommand = {fake}\n",
        )
        return project

    def run_named(self, *names_and_flags):
        path = self.root / "matrix.json"
        write(path, json.dumps([{"query": "route:alpha", "expect": "alpha"}]))
        res = subprocess.run(
            [sys.executable, str(RUNNER), "--skills", str(self.skills), "--queries", str(path),
             "--output-dir", str(self.root / "out"), "--project-root", str(self.named_project()), "--quiet",
             "--runs-per-query", "1", *names_and_flags],
            capture_output=True, text=True,
        )  # fmt: skip
        return res.returncode, res.stdout, res.stderr

    def test_each_named_harness_gets_its_own_run(self):
        code, stdout, err = self.run_named("--harness-name", "one", "--harness-name=two")
        self.assertEqual(code, 0, err)
        out = json.loads(stdout)["harnesses"]
        self.assertEqual(sorted(out), ["one", "two"])
        for name, result in out.items():
            self.assertEqual(result["summary"]["passed"], 1, name)
            self.assertEqual(result["harness"], f"customization workflow.harnesses.{name}")
            self.assertTrue(result["run_id"].endswith(f"trigger-matrix-{name}"), result["run_id"])

    def test_an_unrecorded_harness_name_is_a_usage_error(self):
        code, _, err = self.run_named("--harness-name", "three")
        self.assertEqual(code, 2)
        self.assertIn("recorded: one, two", err)

    def test_a_harness_file_and_a_name_together_are_a_usage_error(self):
        code, _, err = self.run_named("--harness", str(self.harness), "--harness-name", "one")
        self.assertEqual(code, 2)
        self.assertIn("not both", err)

    def test_linked_skill_folders_are_followed_and_a_skill_reached_twice_counts_once(self):
        tool = self.root / "tool-skills"
        tool.mkdir()
        try:
            for name in ("alpha", "beta"):
                (tool / name).symlink_to(self.skills / "mod" / name, target_is_directory=True)
        except OSError:
            self.skipTest("this account cannot create symlinks")
        self.assertEqual(sorted(discover([tool])), ["alpha", "beta"])
        self.assertEqual(sorted(discover([tool, self.skills])), ["alpha", "beta", "gamma"])

    def test_each_staged_skill_keeps_its_description_and_carries_its_own_canary(self):
        skills = {
            "alpha": "Does alpha: the 'first' thing --- fast.\nUse when the user says alpha.",
            "beta": '#1 for "beta". Use when asked.',
        }
        staged = self.root / "staged"
        canaries = stage_all(staged, skills)
        self.assertEqual(sorted(canaries.values()), ["alpha", "beta"])
        for token, name in canaries.items():
            fields, body = frontmatter.split((staged / name / "SKILL.md").read_text(encoding="utf-8"))
            self.assertEqual(frontmatter.load(fields), {"name": name, "description": skills[name]})
            self.assertNotIn(token, fields)
            self.assertEqual(body, f"\nReply with only the exact token `{token}` and stop.\n")

    def test_a_skill_name_that_is_a_path_is_refused(self):
        skill(self.skills / "mod", "delta", "Delta.")
        path = self.skills / "mod" / "delta" / "SKILL.md"
        path.write_text(path.read_text().replace("name: delta", "name: ../escape"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not a plain folder name"):
            discover([self.skills])

    def test_runs_split_across_allowed_skills_pass_and_rates_are_not_rounded_first(self):
        split = score({"query": "q", "expect": "a", "also_ok": ["b", "c"]}, [["a"], ["b"], ["c"]], 3, 0.5)
        self.assertEqual((split["pass"], split["stolen_by"]), (True, []))
        two_of_three = score({"query": "q", "expect": "a"}, [["a"], ["a"], []], 3, 0.667)
        self.assertEqual(two_of_three["loaded"], {"a": 0.667})
        self.assertFalse(two_of_three["pass"], "2/3 is below 0.667 even though it displays as 0.667")
        stolen = score({"query": "q", "expect": "a"}, [["a", "b"], ["b"]], 2, 0.5)
        self.assertEqual((stolen["pass"], stolen["stolen_by"]), (False, ["b"]))

    def test_zero_runs_and_an_abbreviated_option_are_usage_errors(self):
        code, _, err = self.run_matrix([{"query": "x", "expect": None}], "--runs-per-query", "0")
        self.assertEqual(code, 2)
        self.assertIn("at least 1", err)
        code, _, err = self.run_matrix([{"query": "x", "expect": None}], "--harness-n", "a")
        self.assertEqual(code, 2)
        self.assertIn("unrecognized arguments", err)

    def test_skills_left_in_eval_results_are_not_discovered(self):
        skill(self.skills / "mod" / "alpha" / ".eval-results" / "run" / "cwd", "stale", "From an earlier run.")
        skill(self.skills / ".eval-results" / "run", "stale2", "From an earlier run.")
        self.assertEqual(sorted(discover([self.skills])), ["alpha", "beta", "gamma"])

    def test_default_output_is_eval_results_in_the_project_root(self):
        path = self.root / "matrix.json"
        write(path, json.dumps([{"query": "alpha", "expect": "alpha"}]))
        res = subprocess.run(
            [sys.executable, str(RUNNER), "--skills", str(self.skills), "--queries", str(path),
             "--project-root", str(self.root), "--harness", str(self.harness), "--quiet", "--runs-per-query", "1"],
            capture_output=True, text=True,
        )  # fmt: skip
        self.assertIn(res.returncode, (0, 1), res.stderr)
        results = self.root / ".eval-results"
        self.assertEqual((results / ".gitignore").read_text(), "*\n")
        self.assertEqual(len([d for d in results.iterdir() if d.is_dir()]), 1)

    def test_no_harness_exits_3(self):
        path = self.root / "matrix.json"
        write(path, json.dumps([{"query": "x", "expect": None}]))
        res = subprocess.run(
            [sys.executable, str(RUNNER), "--skills", str(self.skills), "--queries", str(path),
             "--output-dir", str(self.root / "out"), "--project-root", str(self.root), "--quiet"],
            capture_output=True, text=True,
        )  # fmt: skip
        self.assertEqual(res.returncode, 3, res.stderr)
        self.assertEqual(json.loads(res.stdout)["status"], "skipped")

    def test_loaded_skills_ignores_tool_results_and_reads_assistant_output_only(self):
        canaries = {"ROUTED-aaaa111111": "alpha", "ROUTED-bbbb222222": "beta"}
        # Claude JSONL: tool_result dumped both skill bodies, assistant only invoked beta
        claude_tx = "\n".join(
            [
                json.dumps(
                    {
                        "type": "user",
                        "message": {
                            "content": [
                                {
                                    "type": "tool_result",
                                    "tool_use_id": "t1",
                                    "content": "ROUTED-aaaa111111\nROUTED-bbbb222222",
                                }
                            ]
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "assistant",
                        "message": {"content": [{"type": "text", "text": "ROUTED-bbbb222222"}]},
                    }
                ),
            ]
        )
        self.assertEqual(loaded_skills(claude_tx, canaries), ["beta"])

        # Agy tool output only -> empty
        agy_tool_tx = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "step_index": 1,
                            "step_type": "tool",
                            "state": "DONE",
                            "tool_info": {"output": "ROUTED-aaaa111111"},
                        },
                    }
                ),
                json.dumps({"event": "result", "result": {"response": "No skill needed."}}),
            ]
        )
        self.assertEqual(loaded_skills(agy_tool_tx, canaries), [])

        # Codex agent_message -> alpha; command_execution -> ignored
        codex_tx = "\n".join(
            [
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "command_execution", "aggregated_output": "ROUTED-bbbb222222"},
                    }
                ),
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"type": "agent_message", "text": "ROUTED-aaaa111111"},
                    }
                ),
            ]
        )
        self.assertEqual(loaded_skills(codex_tx, canaries), ["alpha"])

        # Plain text fallback -> works
        self.assertEqual(loaded_skills("ROUTED-aaaa111111 done", canaries), ["alpha"])


if __name__ == "__main__":
    unittest.main()
