import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

import knowledge  # noqa: E402

SOURCE = "github:acme/tools/skills"


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def template(key: str, value: str, *extra: str) -> str:
    return "\n".join(["---", f"{key}: {value}", 'description: "When to use it"', *extra, "---", "", "# Title", ""])


class ModuleTemplatesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name) / "skills"
        record = self.root / "bmod-demo"
        write(
            record / "bmod.toml",
            f'[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["demo-agent"]\n',
        )
        self.record = record
        self.agent = self.root / "demo-agent"
        write(self.agent / "bmod.toml", f'[skill]\nbmod = "bmod-demo"\nsource = "{SOURCE}"\n')

    def templates(self) -> list[dict[str, object]]:
        return knowledge.collect([self.root])["templates"]

    def test_a_record_template_lists_its_agents_and_description(self) -> None:
        write(
            self.record / "doc-templates" / "shared.md",
            template("template", "shared", "version: 1.2.0", 'agents: [demo-agent, "other-agent"]'),
        )
        listed = self.templates()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["module"], "demo")
        self.assertEqual(listed[0]["id"], "shared")
        self.assertEqual(listed[0]["version"], "1.2.0")
        self.assertEqual(listed[0]["description"], "When to use it")
        self.assertEqual(listed[0]["agents"], ["demo-agent", "other-agent"])

    def test_only_the_short_fields_are_listed(self) -> None:
        write(self.record / "doc-templates" / "open.md", template("template", "open", 'not_for: "Long detail."'))
        self.assertEqual(self.templates(), [{"module": "demo", "id": "open", "description": "When to use it"}])

    def test_a_template_in_a_skills_assets_belongs_to_that_skill(self) -> None:
        write(self.agent / "assets" / "template-own.md", template("template", "own"))
        self.assertEqual(self.templates()[0]["agents"], ["demo-agent"])

    def test_an_extension_is_listed_by_what_it_extends(self) -> None:
        write(self.record / "doc-templates" / "more.md", template("extends", "shared"))
        listed = self.templates()[0]
        self.assertEqual(listed["extends"], "shared")
        self.assertNotIn("id", listed)

    def test_other_files_are_left_out(self) -> None:
        write(self.agent / "assets" / "notes.md", "# Notes\n")
        write(self.record / "doc-templates" / "rubric-demo.md", "Rate each one.\n")
        self.assertEqual(self.templates(), [])

    def test_an_unreadable_template_is_a_problem_not_a_crash(self) -> None:
        write(self.record / "doc-templates" / "large.md", "x" * (knowledge.READ_LIMIT + 1))
        report = knowledge.collect([self.root])
        self.assertEqual(report["templates"], [])
        self.assertTrue(any("large.md" in str(problem["problem"]) for problem in report["problems"]))


if __name__ == "__main__":
    unittest.main()


def test_template_index_is_local_effective_and_separate_from_digest(tmp_path, capsys):
    root = tmp_path / "skills"
    record = root / "bmod-demo"
    coach = root / "coach"
    write(record / "bmod.toml", f'[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="{SOURCE}"\nskills=["coach"]\n')
    write(coach / "SKILL.md", "---\nname: coach\ndescription: Coach.\n---\n")
    write(coach / "bmod.toml", f'[skill]\nbmod="bmod-demo"\nsource="{SOURCE}"\n')
    write(coach / "customize.toml", '[agent]\nname="Coach"\n')
    library = record / "doc-templates"
    write(library / "joint.md", template("template", "joint", "agents: [coach, writer]"))
    write(library / "solo.md", template("template", "solo"))
    write(library / "offer.md", template("template", "offer", "agents: [coach]"))
    local = tmp_path / "_bmad/custom/facilitate-templates"
    write(local / "offer.md", "---\ntemplate: offer\ndescription: Local replacement\n---\nPrivate exercise.")
    write(
        local / "joint.md",
        "---\nextends: joint\noverride: [description]\ndescription: Team workshop\n---\nOther content.",
    )
    args = ["--root", str(root), "--project-root", str(tmp_path)]

    assert knowledge.main([*args, "--template-index"]) == 0
    compact = capsys.readouterr().out.strip()
    assert "demo · coach, writer\njoint | Team workshop" in compact
    assert "demo · bmad-facilitate\nsolo | When to use it" in compact
    assert "custom:project · coach\noffer | Local replacement" in compact
    assert compact.count("joint |") == compact.count("offer |") == 1
    assert "Private exercise" not in compact and "Other content" not in compact
    assert knowledge.main([*args, "--digest", "--activate", "--skill", str(coach)]) == 0
    activation = capsys.readouterr().out
    assert "joint" in activation and "Team workshop" not in activation
    assert knowledge.main([*args, "--template-index", "--skill", str(coach)]) == 0
    assert compact == capsys.readouterr().out.strip()


