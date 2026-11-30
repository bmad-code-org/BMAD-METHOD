# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest>=8.0"]
# ///
"""Tests for list_templates.py. Run: uv run --with pytest pytest tests/core-tools/bmad/test_list_templates.py

What counts as a template, search order across libraries, what each kind of source yields, and
how an unreadable source is reported.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"
sys.path.insert(0, str(SCRIPTS))
_SPEC = importlib.util.spec_from_file_location("list_templates", SCRIPTS / "list_templates.py")
list_templates = importlib.util.module_from_spec(_SPEC)
sys.modules["list_templates"] = list_templates
_SPEC.loader.exec_module(list_templates)


def template(template_id: str, description: str = "Use it.", extra: str = "") -> str:
    return f'---\ntitle: ""\ntemplate: {template_id}\ndescription: "{description}"\n{extra}---\n\n# {{title}}\n'


def ids(result: dict) -> list[str]:
    return [t["id"] for t in result["templates"]]


def test_only_files_with_a_template_key_are_templates(tmp_path):
    (tmp_path / "template-a.md").write_text(template("a"))
    (tmp_path / "rubric-a.md").write_text("Rate each strong or thin.\n")
    (tmp_path / "notes.md").write_text('---\ntitle: "Notes"\n---\n')
    (tmp_path / "methods.csv").write_text("---\ntemplate: nope\n---\n")
    assert ids(list_templates.scan([str(tmp_path)])) == ["a"]


def test_description_keeps_its_colon(tmp_path):
    (tmp_path / "t.md").write_text(template("a", "Asking for money: a grant or a bid."))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["description"] == "Asking for money: a grant or a bid."


def test_rubric_methods_and_guidance_resolve_beside_the_template(tmp_path):
    (tmp_path / "t.md").write_text(
        template("a", extra="rubric: rubric-a.md\nmethods: methods-a.csv\nguidance: guidance-a.md\n")
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["rubric"] == str(tmp_path / "rubric-a.md")
    assert found["guidance"] == str(tmp_path / "guidance-a.md")
    assert found["methods"] == str(tmp_path / "methods-a.csv")


def test_first_library_wins_and_the_other_is_reported(tmp_path):
    local, shared = tmp_path / "local", tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    (local / "t.md").write_text(template("a", "Ours."))
    (shared / "t.md").write_text(template("a", "Theirs."))
    (shared / "u.md").write_text(template("b"))
    result = list_templates.scan([str(local), str(shared)])
    assert ids(result) == ["a", "b"]
    assert result["templates"][0]["description"] == "Ours."
    assert result["shadowed"] == [
        {"id": "a", "file": str(shared / "t.md"), "source": str(shared), "kept": str(local / "t.md"), "agents": []}
    ]


def test_missing_folder_adds_nothing(tmp_path):
    result = list_templates.scan([str(tmp_path / "nothing-here")])
    assert result == {
        "templates": [],
        "shadowed": [],
        "orphaned": [],
        "unreachable": [],
        "missing": [str(tmp_path / "nothing-here")],
        "tool_sources": [],
    }


def test_a_missing_path_with_a_space_is_missing_not_a_sentence(tmp_path):
    path = str(tmp_path / "My Templates")
    result = list_templates.scan([path])
    assert result["missing"] == [path]
    assert result["tool_sources"] == []


def test_a_home_path_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    library = tmp_path / "custom-templates"
    library.mkdir(parents=True)
    (library / "t.md").write_text(template("mine"))
    result = list_templates.scan(["~/custom-templates"])
    assert ids(result) == ["mine"]
    assert result["missing"] == []


def test_a_home_path_missing_and_unresolvable_home_degrade_cleanly(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    result = list_templates.scan(["~/custom-templates"])
    assert result["templates"] == []
    assert result["missing"] == ["~/custom-templates"]
    assert result["unreachable"] == []

    with monkeypatch.context() as m:
        m.setattr(Path, "expanduser", lambda self: (_ for _ in ()).throw(RuntimeError("no home")))
        err_result = list_templates.scan(["~/custom-templates"])
        assert list_templates.absolute("~/my-style.css") == "~/my-style.css"
        with pytest.raises(OSError, match="no home"):
            list_templates.read_source("~/custom-templates")
    assert err_result["templates"] == []
    assert len(err_result["unreachable"]) == 1
    assert err_result["unreachable"][0]["source"] == "~/custom-templates"


def test_merge_with_unresolvable_home_handles_frontmatter_and_merge_path(tmp_path, monkeypatch, capsys):
    lib = tmp_path / "lib"
    lib.mkdir()
    (lib / "t.md").write_text(template("styled", extra='style: "~/my-style.css"\n'))
    out_file = tmp_path / "merged.md"

    real_expanduser = Path.expanduser

    def fail_tilde(self):
        if str(self).startswith("~"):
            raise RuntimeError("no home")
        return real_expanduser(self)

    monkeypatch.setattr(Path, "expanduser", fail_tilde)
    rc = list_templates.main([str(lib), "--template", "styled", "--merge", str(out_file)])
    assert rc == 0
    assert json.loads(capsys.readouterr().out)["merged"] == str(out_file)
    assert list_templates.read_fields(out_file.read_text(encoding="utf-8"))["style"] == "~/my-style.css"

    err_rc = list_templates.main([str(lib), "--template", "styled", "--merge", "~/merged.md"])
    assert err_rc == 1
    assert "error" in json.loads(capsys.readouterr().out)


def test_a_home_root_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    module(tmp_path / "skills", "bmod-x", ("t.md", template("a")))
    assert len(list_templates.module_libraries(["~/skills"])) == 1


def test_a_source_can_be_one_file(tmp_path):
    (tmp_path / "t.md").write_text(template("a"))
    (tmp_path / "u.md").write_text(template("b"))
    assert ids(list_templates.scan([str(tmp_path / "t.md")])) == ["a"]


def test_a_sentence_is_left_for_the_agent():
    sentence = "Search corp:confluence_search in the DOCS space for templates"
    assert list_templates.scan([sentence])["tool_sources"] == [sentence]


def fake_gh(calls: list, *files: tuple[str, str]):
    """gh stand-in serving a folder listing, then each file's raw text."""

    def run(args: list[str]) -> str:
        calls.append(args)
        if args[0] == "-H":
            return dict(files)[args[-1].split("/contents/")[1].split("?")[0]]
        listing = [
            {"type": "file", "name": p.rsplit("/", 1)[-1], "path": p, "html_url": f"https://github.com/o/r/blob/v1/{p}"}
            for p, _ in files
        ]
        listing.append({"type": "dir", "name": "old.md", "path": "t/old.md", "html_url": ""})
        return json.dumps(listing)

    return run


