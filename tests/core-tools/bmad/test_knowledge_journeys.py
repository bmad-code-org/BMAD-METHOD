import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

import knowledge  # noqa: E402

GUIDE = """name = "First rehearsal"
when = "A live talk is coming up."
why = "Get early feedback."
next = ["demo/practice", "missing/review"]

[try]
suggest = ["coach:PRACTICE", "notes", "outside", "missing", "coach:DROPPED"]
guidance = "Watch the audience."

[reflect]
guidance = "Keep the best line."
"""


def write(path, content):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def project(tmp_path):
    root = tmp_path / ".agents/skills"
    write(
        root / "coach/bmod.toml",
        '[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="github:acme/tools"\n[skill]\n[skill.help]\nwrites="talk.md"',
    )
    for name in ("coach", "friend", "bmad-facilitate"):
        write(root / name / "SKILL.md", f"---\nname: {name}\ndescription: Guide.\n---\n")
    write(root / "coach/journeys/talk.toml", GUIDE)
    write(root / "coach/journeys/practice.toml", GUIDE.replace("First rehearsal", "Practice"))
    write(
        root / "coach/customize.toml",
        '[agent]\nname="Sam"\nidentity="keep private"\n[[agent.menu]]\ncode="PRACTICE"\n'
        'description="Rehearsal"\nprompt="hidden prompt"\n[[agent.menu]]\ncode="DROPPED"\nskill="absent"',
    )
    write(root / "friend/customize.toml", '[agent]\nname="Jo"')
    write(
        root / "coach/doc-templates/template-notes.md",
        "---\ntemplate: notes\ndescription: Speaking notes.\nagents: [coach, friend, absent]\n"
        "companions: [notes.md]\n---\n# Notes\n",
    )
    write(
        root / "coach/doc-templates/template-outside.md",
        "---\ntemplate: outside\ndescription: Follow up.\nagents: []\n---\n# Notes\n",
    )
    write(tmp_path / "_bmad/config.toml", "[core]\n")
    return tmp_path


def cli(project, *args):
    return knowledge.main(["--project-root", str(project), *args])


def test_catalog_compact_detail_on_demand_and_search(project, capsys):
    assert cli(project, "--digest") == 0
    digest = capsys.readouterr().out
    assert "demo/talk" in digest and "First rehearsal" in digest and "Watch the audience" not in digest
    assert cli(project, "--search", "rehearsal", "--module", "demo") == 0
    assert "--journey demo/talk" in capsys.readouterr().out
    assert cli(project, "--journey", "demo/talk") == 0
    detail = json.loads(capsys.readouterr().out)
    assert list(detail["phases"]) == ["try", "reflect"]
    assert detail["next"] == ["demo/practice"]
    opts = detail["options"]
    assert opts["notes"]["owners"] == {"coach": "Sam", "friend": "Jo"}
    assert opts["notes"]["companions"] == ["notes.md"]
    assert opts["outside"]["owners"] == {} and opts["outside"]["via"] == "bmad-facilitate"
    assert "unavailable" in opts["missing"] and "unavailable" in opts["coach:DROPPED"]
    assert "unavailable" not in opts["coach:PRACTICE"]


def test_effective_agent_and_template_without_private_context(project, capsys):
    custom = project / "_bmad/custom"
    write(custom / "coach.toml", '[agent]\nname="Team"\npersistent_facts=["secret"]')
    write(
        custom / "coach.user.toml",
        '[agent]\nname="Person"\n[[agent.menu]]\ncode="PRACTICE"\nprompt="hidden prompt"\ndescription="Improv"',
    )
    write(
        custom / "facilitate-templates/template-notes.md",
        "---\ntemplate: notes\ndescription: Team.\nagents: [friend]\n---\n# Team\n",
    )
    assert cli(project, "--journey", "demo/talk") == 0
    raw = capsys.readouterr().out
    assert all(s not in raw for s in ("keep private", "hidden prompt", "secret"))
    opts = json.loads(raw)["options"]
    assert opts["coach:PRACTICE"] == {"agent": "Person", "capability": "Improv"}
    assert opts["notes"]["owners"] == {"friend": "Jo"}
    assert cli(project, "--journey", "demo/talk", "--source") == 0
    assert capsys.readouterr().out == GUIDE