def test_help_and_execution_use_the_same_libraries_and_owners(tmp_path, capsys):
    import json

    import list_templates

    root = tmp_path / "skills"
    record = root / "bmod-demo"
    write(
        record / "bmod.toml",
        f'[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "{SOURCE}"\nskills = ["bmad-facilitate", "coach"]\n',
    )
    for skill in ("bmad-facilitate", "coach"):
        write(root / skill / "bmod.toml", f'[skill]\nbmod="bmod-demo"\nsource="{SOURCE}"\n')
        write(root / skill / "SKILL.md", f"---\nname: {skill}\ndescription: Try this.\n---\n")
        write(root / skill / "customize.toml", "[workflow]\ntemplate_libraries=[]\n")
    project = tmp_path / "_bmad/custom"
    write(project / "bmad-facilitate.toml", '[workflow]\ntemplate_libraries=["shared"]\n')
    write(project / "coach.user.toml", '[workflow]\ntemplate_libraries=["{skill-root}/workshops"]\n')
    write(root / "bmad-facilitate/assets/author.md", template("template", "author"))
    write(root / "coach/workshops/session.md", template("template", "session"))
    write(root / "coach/workshops/shared.md", template("template", "shared", "label: Caller"))
    write(tmp_path / "shared/template.md", template("template", "shared", "label: Configured"))
    write(record / "doc-templates/original.md", template("template", "replaced", "agents: [coach]"))
    write(project / "facilitate-templates/base.md", template("template", "replaced", "label: Local"))
    write(project / "facilitate-templates/additions.md", "---\nextends: session\nlabel: Custom\n---\n## Stance\nFocus.")
    args = ["--root", str(root), "--project-root", str(tmp_path)]
    assert list_templates.main([*args, "--brief"]) == 0
    offers = json.loads(capsys.readouterr().out)["templates"]
    index = knowledge.build_index([root], project_root=tmp_path)

    def by_id(entries):
        return {t["id"]: (t["label"], t.get("agents", [])) for t in entries}

    assert (
        by_id(offers)
        == by_id(index["templates"] + index["custom_templates"])
        == {
            "author": ("Author", ["bmad-facilitate"]),
            "session": ("Custom", ["coach"]),
            "shared": ("Configured", ["coach"]),
            "replaced": ("Local", ["coach"]),
        }
    )
    assert list_templates.main([*args, "--agent", "coach", "--brief"]) == 0
    assert {t["id"] for t in json.loads(capsys.readouterr().out)["templates"]} == {"session", "shared", "replaced"}
    assert list_templates.main([*args, "--agent", "coach", "--template", "session", "--resolve"]) == 0
    assert "Focus." in json.loads(capsys.readouterr().out)["resolved"]["markdown"]
    assert knowledge.main([*args, "--templates", "--agent", "coach"]) == 0
    help_text = capsys.readouterr().out
    assert all(f"`{name}`" in help_text for name in ("session", "shared", "replaced"))
    assert "`author`" not in help_text
    # A direct call uses the libraries supplied for that call, even without an agent filter.
    write(tmp_path / "caller/session.md", template("template", "session"))
    scoped = [*args, "--libraries-of", str(root / "bmad-facilitate"), str(tmp_path / "caller")]
    assert list_templates.main([*scoped, "--template", "session", "--resolve"]) == 0
    assert json.loads(capsys.readouterr().out)["templates"][0]["file"] == str(tmp_path / "caller/session.md")
    write(project / "coach.user.toml", '[workflow]\ntemplate_libraries=["missing"]\n')
    assert list_templates.main([*scoped, "--template", "session", "--resolve"]) == 0
    capsys.readouterr()
    write(project / "coach.user.toml", "[workflow\ninvalid")
    assert list_templates.main([*args, "--agent", "coach", "--template", "session", "--resolve"]) == 1
    assert "coach.user.toml" in json.loads(capsys.readouterr().out)["error"]
    assert any(
        "coach.user.toml" in i["problem"] for i in knowledge.build_index([root], project_root=tmp_path)["problems"]
    )
    assert knowledge.main([*args, "--templates", "--agent", "coach"]) == 1
    result = capsys.readouterr()
    assert "coach.user.toml" in result.err and not result.out
    assert list_templates.main([*args, "--exact", str(root / "coach/workshops/session.md"), "--resolve"]) == 0
    assert "Focus." not in json.loads(capsys.readouterr().out)["resolved"]["markdown"]