def test_github_folder_at_a_ref(monkeypatch):
    calls = []
    files = (
        ("t/a.md", template("a", extra="rubric: rubric-a.md\n")),
        ("t/rubric-a.md", "Rate it.\n"),
        ("t/photo.png", "not read"),
    )
    monkeypatch.setattr(list_templates, "run_gh", fake_gh(calls, *files))
    source = "https://github.com/o/r/tree/v1/t"
    found = list_templates.scan([source])["templates"]
    assert [t["id"] for t in found] == ["a"]
    assert found[0]["file"] == "https://github.com/o/r/blob/v1/t/a.md"
    assert found[0]["rubric"] == "https://github.com/o/r/blob/v1/t/rubric-a.md"
    assert calls[0] == ["repos/o/r/contents/t?ref=v1"]
    assert len(calls) == 3


def test_github_path_with_an_encoded_space_is_encoded_once(monkeypatch):
    calls = []
    monkeypatch.setattr(list_templates, "run_gh", fake_gh(calls, ("t/a.md", template("a"))))
    list_templates.scan(["https://github.com/o/r/tree/v1/my%20templates"])
    assert calls[0] == ["repos/o/r/contents/my%20templates?ref=v1"]


def test_github_repo_with_at_ref(monkeypatch):
    calls = []
    monkeypatch.setattr(list_templates, "run_gh", fake_gh(calls, ("a.md", template("a"))))
    assert ids(list_templates.scan(["https://github.com/acme/secret-templates@v1.2.0"])) == ["a"]
    assert calls[0] == ["repos/acme/secret-templates/contents/?ref=v1.2.0"]


def test_github_repo_with_no_ref_uses_its_default_branch(monkeypatch):
    calls = []
    monkeypatch.setattr(list_templates, "run_gh", fake_gh(calls, ("a.md", template("a"))))
    list_templates.scan(["https://github.com/o/r/"])
    assert calls[0] == ["repos/o/r/contents/"]


def test_github_failure_is_reported_and_the_rest_still_load(monkeypatch, tmp_path):
    def refuse(args):
        raise subprocess.CalledProcessError(1, "gh", stderr="HTTP 404: Not Found\n")

    monkeypatch.setattr(list_templates, "run_gh", refuse)
    (tmp_path / "t.md").write_text(template("a"))
    source = "https://github.com/o/secret"
    result = list_templates.scan([source, str(tmp_path)])
    assert result["unreachable"] == [{"source": source, "reason": "HTTP 404: Not Found"}]
    assert ids(result) == ["a"]


def test_gh_not_installed_is_reported(monkeypatch):
    def missing(args):
        raise FileNotFoundError("gh")

    monkeypatch.setattr(list_templates, "run_gh", missing)
    assert list_templates.scan(["https://github.com/o/r"])["unreachable"][0]["reason"] == "gh"


def test_url_to_one_file(monkeypatch):
    monkeypatch.setattr(list_templates, "fetch_url", lambda url: template("a", extra="rubric: r.md\n"))
    found = list_templates.scan(["https://example.com/t/a.md"])["templates"][0]
    assert found["id"] == "a"
    assert found["rubric"] == "https://example.com/t/r.md"


def test_plain_url_to_a_folder_cannot_be_listed():
    result = list_templates.scan(["https://example.com/templates/"])
    assert "cannot be listed" in result["unreachable"][0]["reason"]


