import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
KNOWLEDGE_PY = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts" / "knowledge.py"
SOURCE = "github:acme/tools/skills"


def load_knowledge():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("bmad_knowledge", KNOWLEDGE_PY)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def knowledge_entry(path: str, skills: object = None) -> str:
    lines = ["[[bmod.knowledge]]", f"path = {json.dumps(path)}"]
    if skills is not None:
        lines.append(f"skills = {json.dumps(skills)}")
    return "\n".join(lines) + "\n"


def make_skill(root: Path, skill: str, bmod: str) -> None:
    write(root / skill / "bmod.toml", f'[skill]\nbmod = "{bmod}"\nsource = "{SOURCE}"\n')


def make_module(
    root: Path,
    code: str,
    skills: list[str],
    docs: dict[str, object],
    *,
    folder: str | None = None,
    installed: list[str] | None = None,
) -> Path:
    """Write a module record, its documents, and its installed member skills.

    `docs` maps a document path to the entry's `skills` value; None leaves the key out.
    """
    folder = folder or f"bmod-{code}"
    record = (
        f'[bmod]\ncode = "{code}"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = {json.dumps(skills)}\n\n'
    )
    write(root / folder / "bmod.toml", record + "\n".join(knowledge_entry(path, docs[path]) for path in docs))
    for path in docs:
        write(root / folder / path, f"# {code} {path}\n")
    for skill in skills if installed is None else installed:
        make_skill(root, skill, folder)
    return root / folder


