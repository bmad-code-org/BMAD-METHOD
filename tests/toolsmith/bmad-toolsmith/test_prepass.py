"""Tests for prepass.py: the JSON contract and the shape inference."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith/scripts/prepass.py"

KEYS = {
    "skill",
    "shape_hint",
    "files",
    "skill_md_tokens",
    "total_tokens",
    "has_customize",
    "has_scripts",
    "scripts",
    "description_chars",
    "has_use_when",
    "frontmatter_ok",
    "bmod_kind",
    "path_findings",
    "script_findings",
    "long_paragraphs",
    "toml_errors",
    "help_findings",
    "token_method",
    "evals_dir",
    "tests_dir",
    "skill_path",
    "triggers",
    "customize_findings",
    "repeated_passages",
}
SKILL_MD = "---\nname: {name}\ndescription: 'Does a thing. Use when asked.'\n---\n\n# Body\n\n{body}\n"
GOOD_SCRIPT = '# /// script\n# requires-python = ">=3.11"\n# ///\nprint(1)\n'


def make_skill(root: Path, name="bmad-demo", body="Read `references/a.md`.", files=None, skill_md=True) -> Path:
    skill = root / name
    skill.mkdir(parents=True)
    if skill_md:
        (skill / "SKILL.md").write_text(SKILL_MD.format(name=name, body=body), encoding="utf-8")
    for rel, text in (files or {}).items():
        path = skill / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return skill


def prepass(skill: Path):
    res = subprocess.run([sys.executable, str(SCRIPT), str(skill)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


class PrepassTest(unittest.TestCase):
    def test_shared_party_entries_are_consumed_by_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                files={
                    "customize.toml": '[[workflow.party_members]]\ncode="critic"\n'
                    '[[workflow.party_groups]]\nid="panel"\nmembers=["critic"]\n',
                },
            )
            self.assertEqual(prepass(skill)["customize_findings"], [])

    def test_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                body="Read `references/a.md` and `references/missing.md`. Run `uv run scripts/go.py`.",
                files={
                    "references/a.md": "A reference.\n",
                    "scripts/go.py": GOOD_SCRIPT,
                    "scripts/bare.py": "print(2)\n",
                    "scripts/tests/test_go.py": "import unittest\n",
                    "assets/SKILL-template.md": "template\n",
                    "customize.toml": "[workflow]\nx = 1\n",
                    ".scratch.md": "- (note) hidden\n",
                },
            )
            data = prepass(skill)
            self.assertEqual(set(data), KEYS)
            self.assertEqual(data["skill"], "bmad-demo")
            kinds = {f["path"]: f["kind"] for f in data["files"]}
            self.assertEqual(
                kinds,
                {
                    "SKILL.md": "entry",
                    "references/a.md": "prompt",
                    "scripts/go.py": "script",
                    "scripts/bare.py": "script",
                    "scripts/tests/test_go.py": "test",
                    "assets/SKILL-template.md": "asset",
                    "customize.toml": "config",
                },
            )
            self.assertTrue(all(f["tokens"] > 0 for f in data["files"]))
            self.assertEqual(data["total_tokens"], sum(f["tokens"] for f in data["files"]))
            self.assertEqual(
                data["skill_md_tokens"], kinds and next(f["tokens"] for f in data["files"] if f["path"] == "SKILL.md")
            )
            self.assertTrue(data["has_customize"])
            self.assertTrue(data["has_scripts"])
            self.assertEqual(
                data["scripts"],
                [
                    {"path": "scripts/bare.py", "has_pep723": False, "has_test": False, "has_argparse": False},
                    {"path": "scripts/go.py", "has_pep723": True, "has_test": True, "has_argparse": False},
                ],
            )
            self.assertEqual(data["description_chars"], len("Does a thing. Use when asked."))
            self.assertTrue(data["has_use_when"])
            self.assertTrue(data["frontmatter_ok"])
            self.assertEqual(sorted(f["rule"] for f in data["path_findings"]), ["bare-script-call", "missing-file"])
            self.assertEqual(sorted(f["rule"] for f in data["script_findings"]), ["pep723-missing", "test-missing"])
            self.assertEqual(data["shape_hint"], "plain-skill")
            self.assertEqual(data["token_method"], "chars/4")

    def test_long_paragraphs(self):
        long_paragraph = " ".join(["Do this thing now."] * 40)
        long_sentence = " ".join(["word"] * 61) + "."
        body = f"Short line.\n\n{long_paragraph}\n\n- {long_sentence}\n\n# {long_paragraph}\n\n| {long_paragraph} |"
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                body=body,
                files={
                    "references/fenced.md": f"```text\n{long_paragraph}\n```\n",
                    "assets/template.md": f"{long_paragraph}\n",
                },
            )
            found = prepass(skill)["long_paragraphs"]
            self.assertEqual(
                found,
                [
                    {"path": "SKILL.md", "line": 10, "words": 160, "sentences": 40, "longest_sentence": 4},
                    {"path": "SKILL.md", "line": 12, "words": 62, "sentences": 1, "longest_sentence": 62},
                    {"path": "assets/template.md", "line": 1, "words": 160, "sentences": 40, "longest_sentence": 4},
                ],
            )

    def test_long_paragraph_lines_count_from_the_top_of_the_file(self):
        long_paragraph = " ".join(["Do this thing now."] * 40)
        skill_md = (
            "---\r\nname: bmad-demo\r\ndescription: |\r\n  Does a thing --- fast.\r\n  ---\r\n"
            f"  Use when asked.\r\n---\r\n\r\n{long_paragraph}\r\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                skill_md=False,
                files={"references/open.md": f"---\ntitle: never closed\n\n{long_paragraph}\n"},
            )
            (skill / "SKILL.md").write_bytes(skill_md.encode())  # as written, on any platform
            result = prepass(skill)
            found = [(item["path"], item["line"]) for item in result["long_paragraphs"]]
            self.assertEqual(found, [("SKILL.md", 9), ("references/open.md", 4)])
            self.assertTrue(result["frontmatter_ok"])

    def test_dense_lines_are_flagged_by_length_or_by_rule_count(self):
        six_rules = " ".join(["Do the first thing with care; then check it twice now."] * 4)  # 44 words, 8 clauses
        dense = f"- {six_rules} {six_rules}"  # 89 words, 16 clauses
        few_rules = " ".join(["word"] * 40) + ". " + " ".join(["word"] * 44) + "."  # 84 words, 2 sentences
        long_bullet = "- " + " ".join((["word"] * 30 + ["end."]) * 4)  # 125 words, 4 sentences
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), body=f"{dense}\n\n{few_rules}\n\n{long_bullet}\n\n- {six_rules}")
            found = [(item["line"], item["words"], item["sentences"]) for item in prepass(skill)["long_paragraphs"]]
            self.assertEqual(found, [(8, 89, 16), (12, 125, 4)])

    def test_customize_findings(self):
        customize = (
            "# {workflow.in_a_comment} is ignored\n"
            "[workflow]\n"
            'used = "x"\n'
            'unused = "y"\n'
            "switch = true\n"
            "[[workflow.items]]\n"
            'code = "A"\n'
            "private = true\n"
            "[[workflow.items]]\n"
            'label = "no id"\n'
            "[agent]\n"
            'name = "Ann"\n'
            "[[agent.menu]]\n"
            'code = "ONE"\n'
            'prompt = "Read {agent.nickname}."\n'
            "[[agent.menu]]\n"
            'code = "TWO"\n'
            'prompt = "x"\n'
            'skill = "bmad-x"\n'
            "[[agent.menu]]\n"
            'code = "THREE"\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                body="Write to `{workflow.used}`; `{workflow.missing}` and `{{ workflow.items }}` here.",
                files={
                    "customize.toml": customize,
                    "assets/customize-template.toml": "[agent\n{placeholder} = {workflow.nope}\n",
                    "assets/note.md": "{workflow.also_nope}\n",
                    "references/r.md": "Loop {% for i in workflow.items %}x{% endfor %}.\n",
                },
            )
            got = [(f["rule"], f["location"]) for f in prepass(skill)["customize_findings"]]
            self.assertEqual(
                sorted(got),
                sorted(
                    [
                        ("unknown-token", "SKILL.md:8"),
                        ("missing-resolver-call", "customize.toml:1"),
                        ("jinja-without-renderer", "references/r.md:1"),
                        ("jinja-without-renderer", "references/r.md:1"),
                        ("unread-key", "customize.toml:4"),
                        ("unread-key", "customize.toml:5"),
                        ("boolean-toggle", "customize.toml:5"),
                        ("entry-without-id", "customize.toml:9"),
                        ("agent-missing-field", "customize.toml:11"),
                        ("unknown-token", "customize.toml:15"),
                        ("menu-item-target", "customize.toml:16"),
                        ("menu-item-target", "customize.toml:20"),
                    ]
                ),
            )
            rendered = make_skill(
                Path(tmp),
                name="bmad-rendered",
                body='Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`. {{ workflow.ghost }} {{ workflow.real }}',
                files={"customize.toml": '[workflow]\nreal = "x"\n'},
            )
            got = [(f["rule"], f["detail"]) for f in prepass(rendered)["customize_findings"]]
            self.assertEqual(got, [("unknown-token", "workflow.ghost is not declared")])
            broken = make_skill(Path(tmp), name="bmad-broken", files={"customize.toml": "[agent\n"})
            self.assertEqual(prepass(broken)["customize_findings"], [])

    def test_a_byte_order_mark_on_the_manifests_changes_nothing(self):
        customize = '# See {skill-root}/missing.md\n[agent]\nname = "A"\ntitle = "T"\nicon = "x"\n\n[workflow]\nenabled = false\n'
        record = '[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "file:skills"\nskills = ["bmad-demo"]\n'
        fields = ("shape_hint", "bmod_kind", "toml_errors", "customize_findings", "path_findings")
        with tempfile.TemporaryDirectory() as tmp:
            plain = make_skill(Path(tmp) / "plain", files={"customize.toml": customize, "bmod.toml": record})
            marked = make_skill(
                Path(tmp) / "marked", files={"customize.toml": "\ufeff" + customize, "bmod.toml": "\ufeff" + record}
            )
            expected = {key: prepass(plain)[key] for key in fields}
            self.assertEqual(expected["toml_errors"], [])
            self.assertEqual(expected["bmod_kind"], "record")
            self.assertEqual({key: prepass(marked)[key] for key in fields}, expected)

    def test_customize_key_lines_come_from_their_own_table(self):
        customize = (
            '[agent]\nname = "A"\ntitle = "T"\nicon = "x"\n\n'
            '[[agent.menu]]\ncode = "go"\nskill = "s"\nenabled = true\n\n'
            "[workflow]\n\nenabled = false\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), body="Nothing here.", files={"customize.toml": customize})
            got = sorted((f["rule"], f["location"]) for f in prepass(skill)["customize_findings"])
            self.assertEqual(
                got,
                [
                    ("boolean-toggle", "customize.toml:13"),
                    ("missing-resolver-call", "customize.toml:1"),
                    ("unread-key", "customize.toml:13"),
                ],
            )

    def test_jinja_constructs_are_scanned_whole_and_bound_names_skipped(self):
        render = 'Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`.'
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                body=render
                + '\n\n{% if workflow.depth and workflow.missing %}\nGo {{ 1 | default(workflow.gone) }} {{ rendered("workflow.md") }}.\n{% endif %}',
                files={
                    "customize.toml": "[workflow]\ndepth = 3\n",
                    "references/loop.md": (
                        "{% for workflow in workflows %}{{ workflow.title }}{% endfor %}\n"
                        "{% set agent = pick() %}{{ agent.nick }} {{ x | default(workflow.ghost) }}\n"
                    ),
                },
            )
            got = sorted((f["location"], f["detail"]) for f in prepass(skill)["customize_findings"])
            self.assertEqual(
                got,
                [("SKILL.md:10", "workflow.missing is not declared"), ("SKILL.md:11", "workflow.gone is not declared")],
            )

    def test_repeated_passages(self):
        rule = "Every reviewer gets the canon, the standards and its own lens file as absolute paths."
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                body=f"Intro. {rule}\n\n- Too short to count here.",
                files={
                    "modes/review.md": f"- {rule.replace('absolute', 'full')}\n\nToo short to count here.\n",
                    "modes/other.md": f"```\n{rule}\n```\n{rule.replace('canon', 'whole canon and more')}\n",
                    "assets/template.md": f"{rule}\n",
                },
            )
            found = prepass(skill)["repeated_passages"]
            self.assertEqual(len(found), 1)
            self.assertEqual(found[0]["text"], rule)
            self.assertEqual(
                found[0]["locations"], [{"path": "SKILL.md", "line": 8}, {"path": "modes/review.md", "line": 1}]
            )

    def test_long_paragraphs_close_a_fence_only_on_its_own_marker(self):
        prose = " ".join(["word"] * 151)
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp),
                files={
                    "references/nested.md": f"````\n```\n{prose}\n````\n\n{prose}\n",
                    "references/tilde.md": f"~~~\n{prose}\n```\n{prose}\n~~~\n\n{prose}\n",
                },
            )
            found = [(item["path"], item["line"]) for item in prepass(skill)["long_paragraphs"]]
            self.assertEqual(found, [("references/nested.md", 6), ("references/tilde.md", 7)])

    def test_shape_hints(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            cases = {
                "bmad-plain": ({}, "plain-skill"),
                "bmad-scripted": ({"scripts/x.py": GOOD_SCRIPT}, "plain-skill"),
                "bmad-agent": ({"customize.toml": "[agent]\nname = 'Ann'\n"}, "agent"),
                "bmad-memory": ({"customize.toml": "[agent]\n", "scripts/wake.py": GOOD_SCRIPT}, "memory-agent"),
                "bmad-single": ({"bmod.toml": "[bmod]\ncode = 'x'\n[skill]\n"}, "single-skill-module"),
                "bmod-multi": ({"bmod.toml": "[bmod]\ncode = 'multi'\n"}, "multi-skill-module"),
                "bmad-broken": ({"customize.toml": "[agent\nname = 'Ann'\n"}, "unknown"),
            }
            for name, (files, expected) in cases.items():
                skill = make_skill(root, name=name, files=files)
                self.assertEqual(prepass(skill)["shape_hint"], expected, name)

            self.assertEqual(prepass(root / "bmad-broken")["toml_errors"][0]["path"], "customize.toml")
            self.assertEqual(prepass(root / "bmad-agent")["toml_errors"], [])

            rendered = make_skill(
                root, name="bmad-rendered", body='Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`.'
            )
            self.assertEqual(prepass(rendered)["shape_hint"], "rendered")

            rendered_agent = make_skill(
                root,
                name="bmad-rendered-a",
                body='Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`.',
                files={"customize.toml": "[agent]\nname = 'Ann'\n"},
            )
            self.assertEqual(prepass(rendered_agent)["shape_hint"], "rendered")

            memory_text = make_skill(root, name="bmad-mem2", body="Memory at `{project-root}/_bmad/memory/bmad-mem2/`.")
            self.assertEqual(prepass(memory_text)["shape_hint"], "memory-agent")

            long_body = "\n".join(f"Line {i}." for i in range(70))
            long_skill = make_skill(root, name="bmad-long2", body=long_body, files={"scripts/x.py": GOOD_SCRIPT})
            self.assertEqual(prepass(long_skill)["shape_hint"], "plain-skill")

    def test_no_skill_md(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), skill_md=False, files={"notes.md": "x\n"})
            data = prepass(skill)
            self.assertEqual(data["shape_hint"], "unknown")
            self.assertEqual(data["skill_md_tokens"], 0)
            self.assertFalse(data["frontmatter_ok"])
            self.assertEqual(data["description_chars"], 0)
            self.assertFalse(data["has_use_when"])

    def test_bad_frontmatter_is_not_ok(self):
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(
                Path(tmp), files={"SKILL.md": "---\nname: wrong\ndescription: 'x'\nextra: 1\n---\n\nBody\n"}
            )
            data = prepass(skill)
            self.assertFalse(data["frontmatter_ok"])
            self.assertFalse(data["has_use_when"])
            self.assertEqual(data["description_chars"], 1)
            (skill / "SKILL.md").write_text("---\nname: s\ndescription: [Use when asked]\n---\n\nBody\n")
            self.assertFalse(prepass(skill)["frontmatter_ok"])

    def test_disable_model_invocation_frontmatter(self):
        with tempfile.TemporaryDirectory() as tmp:
            ok_skill = make_skill(
                Path(tmp),
                name="bmad-manual",
                files={
                    "SKILL.md": "---\nname: bmad-manual\ndescription: 'Manual skill.'\ndisable-model-invocation: true\n---\n\nBody\n"
                },
            )
            self.assertTrue(prepass(ok_skill)["frontmatter_ok"])
            quoted_skill = make_skill(
                Path(tmp),
                name="bmad-manual-quoted",
                files={
                    "SKILL.md": "---\nname: bmad-manual-quoted\ndescription: 'Manual skill.'\ndisable-model-invocation: 'true'\n---\n\nBody\n"
                },
            )
            self.assertTrue(prepass(quoted_skill)["frontmatter_ok"])
            bad_skill = make_skill(
                Path(tmp),
                name="bmad-manual-false",
                files={
                    "SKILL.md": "---\nname: bmad-manual-false\ndescription: 'Manual skill.'\ndisable-model-invocation: false\n---\n\nBody\n"
                },
            )
            self.assertFalse(prepass(bad_skill)["frontmatter_ok"])
            int_skill = make_skill(
                Path(tmp),
                name="bmad-manual-one",
                files={
                    "SKILL.md": "---\nname: bmad-manual-one\ndescription: 'Manual skill. Use when asked.'\ndisable-model-invocation: 1\n---\n\nBody\n"
                },
            )
            self.assertFalse(prepass(int_skill)["frontmatter_ok"])

    def test_preserves_copy_of_and_reports_mirror_and_triggers(self):
        frontmatter_src = SCRIPT.parent.parent / "shapes/memory-agent/assets/frontmatter-template.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            skill = make_skill(
                root / "skills" / "demo",
                name="bmad-demo",
                files={"scripts/frontmatter.py": frontmatter_src.read_text(encoding="utf-8")},
            )
            triggers = root / "evals" / "demo" / "bmad-demo" / "triggers.json"
            triggers.parent.mkdir(parents=True)
            triggers.write_text(
                json.dumps(
                    [
                        {"query": "yes 1", "should_trigger": True},
                        {"query": "yes 2", "should_trigger": True},
                        {"query": "no 1", "should_trigger": False},
                    ]
                ),
                encoding="utf-8",
            )
            data = prepass(skill)
            self.assertEqual(data["scripts"][0]["copy_of"], "shapes/memory-agent/assets/frontmatter-template.py")
            self.assertEqual(data["evals_dir"], (root / "evals" / "demo" / "bmad-demo").resolve().as_posix())
            self.assertEqual(data["tests_dir"], (root / "tests" / "demo" / "bmad-demo").resolve().as_posix())
            self.assertEqual(data["skill_path"], "skills/demo/bmad-demo")
            self.assertEqual(
                data["triggers"],
                {"path": triggers.resolve().as_posix(), "exists": True, "positive": 2, "negative": 1},
            )

    def test_deterministic_customize_schema_and_jinja_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = make_skill(
                Path(tmp),
                name="bmad-bad-custom",
                body="Uses {{ workflow.x }} and `{workflow.x}` but inline `{{ not_real }}` is code.\n",
                files={
                    "customize.toml": (
                        '[workflow]\nidentity = "wrong"\nx = "ok"\n'
                        '[[workflow.items]]\ncode = "A"\n'
                        '[[workflow.items]]\nid = "B"\n'
                        '[agent]\nname = "A"\ntitle = "T"\nicon = "I"\nextra_key = "nope"\n'
                    ),
                },
            )
            rules_found = sorted(f["rule"] for f in prepass(bad)["customize_findings"])
            self.assertIn("persona-in-workflow", rules_found)
            self.assertIn("unknown-agent-key", rules_found)
            self.assertIn("missing-resolver-call", rules_found)
            self.assertIn("mixed-id-keys", rules_found)
            self.assertEqual(rules_found.count("jinja-without-renderer"), 1)

            rendered = make_skill(
                Path(tmp),
                name="bmad-rendered",
                body='Run `uv run --no-cache "{project-root}/_bmad/scripts/render_skill.py"`.\n',
                files={
                    "customize.toml": '[workflow]\nmode = "fast"\n',
                    "workflow.md": "Mode: {{ workflow.mode }}.\n",
                    "assets/report-template.md": "Bad: {{ config.output_folder }} and {{ workflow.mode }}.\nOk: {% raw %}{{ workflow.mode }}{% endraw %}.\n",
                },
            )
            tpl_hits = [f for f in prepass(rendered)["customize_findings"] if f["rule"] == "template-has-runtime-vars"]
            self.assertEqual(len(tpl_hits), 2, tpl_hits)

    def test_triggers_error_and_help_findings(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "_bmad").mkdir()
            record = make_skill(
                root / "skills" / "demo",
                name="bmod-demo",
                files={
                    "bmod.toml": '[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "file:skills"\nskills = []\n',
                    "help/missing-fm.md": "# No frontmatter\n",
                    "help/bad-fm.md": "---\ntitle: [unclosed\n---\nBody\n",
                    "help/partial-fm.md": "---\ntitle: Partial\n---\nBody\n",
                },
            )
            triggers = root / "evals" / "demo" / "bmod-demo" / "triggers.json"
            triggers.parent.mkdir(parents=True)
            triggers.write_text("{not json", encoding="utf-8")

            data = prepass(record)
            self.assertTrue(data["triggers"]["exists"])
            self.assertIn("error", data["triggers"])
            help_rules = sorted((f["rule"], f["location"]) for f in data["help_findings"])
            self.assertEqual(
                help_rules,
                [
                    ("help-frontmatter-invalid", "help/bad-fm.md:1"),
                    ("help-frontmatter-keys", "help/partial-fm.md:1"),
                    ("help-frontmatter-missing", "help/missing-fm.md:1"),
                    ("missing-routing-toml", "help/routing.toml:1"),
                ],
            )

            (record / "help" / "routing.toml").write_text("[module\nbroken = true\n", encoding="utf-8")
            self.assertIn("help/routing.toml", [e["path"] for e in prepass(record)["toml_errors"]])

    def test_template_runtime_vars_inside_code_and_jinja_edge_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".git").mkdir()
            rendered = make_skill(
                root / "skills" / "demo",
                name="bmad-rendered-edge",
                body=(
                    'Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`.\n'
                    "Depth minus one: {{ workflow.depth-1 }}.\n"
                    "{# {{ workflow.commented_out }} #}\n"
                    "{% raw %}{{ workflow.raw_ignored }}{% endraw %}\n"
                ),
                files={
                    "customize.toml": ('[workflow]\ndepth = 3\nnote = "Literal {{ workflow.not_jinja_here }}"\n'),
                    "assets/report-template.md": (
                        "Inline: `{{ workflow.depth }}`\n"
                        "```yaml\nout: {{ config.output_folder }}\n```\n"
                        "{% for agent in items %}{{ agent.bound_ok }}{% endfor %}\n"
                        "{# {{ config.in_comment }} #}\n"
                        "{% raw %}{{ config.in_raw }}{% endraw %}\n"
                    ),
                    "assets/helper-template.py": 'x = "{{ workflow.depth }}"\n',
                },
            )
            triggers = root / "evals" / "demo" / "bmad-rendered-edge" / "triggers.json"
            triggers.parent.mkdir(parents=True)
            triggers.write_text(json.dumps({"queries": [{"query": "a", "should_trigger": True}]}), encoding="utf-8")
            data = prepass(rendered)
            tpl_hits = [
                (f["location"], f["detail"])
                for f in data["customize_findings"]
                if f["rule"] == "template-has-runtime-vars"
            ]
            self.assertEqual(
                tpl_hits,
                [
                    ("assets/report-template.md:1", "workflow.depth inside a file named template"),
                    ("assets/report-template.md:3", "config.output_folder inside a file named template"),
                ],
            )
            unknown = [f for f in data["customize_findings"] if f["rule"] == "unknown-token"]
            self.assertEqual(unknown, [])
            self.assertIn("error", data["triggers"])

    def test_unclosed_jinja_is_linear_and_loop_bindings_stay_scoped(self):
        with tempfile.TemporaryDirectory() as tmp:
            unclosed = "{{" + '"a"' * 40
            non_rendered = make_skill(Path(tmp), name="bmad-unclosed", body=f"Pasted: {unclosed}\n")
            self.assertEqual(prepass(non_rendered)["customize_findings"], [])

            rendered = make_skill(
                Path(tmp),
                name="bmad-scoped",
                body='Run `uv run "{project-root}/_bmad/scripts/render_skill.py"`.\n',
                files={
                    "customize.toml": '[workflow]\nsecret = "x"\n',
                    "assets/out-template.md": (
                        "{% for workflow in [] %}{{ workflow.label }}{% endfor %}\n{{ workflow.secret }}\n"
                    ),
                },
            )
            tpl_hits = [
                (f["location"], f["detail"])
                for f in prepass(rendered)["customize_findings"]
                if f["rule"] == "template-has-runtime-vars"
            ]
            self.assertEqual(
                tpl_hits,
                [("assets/out-template.md:2", "workflow.secret inside a file named template")],
            )

    def test_binary_execution_booleans_allowed_but_feature_flags_flagged(self):
        customize = (
            "[workflow]\n"
            "interactive = true\n"
            "orchestrator = false\n"
            "enable_lint = true\n"
            "[workflow.nested]\n"
            "interactive = false\n"
            "[[workflow.items]]\n"
            'code = "A"\n'
            "private = true\n"
            "[agent]\n"
            'name = "A"\n'
            'title = "T"\n'
            'icon = "x"\n'
            "orchestrator = true\n"
        )
        body = (
            'Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py"`.\n'
            "{workflow.interactive} {workflow.orchestrator} {workflow.enable_lint} {workflow.nested} {workflow.items}\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), body=body, files={"customize.toml": customize})
            findings = prepass(skill)["customize_findings"]
            toggles = [(f["location"], f["detail"]) for f in findings if f["rule"] == "boolean-toggle"]
            self.assertEqual(
                toggles,
                [
                    ("customize.toml:4", "workflow.enable_lint = true"),
                    ("customize.toml:6", "workflow.nested.interactive = false"),
                    ("customize.toml:14", "agent.orchestrator = true"),
                ],
            )

            unread_skill = make_skill(
                Path(tmp),
                name="bmad-unread-exec",
                body='Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py"`.\n',
                files={"customize.toml": "[workflow]\ninteractive = true\norchestrator = false\n"},
            )
            unread_findings = [(f["rule"], f["detail"]) for f in prepass(unread_skill)["customize_findings"]]
            self.assertEqual(
                unread_findings,
                [
                    ("unread-key", "workflow.interactive is read nowhere"),
                    ("unread-key", "workflow.orchestrator is read nowhere"),
                ],
            )

    def test_operational_fences_check_tokens_and_preserve_line_numbers(self):
        body = (
            '```bash\necho "{workflow.output_path}"\n```\n'
            '```toml\nkey = "{workflow.example}"\n```\n'
            '```\nuv run demo.py "{agent.log}"\n```\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            result = prepass(make_skill(Path(tmp), body=body))
        findings = [(f["location"], f["detail"]) for f in result["customize_findings"] if f["rule"] == "unknown-token"]
        self.assertEqual(
            findings,
            [("SKILL.md:9", "workflow.output_path is not declared"), ("SKILL.md:15", "agent.log is not declared")],
        )

    def test_unknown_token_ignores_fenced_raw_and_comment_blocks(self):
        body = (
            'Run `uv run "{project-root}/_bmad/scripts/resolve_customization.py"`.\n'
            "Use `{workflow.ok}` and `{workflow.missing}`.\n"
            "```md\nExample: {workflow.in_fence} and {agent.in_fence}\n```\n"
            "{% raw %}{workflow.in_raw}{% endraw %}\n"
            "{# {workflow.in_comment} #}\n"
        )
        customize = '[workflow]\nok = "x"\n[agent]\nname = "A"\ntitle = "T"\nicon = "x"\n[[agent.menu]]\ncode = "G"\nprompt = "Use {agent.bad_in_toml}"\n'
        with tempfile.TemporaryDirectory() as tmp:
            skill = make_skill(Path(tmp), body=body, files={"customize.toml": customize})
            unknown = [
                (f["location"], f["detail"])
                for f in prepass(skill)["customize_findings"]
                if f["rule"] == "unknown-token"
            ]
            self.assertEqual(
                unknown,
                [
                    ("SKILL.md:9", "workflow.missing is not declared"),
                    ("customize.toml:9", "agent.bad_in_toml is not declared"),
                ],
            )


if __name__ == "__main__":
    unittest.main()