def test_search_reports_a_blocked_catalog_and_keeps_other_hits(tmp_path, capsys):
    root = tmp_path / "skills"
    record = root / "bmod-demo"
    write(record / "bmod.toml", f'[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="{SOURCE}"\nskills=["coach"]\n')
    write(root / "coach/bmod.toml", f'[skill]\nbmod="bmod-demo"\nsource="{SOURCE}"\n')
    write(record / "doc-templates/brief.md", template("template", "brief"))
    write(record / "help/coaching.md", "# Coaching\nPractice with a colleague.")
    write(root / "coach/SKILL.md", "---\nname: coach\ndescription: Practice together.\n---\n")
    args = ["--root", str(root), "--project-root", str(tmp_path)]

    assert knowledge.main([*args, "--search", "brief"]) == 0
    assert "[template] `brief`" in capsys.readouterr().out

    library = tmp_path / "_bmad/custom/facilitate-templates"
    write(library, "not a directory")
    assert knowledge.main([*args, "--search", "practice"]) == 0
    output = capsys.readouterr().out
    assert "[topic] `demo/coaching`" in output and "[skill] `coach`" in output
    assert "Templates unavailable" in output and str(library) in output

    assert knowledge.main([*args, "--search", "brief"]) == 0
    output = capsys.readouterr().out
    assert "Templates unavailable" in output and "No matches for" not in output
    assert knowledge.main([*args, "--search", "brief", "--module", "custom:project"]) == 0
    output = capsys.readouterr().out
    assert "Templates unavailable" in output and str(library) in output
    assert "No documents matched" not in output
    assert knowledge.main([*args, "--templates"]) == 1
    assert str(library) in capsys.readouterr().err
    assert knowledge.main([*args, "--template-index"]) == 1
    failed = capsys.readouterr()
    assert str(library) in failed.err and not failed.out


def test_search_identifies_a_rejected_template_and_keeps_its_sibling(tmp_path, capsys):
    library = tmp_path / "_bmad/custom/facilitate-templates"
    write(library / "pilot.md", template("template", "pilot", "mode: freeform"))
    write(library / "team.md", "---\nextends: pilot\nmode: fast\n---\n")
    write(library / "brief.md", template("template", "brief"))
    args = ["--root", str(tmp_path), "--project-root", str(tmp_path)]
    assert knowledge.main([*args, "--search", "pilot"]) == 0
    output = capsys.readouterr().out
    assert "`pilot`" in output and "override: [mode]" in output
    assert "No matches for" not in output
    assert knowledge.main([*args, "--search", "brief"]) == 0
    assert "[template] `brief`" in capsys.readouterr().out


def test_search_warns_about_an_unchecked_library_without_fetching_it(tmp_path, capsys, monkeypatch):
    import list_templates

    def offline(url):
        raise AssertionError(f"Unexpected fetch of {url}")

    monkeypatch.setattr(list_templates, "fetch_url", offline)
    remote = "https://example.invalid/team.md"
    signed = "https://user:pass@private.invalid/team.md?token=sample#secret"
    skill = tmp_path / "skills/bmad-facilitate"
    write(skill / "SKILL.md", "---\nname: bmad-facilitate\ndescription: Coach.\n---\n")
    write(skill / "customize.toml", f'[workflow]\ntemplate_libraries=["{remote}", "{signed}"]\n')
    write(skill / "assets/brief.md", template("template", "brief"))
    assert knowledge.main(["--root", str(skill.parent), "--project-root", str(tmp_path), "--search", "brief"]) == 0
    output = capsys.readouterr().out
    assert "[template] `brief`" in output
    assert remote in output and "incomplete" in output
    assert knowledge.main(["--root", str(skill.parent), "--project-root", str(tmp_path), "--template-index"]) == 0
    local = capsys.readouterr()
    assert "brief | When to use it" in local.out and remote in local.err
    for diagnostic in (output, local.err):
        assert "private.invalid" in diagnostic
        assert all(part not in diagnostic for part in ("user:pass", "token=sample", "#secret"))