def test_main_prints_json(tmp_path, capsys):
    (tmp_path / "t.md").write_text(template("a"))
    assert list_templates.main([str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["templates"][0]["id"] == "a"


def module(
    root: Path, name: str, *files: tuple[str, str], record: str = '[bmod]\ncode = "x"\n', folder: str = "doc-templates"
) -> Path:
    folder = root / name / folder
    folder.mkdir(parents=True)
    (root / name / "bmod.toml").write_text(record)
    for file, text in files:
        (folder / file).write_text(text)
    return folder


def test_module_templates_come_after_every_library(tmp_path, capsys):
    skills = tmp_path / "skills"
    module(skills, "bmod-core-tools", ("t.md", template("a", "Shipped.")), ("u.md", template("b")))
    custom = tmp_path / "custom"
    custom.mkdir()
    (custom / "t.md").write_text(template("a", "Ours."))
    assert list_templates.main([str(custom), "--root", str(skills)]) == 0
    result = json.loads(capsys.readouterr().out)
    assert [(t["id"], t["description"]) for t in result["templates"]] == [("a", "Ours."), ("b", "Use it.")]
    assert result["shadowed"][0]["id"] == "a"


def test_only_module_records_count(tmp_path):
    module(tmp_path, "bmod-x", ("t.md", template("a")))
    module(tmp_path, "bmad-skill", ("u.md", template("b")), record='[skill]\nbmod = "bmod-x"\n')
    module(tmp_path, "bmad-broken", ("v.md", template("c")), record="not toml [")
    assert list_templates.module_libraries([str(tmp_path)]) == [str(tmp_path / "bmod-x" / "doc-templates")]


def test_a_module_grouped_in_its_own_folder_is_found(tmp_path):
    module(tmp_path / "founder", "bmod-x", ("t.md", template("a")))
    assert list_templates.module_libraries([str(tmp_path)]) == [str(tmp_path / "founder" / "bmod-x" / "doc-templates")]


def test_a_module_in_two_linked_roots_is_read_once(tmp_path):
    real = tmp_path / "real"
    module(real, "bmod-x", ("t.md", template("a")))
    link = tmp_path / "link"
    link.symlink_to(real)
    assert len(list_templates.module_libraries([str(real), str(link)])) == 1


def test_roots_alone_are_enough(tmp_path, capsys):
    module(tmp_path, "bmod-x", ("t.md", template("a")))
    assert list_templates.main(["--root", str(tmp_path)]) == 0
    assert json.loads(capsys.readouterr().out)["templates"][0]["id"] == "a"


def test_folder_picks_which_module_templates_are_searched(tmp_path, capsys):
    module(tmp_path, "bmod-x", ("t.md", template("doc")))
    module(tmp_path, "bmod-y", ("t.md", template("note")), folder="ingest-templates")
    assert list_templates.main(["--root", str(tmp_path), "--folder", "ingest-templates"]) == 0
    assert ids(json.loads(capsys.readouterr().out)) == ["note"]


def extension(base: str, extra: str = "") -> str:
    return f"---\nextends: {base}\n{extra}---\n\n## Review Comments\n"


def test_an_extension_adds_to_its_template_and_is_not_offered(tmp_path):
    (tmp_path / "t.md").write_text(template("a"))
    (tmp_path / "x.md").write_text(extension("a"))
    result = list_templates.scan([str(tmp_path)])
    assert ids(result) == ["a"]
    assert result["templates"][0]["file"] == str(tmp_path / "t.md")
    assert result["templates"][0]["extensions"] == [str(tmp_path / "x.md")]


def test_a_module_extension_applies_to_a_template_found_earlier(tmp_path):
    agent, skills = tmp_path / "agent", tmp_path / "skills"
    agent.mkdir()
    (agent / "prd.md").write_text(template("prd"))
    folder = module(skills, "bmod-fernhollow-cards", ("track.md", extension("prd")))
    result = list_templates.scan([str(agent), *list_templates.module_libraries([str(skills)])])
    assert result["templates"][0]["extensions"] == [str(folder / "track.md")]


def test_extensions_stay_in_search_order_and_the_first_value_wins(tmp_path):
    local, shared = tmp_path / "local", tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    (local / "x.md").write_text(extension("a", "output: docs/ours/{slug}\n"))
    (shared / "x.md").write_text(extension("a", "output: docs/theirs/{slug}\nrubric: r.md\n"))
    (shared / "t.md").write_text(template("a", extra="rubric: base.md\n"))
    found = list_templates.scan([str(local), str(shared)])["templates"][0]
    assert found["extensions"] == [str(local / "x.md"), str(shared / "x.md")]
    assert found["output"] == "docs/ours/{slug}"
    assert found["rubric"] == str(shared / "r.md")


def test_values_a_template_sets_come_through(tmp_path):
    extra = "output: docs/a/{slug}\nstyle: a.css\ncategory: general\n"
    (tmp_path / "t.md").write_text(template("a", extra=extra))
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["output"] == "docs/a/{slug}"
    assert found["category"] == "general"
    assert found["style"] == str(tmp_path / "a.css")


def test_a_placeholder_path_is_left_for_the_agent(tmp_path):
    (tmp_path / "t.md").write_text(template("a", extra='style: "{project-root}/brand.css"\n'))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["style"] == "{project-root}/brand.css"


def test_an_extension_with_no_template_is_reported(tmp_path):
    (tmp_path / "x.md").write_text(extension("gone"))
    result = list_templates.scan([str(tmp_path)])
    assert result["templates"] == []
    assert result["orphaned"] == [{"extends": "gone", "file": str(tmp_path / "x.md"), "source": str(tmp_path)}]


def test_no_sources_exits_2(capsys):
    assert list_templates.main([]) == 2
    assert "usage" in capsys.readouterr().err


def test_rubric_path_resolves_and_a_bare_name_stays_a_name(tmp_path):
    (tmp_path / "template-a.md").write_text(template("a", extra="rubric: rubric-a.md\n"))
    (tmp_path / "template-b.md").write_text(template("b", extra="rubric: rubric-planning\n"))
    found = {t["id"]: t["rubric"] for t in list_templates.scan([str(tmp_path)])["templates"]}
    assert found == {"a": str(tmp_path / "rubric-a.md"), "b": "rubric-planning"}


def test_agents_come_back_as_a_list(tmp_path):
    (tmp_path / "t.md").write_text(template("a", extra="agents: [bmad-agent-pm, 'bmad-agent-analyst']\n"))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["agents"] == ["bmad-agent-pm", "bmad-agent-analyst"]


def test_agent_keeps_templates_naming_it_and_its_own_unnamed_ones(tmp_path, capsys):
    own, shared = tmp_path / "bmad-agent-analyst" / "assets", tmp_path / "shared"
    own.mkdir(parents=True)
    shared.mkdir()
    (own / "a.md").write_text(template("mine"))
    (shared / "b.md").write_text(template("named", extra="agents: [bmad-agent-analyst]\n"))
    (shared / "c.md").write_text(template("anyone"))
    (shared / "d.md").write_text(template("other", extra="agents: [bmad-agent-pm]\n"))
    assert list_templates.main([str(own), str(shared), "--agent", "bmad-agent-analyst"]) == 0
    assert [t["id"] for t in json.loads(capsys.readouterr().out)["templates"]] == ["mine", "named"]


def test_a_replacement_keeps_the_agent_of_the_template_it_hides(tmp_path, capsys):
    custom, own = tmp_path / "custom", tmp_path / "bmad-agent-analyst" / "assets"
    custom.mkdir()
    own.mkdir(parents=True)
    (custom / "brief.md").write_text(template("brief", "Ours."))
    (own / "template-brief.md").write_text(template("brief", "Shipped."))
    (own / "template-prfaq.md").write_text(template("prfaq"))
    assert list_templates.main([str(custom), str(own), "--agent", "bmad-agent-analyst"]) == 0
    found = json.loads(capsys.readouterr().out)["templates"]
    assert [(t["id"], t["description"]) for t in found] == [("brief", "Ours."), ("prfaq", "Use it.")]


def test_a_replacement_naming_other_agents_is_not_kept(tmp_path, capsys):
    custom, own = tmp_path / "custom", tmp_path / "bmad-agent-analyst" / "assets"
    custom.mkdir()
    own.mkdir(parents=True)
    (custom / "brief.md").write_text(template("brief", extra="agents: [bmad-agent-pm]\n"))
    (own / "template-brief.md").write_text(template("brief"))
    assert list_templates.main([str(custom), str(own), "--agent", "bmad-agent-analyst"]) == 0
    assert json.loads(capsys.readouterr().out)["templates"] == []


ORDERED = """---
template: t
description: "Use it."
facilitation_order: [problem, what-makes-it-different, vision, summary]
---

# {title}

## Table of Contents

## Summary
<!-- The whole thing. -->

## Problem

## What makes it different?

## Vision
<!-- optional. Where it goes. -->
"""


def test_facilitation_order_comes_back_as_a_list_with_no_problems(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == ["problem", "what-makes-it-different", "vision", "summary"]
    assert found["order_problems"] == []


def test_order_problems_name_unknown_repeated_and_unlisted_sections(tmp_path):
    broken = ORDERED.replace("[problem, what-makes-it-different, vision, summary]", "[problem, problem, scope, vision]")
    (tmp_path / "t.md").write_text(broken)
    problems = list_templates.scan([str(tmp_path)])["templates"][0]["order_problems"]
    assert problems == [
        "`problem` is listed twice",
        "`scope` names no heading",
        "heading `summary` is not listed",
        "heading `what-makes-it-different` is not listed",
    ]


def test_a_built_section_taken_up_before_a_worked_one_is_an_order_problem(tmp_path):
    text = (
        '---\ntemplate: t\ndescription: "Use it."\nfacilitation_order: [glossary, problem, summary]\n---\n\n# {title}\n\n'
        "## Summary\n<!-- built: from the sections below. -->\n\n## Problem\n<!-- What hurts. -->\n\n"
        "## Glossary\n<!-- Built: from the terms the sections use. -->\n"
    )
    (tmp_path / "t.md").write_text(text)
    problems = list_templates.scan([str(tmp_path)])["templates"][0]["order_problems"]
    assert problems == ["`glossary` is built from the other sections but is taken up before `problem`"]


def test_built_sections_last_in_the_order_are_no_problem(tmp_path):
    text = (
        '---\ntemplate: t\ndescription: "Use it."\nfacilitation_order: [problem, glossary, summary]\n---\n\n# {title}\n\n'
        "## Summary\n<!-- built: from the sections below. -->\n\n## Problem\n<!-- What hurts. -->\n\n"
        "## Glossary\n<!-- built: from the terms the sections use. -->\n"
    )
    (tmp_path / "t.md").write_text(text)
    assert list_templates.scan([str(tmp_path)])["templates"][0]["order_problems"] == []


def test_a_section_an_extension_appends_after_a_built_one_is_no_order_problem(tmp_path):
    text = (
        '---\ntemplate: t\ndescription: "Use it."\nfacilitation_order: [problem, summary]\n---\n\n# {title}\n\n'
        "## Summary\n<!-- built: from the other sections. -->\n\n## Problem\n<!-- What hurts. -->\n"
    )
    (tmp_path / "t.md").write_text(text)
    (tmp_path / "e.md").write_text("---\nextends: t\n---\n\n## Sign-off\n<!-- After Problem. -->\n")
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == ["problem", "summary", "sign-off"]
    assert found["order_problems"] == []


def test_a_section_an_extension_adds_joins_the_order_as_required(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text("---\nextends: t\n---\n\n## Security sign-off\n<!-- After Problem. -->\n")
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == [
        "problem",
        "what-makes-it-different",
        "vision",
        "summary",
        "security-sign-off",
    ]
    assert found["order_problems"] == []


def test_an_optional_section_an_extension_adds_joins_the_order_by_its_id(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\n---\n\n## Quote\n<!-- optional. First. -->\n\n## Risks\n<!-- include when: a launch. -->\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"][-2:] == ["quote", "risks"]


def test_a_question_mark_left_on_an_id_is_an_order_problem(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED.replace("vision, summary]", "'vision?', summary]"))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["order_problems"] == [
        "`vision?`: drop the `?`; a section's comment says whether it is required"
    ]


def test_an_extension_heading_the_template_has_is_not_added_twice(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text("---\nextends: t\n---\n\n## Problem\n<!-- Cite the incident log. -->\n")
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == ["problem", "what-makes-it-different", "vision", "summary"]


def test_sections_of_a_later_extension_join_an_earlier_extensions_order(tmp_path):
    local, shared = tmp_path / "local", tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    (shared / "t.md").write_text(ORDERED)
    (local / "a.md").write_text(
        "---\nextends: t\nfacilitation_order: [summary, problem, what-makes-it-different, vision, sign-off]\n---\n\n## Sign-off\n"
    )
    (shared / "b.md").write_text("---\nextends: t\n---\n\n## Budget owner\n")
    found = list_templates.scan([str(local), str(shared)])["templates"][0]
    assert found["facilitation_order"][-2:] == ["sign-off", "budget-owner"]
    assert found["order_problems"] == []


def test_an_extension_sets_the_layout_and_whether_it_renders(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="layout: slides\n"))
    (tmp_path / "e.md").write_text(extension("t", "layout: page.html\nview: always\n"))
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["layout"] == str(tmp_path / "page.html")
    assert found["view"] == "always"


def test_mode_and_order_come_through_and_are_empty_when_unset(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="mode: freeform\norder: fixed\n"))
    (tmp_path / "u.md").write_text(template("u"))
    found = {t["id"]: t for t in list_templates.scan([str(tmp_path)])["templates"]}
    assert (found["t"]["mode"], found["t"]["order"]) == ("freeform", "fixed")
    assert (found["u"]["mode"], found["u"]["order"]) == ("", "")


def test_an_extension_sets_order(tmp_path):
    (tmp_path / "t.md").write_text(template("t"))
    (tmp_path / "e.md").write_text(extension("t", "order: fixed\n"))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["order"] == "fixed"


def test_an_extension_clears_order_with_an_empty_value_and_the_merge_says_so(tmp_path, capsys):
    lib, custom = tmp_path / "lib", tmp_path / "custom"
    lib.mkdir()
    custom.mkdir()
    (lib / "t.md").write_text(template("t", extra="order: fixed\n"))
    (custom / "e.md").write_text(extension("t", 'order: ""\n'))
    list_templates.main([str(custom), str(lib), "--template", "t", "--merge", str(tmp_path / "m.md")])
    assert json.loads(capsys.readouterr().out)["templates"][0]["order"] == ""
    assert list_templates.read_fields((tmp_path / "m.md").read_text())["order"] == ""


def test_an_extension_without_order_keeps_the_templates(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="order: fixed\n"))
    (tmp_path / "e.md").write_text(extension("t", "view: never\n"))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["order"] == "fixed"


def facilitate_skill(tmp_path, mode: str = "") -> Path:
    skill = tmp_path / "skills" / "bmad-facilitate"
    (skill / "assets").mkdir(parents=True)
    (skill / "customize.toml").write_text(
        f'[workflow]\nmode = "{mode}"\ntemplate_libraries = ["{{project-root}}/_bmad/custom/facilitate-templates", "{{skill-root}}/assets"]\n'
    )
    return skill


def listed_mode(tmp_path, capsys, front: str = "", team: str | None = None, user: str | None = None, extend: str = ""):
    skill = facilitate_skill(tmp_path)
    (skill / "assets" / "t.md").write_text(template("t", extra=front))
    custom = tmp_path / "_bmad" / "custom"
    (custom / "facilitate-templates").mkdir(parents=True)
    if extend:
        (custom / "facilitate-templates" / "e.md").write_text(extension("t", extend))
    for name, value in (("bmad-facilitate.toml", team), ("bmad-facilitate.user.toml", user)):
        if value is not None:
            (custom / name).write_text(f'[workflow]\nmode = "{value}"\n')
    merge = tmp_path / "m.md"
    list_templates.main(
        ["--libraries-of", str(skill), "--project-root", str(tmp_path), "--template", "t", "--merge", str(merge)]
    )
    found = json.loads(capsys.readouterr().out)["templates"][0]
    assert list_templates.read_fields(merge.read_text())["mode"] == found["mode"]
    return found


def test_with_nothing_set_a_walk_is_freeform(tmp_path, capsys):
    assert listed_mode(tmp_path, capsys)["mode"] == "freeform"


def test_a_template_sets_its_own_mode(tmp_path, capsys):
    assert listed_mode(tmp_path, capsys, front="mode: step-by-step\n")["mode"] == "step-by-step"


def test_an_extension_changes_one_templates_mode(tmp_path, capsys):
    assert listed_mode(tmp_path, capsys, extend="mode: fast\n")["mode"] == "fast"


def test_the_teams_mode_beats_the_templates(tmp_path, capsys):
    assert listed_mode(tmp_path, capsys, front="mode: freeform\n", team="fast")["mode"] == "fast"


def test_the_users_mode_beats_the_teams(tmp_path, capsys):
    assert listed_mode(tmp_path, capsys, team="fast", user="freeform")["mode"] == "freeform"


def test_a_fixed_order_turns_freeform_into_step_by_step_but_keeps_fast(tmp_path, capsys):
    assert listed_mode(tmp_path / "a", capsys, front="order: fixed\n")["mode"] == "step-by-step"
    assert listed_mode(tmp_path, capsys, front="order: fixed\n", team="freeform")["mode"] == "step-by-step"
    assert listed_mode(tmp_path / "b", capsys, front="order: fixed\n", team="fast")["mode"] == "fast"


def listed_view(tmp_path, capsys, front: str = "", team: str = "") -> dict:
    skill = facilitate_skill(tmp_path)
    (skill / "assets" / "t.md").write_text(template("t", extra=front))
    custom = tmp_path / "_bmad" / "custom"
    custom.mkdir(parents=True)
    if team:
        (custom / "bmad-facilitate.toml").write_text(f"[workflow]\n{team}\n")
    list_templates.main(["--libraries-of", str(skill), "--project-root", str(tmp_path), "--template", "t"])
    return json.loads(capsys.readouterr().out)["templates"][0]


def test_with_nothing_set_the_view_is_offered(tmp_path, capsys):
    assert listed_view(tmp_path, capsys)["view"] == "offer"


def test_the_templates_view_is_kept_until_the_team_sets_one(tmp_path, capsys):
    assert listed_view(tmp_path, capsys, front="view: always\n")["view"] == "always"
    assert listed_view(tmp_path / "b", capsys, front="view: always\n", team='view = "never"')["view"] == "never"


def test_the_teams_style_beats_the_templates(tmp_path, capsys):
    found = listed_view(tmp_path, capsys, front="style: own.css\n")
    assert found["style"] == str(tmp_path / "skills" / "bmad-facilitate" / "assets" / "own.css")
    assert (
        listed_view(tmp_path / "b", capsys, front="style: own.css\n", team='style = "brand.css"')["style"]
        == "brand.css"
    )


def test_an_extensions_bad_value_is_named_and_the_templates_kept(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="mode: fast\norder: fixed\n"))
    (tmp_path / "e.md").write_text(extension("t", "mode: quick\norder: true\n"))
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert (found["mode"], found["order"]) == ("fast", "fixed")
    assert found["order_problems"] == [
        f"`mode` in {tmp_path / 'e.md'} is `quick`, not one of freeform, step-by-step, fast, so it is ignored",
        f"`order` in {tmp_path / 'e.md'} is `true`, not one of fixed, so it is ignored",
    ]


def test_an_order_other_than_fixed_is_named_and_cleared(tmp_path, capsys):
    found = listed_view(tmp_path, capsys, front="order: true\n")
    assert found["order"] == ""
    assert found["order_problems"] == ["`order` is `true`, not `fixed`, so it is ignored"]


def test_an_unknown_mode_is_named_and_skipped(tmp_path, capsys):
    found = listed_mode(tmp_path, capsys, front="mode: freeform\n", team="quick")
    assert found["mode"] == "freeform"
    assert found["order_problems"] == [
        "`mode` in the customization is `quick`, not one of freeform, step-by-step, fast, so it is ignored"
    ]


def test_a_bare_layout_name_stays_a_name(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="layout: slides\n"))
    assert list_templates.scan([str(tmp_path)])["templates"][0]["layout"] == "slides"


def test_a_template_section_an_extension_order_leaves_out_is_removed(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\nfacilitation_order: [problem, security-sign-off, summary]\n---\n\n## Security sign-off\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == ["problem", "security-sign-off", "summary"]
    assert found["removed"] == ["what-makes-it-different", "vision"]
    assert found["order_problems"] == []


def test_an_extension_order_must_list_the_extensions_own_sections(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\nfacilitation_order: [problem, what-makes-it-different, vision, summary]\n---\n\n## Security sign-off\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["order_problems"] == ["heading `security-sign-off` is not listed"]
    assert found["removed"] == []


def test_brief_keeps_only_what_choosing_needs(tmp_path, capsys):
    (tmp_path / "t.md").write_text(template("a", extra="rubric: r.md\nfacilitation_order: [x]\n"))
    list_templates.main([str(tmp_path), "--brief"])
    found = json.loads(capsys.readouterr().out)["templates"]
    assert found == [
        {"id": "a", "label": "A", "description": "Use it.", "not_for": "", "category": "", "agents": [], "output": ""}
    ]


def test_brief_names_who_offers_a_template(tmp_path, capsys):
    custom, shipped = tmp_path / "custom", tmp_path / "shipped"
    custom.mkdir()
    shipped.mkdir()
    (custom / "brief.md").write_text(template("brief", "Ours."))
    (shipped / "brief.md").write_text(template("brief", extra="agents: [bmad-agent-analyst]\n"))
    (shipped / "charter.md").write_text(template("charter", extra="agents: [bmad-agent-analyst, bmad-agent-pm]\n"))
    list_templates.main([str(custom), str(shipped), "--brief"])
    found = {t["id"]: t for t in json.loads(capsys.readouterr().out)["templates"]}
    assert found["brief"]["description"] == "Ours."
    assert found["brief"]["agents"] == ["bmad-agent-analyst"], "a replacement with no list keeps the owner"
    assert found["charter"]["agents"] == ["bmad-agent-analyst", "bmad-agent-pm"]


def test_brief_names_the_skill_whose_folder_holds_a_template_that_names_no_one(tmp_path, capsys):
    custom, agent, module = (
        tmp_path / "custom",
        tmp_path / "acme-agent" / "assets",
        tmp_path / "bmod-acme" / "doc-templates",
    )
    for folder in (custom, agent, module):
        folder.mkdir(parents=True)
    for skill in (agent.parent, module.parent):
        (skill / "SKILL.md").write_text("---\nname: x\n---\n")
    (agent / "plan.md").write_text(template("plan"))
    (agent / "memo.md").write_text(template("memo", "Shipped."))
    (custom / "memo.md").write_text(template("memo", "Ours."))
    (module / "record.md").write_text(template("record"))
    list_templates.main([str(custom), str(agent), str(module), "--brief"])
    found = {t["id"]: t for t in json.loads(capsys.readouterr().out)["templates"]}
    assert found["plan"]["agents"] == ["acme-agent"]
    assert (found["memo"]["description"], found["memo"]["agents"]) == ("Ours.", ["acme-agent"])
    assert found["record"]["agents"] == [], "a module record's folder holds for no one"


def test_template_keeps_one_and_an_unknown_id_exits_1(tmp_path, capsys):
    (tmp_path / "a.md").write_text(template("a"))
    (tmp_path / "b.md").write_text(template("b"))
    assert list_templates.main([str(tmp_path), "--template", "b"]) == 0
    assert ids(json.loads(capsys.readouterr().out)) == ["b"]
    assert list_templates.main([str(tmp_path), "--template", "c"]) == 1
    assert "no template" in json.loads(capsys.readouterr().out)["error"]


def test_merge_writes_one_file_with_the_customizations_first(tmp_path, capsys):
    lib, custom, run = tmp_path / "lib", tmp_path / "custom", tmp_path / "run"
    lib.mkdir()
    custom.mkdir()
    (lib / "t.md").write_text(ORDERED.replace("description:", "rubric: r.md\ndescription:"))
    (custom / "e.md").write_text(
        "---\nextends: t\nview: always\nfacilitation_order: [codename, problem, summary]\n---\n\n"
        "<!-- inputs: Ask for a codename first. -->\n\n## Codename\n<!-- First. -->\n"
    )
    list_templates.main([str(custom), str(lib), "--template", "t", "--merge", str(run / ".template.md")])
    result = json.loads(capsys.readouterr().out)
    text = (run / ".template.md").read_text()
    assert result["merged"] == str(run / ".template.md")
    assert "_text" not in result["templates"][0]
    front = list_templates.read_fields(text)
    assert front["view"] == "always"
    assert front["facilitation_order"] == ["codename", "problem", "summary"]
    assert front["rubric"] == (lib / "r.md").resolve().as_posix()
    assert "extends" not in front
    assert text.startswith("---\ntemplate: t\nrubric: "), "a changed value stays where it was"
    assert '\ndescription: "Use it."\n' in text, "untouched lines keep their quoting"
    assert (
        text.index("Ask for a codename first.")
        < text.index(f"The template, from {lib / 't.md'}")
        < text.index("## Problem")
    )
    assert "## Vision" not in text and "## What makes it different?" not in text
    assert "## Summary" in text


def test_merge_keeps_a_heading_inside_a_fence_and_the_title(tmp_path):
    text = "# {title}\n\n## Keep\n\n```\n## Drop\n```\n\n## Drop\nGone.\n\n## After\n"
    assert list_templates.drop_sections(text, ["drop"]) == "# {title}\n\n## Keep\n\n```\n## Drop\n```\n\n## After\n"


def test_a_heading_inside_a_code_fence_is_not_a_section():
    text = "```\n## Not a section\n```\n\n## Problem\n"
    assert list_templates.section_ids(text) == ["problem"]


def test_a_shorter_fence_inside_a_longer_one_does_not_close_it():
    text = "````\n```\n## Inside\n```\n## Still inside\n````\n## Problem\n"
    assert list_templates.section_ids(text) == ["problem"]


def test_an_order_written_as_a_block_list_is_read(tmp_path):
    (tmp_path / "t.md").write_text(
        "---\ntemplate: t\ndescription: x\nfacilitation_order:\n  - problem\n---\n\n## Problem\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert (found["facilitation_order"], found["order_problems"]) == (["problem"], [])


def test_an_order_that_is_not_a_list_is_reported(tmp_path):
    (tmp_path / "t.md").write_text("---\ntemplate: t\ndescription: x\nfacilitation_order: problem\n---\n\n## Problem\n")
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == []
    assert found["order_problems"] == ["`facilitation_order` must be a list of section ids, such as `[problem, scope]`"]


def test_project_root_fills_the_placeholder_in_each_source(tmp_path, capsys):
    folder = tmp_path / "_bmad" / "custom" / "facilitate-templates"
    folder.mkdir(parents=True)
    (folder / "t.md").write_text(template("mine"))
    list_templates.main(["{project-root}/_bmad/custom/facilitate-templates", "--project-root", str(tmp_path)])
    result = json.loads(capsys.readouterr().out)
    assert ids(result) == ["mine"]
    assert result["missing"] == []


def test_merge_works_for_a_template_with_no_extensions(tmp_path, capsys):
    (tmp_path / "t.md").write_text(ORDERED)
    assert (
        list_templates.main([str(tmp_path), "--template", "t", "--merge", str(tmp_path / "run" / ".template.md")]) == 0
    )
    text = (tmp_path / "run" / ".template.md").read_text()
    assert "Customization from" not in text and "## Problem" in text


def test_libraries_of_reads_a_skills_template_libraries_and_its_overrides(tmp_path, capsys):
    skill = tmp_path / "skills" / "bmad-facilitate"
    skill.mkdir(parents=True)
    (skill / "customize.toml").write_text(
        '[workflow]\ntemplate_libraries = ["{project-root}/_bmad/custom/facilitate-templates", "{skill-root}/assets"]\n'
    )
    (skill / "assets").mkdir()
    (skill / "assets" / "t.md").write_text(template("shipped"))
    custom = tmp_path / "_bmad" / "custom" / "facilitate-templates"
    custom.mkdir(parents=True)
    (custom / "e.md").write_text(extension("shipped"))
    list_templates.main(["--libraries-of", str(skill), "--project-root", str(tmp_path)])
    found = json.loads(capsys.readouterr().out)["templates"]
    assert ids({"templates": found}) == ["shipped"]
    assert found[0]["extensions"] == [str(custom / "e.md")]


def test_an_extension_order_that_is_not_a_list_is_reported_beside_a_good_one(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text("---\nextends: t\nfacilitation_order: problem\n---\n\n## Extra\n")
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"][:4] == ["problem", "what-makes-it-different", "vision", "summary"]
    assert found["order_problems"] == [
        f"`facilitation_order` in {tmp_path / 'e.md'} is ignored: it must be a list of section ids, such as `[problem, scope]`"
    ]


def test_sources_may_sit_on_both_sides_of_an_option(tmp_path, capsys):
    first, second = tmp_path / "first", tmp_path / "second"
    first.mkdir()
    second.mkdir()
    (first / "a.md").write_text(template("alpha"))
    (second / "b.md").write_text(template("beta"))
    list_templates.main([str(first), "--project-root", str(tmp_path), str(second), "--brief"])
    assert ids(json.loads(capsys.readouterr().out)) == ["alpha", "beta"]


def test_companions_forbid_id_prefixes_and_lint_defaults(tmp_path):
    (tmp_path / "t.md").write_text(template("a"))
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["companions"] == []
    assert found["forbid_id_prefixes"] == []
    assert found["lint"] == ""


def test_companions_forbid_id_prefixes_and_relative_lint_resolve_and_merge(tmp_path, capsys):
    lib, run = tmp_path / "lib", tmp_path / "run"
    lib.mkdir()
    (lib / "t.md").write_text(
        template(
            "a",
            extra="companions: [DESIGN.md, EXPERIENCE.md]\nforbid_id_prefixes: [FR, E01-TASK]\nlint: lint_a.py\n",
        )
    )
    list_templates.main([str(lib), "--template", "a", "--merge", str(run / "template.md")])
    found = json.loads(capsys.readouterr().out)["templates"][0]
    assert found["companions"] == ["DESIGN.md", "EXPERIENCE.md"]
    assert found["forbid_id_prefixes"] == ["FR", "E01-TASK"]
    assert found["lint"] == str(lib / "lint_a.py")
    merged_front = list_templates.read_fields((run / "template.md").read_text())
    assert merged_front["companions"] == ["DESIGN.md", "EXPERIENCE.md"]
    assert merged_front["forbid_id_prefixes"] == ["FR", "E01-TASK"]
    assert merged_front["lint"] == (lib / "lint_a.py").resolve().as_posix()


def test_lint_command_string_stays_verbatim_in_scan_and_merge(tmp_path, capsys):
    lib, run = tmp_path / "lib", tmp_path / "run"
    lib.mkdir()
    for cmd in ('uv run "{project-root}/scripts/lint.py" "{doc}"', "uv run scripts/lint.py"):
        (lib / "t.md").write_text(template("a", extra=f"lint: {json.dumps(cmd)}\n"))
        list_templates.main([str(lib), "--template", "a", "--merge", str(run / "template.md")])
        found = json.loads(capsys.readouterr().out)["templates"][0]
        assert found["lint"] == cmd
        merged_meta = list_templates.read_fields((run / "template.md").read_text())
        assert merged_meta["lint"] == cmd


def test_spaced_lint_script_and_spaced_relative_library_resolve_and_merge(tmp_path, monkeypatch, capsys):
    lib = tmp_path / "my templates"
    checks = lib / "checks"
    checks.mkdir(parents=True)
    script_spaced = checks / "check ids.py"
    script_spaced.write_text("# lint\n")
    (lib / "a.md").write_text(template("a", extra='lint: "checks/check ids.py"\n'))
    (lib / "b.md").write_text(template("b", extra="lint: lint_b.py\n"))

    run = tmp_path / "run"
    monkeypatch.chdir(tmp_path)

    list_templates.main(["my templates", "--template", "a", "--merge", str(run / "a.md")])
    found_a = json.loads(capsys.readouterr().out)["templates"][0]
    assert found_a["lint"] == str(Path("my templates") / "checks" / "check ids.py")
    assert list_templates.read_fields((run / "a.md").read_text())["lint"] == script_spaced.resolve().as_posix()

    list_templates.main(["my templates", "--template", "b", "--merge", str(run / "b.md")])
    found_b = json.loads(capsys.readouterr().out)["templates"][0]
    assert found_b["lint"] == str(Path("my templates") / "lint_b.py")
    assert list_templates.read_fields((run / "b.md").read_text())["lint"] == (lib / "lint_b.py").resolve().as_posix()


def test_extension_can_override_preserve_or_clear_companions_prefixes_and_lint(tmp_path, capsys):
    lib, custom, run = tmp_path / "lib", tmp_path / "custom", tmp_path / "run"
    lib.mkdir()
    custom.mkdir()
    (lib / "t.md").write_text(
        template(
            "a",
            extra="companions: [A.md]\nforbid_id_prefixes: [FR]\nlint: lint_a.py\n",
        )
    )
    # Omitting those keys in extension preserves base values.
    (custom / "e.md").write_text(extension("a", "view: never\n"))
    preserved = list_templates.scan([str(custom), str(lib)])["templates"][0]
    assert preserved["companions"] == ["A.md"]
    assert preserved["forbid_id_prefixes"] == ["FR"]
    assert preserved["lint"] == str(lib / "lint_a.py")

    # Explicit override replaces values.
    (custom / "e.md").write_text(
        extension("a", 'companions: ["{id}-{slug}-notice.md"]\nforbid_id_prefixes: [REQ]\nlint: ext_lint.py\n')
    )
    overridden = list_templates.scan([str(custom), str(lib)])["templates"][0]
    assert overridden["companions"] == ["{id}-{slug}-notice.md"]
    assert overridden["forbid_id_prefixes"] == ["REQ"]
    assert overridden["lint"] == str(custom / "ext_lint.py")

    # Explicit empty values clear base values and propagate into merged frontmatter.
    (custom / "e.md").write_text(extension("a", 'companions: []\nforbid_id_prefixes: []\nlint: ""\n'))
    list_templates.main([str(custom), str(lib), "--template", "a", "--merge", str(run / "template.md")])
    cleared = json.loads(capsys.readouterr().out)["templates"][0]
    assert cleared["companions"] == []
    assert cleared["forbid_id_prefixes"] == []
    assert cleared["lint"] == ""
    merged_front = list_templates.read_fields((run / "template.md").read_text())
    assert merged_front["companions"] == []
    assert merged_front["forbid_id_prefixes"] == []
    assert merged_front["lint"] == ""


def test_brief_omits_new_fields_and_rubric_general_stays_bare(tmp_path, capsys):
    (tmp_path / "a.md").write_text(
        template(
            "a",
            extra="companions: [A.md]\nforbid_id_prefixes: [FR]\nlint: lint.py\nrubric: rubric-general\nguidance: guidance-method.md\n",
        )
    )
    full = list_templates.scan([str(tmp_path)])["templates"][0]
    assert full["rubric"] == "rubric-general"
    assert full["guidance"] == str(tmp_path / "guidance-method.md")
    list_templates.main([str(tmp_path), "--brief"])
    brief = json.loads(capsys.readouterr().out)["templates"][0]
    assert set(brief) == {"id", "label", "description", "not_for", "category", "agents", "output"}


def test_label_defaults_with_acronyms_and_explicit_override_never_leaks_on_merge(tmp_path, capsys):
    assert list_templates.format_label("ux-audit") == "UX Audit"
    assert list_templates.format_label("api-design") == "API Design"
    assert list_templates.format_label("brand-identity") == "Brand Identity"
    assert list_templates.format_label("team-rfp") == "Team RFP"

    lib, custom, run = tmp_path / "lib", tmp_path / "custom", tmp_path / "run"
    lib.mkdir()
    custom.mkdir()
    (lib / "a.md").write_text(ORDERED)
    (lib / "b.md").write_text(template("ux-audit", extra='label: "Custom UI Audit"\n'))
    (custom / "ext.md").write_text(extension("t", 'label: "Overridden Label"\n'))

    plain = list_templates.scan([str(lib)])["templates"]
    by_id = {item["id"]: item for item in plain}
    assert by_id["t"]["label"] == "T"
    assert by_id["ux-audit"]["label"] == "Custom UI Audit"

    # Unmodified merge keeps no synthetic `label:` in frontmatter; extension override writes it.
    list_templates.main([str(lib), "--template", "t", "--merge", str(run / "plain.md")])
    capsys.readouterr()
    assert "label" not in list_templates.read_fields((run / "plain.md").read_text())

    list_templates.main([str(custom), str(lib), "--template", "t", "--merge", str(run / "ext.md")])
    capsys.readouterr()
    assert list_templates.read_fields((run / "ext.md").read_text())["label"] == "Overridden Label"
