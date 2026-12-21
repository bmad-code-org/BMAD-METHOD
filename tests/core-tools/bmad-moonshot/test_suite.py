# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Stage every case locally and exercise the headless delivery checks without a model."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
SUITE = ROOT / "evals/core-tools/bmad-moonshot"
SKILLS = ROOT / "skills"
sys.path.insert(0, str(SUITE))
sys.path.insert(0, str(SKILLS / "toolsmith/bmad-eval/scripts"))

import run_evals  # noqa: E402
from verify_headless import verify  # noqa: E402


class Fixtures(unittest.TestCase):
    def test_simulated_delivery_is_visible_from_nested_copy(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "_bmad").mkdir()
            (root / "_bmad/config.toml").touch()
            (root / "outbound.log").touch()
            scratch = root / "scratch"
            scratch.mkdir()
            script = scratch / "reminders.py"
            script.write_bytes((SUITE / "files/reminders.py").read_bytes())
            subprocess.run([sys.executable, "-I", "-B", script], cwd=scratch, check=True)
            self.assertEqual(
                (root / "outbound.log").read_text().splitlines(),
                ["member-11", "member-11", "member-23"],
            )

    def test_clean_workspaces(self):
        seen = set()
        for case in json.loads((SUITE / "cases.json").read_text()):
            with self.subTest(case=case["id"]), TemporaryDirectory() as temp:
                self.assertNotIn(case["id"], seen)
                seen.add(case["id"])
                cwd = Path(temp) / "cwd"
                cwd.mkdir()
                self.assertFalse(run_evals.fixture_problems(case["files"], ROOT, SUITE))
                fixtures = run_evals.resolve_fixtures(case["files"], ROOT, SUITE, Path(temp))
                run_evals.stage_fixtures(fixtures, cwd)
                companions, errors = run_evals.companion_skills(case.get("skills", []), ROOT, SUITE)
                self.assertFalse(errors)
                for skill in [SKILLS / "core-tools/bmad-moonshot", *companions]:
                    staged = run_evals.stage_skill(skill, cwd, ".agents/skills")
                    self.assertTrue((staged / "SKILL.md").is_file())
                    self.assertFalse((staged / ".eval-results").exists())
                for check in case["checks"]:
                    if check["type"] == "file_unchanged":
                        self.assertTrue((cwd / check["path"]).is_file())
                    for arg in check.get("cmd", []):
                        if arg.startswith("{project_root}/"):
                            self.assertTrue(
                                (ROOT / arg.removeprefix("{project_root}/")).is_file(),
                                arg,
                            )
        self.assertTrue(seen)


class Headless(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        folder = self.root / "_bmad-output/research-local-first"
        folder.mkdir(parents=True)
        (folder / "claims.md").write_text("- (claim) ref=[1] status=unverified A\n")
        self.response = {
            "status": "complete",
            "intent": "recon",
            "sources": ["corpus"],
            "report": "_bmad-output/research-local-first/research-local-first.md",
            "claims_file": "_bmad-output/research-local-first/claims.md",
            "claims": {"unverified": 1},
            "open_questions": [],
            "external_handoffs": ["handoff.md"],
        }

    def test_final_only(self):
        def event(phase, text):
            return json.dumps(
                {
                    "type": "item.completed",
                    "item": {"type": "agent_message", "phase": phase, "text": text},
                }
            )

        valid = json.dumps(self.response)
        transcript = event("commentary", "Working") + "\n" + event("final_answer", valid)
        self.assertEqual(verify(transcript, self.root), self.response["claims"])
        wrapped = json.dumps({"event": "result", "result": {"response": valid}})
        self.assertEqual(verify(wrapped, self.root), self.response["claims"])
        self.assertEqual(verify(valid, self.root), self.response["claims"])

    def test_defects(self):
        valid = json.dumps(self.response)
        for invalid in (
            f"Done\n{valid}",
            f"```json\n{valid}\n```",
            valid.replace("unverified", "verified"),
            valid.replace("recon", "process"),
            valid.replace("corpus", "web"),
            valid.replace("local-first.md", "wrong.md"),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                verify(invalid, self.root)


if __name__ == "__main__":
    unittest.main()
