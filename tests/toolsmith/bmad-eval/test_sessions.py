"""Deterministic conversation, fresh-session and installation receipts."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-eval/scripts"))

from run_matrix import discover, stage_all  # noqa: E402
from test_grade_evals import grade_evals  # noqa: E402
from test_run_evals import eval_common, make_project, run, write  # noqa: E402

PROBE = """from pathlib import Path
import sys,json
prompt=sys.argv[1]
home=Path.home()/'marker'
if prompt=='start':
    home.touch()
    for phase, text in [('commentary','looking'), ('final_answer','initial answer')]:
        print(json.dumps({'type':'item.completed','item':{'type':'agent_message','phase':phase,'text':text}}))
elif prompt.endswith('build'):
    assert home.exists() and 'initial answer' in prompt and 'looking' not in prompt
    folder=Path('skills/demo')
    folder.mkdir(parents=True)
    (folder/'SKILL.md').write_text('installed')
    print('built')
else:
    assert prompt=='new request' and not home.exists()
    assert Path('.agents/skills/demo/SKILL.md').read_text()=='installed'
    print(json.dumps({'type':'item.completed','item':{'type':'agent_message','text':'fresh'}}))
print(json.dumps({'type':'turn.completed','usage':{'input_tokens':12,'output_tokens':5}}))
"""


class SessionTests(unittest.TestCase):
    def test_phased_messages_keep_progress_out_of_the_final_answer(self):
        def message(phase, text):
            return json.dumps(
                {"type": "item.completed", "item": {"type": "agent_message", "phase": phase, "text": text}}
            )

        progress = message("commentary", '{"verdict":"pending"}')
        final = message("final_answer", '{"verdict":"hold"}')
        self.assertEqual(eval_common.extract_transcript_text(progress)["final_response"], "")
        reply = eval_common.extract_transcript_text(progress + "\n" + final)["final_response"]
        self.assertEqual(json.loads(reply), {"verdict": "hold"})

    def test_visible_replay_and_fresh_home_with_installed_skill(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            skill, cases, harness = make_project(root, [sys.executable, "-c", PROBE, "{prompt}"])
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
            self.assertEqual(evidence["turns"][0]["assistant"], "initial answer")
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