def test_first_root_wins_and_standalone_agent_is_discoverable(tmp_path, capsys):
    import json

    import list_templates

    project, shared = tmp_path / "local", tmp_path / "shared"
    for root in (project, shared):
        write(root / "bmod-demo/bmod.toml", f'[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="{SOURCE}"\n')
    write(project / "bmod-demo/doc-templates/base.md", template("template", "session"))
    write(shared / "bmod-demo/doc-templates/old.md", template("template", "retired"))
    write(shared / "bmod-demo/doc-templates/patch.md", "---\nextends: session\n---\nStale.")
    write(shared / "coach/SKILL.md", "---\nname: coach\ndescription: Help.\n---\n")
    write(shared / "coach/assets/practice.md", template("template", "practice"))
    args = ["--project-root", str(tmp_path), "--root", str(project), "--root", str(shared)]
    assert knowledge.main([*args, "--templates", "--agent", "coach"]) == 0
    assert "`practice`" in capsys.readouterr().out
    assert list_templates.main([*args, "--brief"]) == 0
    assert {t["id"] for t in json.loads(capsys.readouterr().out)["templates"]} == {"practice", "session"}
    assert list_templates.main([*args, "--template", "session", "--resolve"]) == 0
    assert "Stale." not in json.loads(capsys.readouterr().out)["resolved"]["markdown"]


def test_project_brief_inherits_both_owners_until_pinned(tmp_path, capsys):
    import json

    import list_templates

    root = tmp_path / "skills"
    record = root / "bmod-demo"
    write(record / "bmod.toml", f'[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="{SOURCE}"\n')
    write(record / "doc-templates/brief.md", template("template", "brief", "agents: [coach, advisor]"))
    local = tmp_path / list_templates.PROJECT_LIBRARY / "brief.md"
    for pinned in (False, True):
        write(local, template("template", "brief", "label: Local", "agents: [coach]" if pinned else ""))
        for agent in ("coach", "advisor"):
            args = ["--root", str(root), "--project-root", str(tmp_path), "--agent", agent]
            expected = not pinned or agent == "coach"
            assert list_templates.main([*args, "--brief"]) == 0
            assert [t["label"] for t in json.loads(capsys.readouterr().out)["templates"]] == (
                ["Local"] if expected else []
            )
            assert knowledge.main([*args, "--templates"]) == 0
            assert ("Local" in capsys.readouterr().out) == expected

    write(local, "---\nextends: [\n---\nPolicy.")
    assert knowledge.main([*args, "--templates"]) == 1
    assert str(local) in capsys.readouterr().err


def test_localized_template_keeps_its_identity_from_discovery_through_resume(tmp_path, capsys):
    import json

    import list_templates

    root = tmp_path / "skills"
    root.mkdir()
    library = tmp_path / list_templates.PROJECT_LIBRARY
    base = library / "plano.md"
    patch = library / "revisao.md"
    write(
        base,
        "---\ntemplate: pilot\nlabel: Plano de ação\ndescription: 結果を確認する。\n"
        "facilitation_order: [ação, output]\noutputs:\n  - path: plano.md\n"
        "  - path: dados.json\n    when: Há medições.\n---\n## Ação\nDefina a meta.\n## Output\nResumo.\n",
    )
    write(patch, "---\nextends: pilot\n---\n## Ação\n確認者を記録する。\n")
    args = ["--root", str(root), "--project-root", str(tmp_path)]
    assert knowledge.main([*args, "--templates"]) == 0
    listing = capsys.readouterr().out
    assert all(value in listing for value in ("pilot", "Plano de ação", "結果を確認する。"))
    assert list_templates.main([*args, "--template", "pilot", "--resolve"]) == 0
    result = json.loads(capsys.readouterr().out)
    selected = result["templates"][0]
    assert selected["facilitation_order"] == ["ação", "output"]
    assert not selected["order_problems"]
    assert selected["outputs"] == [{"path": "plano.md"}, {"path": "dados.json", "when": "Há medições."}]
    body = result["resolved"]["markdown"]
    assert body.count("## Ação") == 1
    assert "Defina a meta." in body and "確認者を記録する。" in body
    assert list_templates.main([*args, "--exact", str(base), "--extension", str(patch), "--resolve"]) == 0
    resumed = json.loads(capsys.readouterr().out)
    assert resumed["resolved"]["markdown"] == body
    assert resumed["pin"] == {
        "template_source": base.relative_to(tmp_path).as_posix(),
        "template_extensions": [patch.relative_to(tmp_path).as_posix()],
    }