class KnowledgeCollectionTests(unittest.TestCase):
    def setUp(self):
        self.knowledge = load_knowledge()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "skills"
        self.root.mkdir(parents=True)
        self.addCleanup(self.tmp.cleanup)

    def documents(self, report):
        return {(item["module"], item["path"]): item for item in report["documents"]}

    def test_a_document_is_reported_once_with_the_modules_skills(self):
        make_module(self.root, "alpha", ["a-1", "a-2", "a-3"], {"module-help.md": "*"})

        report = self.knowledge.collect([self.root])

        self.assertEqual(len(report["documents"]), 1)
        document = report["documents"][0]
        self.assertEqual(document["skills"], ["a-1", "a-2", "a-3"])
        self.assertEqual(document["installed_skills"], ["a-1", "a-2", "a-3"])
        self.assertEqual(document["reported_from"], "bmod-alpha")
        self.assertEqual(report["problems"], [])

    def test_same_filename_in_two_modules_stays_two_documents(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})
        make_module(self.root, "beta", ["b-1"], {"module-help.md": "*"})

        report = self.knowledge.collect([self.root])

        self.assertEqual(len(report["documents"]), 2)
        documents = self.documents(report)
        self.assertEqual(documents[("alpha", "module-help.md")]["skills"], ["a-1"])
        self.assertEqual(documents[("beta", "module-help.md")]["skills"], ["b-1"])

    def test_a_named_skills_list_limits_a_document_and_a_star_or_no_key_covers_the_module(self):
        make_module(self.root, "alpha", ["a-1", "a-2"], {"module-help.md": "*", "foo-help.md": ["a-2"], "bar.md": None})

        documents = self.documents(self.knowledge.collect([self.root]))

        self.assertEqual(documents[("alpha", "module-help.md")]["skills"], ["a-1", "a-2"])
        self.assertEqual(documents[("alpha", "bar.md")]["skills"], ["a-1", "a-2"])
        self.assertEqual(documents[("alpha", "foo-help.md")]["skills"], ["a-2"])

    def test_installed_skills_are_the_listed_skills_whose_folder_exists(self):
        make_module(self.root, "alpha", ["a-1", "a-2"], {"module-help.md": "*"}, installed=["a-2"])

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"][0]["skills"], ["a-1", "a-2"])
        self.assertEqual(report["documents"][0]["installed_skills"], ["a-2"])
        self.assertEqual([item["skill"] for item in report["skills"]], ["a-2"])
        self.assertEqual(report["problems"], [])

    def test_a_single_skill_module_is_its_own_one_member(self):
        write(
            self.root / "changelog" / "bmod.toml",
            f'[bmod]\ncode = "notes"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\n\n[skill]\n',
        )
        write(self.root / "changelog" / "help" / "help.md", "# notes\n")

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"][0]["skills"], ["changelog"])
        self.assertEqual(report["documents"][0]["installed_skills"], ["changelog"])
        (skill,) = report["skills"]
        self.assertEqual((skill["skill"], skill["module"], skill["bmod"]), ("changelog", "notes", "changelog"))
        self.assertEqual(report["problems"], [])

    def test_a_record_is_found_whatever_its_folder_is_called(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"}, folder="alpha-record")

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"][0]["reported_from"], "alpha-record")
        self.assertEqual(report["skills"][0]["module"], "alpha")
        self.assertEqual(report["problems"], [])

    def test_a_second_record_for_a_code_is_a_problem_and_the_first_wins(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"}, folder="a-record")
        make_module(self.root, "alpha", ["a-2"], {"other-help.md": "*"}, folder="b-record")

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["path"] for item in report["documents"]], ["module-help.md"])
        (problem,) = report["problems"]
        self.assertEqual((problem["kind"], problem["skill"]), ("module", "b-record"))

    def test_a_skill_whose_record_is_absent_has_no_module_and_names_the_install_command(self):
        make_skill(self.root, "a-1", "bmod-alpha")
        make_skill(self.root, "a-2", "bmod-alpha")

        report = self.knowledge.collect([self.root])

        self.assertEqual([(item["skill"], item["module"]) for item in report["skills"]], [("a-1", None), ("a-2", None)])
        (problem,) = report["problems"]
        self.assertEqual(
            (problem["kind"], problem["bmod"], problem["skills"]), ("module", "bmod-alpha", ["a-1", "a-2"])
        )
        self.assertEqual(problem["install"], "npx skills add acme/tools --skill bmod-alpha")
        self.assertTrue(problem["problem"].endswith("install it with `npx skills add acme/tools --skill bmod-alpha`"))

    def test_a_named_record_folder_with_no_usable_record_offers_no_install_command(self):
        make_skill(self.root, "a-1", "bmod-alpha")
        write(self.root / "bmod-alpha" / "SKILL.md", "# no record here\n")

        report = self.knowledge.collect([self.root])

        self.assertIsNone(report["skills"][0]["module"])
        (problem,) = report["problems"]
        self.assertEqual((problem["kind"], problem["bmod"]), ("module", "bmod-alpha"))
        self.assertIn("has no usable module record", problem["problem"])
        self.assertNotIn("install", problem)

    def test_a_skill_that_names_no_record_is_a_problem(self):
        write(self.root / "a-1" / "bmod.toml", f'[skill]\nsource = "{SOURCE}"\n')

        report = self.knowledge.collect([self.root])

        self.assertEqual((report["skills"][0]["module"], report["skills"][0]["bmod"]), (None, None))
        (problem,) = report["problems"]
        self.assertEqual((problem["kind"], problem["skill"]), ("manifest", "a-1"))

    def test_a_skills_value_of_the_wrong_type_drops_the_document(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*", "bad.md": "a-1", "worse.md": [1]})

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["path"] for item in report["documents"]], ["module-help.md"])
        self.assertEqual([problem["kind"] for problem in report["problems"]], ["knowledge", "knowledge"])

    def test_help_md_is_read_with_no_entry_and_covers_every_skill(self):
        folder = make_module(self.root, "alpha", ["a-1", "a-2"], {"extra.md": ["a-2"]})
        write(folder / "help" / "help.md", "# alpha help\n")

        report = self.knowledge.collect([self.root], include_content=True)

        documents = self.documents(report)
        self.assertEqual(sorted(documents), [("alpha", "extra.md"), ("alpha", "help/help.md")])
        self.assertEqual(documents[("alpha", "help/help.md")]["skills"], ["a-1", "a-2"])
        self.assertEqual(documents[("alpha", "help/help.md")]["content"], "# alpha help" + os.linesep)
        self.assertEqual(report["problems"], [])

    def test_a_module_without_help_md_offers_no_document_and_no_problem(self):
        make_module(self.root, "alpha", ["a-1"], {})

        report = self.knowledge.collect([self.root])

        self.assertEqual((report["documents"], report["problems"]), ([], []))

    def test_an_entry_naming_help_md_is_reported_and_the_file_is_read_once(self):
        make_module(self.root, "alpha", ["a-1", "a-2"], {"help/help.md": ["a-1"]})

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["skills"] for item in report["documents"]], [["a-1", "a-2"]])
        self.assertEqual([problem["kind"] for problem in report["problems"]], ["knowledge"])

    def test_topic_files_are_listed_with_their_path_and_never_their_text(self):
        folder = make_module(self.root, "alpha", ["a-1"], {})
        write(folder / "help" / "help.md", "# help\n")
        write(folder / "help" / "deep-dive.md", "# deep dive\n")
        write(folder / "help" / "notes.txt", "not a topic\n")

        report = self.knowledge.collect([self.root], include_content=True)

        self.assertEqual(
            report["topics"],
            [
                {
                    "module": "alpha",
                    "topic": "deep-dive",
                    "path": "help/deep-dive.md",
                    "file": str(folder / "help" / "deep-dive.md"),
                }
            ],
        )
        self.assertEqual([item["path"] for item in report["documents"]], ["help/help.md"])
        self.assertEqual(report["problems"], [])

    def test_a_help_file_named_as_a_knowledge_document_is_not_also_a_topic(self):
        make_module(self.root, "alpha", ["a-1"], {"help/extra.md": "*"})

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["path"] for item in report["documents"]], ["help/extra.md"])
        self.assertEqual(report["topics"], [])

    def test_a_topic_that_links_outside_the_record_is_a_problem_and_not_listed(self):
        folder = make_module(self.root, "alpha", ["a-1"], {})
        write(self.root / "elsewhere.md", "# elsewhere\n")
        (folder / "help").mkdir()
        try:
            (folder / "help" / "leak.md").symlink_to(self.root / "elsewhere.md")
        except OSError:
            self.skipTest("symlinks are not available")

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["topics"], [])
        self.assertEqual([problem["kind"] for problem in report["problems"]], ["document"])

    def test_a_path_named_twice_is_reported_and_the_first_entry_is_kept(self):
        make_module(self.root, "alpha", ["a-1", "a-2"], {"module-help.md": ["a-1"]})
        record = self.root / "bmod-alpha" / "bmod.toml"
        write(record, record.read_text(encoding="utf-8") + "\n" + knowledge_entry("./module-help.md", ["a-2"]))

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["skills"] for item in report["documents"]], [["a-1"]])
        (problem,) = report["problems"]
        self.assertEqual(problem["kind"], "knowledge")
        self.assertIn("twice", problem["problem"])

    def test_a_url_is_reported_as_a_problem_not_read_as_a_path(self):
        make_module(self.root, "alpha", ["a-1"], {})
        record = self.root / "bmod-alpha" / "bmod.toml"
        write(record, record.read_text(encoding="utf-8") + knowledge_entry("https://example.com/help.md"))

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"], [])
        self.assertEqual(len(report["problems"]), 1)
        self.assertIn("unsafe path", report["problems"][0]["problem"])

    def test_traversal_is_refused(self):
        make_module(self.root, "alpha", ["a-1"], {})
        record = self.root / "bmod-alpha" / "bmod.toml"
        write(record, record.read_text(encoding="utf-8") + knowledge_entry("../escape.md"))
        write(self.root / "escape.md", "# escaped\n")

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"], [])
        self.assertIn("unsafe path", report["problems"][0]["problem"])

    def test_a_document_that_links_outside_the_record_folder_is_refused(self):
        folder = make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})
        write(self.root / "a-1" / "secret.md", "# elsewhere\n")
        (folder / "module-help.md").unlink()
        try:
            (folder / "module-help.md").symlink_to(self.root / "a-1" / "secret.md")
        except OSError:
            self.skipTest("symlinks are not available")

        report = self.knowledge.collect([self.root], include_content=True)

        self.assertEqual(report["documents"], [])
        self.assertEqual([problem["kind"] for problem in report["problems"]], ["document"])

    def test_a_named_document_that_is_absent_is_a_problem(self):
        folder = make_module(self.root, "alpha", ["a-1"], {"absent.md": "*"})
        (folder / "absent.md").unlink()

        report = self.knowledge.collect([self.root])

        self.assertEqual(report["documents"], [])
        self.assertEqual(len(report["problems"]), 1)

    def test_an_unreadable_file_is_named_and_the_rest_continue(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})
        write(self.root / "a-2" / "bmod.toml", "[skill\n")

        report = self.knowledge.collect([self.root])

        self.assertEqual(len(report["documents"]), 1)
        self.assertEqual(report["problems"][0]["skill"], "a-2")

    def test_a_folder_without_a_bmod_file_is_ignored(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})
        write(self.root / "not-a-skill" / "SKILL.md", "# nope\n")

        report = self.knowledge.collect([self.root])

        self.assertEqual([item["skill"] for item in report["skills"]], ["a-1"])
        self.assertEqual(report["problems"], [])

    def test_the_first_root_shadows_later_ones(self):
        other = Path(self.tmp.name) / "user-skills"
        other.mkdir()
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})
        user = make_module(other, "alpha", ["a-1"], {"module-help.md": "*"})
        write(user / "module-help.md", "# user\n")

        report = self.knowledge.collect([self.root, other], include_content=True)

        self.assertEqual(len(report["skills"]), 1)
        self.assertEqual(report["skills"][0]["root"], str(self.root))
        self.assertEqual(report["documents"][0]["content"], "# alpha module-help.md" + os.linesep)
        self.assertEqual(report["problems"], [])

    def test_a_record_in_one_root_covers_its_skills_in_another(self):
        other = Path(self.tmp.name) / "user-skills"
        other.mkdir()
        make_module(other, "alpha", ["a-1"], {"module-help.md": "*"}, installed=[])
        make_skill(self.root, "a-1", "bmod-alpha")

        report = self.knowledge.collect([self.root, other])

        self.assertEqual(report["skills"][0]["module"], "alpha")
        self.assertEqual(report["documents"][0]["installed_skills"], ["a-1"])
        self.assertEqual(report["problems"], [])

    def test_content_is_returned_on_request(self):
        make_module(self.root, "alpha", ["a-1"], {"module-help.md": "*"})

        self.assertNotIn("content", self.knowledge.collect([self.root])["documents"][0])
        report = self.knowledge.collect([self.root], include_content=True)

        self.assertEqual(report["documents"][0]["content"], "# alpha module-help.md" + os.linesep)