def test_source_preserves_crlf_on_a_windows_text_stream(project, monkeypatch):
    guide = GUIDE.replace("\n", "\r\n")
    (project / ".agents/skills/coach/journeys/talk.toml").write_bytes(guide.encode("utf-8"))
    output = io.StringIO(newline="\r\n")
    monkeypatch.setattr(sys, "stdout", output)
    assert cli(project, "--journey", "demo/talk", "--source") == 0
    assert output.getvalue() == guide


def test_plain_skill_outputs_and_cross_module_choices(project, capsys):
    root = project / ".agents/skills"
    guide = GUIDE.replace('"missing"', '"coach", "guest", "outline"')
    write(root / "coach/journeys/talk.toml", guide)

    def options():
        assert cli(project, "--journey", "demo/talk") == 0
        return json.loads(capsys.readouterr().out)["options"]

    before = options()
    assert before["coach"]["writes"] == "talk.md"
    assert "writes" not in before["coach:PRACTICE"]
    assert all("unavailable" in before[key] for key in ("guest", "outline"))
    guest = root / "guest"
    write(guest / "bmod.toml", '[bmod]\ncode="guest"\nversion="1.0.0"\nupdate_source="github:acme/guest"\n[skill]')
    write(guest / "SKILL.md", "---\nname: guest\ndescription: Visit.\n---\n")
    write(guest / "customize.toml", '[agent]\nname="Lee"')
    write(
        guest / "doc-templates/template-outline.md",
        "---\ntemplate: outline\ndescription: Draft.\nagents: [guest]\n---\n# Outline\n",
    )
    installed = options()
    assert installed["guest"] == {"agent": "Lee"}
    assert installed["outline"]["owners"] == {"guest": "Lee"}
    guest.rename(project / "uninstalled")
    assert options() == before


def test_module_record_local_override_and_saved_copy(project, capsys):
    record = project / ".agents/skills/bmod-library"
    write(record / "bmod.toml", '[bmod]\ncode="library"\nversion="1.0.0"\nupdate_source="github:acme/lib"')
    write(record / "journeys/talk.toml", GUIDE)
    custom = project / "_bmad/custom/journeys"
    local = custom / "demo/talk.toml"
    write(local, GUIDE.replace("First rehearsal", "Private rehearsal"))
    write(custom / "office/talk.toml", GUIDE)
    assert cli(project, "--journeys") == 0
    catalog = capsys.readouterr().out
    assert catalog.count("demo/talk") == 1 and "Private rehearsal" in catalog
    assert "library/talk" in catalog and "office/talk" in catalog
    assert cli(project, "--journey", "demo/talk", "--source") == 0
    saved = project / "my-work/journey.toml"
    write(saved, capsys.readouterr().out)
    local.unlink()
    assert cli(project, "--journey-file", str(saved)) == 0
    assert json.loads(capsys.readouterr().out)["name"] == "Private rehearsal"
    assert cli(project, "--journey", "demo/talk") == 0
    assert json.loads(capsys.readouterr().out)["name"] == "First rehearsal"


@pytest.mark.parametrize(
    "change",
    ["[", '[later]\nsuggest = "coach"', '[later]\nsuggest = [""]', '[later]\nunknown = "go"'],
)
def test_a_bad_replacement_blocks_only_its_id(project, capsys, change):
    local = project / "_bmad/custom/journeys/demo/talk.toml"
    write(local, GUIDE + change)
    assert cli(project, "--journey", "demo/talk") == 1
    captured = capsys.readouterr()
    assert "talk.toml" in captured.err and not captured.out
    assert cli(project, "--journeys") == 0
    result = capsys.readouterr()
    assert "demo/practice" in result.out and "demo/talk" not in result.out


