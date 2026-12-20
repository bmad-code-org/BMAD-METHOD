"""Deterministic conversation, fresh-session and installation receipts."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

from run_matrix import discover, stage_all
from test_grade_evals import grade_evals
from test_run_evals import eval_common, make_project, run, write

PROBE = """from pathlib import Path
import sys,json
prompt=sys.argv[1]
home=Path.home()/'marker'
if prompt=='start':
    home.touch()
    print('initial answer')
elif prompt.endswith('build'):
    assert home.exists() and 'initial answer' in prompt
    folder=Path('skills/demo')
    folder.mkdir(parents=True)
    (folder/'SKILL.md').write_text('installed')
    print('built')
else:
    assert prompt=='new request' and not home.exists()
    assert Path('.agents/skills/demo/SKILL.md').read_text()=='installed'
    print('fresh')
print(json.dumps({'type':'turn.completed','usage':{'input_tokens':12,'output_tokens':5}}))
"""


class SessionTests(unittest.TestCase):
    def test_visible_replay_and_fresh_home_with_installed_skill(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            probe = PROBE.replace(
                "print('initial answer')",
                "print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'initial answer'}}))",
            ).replace(
                "print('fresh')",
                "print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'fresh'}}))",
            )
            skill, cases, harness = make_project(root, [sys.executable, "-c", probe, "{prompt}"])
            case = {
                "id": "demo",
                "input": "start",
                "rubric": ["review"],
                "turns": [{"input": "build"}, {"session": "fresh", "input": "new request", "install": ["skills/demo"]}],
            }
            write(cases, json.dumps([case]))
            args = (
                "--cases",
                str(cases),
                "--skill-path",
                str(skill),
                "--project-root",
                str(root),
                "--harness",
                str(harness),
            )
            res = run(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            folder = Path(json.loads(res.stdout)["run_dir"]) / "skill/demo"
            evidence = eval_common.extract_transcript_summary(folder / "transcript.jsonl")
            self.assertEqual(evidence["final_response"], "fresh")
            self.assertEqual(evidence["turns"][1]["changed"], ["skills/demo/SKILL.md"])
            self.assertEqual(eval_common.read_json(folder / "timing.json")["total_tokens"], 51)
            self.assertEqual(run(*args, "--read-only").returncode, 2)
            case["turns"][1]["install"] = ["../skills"]
            write(cases, json.dumps([case]))
            self.assertEqual(run(*args).returncode, 2)

    def test_disable_model_invocation_survives_staging(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(
                root / "skills/meta/SKILL.md",
                "---\nname: meta\ndescription: metadata\ndisable-model-invocation: true\n---\n",
            )
            disabled = set()
            skills = discover([root / "skills"], disabled)
            stage_all(root / "staged", skills, disabled)
            from run_triggers import invocation_disabled

            self.assertTrue(invocation_disabled(root / "staged/meta"))

    def test_explicit_insufficient_evidence_stays_unknown(self):
        expectations, _ = grade_evals.parse_judge_json(
            json.dumps(
                {"expectations": [{"passed": None, "insufficient_evidence": True, "evidence": "preview truncated"}]}
            ),
            ["readable"],
            tier="tier1",
        )
        verdict = grade_evals._build_grading_payload(case_id="preview", judge="test", expectations=expectations)
        self.assertEqual(verdict["summary"]["unknown"], 1)
        self.assertEqual(verdict["summary"]["failed"], 0)