class HybridIndexAndQueryTests(unittest.TestCase):
    def setUp(self):
        self.knowledge = load_knowledge()
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "skills"
        self.root.mkdir(parents=True)
        self.addCleanup(self.tmp.cleanup)

    def _build_sample_ecosystem(self) -> None:
        rec = self.root / "bmod-alpha"
        write(
            rec / "bmod.toml",
            f'[bmod]\ncode = "alpha"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["a-build", "a-plan"]\n',
        )
        write(
            rec / "help" / "routing.toml",
            '[module]\nrole = "Alpha structured delivery."\nnot_for = "Marketing."\n'
            'status_script = "a-plan:scripts/status.py"\n'
            'rules = ["Keep blast radius small."]\n\n'
            '[[routes]]\nkind = "entry"\nwhen = "One bounded story"\nrecommend = "a-build"\n'
            'why = "Direct build avoids epic overhead."\ntopic = "alpha/guide"\n',
        )
        write(
            rec / "help" / "guide.md",
            '---\ntitle: "Alpha Guide"\nwhen: "How alpha sizing and epics work"\n'
            "tags: [sizing, epics]\nrelated: [a-build/build-tips]\n---\n\n"
            "# Alpha Guide\n\n## Epic Sizing\nTreat an epic as a cohesive boulder.\n",
        )
        write(
            self.root / "a-build" / "SKILL.md",
            '---\nname: a-build\ndescription: "Implements one bounded story. Use when the user asks to build."\n---\n# Build\n',
        )
        write(
            self.root / "a-build" / "bmod.toml",
            f'[skill]\nbmod = "bmod-alpha"\nsource = "{SOURCE}"\n\n'
            '[skill.help]\nphase = "implement"\nwhen = "Ready story"\nwrites = "plan.md"\nafter = ["a-plan"]\n',
        )
        write(
            self.root / "a-build" / "help" / "build-tips.md",
            '---\ntitle: "Build Tips"\nwhen: "Tips for running builds"\ntags: [build, debugging]\nrelated: [alpha/guide]\n---\n\n'
            "# Build Tips\n\n## Retries\nRestart fresh if context drifts.\n",
        )
        write(
            self.root / "a-plan" / "SKILL.md",
            '---\nname: a-plan\ndescription: "Plans initiatives and epics. Use when the user asks to plan."\n---\n# Plan\n',
        )
        write(
            self.root / "a-plan" / "bmod.toml",
            f'[skill]\nbmod = "bmod-alpha"\nsource = "{SOURCE}"\n\n[skill.help]\npersona = "Pat, Planner"\nphase = "plan"\n',
        )
        write(
            rec / "doc-templates" / "template-prd.md",
            '---\ntemplate: prd\ndescription: "Initiative outcomes"\nnot_for: "Single story"\ncategory: planning\nagents: [a-plan]\n---\n# PRD\n',
        )

    def test_digest_combines_routing_skill_help_templates_and_topics(self):
        self._build_sample_ecosystem()
        digest = self.knowledge.render_digest([self.root])

        self.assertIn("### alpha", digest)
        self.assertIn("Keep blast radius small.", digest)
        self.assertIn("`a-build` (implement): Ready story | after: a-plan", digest)
        self.assertIn("`a-plan` (Pat, Planner | plan): Plans initiatives and epics.", digest)
        self.assertIn("templates: prd", digest)
        self.assertIn("`alpha/guide`: How alpha sizing and epics work", digest)
        self.assertIn("`a-build/build-tips`: Tips for running builds", digest)

    def test_search_and_topic_with_backlinks(self):
        self._build_sample_ecosystem()
        index = self.knowledge.build_index([self.root])

        search_out = self.knowledge.search_index(index, "cohesive boulder sizing")
        self.assertIn("alpha/guide", search_out)
        self.assertIn("Epic Sizing", search_out)

        topic_out, code = self.knowledge.render_topic(index, ["a-build/build-tips"])
        self.assertEqual(code, 0)
        self.assertIn("Related: alpha/guide", topic_out)
        self.assertIn("Backlinks: alpha/guide", topic_out)
        self.assertIn("Restart fresh", topic_out)

    def test_templates_includes_custom_project_templates(self):
        self._build_sample_ecosystem()
        project = Path(self.tmp.name) / "proj"
        write(
            project / "_bmad" / "custom" / "facilitate-templates" / "team-rfc.md",
            '---\ntemplate: team-rfc\ndescription: "Team RFC"\nnot_for: "Quick fixes"\ncategory: architecture\n---\n# RFC\n',
        )
        index = self.knowledge.build_index([self.root], project_root=project)
        digest = self.knowledge.render_digest([self.root], project_root=project)
        tpls = self.knowledge.render_templates(index, query="RFC")

        self.assertIn("Custom project templates: team-rfc", digest)
        self.assertIn("Team RFC", tpls)
        self.assertIn("`team-rfc`", tpls)
        self.assertIn("Quick fixes", tpls)

        write(
            project / "_bmad" / "custom" / "facilitate-templates" / "team-brief.md",
            '---\ntemplate: team-brief\nlabel: "Executive One-Pager"\ndescription: "Summary brief"\n---\n# Brief\n',
        )
        index2 = self.knowledge.build_index([self.root], project_root=project)
        tpls2 = self.knowledge.render_templates(index2, query="Executive")
        self.assertIn("Executive One-Pager", tpls2)
        self.assertIn("`team-brief`", tpls2)

    def test_legacy_help_md_module_falls_back_cleanly(self):
        self._build_sample_ecosystem()
        legacy = self.root / "bmod-legacy"
        write(
            legacy / "bmod.toml",
            f'[bmod]\ncode = "legacy"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["leg-1"]\n',
        )
        write(legacy / "help" / "help.md", "# Legacy help\nUse `leg-1` for legacy flows.\n")
        write(self.root / "leg-1" / "bmod.toml", f'[skill]\nbmod = "bmod-legacy"\nsource = "{SOURCE}"\n')

        digest = self.knowledge.render_digest([self.root])
        self.assertIn("### legacy (legacy)", digest)
        self.assertIn("Use `leg-1` for legacy flows.", digest)

    def test_ten_module_scale_digest_stays_compact(self):
        for i in range(10):
            rec = self.root / f"bmod-m{i}"
            skills = [f"m{i}-s1", f"m{i}-s2"]
            write(
                rec / "bmod.toml",
                f'[bmod]\ncode = "m{i}"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = {json.dumps(skills)}\n',
            )
            write(
                rec / "help" / "routing.toml",
                f'[module]\nrole = "Module {i} domain."\nrules = ["Rule one for m{i}."]\n'
                f'[[routes]]\nkind = "entry"\nwhen = "Task {i}"\nrecommend = "m{i}-s1"\nwhy = "Best fit."\n',
            )
            write(
                rec / "help" / "topic.md",
                f'---\ntitle: "M{i} Topic"\nwhen: "When asking about module {i}"\ntags: [m{i}]\n---\n# M{i}\nDetail.\n',
            )
            for s in skills:
                write(self.root / s / "bmod.toml", f'[skill]\nbmod = "bmod-m{i}"\nsource = "{SOURCE}"\n')
                write(
                    self.root / s / "SKILL.md",
                    f'---\nname: {s}\ndescription: "Does {s}. Use when user asks for {s}."\n---\n# {s}\n',
                )

        digest = self.knowledge.render_digest([self.root])
        self.assertLess(len(digest.encode("utf-8")), 30000)

    def test_custom_knowledge_external_sources_and_cli_auto_roots(self):
        project = Path(self.tmp.name) / "proj"
        agents_skills = project / ".claude" / "skills"
        rec = agents_skills / "bmod-alpha"
        write(
            rec / "bmod.toml",
            f'[bmod]\ncode = "alpha"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["a-ux"]\n',
        )
        write(
            rec / "help" / "routing.toml",
            '[module]\nrole = "Alpha"\n'
            '[[sources]]\nid = "mod-handbook"\nwhen = "Handbook policies"\nhow = "https://example.com/handbook"\ntags = ["handbook"]\n',
        )
        write(agents_skills / "a-ux" / "SKILL.md", "---\nname: a-ux\ndescription: UX.\n---\n")
        write(agents_skills / "a-ux" / "bmod.toml", f'[skill]\nbmod = "bmod-alpha"\nsource = "{SOURCE}"\n')

        write(
            project / "_bmad" / "custom" / "knowledge" / "deploy-policy.md",
            '---\ntitle: "Deploy Policy"\nwhen: "Canary rollout thresholds"\ntags: [canary, deploy]\n---\n\n'
            "# Deploy Policy\nRoll back if p99 exceeds 400ms.\n",
        )
        write(project / "_bmad" / "config.toml", '[core]\noutput_folder = "{project-root}/_bmad-output"\n')
        write(
            project / "_bmad" / "custom" / "config.toml",
            '[core.knowledge_sources.acme-design-wiki]\nkind = "mcp"\ntool = "confluence"\n'
            'target = "space=DESIGN"\nscope = ["design", "tokens"]\n'
            'guidance = "Internal design tokens and component standards"\n',
        )
        write(
            project / "_bmad" / "custom" / "config.user.toml",
            '[core.knowledge_sources.acme-design-wiki]\nguidance = "Internal design tokens and Storybook standards"\n',
        )

        roots = self.knowledge.discover_roots(project)
        self.assertEqual(roots, [agents_skills.resolve()])

        digest = self.knowledge.render_digest(roots, project_root=project)
        self.assertIn("`custom/deploy-policy`: Canary rollout thresholds", digest)
        self.assertIn("## External & Custom Knowledge", digest)
        self.assertIn(
            "`acme-design-wiki` (all): Internal design tokens and Storybook standards -> mcp confluence space=DESIGN",
            digest,
        )
        self.assertIn("`mod-handbook` (all): Handbook policies -> https://example.com/handbook", digest)

        index = self.knowledge.build_index(roots, project_root=project)
        srch = self.knowledge.search_index(index, "Storybook design tokens", agent="a-ux")
        self.assertIn("[source] `acme-design-wiki`", srch)
        self.assertIn("How: mcp confluence space=DESIGN", srch)

        topic_out, code = self.knowledge.render_topic(index, ["custom/deploy-policy"])
        self.assertEqual(code, 0)
        self.assertIn("p99 exceeds 400ms", topic_out)

        cli = subprocess.run(
            [sys.executable, str(KNOWLEDGE_PY), "--project-root", str(project), "--search", "canary p99"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(cli.returncode, 0, cli.stderr)
        self.assertIn("custom/deploy-policy", cli.stdout)

    def test_custom_knowledge_workspace_layering_ignore_disabled_and_errors(self):
        workspace = Path(self.tmp.name) / "ws"
        repo = workspace / "repo-a"
        write(workspace / "_bmad" / "config.toml", '[core]\noutput_folder = "{project-root}/_bmad-output"\n')
        write(
            workspace / "_bmad" / "custom" / "config.toml",
            '[core.knowledge_sources.ws-docs]\nkind = "path"\ntarget = "docs/ws.md"\nguidance = "Workspace guide"\n\n'
            '[core.knowledge_sources.ws-disabled]\nkind = "url"\ntarget = "https://example.com/old"\n'
            'guidance = "Old guide"\n',
        )
        write(repo / "_bmad" / "config.toml", '[core]\noutput_folder = "{project-root}/_bmad-output"\n')
        write(
            repo / "_bmad" / "custom" / "config.toml",
            '[core.knowledge_sources.ws-docs]\nguidance = """Repo note\nline two"""\n\n'
            '[core.knowledge_sources.ignored-wiki]\nkind = "mcp"\ntool = "confluence"\ntarget = "space=ENG"\n'
            'guidance = "Ignored tool"\n\n'
            '[core.knowledge_sources.bare-url]\nkind = "url"\ntarget = "https://example.com/ref"\n',
        )
        write(
            repo / "_bmad" / "custom" / "config.user.toml",
            '[core.tooling]\nignore = ["confluence"]\n\n[core.knowledge_sources.ws-disabled]\nmode = "disabled"\n',
        )

        index = self.knowledge.build_index([], project_root=repo)
        self.assertEqual(index["problems"], [])
        by_id = {src["id"]: src for src in index["sources"]}
        self.assertEqual(set(by_id), {"ws-docs", "bare-url"})
        self.assertEqual(by_id["ws-docs"]["when"], "Repo note line two")
        self.assertEqual(by_id["ws-docs"]["how"], f"path {(workspace / 'docs' / 'ws.md').resolve().as_posix()}")
        self.assertEqual(by_id["bare-url"]["when"], "url knowledge source")
        self.assertEqual(by_id["bare-url"]["how"], "url https://example.com/ref")

        digest = self.knowledge.render_digest([], project_root=repo)
        self.assertIn("`ws-docs` (all): Repo note line two -> path ", digest)
        self.assertNotIn("ws-disabled", digest)
        self.assertNotIn("ignored-wiki", digest)

        # Standalone inner repo ignores outer workspace sources, and invalid config surfaces in problems.
        write(
            repo / "_bmad" / "config.toml", '[core]\nstandalone = true\noutput_folder = "{project-root}/_bmad-output"\n'
        )
        standalone_index = self.knowledge.build_index([], project_root=repo)
        self.assertEqual(standalone_index["sources"], [])
        self.assertTrue(any(p["kind"] == "custom_knowledge" for p in standalone_index["problems"]))

        # Eval fixture for external sources loads cleanly under the current schema.
        eval_proj = Path(self.tmp.name) / "eval-ext"
        write(eval_proj / "_bmad" / "config.toml", '[core]\noutput_folder = "{project-root}/_bmad-output"\n')
        fixture = REPO_ROOT / "evals" / "core-tools" / "bmad" / "files" / "configs" / "config-ext-sources.toml"
        write(eval_proj / "_bmad" / "custom" / "config.toml", fixture.read_text(encoding="utf-8"))
        eval_index = self.knowledge.build_index([], project_root=eval_proj)
        self.assertEqual(eval_index["problems"], [])
        self.assertEqual([s["id"] for s in eval_index["sources"]], ["acme-design-wiki"])

    def test_tokenization_slots_target_symlink_skill_custom_extends_and_edge_cases(self):
        self._build_sample_ecosystem()
        project = Path(self.tmp.name) / "proj2"
        proj_skills = project / ".claude" / "skills"
        make_module(proj_skills, "acme", ["acme-check"], {})
        write(
            proj_skills / "bmod-acme" / "help" / "routing.toml",
            '[module]\nrole = "Acme rules."\n'
            '[[slots]]\nmodule = "alpha"\nwhen = "Auth epic"\nrecommend = "acme-check"\nwhy = "Security sign-off."\n'
            '[[sources]]\nid = "handbook"\nwhen = "Acme handbook"\nhow = "mcp:acme"\n',
        )
        # Same-ID source in another module must not overwrite acme's source.
        make_module(self.root, "legacy", ["leg-1"], {})
        write(self.root / "bmod-legacy" / "help" / "help.md", "# Legacy\nUniqueKeywordZebra for search.\n")
        write(
            self.root / "bmod-beta" / "bmod.toml",
            f'[bmod]\ncode = "beta"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["b-1"]\n',
        )
        write(
            self.root / "bmod-beta" / "help" / "routing.toml",
            '[module]\nrole = "Beta."\n[[sources]]\nid = "handbook"\nwhen = "Beta handbook"\nhow = "mcp:beta"\n',
        )
        write(self.root / "b-1" / "bmod.toml", f'[skill]\nbmod = "bmod-beta"\nsource = "{SOURCE}"\n')

        # 1. Singular/plural -es folding: "templates" <-> "template", "boxes" <-> "box"
        self.assertIn("template", self.knowledge._tokenize("templates"))
        self.assertIn("module", self.knowledge._tokenize("modules"))
        self.assertIn("box", self.knowledge._tokenize("boxes"))

        # 2. Slots preserve From + Target; same-ID sources preserved across modules
        digest = self.knowledge.render_digest([proj_skills, self.root], project_root=project)
        self.assertIn("| From | Target | When | Recommend | Why |", digest)
        self.assertIn("| acme | alpha | Auth epic | acme-check |", digest)

        index = self.knowledge.build_index([proj_skills, self.root], project_root=project)
        handbooks = [s for s in index["sources"] if s["id"] == "handbook"]
        self.assertEqual({s["owner"] for s in handbooks}, {"acme", "beta"})

        # 3. legacy_help is searchable
        leg_search = self.knowledge.search_index(index, "UniqueKeywordZebra")
        self.assertIn("legacy/help", leg_search)

        # 4. Custom template extends: + same-ID override inheriting agent
        write(
            project / "_bmad" / "custom" / "facilitate-templates" / "ext-prd.md",
            '---\nextends: prd\nlabel: "Acme PRD"\n---\n## Extra\n',
        )
        write(
            project / "_bmad" / "custom" / "facilitate-templates" / "proj-tpl.md",
            '---\ntemplate: proj-tpl\ndescription: "Project template"\nagents: [a-plan]\n---\n# P\n',
        )
        idx_ext = self.knowledge.build_index([self.root], project_root=project)
        prd_matches = [t for t in idx_ext["templates"] + idx_ext["custom_templates"] if t["id"] == "prd"]
        self.assertEqual(len(prd_matches), 1)
        self.assertEqual(prd_matches[0]["label"], "Acme PRD")
        self.assertIn("a-plan", prd_matches[0].get("agents", []))
        tpls_multi = self.knowledge.render_templates(idx_ext, modules=["alpha", "custom:project"])
        self.assertIn("Acme PRD", tpls_multi)
        self.assertIn("proj-tpl", tpls_multi)

        # 5. CLI: empty --topic ',' exits non-zero; --skill merges project roots + preserves symlink root
        bad_topic = subprocess.run(
            [sys.executable, str(KNOWLEDGE_PY), "--root", str(self.root), "--topic", ","],
            capture_output=True,
            text=True,
        )
        self.assertNotEqual(bad_topic.returncode, 0)

        try:
            link_path = proj_skills / "a-build-link"
            link_path.symlink_to(self.root / "a-build", target_is_directory=True)
        except OSError:
            pass
        else:
            sym_cli = subprocess.run(
                [
                    sys.executable,
                    str(KNOWLEDGE_PY),
                    "--skill",
                    str(link_path),
                    "--project-root",
                    str(project),
                    "--digest",
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(sym_cli.returncode, 0, sym_cli.stderr)
            self.assertIn("### acme", sym_cli.stdout)

    def test_invalid_utf8_template_preserves_siblings_and_long_legacy_topic_retrieves_full(self):
        self._build_sample_ecosystem()
        rec = self.root / "bmod-alpha"
        # Bad UTF-8 file alongside valid template-prd.md and bad-yaml.md in same doc-templates dir
        (rec / "doc-templates" / "broken-utf8.md").write_bytes(b"\xff\xfe---\ntemplate: broken\n---\n")
        write(
            rec / "doc-templates" / "broken-yaml.md",
            "---\ntemplate: [unterminated\n---\n# Broken\n",
        )

        # Long legacy help (>1500 chars) and legacy [[bmod.knowledge]] doc
        make_module(self.root, "legacy", ["leg-1"], {"module-doc.md": "*"})
        long_legacy = "# Legacy\nUniqueKeywordZebra " + ("detail " * 260) + "FINAL_LEGACY_MARKER\n"
        write(self.root / "bmod-legacy" / "help" / "help.md", long_legacy)
        write(self.root / "bmod-legacy" / "module-doc.md", "Legacy guide full body content.\n")

        index = self.knowledge.build_index([self.root], project_root=Path(self.tmp.name))

        # Valid template survives even when a sibling file has invalid UTF-8 or broken YAML
        tpl_ids = {t["id"] for t in index["templates"]}
        self.assertIn("prd", tpl_ids)

        # Both decode failure and unreachable YAML failure are surfaced in problems
        problem_texts = "\n".join(str(p.get("problem", "")) for p in index["problems"])
        self.assertIn("broken-utf8.md", problem_texts)
        self.assertIn("broken-yaml.md", problem_texts)

        # Search truncates long legacy help with `--topic legacy/help`, and render_topic returns the full text
        search_out = self.knowledge.search_index(index, "UniqueKeywordZebra")
        self.assertIn("--topic legacy/help", search_out)
        self.assertNotIn("FINAL_LEGACY_MARKER", search_out)

        rendered_help, rc_help = self.knowledge.render_topic(index, ["legacy/help"])
        self.assertEqual(rc_help, 0)
        self.assertIn("FINAL_LEGACY_MARKER", rendered_help)

        rendered_doc, rc_doc = self.knowledge.render_topic(index, ["legacy/module-doc.md"])
        self.assertEqual(rc_doc, 0)
        self.assertIn("Legacy guide full body content.", rendered_doc)


if __name__ == "__main__":
    unittest.main()
