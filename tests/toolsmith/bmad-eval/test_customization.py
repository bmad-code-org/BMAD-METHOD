"""Pair the real core resolver and renderer with a local deterministic harness."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from test_aggregate_benchmark import run_agg
from test_grade_evals import run_grader
from test_run_evals import RESOLVER, make_project, run, write

PROBE = """import json,sys,subprocess
from pathlib import Path
result=subprocess.check_output([sys.executable,'-B','_bmad/scripts/resolve_customization.py','--skill','.agents/skills/greet','--project-root','.'])
value=json.loads(result)['workflow']['review']
Path('answer.txt').write_text(value)
print(value)
"""


class CustomizationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "project"
        self.skill, self.cases, self.harness = make_project(self.root, [sys.executable, "-B", "-c", PROBE, "{prompt}"])
        write(
            self.cases,
            json.dumps(
                [{"id": "decision", "input": "hello", "checks": [{"type": "file_exists", "path": "answer.txt"}]}]
            ),
        )
        write(self.skill / "customize.toml", '[workflow]\nreview="medium"\n[agent]\npersistent_facts=[]\n')
        self.team = self.root / "_bmad/custom/rules.toml"
        self.user = self.team.parent / "greet.user.toml"
        write(
            self.team,
            '[[rules]]\nmatch="gr*"\n[rules.workflow]\nreview="high"\n[rules.agent]\npersistent_facts=["private note"]\n',
        )
        write(self.user, '[workflow]\nreview="low"\n[agent]\npersistent_facts=["private note"]\n')
        self.plan = {
            "control": {"layers": "effective"},
            "candidate": {
                "from": "control",
                "remove": [{"file": "greet.user.toml", "scope": "project-personal", "key": "workflow.review"}],
            },
            "allow_outputs": ["answer.txt"],
        }
        self.args = [
            "--mode",
            "customization",
            "--skill-path",
            str(self.skill),
            "--core-scripts",
            str(RESOLVER),
            "--project-root",
            str(self.root),
            "--plan",
            str(self.root / "pair.json"),
            "--quiet",
        ]

    def evaluate(self, *args, code=0):
        write(self.root / "pair.json", json.dumps(self.plan))
        res = run(*self.args, *args)
        self.assertEqual(res.returncode, code, res.stderr + res.stdout[:500])
        return json.loads(res.stdout) if res.stdout else {}

    def test_project_helpers_and_saved_paths_cannot_select_the_resolver(self):
        scripts = self.root / "_bmad/scripts"
        for name in ("resolve_customization.py", "config_utils.py"):
            write(scripts / name, 'raise RuntimeError("project helper loaded")')
        index = self.args.index("--core-scripts")
        del self.args[index : index + 2]
        self.assertEqual(self.evaluate("--inspect-only")["inspection"]["changed_keys"], ["workflow.review"])
        out = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness))
        root = Path(out["run_dir"])
        manifest = json.loads((root / "run.json").read_text())
        self.assertEqual(Path(manifest["core_scripts"]), RESOLVER.resolve())
        write(root / "run.json", json.dumps(dict(manifest, core_scripts=str(scripts))))
        result = run("--resume", str(root))
        self.assertEqual(result.returncode, 2)
        self.assertIn("resume core helpers differ", result.stderr)

    def test_changed_helpers_stop_resume_before_import(self):
        scripts = self.root / "selected"
        scripts.mkdir()
        for path in RESOLVER.glob("*.py"):
            shutil.copyfile(path, scripts / path.name)
        self.args[self.args.index("--core-scripts") + 1] = str(scripts)
        out = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness))
        write(scripts / "config_utils.py", 'raise RuntimeError("changed helper loaded")')
        result = run("--resume", out["run_dir"], "--core-scripts", str(scripts))
        self.assertEqual(result.returncode, 2)
        self.assertIn("resume core helpers differ", result.stderr)

    def test_older_resolver_stops_before_running(self):
        scripts = self.root / "previous"
        write(scripts / "resolve_customization.py", "")
        write(scripts / "config_utils.py", "")
        write(self.root / "pair.json", json.dumps(self.plan))
        self.args[self.args.index("--core-scripts") + 1] = str(scripts)
        result = run(*self.args, "--inspect-only")
        self.assertEqual(result.returncode, 2)
        self.assertIn("Update BMad core", result.stderr)
        self.assertNotIn("AttributeError", result.stderr)

    def test_effective_sources_and_identical_arms(self):
        view = self.evaluate("--inspect-only")["inspection"]
        self.assertEqual(view["changed_keys"], ["workflow.review"])
        self.assertEqual(view["control"]["duplicates"], {"agent.persistent_facts": 1})
        self.assertEqual(view["candidate"]["sources"]["workflow.review"], ["shipped", "project-team/rules.toml#0"])
        self.assertNotIn("private note", json.dumps(view))
        details = self.evaluate("--inspect-only", "--show-key", "workflow.review")["inspection"]
        self.assertEqual(
            [details[arm]["values"]["workflow.review"] for arm in ("control", "candidate")], ["low", "high"]
        )
        self.plan["candidate"] = {
            "from": "control",
            "remove": [{"scope": "project-team", "file": "rules.toml", "key": "rules.0.workflow.review"}],
        }
        result = self.evaluate()
        self.assertTrue(result["inspection"]["equivalent"])
        self.assertEqual(result["executed"], 0)
        self.assertFalse((self.root / ".eval-results").exists())

    def test_rendered_links_are_stable_and_follow_step_content(self):
        write(self.skill / "SKILL.md", "render_skill.py")
        write(self.skill / "workflow.md", "Read {{ rendered('steps/review.md') }}\n")
        write(self.skill / "steps/review.md", "Review at {{ workflow.review }}\n")
        edit = self.plan["candidate"]
        self.plan["candidate"] = {"layers": "effective"}
        view = self.evaluate("--inspect-only")["inspection"]
        self.assertTrue(view["equivalent"])
        self.assertEqual(view, self.evaluate("--inspect-only")["inspection"])
        self.plan["candidate"] = edit
        result = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness))
        self.assertTrue(result["inspection"]["render_changed"])
        resumed = run("--resume", result["run_dir"])
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertEqual(json.loads(resumed.stdout)["rerun"], 0)

    def test_pair_uses_real_resolver_and_preserves_local_overrides(self):
        src = self.user.read_bytes()
        out = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness), "--runs", "2")
        folder = Path(out["run_dir"])
        for name, expected in (("control", "low"), ("candidate", "high")):
            self.assertEqual((folder / name / "decision/run-1/cwd/answer.txt").read_text(), expected)
        self.assertEqual(self.user.read_bytes(), src)
        self.assertFalse((self.skill / ".eval-results").exists())
        self.assertEqual(run("--resume", str(folder)).returncode, 0)
        grade = run_grader(str(folder), "--tier0-only")
        self.assertEqual(grade.returncode, 0, grade.stderr)
        report = run_agg("--baseline", str(folder / "control"), "--variant", str(folder / "candidate"))
        self.assertEqual(json.loads(report.stdout)["matched_runs"], 2)
        write(self.user, '[workflow]\nreview="other"\n')
        self.assertEqual(run("--resume", str(folder)).returncode, 2)

    @unittest.skipIf(os.name == "nt", "Windows has no POSIX executable bits")
    def test_customization_input_preserves_execution_bits_and_invalidates_resume(self):
        self.plan["inputs"] = ["extra"]
        source = self.root / "extra"
        write(source, "input")
        source.chmod(0o755)
        out = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness))
        folder = Path(out["run_dir"])
        for arm in ("control", "candidate"):
            self.assertTrue((folder / arm / "decision/cwd/extra").stat().st_mode & 0o111)
        source.chmod(0o644)
        self.assertEqual(run("--resume", str(folder)).returncode, 2)

    def test_cross_root_precedence_and_rules_sibling(self):
        write(self.root.parent / "_bmad/custom/greet.user.toml", '[workflow]\nreview="outer"\n')
        self.assertIn(
            "workspace-personal/greet.user.toml",
            self.evaluate("--inspect-only")["inspection"]["candidate"]["sources"]["workflow.review"],
        )
        write(self.root / "skills/grin/customize.toml", "[agent]\npersistent_facts=[]\n")
        self.plan.update(siblings=["skills/grin"], candidate={"layers": "shipped"})
        sibling = self.evaluate("--inspect-only")["inspection"]["siblings"]["grin"]
        self.assertIn("unmatched-rule-key", sibling["control"]["warnings"])

    def test_unexpected_output_and_wrong_edit_fail(self):
        self.plan["allow_outputs"] = []
        result = self.evaluate("--cases", str(self.cases), "--harness", str(self.harness), code=1)
        self.assertEqual(result["failures"], 2)
        self.plan["candidate"]["remove"][0]["key"] = "workflow.typo"
        self.evaluate("--inspect-only", code=2)

    def test_only_explicit_subject_render_cache_is_allowed(self):
        harness = json.loads(self.harness.read_text(encoding="utf-8"))
        program = (
            PROBE
            + """