def test_nested_overrides_and_bad_header_in_search(project, capsys):
    app = project / "app"
    write(app / "_bmad/config.toml", "[core]\n")
    shared = project / "_bmad/custom/journeys/demo/talk.toml"
    local = app / "_bmad/custom/journeys/demo/talk.toml"
    write(shared, GUIDE.replace("First rehearsal", "Workspace"))
    write(local, GUIDE.replace("First rehearsal", "Project"))

    def lookup(*args):
        return cli(app, "--root", str(project / ".agents/skills"), *args)

    assert lookup("--journey", "demo/talk", "--source") == 0
    assert capsys.readouterr().out == local.read_text()
    write(local, GUIDE.replace('when = "A live talk is coming up."', "when = 1"))
    assert lookup("--search", "talk") == 0
    out = capsys.readouterr().out
    assert "expected one line for when" in out and "talk.toml" in out
    assert "demo/practice" in out and "Workspace" not in out
    assert lookup("--journey", "demo/talk", "--source") == 1
    assert not capsys.readouterr().out
    for removed, expected in ((local, shared.read_text()), (shared, GUIDE)):
        removed.unlink()
        assert lookup("--journey", "demo/talk", "--source") == 0
        assert capsys.readouterr().out == expected


def test_broken_nested_config_keeps_unrelated_topics_available(project, capsys):
    app = project / "app"
    write(app / "_bmad/config.toml", "[core]\n")
    write(app / "_bmad/custom/config.user.toml", "[core")
    root = project / ".agents/skills"
    write(root / "coach/help/timing.md", "---\ntitle: Timing\nwhen: Rehearsal\n---\nCheck the clock.\n")
    for mode in (("--search", "timing"), ("--topic", "demo/timing"), ("--digest",)):
        assert cli(app, "--root", str(root), *mode) == 0
        result = capsys.readouterr().out
        assert "timing" in result.lower() and "demo/talk" not in result
    assert cli(app, "--root", str(root), "--journey", "demo/talk", "--source") == 1
    out = capsys.readouterr()
    assert not out.out and "config.user.toml" in out.err


def test_missing_root_warns_without_hiding_readable_choices(project, capsys):
    roots = ["--root", str(project / "missing"), "--root", str(project / ".agents/skills")]
    for request, expected in (
        (("--template-index",), "notes"),
        (("--journeys",), "demo/talk"),
        (("--journey", "demo/talk"), "PRACTICE"),
        (("--journey", "demo/talk", "--source"), GUIDE),
    ):
        assert cli(project, *roots, *request) == 0
        result = capsys.readouterr()
        assert "cannot read root" in result.err and expected in result.out


def test_blocking_template_order_is_not_offered(project, capsys):
    write(
        project / "_bmad/custom/facilitate-templates/template-notes.md",
        "---\ntemplate: notes\ndescription: Team.\nfacilitation_order: [unknown]\n---\n# Notes\n\n## Start\n",
    )
    assert cli(project, "--journey", "demo/talk") == 0
    result = capsys.readouterr()
    choices = json.loads(result.out)["options"]
    assert "unavailable" in choices["notes"] and "facilitation_order" in result.err
    assert choices["outside"]["via"] == "bmad-facilitate"
    assert cli(project, "--template-index") == 0
    assert "notes |" not in capsys.readouterr().out


def test_no_outside_symlink_and_no_implicit_file_lookup(project, capsys):
    other = project / "outside.toml"
    write(other, GUIDE.replace("First rehearsal", "Outside"))
    link = project / ".agents/skills/coach/journeys/risky.toml"
    link.symlink_to(other)
    assert cli(project, "--journey", "demo/risky") == 1
    err = capsys.readouterr().err
    assert "outside the skill folder" in err and "Outside" not in err
    assert cli(project, "--journey", str(other)) == 1


def test_fallback_and_conflicting_targets(project, capsys):
    root = project / ".agents/skills"
    (root / "bmad-facilitate/SKILL.md").unlink()
    write(root / "notes/SKILL.md", "---\nname: notes\n---\n")
    assert cli(project, "--journey", "demo/talk") == 0
    options = json.loads(capsys.readouterr().out)["options"]
    assert "Ambiguous" in options["notes"]["unavailable"]
    assert "bmad-facilitate" in options["outside"]["unavailable"]