cache=Path('_bmad/render/greet/project/generation')
cache.mkdir(parents=True)
(cache/'workflow.md').write_text(value)
"""
        )
        harness["command"] = [sys.executable, "-B", "-c", program, "{prompt}"]
        write(self.harness, json.dumps(harness))
        args = ("--cases", str(self.cases), "--harness", str(self.harness))
        self.plan["allow_outputs"] = ["**"]
        self.evaluate(*args, code=1)
        self.plan["allow_outputs"] = ["answer.txt", "_bmad/render/greet/**"]
        self.assertEqual(self.evaluate(*args)["failures"], 0)
        self.plan["allow_outputs"] = ["_bmad/render/other/**"]
        self.evaluate(*args, code=2)
        self.plan["allow_outputs"] = ["_bmad/custom/**"]
        self.evaluate(*args, code=2)

    def test_selector_halt_beyond_schema_check(self):
        write(self.skill / "SKILL.md", "render_skill.py")
        write(
            self.skill / "workflow.md",
            "{% if workflow.review == 'bad' %}\n{{ halt('invalid') }}\n{% endif %}\n# {{ workflow.review }}\n",
        )
        self.assertTrue(self.evaluate("--inspect-only")["inspection"]["render_changed"])
        self.plan["candidate"] = {
            "from": "control",
            "set": [{"file": "greet.user.toml", "scope": "project-personal", "key": "workflow.review", "value": "bad"}],
        }
        self.evaluate("--inspect-only", code=2)