def test_catalog_with_only_team_journeys(tmp_path, capsys):
    write(tmp_path / "_bmad/config.toml", "[core]\n")
    root = tmp_path / ".agents/skills"
    root.mkdir(parents=True)
    assert cli(tmp_path, "--journeys") == 0
    assert "No Journeys" in capsys.readouterr().out
    write(tmp_path / "_bmad/custom/journeys/studio/talk.toml", GUIDE)
    assert cli(tmp_path, "--journey", "studio/talk") == 0
    result = json.loads(capsys.readouterr().out)
    assert all("unavailable" in option for option in result["options"].values())
    assert result["next"] == []


def test_invalid_agent_menu_is_local_to_capability(project, capsys):
    write(project / "_bmad/custom/coach.toml", '[agent]\nmenu="oops"')
    assert cli(project, "--journey", "demo/talk") == 0
    result = json.loads(capsys.readouterr().out)
    assert "unavailable" in result["options"]["coach:PRACTICE"]
    assert result["options"]["outside"]["owners"] == {}


@pytest.mark.parametrize(
    "override",
    [
        "[agent]\nname = 2026-05-01",
        '[[agent.menu]]\ncode = "PRACTICE"\nskill = ["friend"]',
        '[[agent.menu]]\ncode = "PRACTICE"\ndescription = { note = "keep this note out" }',
        '[[agent.menu]]\ncode = "PRACTICE"\ndescription = "Label only"',
        '[[agent.menu]]\ncode = "PRACTICE"\nprompt = "  "',
        '[[agent.menu]]\ncode = "PRACTICE"\nprompt = 34',
    ],
)
def test_invalid_option_fields_do_not_break_other_suggestions(project, capsys, override):
    write(project / "_bmad/custom/coach.toml", override)
    assert cli(project, "--journey", "demo/talk") == 0
    raw = capsys.readouterr().out
    assert "keep this note out" not in raw
    options = json.loads(raw)["options"]
    assert "unavailable" in options["coach:PRACTICE"]
    assert options["outside"]["via"] == "bmad-facilitate"


def test_delegated_menu_target_is_trimmed(project, capsys):
    write(project / "_bmad/custom/coach.toml", '[[agent.menu]]\ncode = "PRACTICE"\nskill = " friend "')
    assert cli(project, "--journey", "demo/talk") == 0
    choice = json.loads(capsys.readouterr().out)["options"]["coach:PRACTICE"]
    assert choice == {"agent": "Sam", "capability": "PRACTICE"}


def test_confirmed_outcome_stays_with_the_saved_journey(project, capsys):
    saved = project / "talk/journey.toml"
    outcome = "The listener understood the choice. Keep the shorter opening."
    text = f'confirmed_outcome = "{outcome}"\n{GUIDE}'
    write(saved, text)
    assert cli(project, "--journey-file", str(saved)) == 0
    result = json.loads(capsys.readouterr().out)
    assert result.pop("confirmed_outcome") == outcome
    assert saved.read_text(encoding="utf-8") == text
    assert cli(project, "--journey", "demo/talk") == 0
    original = json.loads(capsys.readouterr().out)
    assert result == {**original, "file": str(saved)}
    assert "source" not in original
    write(project / "_bmad/custom/journeys/demo/talk.toml", text)
    assert cli(project, "--journey", "demo/talk") == 1
    assert "confirmed_outcome" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["true", '"  "', '"first\\nsecond"'])
def test_saved_outcome_requires_a_single_line(project, capsys, value):
    saved = project / "talk/journey.toml"
    write(saved, f"confirmed_outcome = {value}\n{GUIDE}")
    assert cli(project, "--journey-file", str(saved)) == 1
    result = capsys.readouterr()
    assert "confirmed_outcome" in result.err and not result.out


def test_saved_guide_lookup_rechecks_availability(project, capsys):
    saved = project / "saved/journey.toml"
    write(saved, GUIDE)
    write(project / ".agents/skills/absent/SKILL.md", "---\nname: absent\n---\n")
    assert cli(project, "--journey-file", str(saved)) == 0
    assert "capability" in json.loads(capsys.readouterr().out)["options"]["coach:DROPPED"]
    saved.write_text(GUIDE.replace('["demo/practice", "missing/review"]', '["../other"]'))
    assert cli(project, "--journey-file", str(saved)) == 1
    result = capsys.readouterr()
    assert "invalid next" in result.err and not result.out
