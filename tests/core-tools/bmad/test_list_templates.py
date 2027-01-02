# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest>=8.0", "pyyaml>=6.0.2,<7", "markdown-it-py>=3,<5"]
# ///
"""Tests for list_templates.py. Run: uv run --with pytest pytest tests/core-tools/bmad/test_list_templates.py

What counts as a template, search order across libraries, what each kind of source yields, and
how an unreadable source is reported.
"""

import importlib.util
import json
import os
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
    assert found["guidance"] == (tmp_path / "guidance-a.md").as_posix()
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
    module(tmp_path, "bmod-y", ("t.md", template("note")), record='[bmod]\ncode = "y"\n', folder="ingest-templates")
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


def test_extensions_apply_in_reverse_priority_and_the_first_library_wins(tmp_path):
    local, shared = tmp_path / "local", tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    (local / "x.md").write_text(extension("a", "override: [output]\noutput: docs/ours/{slug}\n"))
    (shared / "x.md").write_text(extension("a", "override: [rubric]\noutput: docs/theirs/{slug}\nrubric: r.md\n"))
    (shared / "t.md").write_text(template("a", extra="rubric: base.md\n"))
    found = list_templates.scan([str(local), str(shared)])["templates"][0]
    assert found["extensions"] == [str(shared / "x.md"), str(local / "x.md")]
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
        "---\nextends: t\noverride: [facilitation_order]\nfacilitation_order: [summary, problem, what-makes-it-different, vision, sign-off]\n---\n\n## Sign-off\n"
    )
    (shared / "b.md").write_text("---\nextends: t\n---\n\n## Budget owner\n")
    found = list_templates.scan([str(local), str(shared)])["templates"][0]
    assert found["facilitation_order"][-2:] == ["sign-off", "budget-owner"]
    assert found["order_problems"] == []


def test_an_extension_sets_the_layout_and_whether_it_renders(tmp_path):
    (tmp_path / "t.md").write_text(template("t", extra="layout: slides\n"))
    (tmp_path / "e.md").write_text(extension("t", "override: [layout]\nlayout: page.html\nview: always\n"))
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
    (custom / "e.md").write_text(extension("t", 'override: [order]\norder: ""\n'))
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


@pytest.mark.parametrize(
    "exact,declared,team,personal,override,expected",
    [
        (False, "always", False, None, "always", "never"),
        (True, "offer", True, False, "", "never"),
        (True, "always", False, True, "offer", "offer"),
        (False, "", False, True, "", "offer"),
    ],
)
def test_view_at_selection_and_after_browsing(tmp_path, capsys, exact, declared, team, personal, override, expected):
    skill = facilitate_skill(tmp_path)
    (skill / "SKILL.md").write_text("# Facilitate")
    source = skill / "assets" / "t.md"
    original = template("t", extra=f"view: {declared}\n" if declared else "")
    source.write_text(original)
    custom = tmp_path / "_bmad/custom"
    custom.mkdir(parents=True)
    for filename, setting in [("config.toml", team), ("config.user.toml", personal)]:
        if setting is not None:
            (custom / filename).write_text(f"[core]\nprojections = {str(setting).lower()}\n")
    if override:
        (custom / "bmad-facilitate.toml").write_text(f'[workflow]\nview = "{override}"\n')
    base = ["--project-root", tmp_path, "--root", skill.parent]
    selected = ["--exact", source] if exact else ["--template", "t"]
    direct = query(capsys, *base, "--activate", skill, *selected, "--resolve")
    browse = query(capsys, *base, "--activate", skill, "--brief")
    assert "t" in ids(browse)
    assert browse["config"]["core.projections"] is (team if personal is None else personal)
    followup = query(capsys, *base, *selected, "--resolve")
    assert not {"activation", "config", "workflow"}.intersection(followup)
    for result in (direct, followup):
        assert result["templates"][0]["view"] == expected
        assert f"view: {expected}" in result["resolved"]["markdown"]
    preview = tmp_path / "preview.md"
    query(capsys, *base, *selected, "--merge", preview)
    assert preview.read_text() == direct["resolved"]["markdown"]
    assert source.read_text() == original


@pytest.mark.parametrize("guidance", ["missing.md", "../outside.md"])
def test_failed_resolution_omits_private_activation(tmp_path, capsys, guidance):
    skill = facilitate_skill(tmp_path)
    source = skill / "assets" / "t.md"
    source.write_text(template("t", extra=f"guidance: {guidance}\n"))
    (skill / "outside.md").write_text("External guidance.")
    custom = tmp_path / "_bmad/custom"
    custom.mkdir(parents=True)
    (custom / "config.user.toml").write_text('[core]\nworking_preferences = "Private sentinel"\n')
    args = ["--project-root", tmp_path, "--activate", skill, "--exact", source, "--resolve"]
    error = query(capsys, *args, status=1)
    assert "guidance" in error["error"] and "Private sentinel" not in str(error)
    assert not {"activation", "config", "workflow"}.intersection(error)
    source.write_text(template("t"))
    assert query(capsys, *args)["activation"]["working_preferences"] == "Private sentinel"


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


@pytest.mark.parametrize("field", ["mode: quick", "order: true"])
def test_an_invalid_patch_is_reported_at_its_origin(tmp_path, field):
    (tmp_path / "t.md").write_text(template("t", extra="mode: fast\norder: fixed\n"))
    (tmp_path / "e.md").write_text(extension("t", field + "\n"))
    result = list_templates.scan([str(tmp_path)])
    assert not result["templates"]
    assert "e.md" in result["unreachable"][0]["reason"] and field.split(":")[0] in result["unreachable"][0]["reason"]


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


def test_a_partial_reorder_keeps_every_section_and_reports_the_omissions(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\noverride: [facilitation_order]\nfacilitation_order: [problem, security-sign-off, summary]\n---\n\n## Security sign-off\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["facilitation_order"] == ["problem", "security-sign-off", "summary"]
    text = list_templates.merged(found)
    assert "## Vision" in text and "## What makes it different?" in text
    assert set(found["order_problems"]) == {
        "heading `vision` is not listed",
        "heading `what-makes-it-different` is not listed",
    }


def test_an_extension_order_must_list_the_extensions_own_sections(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\noverride: [facilitation_order]\nfacilitation_order: [problem, what-makes-it-different, vision, summary]\n---\n\n## Security sign-off\n"
    )
    found = list_templates.scan([str(tmp_path)])["templates"][0]
    assert found["order_problems"] == ["heading `security-sign-off` is not listed"]
    assert "## Security sign-off" in list_templates.merged(found)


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


def test_merge_materializes_the_effective_order_and_all_sections(tmp_path, capsys):
    lib, custom, run = tmp_path / "lib", tmp_path / "custom", tmp_path / "run"
    lib.mkdir()
    custom.mkdir()
    (lib / "t.md").write_text(ORDERED.replace("description:", "rubric: r.md\ndescription:"))
    (custom / "e.md").write_text(
        "---\nextends: t\noverride: [facilitation_order]\nview: always\nfacilitation_order: [codename, problem, what-makes-it-different, vision, summary]\n---\n\n"
        "<!-- inputs: Ask for a codename first. -->\n\n## Codename\n<!-- First. -->\n"
    )
    list_templates.main([str(custom), str(lib), "--template", "t", "--merge", str(run / ".template.md")])
    result = json.loads(capsys.readouterr().out)
    text = (run / ".template.md").read_text()
    assert result["merged"] == str(run / ".template.md")
    assert "_text" not in result["templates"][0]
    front = list_templates.read_fields(text)
    assert front["view"] == "always"
    assert front["facilitation_order"] == ["codename", "problem", "what-makes-it-different", "vision", "summary"]
    assert front["rubric"] == (lib / "r.md").resolve().as_posix()
    assert "extends" not in front
    assert front["description"] == "Use it."
    assert front["template"] == "t"
    assert text.index("Ask for a codename first.") < text.index("## Problem")
    assert all("## " + h in text for h in ("Vision", "What makes it different?", "Summary", "Codename"))


def test_merge_ignores_fenced_sections_even_during_explicit_replacement(tmp_path):
    text = template("a") + "## Keep\n\n```\n## Replace\n```\n\n## Replace\nGone.\n\n## After\n"
    (tmp_path / "base.md").write_text(text)
    (tmp_path / "patch.md").write_text("---\nextends: a\noverride: [Replace]\n---\n## Replace\nNew.")
    merged = list_templates.merged(list_templates.scan([str(tmp_path)])["templates"][0])
    assert "```\n## Replace\n```" in merged and "## Replace\n\nNew." in merged
    assert "Gone." not in merged and "# {title}" in merged and "## After" in merged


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


def test_an_extension_order_that_is_not_a_list_reports_the_origin(tmp_path):
    (tmp_path / "t.md").write_text(ORDERED)
    (tmp_path / "e.md").write_text(
        "---\nextends: t\noverride: [facilitation_order]\nfacilitation_order: problem\n---\n"
    )
    result = list_templates.scan([str(tmp_path)])
    assert not result["templates"]
    assert "e.md" in result["unreachable"][0]["reason"]
    assert "facilitation_order" in result["unreachable"][0]["reason"]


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
        extension(
            "a",
            'override: [companions, forbid_id_prefixes, lint]\ncompanions: ["{id}-{slug}-notice.md"]\nforbid_id_prefixes: [REQ]\nlint: ext_lint.py\n',
        )
    )
    overridden = list_templates.scan([str(custom), str(lib)])["templates"][0]
    assert overridden["companions"] == ["{id}-{slug}-notice.md"]
    assert overridden["forbid_id_prefixes"] == ["REQ"]
    assert overridden["lint"] == str(custom / "ext_lint.py")

    # Explicit empty values clear base values and propagate into merged frontmatter.
    (custom / "e.md").write_text(
        extension(
            "a", 'override: [companions, forbid_id_prefixes, lint]\ncompanions: []\nforbid_id_prefixes: []\nlint: ""\n'
        )
    )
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
    assert full["guidance"] == (tmp_path / "guidance-method.md").as_posix()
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


def query(capsys, *args, status=0):
    assert list_templates.main([str(a) for a in args]) == status
    return json.loads(capsys.readouterr().out)


def test_denied_project_listing_leaves_availability_unknown(tmp_path, capsys, monkeypatch):
    library = tmp_path / "_bmad/custom/facilitate-templates"
    library.mkdir(parents=True)
    (library / "visit.md").write_text(template("visit"))
    args = ["--project-root", tmp_path, "--root", tmp_path / "skills"]

    def deny_library(listing):
        def guarded(path):
            if Path(path) == library:
                raise PermissionError("Cannot list project library")
            return listing(path)

        return guarded

    with monkeypatch.context() as denied:
        for name in ("listdir", "scandir"):
            denied.setattr(os, name, deny_library(getattr(os, name)))
        brief = query(capsys, *args, "--brief", status=1)
        assert "blocked" in brief and not brief["templates"]
        assert brief["unreachable"] == [{"source": str(library), "reason": "Cannot list project library"}]
        assert not brief["missing"]
        result = query(capsys, *args, "--template", "visit", "--resolve", status=1)
        assert "no template" not in result["error"] and "resolved" not in result
        assert result["unreachable"] == brief["unreachable"]

        fallback = tmp_path / "other.md"
        fallback.write_text(template("visit", "Another version."))
        out = tmp_path / "combined.md"
        query(capsys, *args, fallback, "--template", "visit", "--merge", out, status=1)
        assert not out.exists()
        assert ids(query(capsys, *args, "--exact", fallback, "--resolve")) == ["visit"]

    assert ids(query(capsys, *args, "--template", "visit", "--resolve")) == ["visit"]


def test_unreadable_project_file_never_uses_another_copy(tmp_path, capsys, monkeypatch):
    project = tmp_path / "_bmad/custom/facilitate-templates"
    project.mkdir(parents=True)
    explicit = project / "requested.md"
    explicit.write_text(template("visit"))
    fallback = tmp_path / "fallback.md"
    fallback.write_text(template("visit"))
    read = Path.read_text

    def deny_requested(path, *args, **kwargs):
        if path == explicit:
            raise PermissionError("Access denied")
        return read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", deny_requested)
    args = ["--project-root", tmp_path, fallback]
    for selector in (["--template", "visit"], ["--exact", explicit, "--with-extensions"]):
        result = query(capsys, *args, *selector, "--resolve", status=1)
        assert "Access denied" in result["unreachable"][0]["reason"]
        assert "no template" not in result["error"] and "resolved" not in result
    assert ids(query(capsys, *args, "--exact", fallback, "--resolve")) == ["visit"]


def test_selected_workshop_is_identical_in_memory_and_on_disk(tmp_path, capsys):
    base = tmp_path / "base"
    custom = tmp_path / "_bmad/custom/facilitate-templates"
    for folder in [base, custom]:
        folder.mkdir(parents=True)
        (folder / "pointers").mkdir()
        (folder / "pointers" / "practice.md").write_text("Hold this exercise until needed.")
    path = base / "talk.md"
    path.write_text(
        "---\ntemplate: talk\ndescription: Discuss it.\ncapture: none\nguidance: rules.md\n---\n"
        "## Facilitation\nFirst [try](pointers/practice.md).\n\n## Output\nOnly on request."
    )
    (base / "rules.md").write_text("Base guidance.")
    (custom / "rules.md").write_text("Support a novice.")
    patch = custom / "patch.md"
    patch.write_text(
        "---\nextends: talk\noverride: [guidance]\nguidance: rules.md\n---\n"
        "## Facilitation\nThen [practice](pointers/practice.md).\n\n## Success\nSomeone learned."
    )
    args = [base, "--project-root", tmp_path]
    before = {file: file.read_bytes() for file in tmp_path.rglob("*") if file.is_file()}
    result = query(capsys, *args, "--template", "talk", "--resolve")
    assert {file: file.read_bytes() for file in tmp_path.rglob("*") if file.is_file()} == before
    selected = result["templates"][0]
    assert selected["capture"] == "none"
    assert selected["origins"]["sections"]["Facilitation"] == [str(path), str(patch)]
    assert selected["origins"]["fields"]["guidance"] == str(patch)
    loaded = result["resolved"]
    assert loaded["guidance"] == [{"file": (custom / "rules.md").as_posix(), "text": "Support a novice."}]
    assert [x["target"] for x in loaded["links"]] == [
        (f / "pointers" / "practice.md").as_posix() for f in (base, custom)
    ]
    assert "Hold this exercise" not in json.dumps(loaded)
    assert loaded["markdown"].count("## Facilitation") == 1
    assert loaded["markdown"].index("First") < loaded["markdown"].index("Then") < loaded["markdown"].index("## Output")
    saved = tmp_path / "materialized.md"
    query(capsys, *args, "--template", "talk", "--merge", saved)
    assert saved.read_text() == loaded["markdown"]
    (custom / "alternate.md").write_text(template("talk", "Replaced.", extra="guidance: rules.md\n"))
    assert query(capsys, *args, "--template", "talk")["templates"][0]["description"] == "Replaced."
    exact = query(capsys, *args, "--exact", path, "--resolve")
    assert exact["pin_root"] == tmp_path.resolve().as_posix()
    assert exact["pin"] == {"template_source": path.relative_to(tmp_path).as_posix(), "template_extensions": []}
    assert "Then" not in exact["resolved"]["markdown"]
    assert exact["resolved"]["guidance"][0]["text"] == "Base guidance."
    applied = query(capsys, *args, "--exact", path, "--with-extensions", "--resolve")
    assert applied["pin"]["template_extensions"] == [patch.relative_to(tmp_path).as_posix()]
    assert "pin" not in result
    assert applied["resolved"] == loaded
    failed = query(capsys, *args, "--exact", base / "missing.md", "--resolve", status=1)
    assert "missing.md" in failed["error"] and "resolved" not in failed


def test_fenced_examples_cannot_set_section_metadata(tmp_path, capsys):
    source = tmp_path / "workshop.md"
    source.write_text(
        template("workshop", extra="facilitation_order: [facilitation, success]\n")
        + "## Facilitation\n```md\n<!-- built: example -->\n```\n<!-- optional -->\n"
        + "## Success\n~~~\n<!-- optional -->\n~~~\n<!-- built: real -->\n"
    )
    query(capsys, "--exact", source, "--resolve")
    assert list_templates.sections(source.read_text()) == [("facilitation", True), ("success", False)]
    assert list_templates.built_ids(source.read_text()) == ["success"]


def test_list_example_cannot_change_capture_or_hide_the_following_section(tmp_path, capsys):
    source = tmp_path / "practice.md"
    example = "- ```markdown\n  ## Output\n  Example only.\n  ```"
    source.write_text(template("practice") + example + "\n\n## Success\nDone.\n")
    result = query(capsys, "--exact", source, "--resolve")
    assert result["templates"][0]["capture"] == "none"
    text = result["resolved"]["markdown"]
    assert example in text
    assert list_templates.section_ids(text) == ["success"]


def test_resume_exact_extensions_ignores_later_additions_and_preserves_order(tmp_path, capsys):
    library = tmp_path / "_bmad/custom/facilitate-templates"
    library.mkdir(parents=True)
    base = tmp_path / "base.md"
    base.write_text(template("session"))
    first, second = library / "a.md", library / "b.md"
    first.write_text(extension("session") + "First")
    second.write_text(extension("session") + "Second")
    args = ["--project-root", tmp_path, "--exact", base, "--resolve"]
    saved = query(capsys, *args, "--with-extensions")
    (library / "later.md").write_text(extension("session") + "Later")
    assert "Later" in query(capsys, *args, "--with-extensions")["resolved"]["markdown"]
    pinned = [*args, "--extension", first, "--extension", second]
    resumed = query(capsys, *pinned)
    assert resumed["pin"] == saved["pin"]
    assert resumed["resolved"] == saved["resolved"]
    second.write_text(extension("other"))
    assert "resolved" not in query(capsys, *pinned, status=1)
    second.unlink()
    assert "resolved" not in query(capsys, *pinned, status=1)


def test_pinned_url_avoids_all_libraries_and_loads_required_guidance_only(tmp_path, capsys, monkeypatch):
    source = "https://example.org/sessions/one.md"
    requests = []

    def fetch(url):
        requests.append(url)
        if url == source:
            return template("one", extra="guidance: guide.md\n") + "[Later](exercise.md)"
        assert url == "https://example.org/sessions/guide.md"
        return "Look for an exception."

    monkeypatch.setattr(list_templates, "fetch_url", fetch)
    result = query(
        capsys, "https://example.org/other.md", "--libraries-of", tmp_path / "absent", "--exact", source, "--resolve"
    )
    assert requests == [source, "https://example.org/sessions/guide.md"]
    assert result["resolved"]["links"][0]["target"] == "https://example.org/sessions/exercise.md"


@pytest.mark.parametrize(
    ("extra", "body", "expected"),
    [
        ("", "One question.", "none"),
        ("", "~~~markdown\n## Output\n~~~\n<!--\n## Output\n-->", "none"),
        ("", "## Output\n# Record\n", "artifact"),
        ("capture: chat\n", "## Output\nFeedback only.", "chat"),
        ("capture: none\n", "## Output\nHold.", "none"),
        ("output: notes.md\n", "Discuss.", "none"),
    ],
)
def test_capture_depends_on_effective_output_and_not_destination_or_examples(tmp_path, capsys, extra, body, expected):
    file = tmp_path / "base.md"
    file.write_text(f"---\ntemplate: demo\ndescription: Talk.\n{extra}---\n{body}")
    assert query(capsys, "--exact", file, "--resolve")["templates"][0]["capture"] == expected


def test_conditional_output_inventory_is_replaced_as_a_unit_at_the_origin(tmp_path, capsys):
    local = tmp_path / "local"
    local.mkdir()
    base = tmp_path / "base.md"
    base.write_text(template("plan", extra="outputs: [{path: old.md}]\n"))
    (local / "replace.md").write_text(
        "---\nextends: plan\noverride: [outputs]\noutputs:\n"
        "  - path: record.md\n  - path: data.json\n    definition: defs/data.md\n    when: Has data.\n---\n"
    )
    result = query(capsys, local, base, "--template", "plan", "--resolve")
    selected = result["templates"][0]
    assert selected["capture"] == "artifact"
    expected = [
        {"path": "record.md"},
        {"path": "data.json", "definition": (local / "defs/data.md").as_posix(), "when": "Has data."},
    ]
    assert selected["outputs"] == expected == list_templates.read_fields(result["resolved"]["markdown"])["outputs"]
    assert "old.md" not in result["resolved"]["markdown"]


@pytest.mark.parametrize(
    "fields",
    [
        "description: missing-id\n",
        "template: bad\n",
        "template: bad\ndescription: missing closing fence",
        "template: bad\ndescription: x\ncapture: artifact\n",
        "template: bad\ndescription: x\noutputs: [{path: a, when: optional}]\n",
        "template: bad\ndescription: x\noutputs: [{path: a}, {path: a}]\n",
        "template: bad\ndescription: x\noutputs: [{path: Design.md}, {path: design.md}]\n",
        "template: bad\ndescription: x\noutputs: [{path: Mock}, {path: mock/item.html}]\n",
        "template: bad\ndescription: x\noutputs: [{path: mock/item.html}, {path: MOCK}]\n",
        "template: bad\ndescription: x\noutputs: [{path: .BMAD-SAVE.lock}]\n",
        "template: bad\ndescription: x\noutputs: [{path: study/.bmad-save.lock/demo.md}]\n",
        "template: bad\ndescription: x\noutputs: [{path: ../a}]\n",
        "template: bad\ndescription: x\noutputs: [{path: a.md}, {path: a.md/file.md}]\n",
        "template: bad\ndescription: x\noutputs: [{path: a.md/file.md}, {path: a.md}]\n",
        "template: bad\ndescription: x\nfacilitation_order: [a, [b]]\n",
        "template: bad\ndescription: x\nguidance: [guide.md]\n",
        "template: bad\ndescription: x\nextends: other\n",
    ],
)
def test_bad_exact_sources_never_create_a_merge(tmp_path, capsys, fields):
    file = tmp_path / "bad.md"
    file.write_text("---\n" + fields + "---\nStart.")
    out = tmp_path / "output.md"
    result = query(capsys, "--exact", file, "--merge", out, status=1)
    assert not out.exists() and result["unreachable"] and "bad.md" in result["error"]


def test_essential_guidance_fails_closed_and_optional_exercise_stays_lazy(tmp_path, capsys):
    t = tmp_path / "demo.md"
    t.write_text(template("demo", extra="guidance: required.md\n") + "[Exercise](optional.md)")
    args = ["--exact", t, "--resolve"]
    assert "required.md" in query(capsys, *args, status=1)["error"]
    g = tmp_path / "required.md"
    g.write_text("---\nguidance: nested.md\n---\nPractice.")
    nested = tmp_path / "nested.md"
    nested.write_text("---\nguidance: required.md\n---\nCircle.")
    assert "cycle" in query(capsys, *args, status=1)["error"]
    nested.write_text("Resolved.")
    loaded = query(capsys, *args)["resolved"]
    assert len(loaded["guidance"]) == 2
    assert "warning" in loaded["links"][0]


def test_patches_apply_low_to_high_with_ordered_additions_and_explicit_conflicts(tmp_path, capsys):
    local, shared = tmp_path / "local", tmp_path / "shared"
    local.mkdir()
    shared.mkdir()
    (shared / "base.md").write_text(template("topic") + "## Stance\nBase.")
    (shared / "add.md").write_text("---\nextends: topic\n---\n## Stance\nShared.")
    for name in ["second", "first"]:
        (local / (name + ".md")).write_text("---\nextends: topic\n---\n## Stance\n" + name)
    args = [local, shared, "--template", "topic", "--resolve"]
    text = query(capsys, *args)["resolved"]["markdown"]
    assert text.index("Base.") < text.index("Shared.") < text.index("first") < text.index("second")
    replacement = "---\nextends: topic\noverride: [Stance]\n---\n## Stance\nReplace."
    (local / "first.md").write_text(replacement)
    text = query(capsys, *args)["resolved"]["markdown"]
    assert "Base." not in text and "Shared." not in text and "second" in text
    (local / "second.md").write_text(replacement)
    error = query(capsys, *args, status=1)["unreachable"][0]["reason"]
    assert all(s in error for s in ("first.md", "second.md", "Stance"))
    (local / "second.md").write_text(replacement.replace("Stance", "Unknown"))
    assert "Unknown" in query(capsys, *args, status=1)["unreachable"][0]["reason"]


def test_metadata_cannot_replace_an_existing_value_implicitly(tmp_path, capsys):
    (tmp_path / "a.md").write_text(template("a", extra="outputs: [{path: first.md}]\n"))
    (tmp_path / "e.md").write_text(extension("a", "outputs: [{path: second.md}]\n"))
    failure = query(capsys, tmp_path, "--template", "a", "--resolve", status=1)
    assert "override: [outputs]" in failure["unreachable"][0]["reason"]


def test_hashes_in_a_title_do_not_change_output_capture(tmp_path, capsys):
    file = tmp_path / "t.md"
    file.write_text(template("talk") + "\n## C#\nLanguage.\n## Output#\nA concept.")
    data = query(capsys, "--exact", file, "--resolve")
    assert data["templates"][0]["capture"] == "none"
    assert "## C#\n" in data["resolved"]["markdown"]
    file.write_text(template("talk") + "\n  ## Output ##\nA short note.")
    assert query(capsys, "--exact", file, "--resolve")["templates"][0]["capture"] == "artifact"
    file.write_text(template("talk") + "\n## Output\n")
    assert "## Output" in str(query(capsys, "--exact", file, "--resolve", status=1)["unreachable"])


@pytest.mark.parametrize("key", ["output", "version", "lint"])
def test_override_cannot_clear_a_value_with_the_wrong_type(tmp_path, capsys, key):
    (tmp_path / "t.md").write_text(template("one", extra=f"{key}: original\n"))
    (tmp_path / "change.md").write_text(extension("one", f"override: [{key}]\n{key}: [bad]\n"))
    error = query(capsys, tmp_path, "--template", "one", "--resolve", status=1)["unreachable"][0]["reason"]
    assert "change.md" in error and key in error


@pytest.mark.parametrize("field", ["rubric", "methods", "layout", "style", "lint"])
def test_merge_leaves_local_template_dependencies_untouched(tmp_path, capsys, field):
    source = tmp_path / "template.md"
    resource = tmp_path / ("check.py" if field == "lint" else "guide.md")
    resource.write_text("Original")
    source.write_text(template("demo", extra=f"{field}: {resource.name}\n"))
    query(capsys, "--exact", source, "--merge", resource, status=1)
    assert resource.read_text() == "Original"


@pytest.mark.parametrize("kind", ["hardlink_to", "symlink_to"])
def test_merge_does_not_follow_alias_to_selected_input(tmp_path, capsys, kind):
    source = tmp_path / "template.md"
    source.write_text(template("demo"))
    target = tmp_path / "scratch.md"
    try:
        getattr(target, kind)(source)
    except OSError as exc:
        pytest.skip(str(exc))
    query(capsys, "--exact", source, "--merge", target, status=1)
    assert source.read_text() == template("demo")


def test_merge_cannot_replace_an_input_resource(tmp_path, capsys):
    path = tmp_path / "base.md"
    path.write_text(template("one", extra="guidance: guide.md\n") + "[Try it](practice.md)")
    for name in ["guide.md", "practice.md"]:
        target = tmp_path / name
        target.write_text("Original")
        query(capsys, "--exact", path, "--merge", target, status=1)
        assert target.read_text() == "Original"


@pytest.mark.parametrize("option,value", [("order", "unsupported"), ("view", "auto"), ("mode", "unsupported")])
def test_invalid_template_settings_block_activation(tmp_path, capsys, option, value):
    path = tmp_path / "workshop.md"
    path.write_text(template("workshop", extra=f"{option}: {value}\n"))
    failure = query(capsys, tmp_path, "--template", "workshop", "--resolve", status=1)
    assert "workshop.md" in failure["error"] and option in failure["error"]


def test_incomplete_order_stops_at_the_patch_that_supplied_it(tmp_path, capsys):
    (tmp_path / "base.md").write_text(template("demo") + "\n## Stance\nTeach.\n## Success\nThey understand.")
    (tmp_path / "change.md").write_text("---\nextends: demo\nfacilitation_order: [stance]\n---\n")
    failure = query(capsys, tmp_path, "--template", "demo", "--resolve", status=1)
    assert "change.md" in failure["error"] and "success" in failure["error"]


def test_authoring_drafts_in_any_library_are_visible_only_by_exact_path(tmp_path):
    library = tmp_path / "team-coaching"
    library.mkdir()
    draft = library / "template-interview.draft.md"
    draft.write_text(template("interview") + "<!-- open: trial -->")
    assert not ids(list_templates.scan([str(library)]))
    assert not ids(list_templates.scan([str(draft)]))
    assert ids(list_templates.scan([], exact=str(draft))) == ["interview"]
    final = library / "template-interview.md"
    final.write_text(template("interview"))
    active = list_templates.scan([str(library)])
    assert ids(active) == ["interview"]
    assert Path(active["templates"][0]["file"]) == final
    assert not active["unreachable"]


@pytest.mark.parametrize(
    "target",
    [
        "~/private.md",
        "{project-root}/private.md",
        "file:///private.md",
        "//other.invalid/f.md",
        "https://github.com/team/library/blob/v1/f.md",
    ],
)
@pytest.mark.parametrize("nested", [False, True])
def test_remote_guidance_boundary(tmp_path, capsys, monkeypatch, target, nested):
    monkeypatch.setenv("HOME", str(tmp_path))
    (tmp_path / "private.md").write_text("Invented fixture.")
    original = Path.open

    def guarded(path, *args, **kwargs):
        if path == tmp_path / "private.md":
            pytest.fail("read a local resource")
        return original(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", guarded)
    source = "https://library.invalid/demo.md"
    seen = []

    def fetch(url):
        seen.append(url)
        if url == source:
            first = "guide.md" if nested else target
            return template("demo", extra=f'guidance: "{first}"\n')
        return f'---\nguidance: "{target}"\n---\nExercise.'

    monkeypatch.setattr(list_templates, "fetch_url", fetch)
    monkeypatch.setattr(list_templates, "run_gh", lambda args: pytest.fail("unexpected repository request"))
    result = query(capsys, "--exact", source, "--resolve", status=1)
    assert "resolved" not in result and "Invented fixture" not in str(result)
    assert seen == ([source, "https://library.invalid/guide.md"] if nested else [source])


def test_guidance_chain_limit(capsys, monkeypatch):
    seen = []

    def fetch(url):
        seen.append(url)
        assert len(seen) < 20
        if len(seen) == 1:
            return template("demo", extra="guidance: first.md\n")
        return f"---\nguidance: guide-{len(seen)}.md\n---\nNext."

    monkeypatch.setattr(list_templates, "fetch_url", fetch)
    result = query(capsys, "--exact", "https://library.invalid/demo.md", "--resolve", status=1)
    assert "limit" in result["error"]


@pytest.mark.parametrize("configured", [True, False])
@pytest.mark.parametrize("invalid", ["extends: [", "template: [", "extends: [demo]", "template: [demo]"])
def test_unknown_team_override_blocks_fallback(tmp_path, capsys, configured, invalid):
    team = tmp_path / ("shared" if configured else list_templates.PROJECT_LIBRARY)
    team.mkdir(parents=True)
    (team / "policy.md").write_text(f"---\n{invalid}\n---\nFollow team policy.")
    base = tmp_path / "base.md"
    base.write_text(template("demo"))
    args = ["--project-root", tmp_path, base]
    if configured:
        skill = tmp_path / "coach"
        skill.mkdir()
        (skill / "customize.toml").write_text('[workflow]\ntemplate_libraries=["shared"]\n')
        args.extend(["--libraries-of", skill])
    for select in (["--template", "demo"], ["--exact", base, "--with-extensions"]):
        result = query(capsys, *args, *select, "--resolve", status=1)
        assert result["unreachable"][0]["library"] == str(team)
        out = tmp_path / "preview.md"
        query(capsys, *args, *select, "--merge", out, status=1)
        assert not out.exists()
    assert ids(query(capsys, *args, "--exact", base, "--resolve")) == ["demo"]


def test_unrelated_invalid_team_override_is_scoped(tmp_path, capsys):
    team = tmp_path / list_templates.PROJECT_LIBRARY
    team.mkdir(parents=True)
    (team / "policy.md").write_text("---\nextends: other\noverride: [absent]\n---\nChange.")
    (team / "other.md").write_text(template("other"))
    base = tmp_path / "base.md"
    base.write_text(template("demo"))
    result = query(capsys, "--project-root", tmp_path, base, "--template", "demo", "--resolve")
    assert result["unreachable"][0]["library"] == str(team)


@pytest.mark.parametrize("kind", ["hardlink_to", "symlink_to"])
def test_merge_protects_home_guidance_alias(tmp_path, capsys, monkeypatch, kind):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    guide = tmp_path / "guide"
    guide.write_text("Original")
    source = tmp_path / "base.md"
    source.write_text(template("demo", extra="guidance: ~/guide\n"))
    alias = tmp_path / "alias.md"
    getattr(alias, kind)(guide)
    result = query(capsys, "--exact", source, "--merge", alias, status=1)
    assert "merge destination separate from the template and its resources" in result["error"]
    assert guide.read_text() == "Original"


def test_guidance_size_limit(tmp_path, capsys, monkeypatch):
    import io

    source = tmp_path / "demo.md"
    source.write_text(template("demo", extra="guidance: guide.md\n"))
    (tmp_path / "guide.md").write_bytes(b"x" * (list_templates.READ_LIMIT + 1))
    assert "byte limit" in query(capsys, "--exact", source, "--resolve", status=1)["error"]

    class Response(io.BytesIO):
        def read(self, size=-1):
            assert size == list_templates.READ_LIMIT + 1
            return super().read(size)

    class Offline:
        def open(self, request, timeout):
            return Response(b"x" * (list_templates.READ_LIMIT + 1))

    monkeypatch.setattr(list_templates, "build_opener", lambda handler: Offline())
    result = query(capsys, "--exact", "https://library.invalid/demo.md", "--resolve", status=1)
    assert "byte limit" in result["unreachable"][0]["reason"]


def test_github_guidance_stays_with_the_selected_revision(capsys, monkeypatch):
    source = "https://github.com/o/r/blob/v1/demo.md"
    for path in ("guide.md", "../v2/guide.md", "https://github.com/o/other/blob/v1/guide.md"):
        calls = []
        monkeypatch.setattr(
            list_templates,
            "run_gh",
            fake_gh(calls, ("demo.md", template("demo", extra=f"guidance: {path}\n")), ("guide.md", "Practice.")),
        )
        allowed = path == "guide.md"
        result = query(capsys, "--exact", source, "--resolve", status=0 if allowed else 1)
        assert len(calls) == (2 if allowed else 1)
        if allowed:
            assert result["resolved"]["guidance"][0]["text"] == "Practice."


@pytest.mark.parametrize("definition", ["## Output\nKeep the outline.", ""])
def test_legacy_outline_migration(tmp_path, capsys, definition):
    source = tmp_path / "outline.md"
    declaration = "" if definition else "outputs: [{path: report.md}]\n"
    source.write_text(template("outline", extra=declaration) + "\n## Decisions\nKeep these.\n" + definition)
    result = query(capsys, "--exact", source, "--resolve")
    assert result["templates"][0]["capture"] == "artifact"
    assert "Keep these." in result["resolved"]["markdown"]


def test_remote_redirect_is_never_followed(monkeypatch, capsys):
    from urllib.request import HTTPHandler

    def offline(handler, request):
        import io
        from urllib.response import addinfourl

        assert request.host == "library.invalid"
        response = addinfourl(io.BytesIO(), {"location": "http://other.invalid/f.md"}, request.full_url, 302)
        response.msg = "Moved"
        return response

    monkeypatch.setattr(HTTPHandler, "http_open", offline)
    monkeypatch.setenv("no_proxy", "*")
    result = query(capsys, "--exact", "http://library.invalid/f.md", "--resolve", status=1)
    assert "redirect" in result["unreachable"][0]["reason"]


def test_guidance_combined_budget(capsys, monkeypatch):
    seen = []

    def fetch(url):
        seen.append(url)
        if len(seen) == 1:
            return template("demo", extra="guidance: first.md\n")
        assert len(seen) <= 6
        return f"---\nguidance: guide-{len(seen)}.md\n---\n".ljust(list_templates.READ_LIMIT, "x")

    monkeypatch.setattr(list_templates, "fetch_url", fetch)
    result = query(capsys, "--exact", "https://library.invalid/demo.md", "--resolve", status=1)
    assert "combined" in result["error"] and "resolved" not in result


def test_origin_suffix_pin_survives_nested_guidance(capsys, monkeypatch):
    calls = []
    files = [
        ("demo.md", template("demo", extra="guidance: guide.md\n")),
        ("guide.md", "---\nguidance: more.md\n---\nFirst"),
        ("more.md", "Second"),
    ]
    monkeypatch.setattr(list_templates, "run_gh", fake_gh(calls, *files))
    source = "https://github.com/o/r/blob/main/demo.md@v1"
    result = query(capsys, "--exact", source, "--resolve")
    assert [c[-1] for c in calls] == [f"repos/o/r/contents/{p}?ref=v1" for p, _ in files]
    assert all("/blob/v1/" in g["file"] for g in result["resolved"]["guidance"])


@pytest.mark.parametrize(
    "url",
    [
        "https://example.org/demo.draft.md?ref=main",
        "https://example.org/demo.draft.md#top",
        "https://github.com/o/r/blob/main/demo.draft.md@v1",
    ],
)
def test_origin_draft_url_is_exact_only(monkeypatch, url):
    monkeypatch.setattr(list_templates, "fetch_url", lambda _: template("draft"))
    monkeypatch.setattr(list_templates, "run_gh", fake_gh([], ("demo.draft.md", template("draft"))))
    assert not ids(list_templates.scan([url]))
    assert ids(list_templates.scan([], exact=url)) == ["draft"]


@pytest.mark.parametrize("kind", ["parent", "symlink", "nested", "extension"])
def test_origin_guidance_stays_inside_declaring_library(tmp_path, capsys, kind):
    library = tmp_path / "lib"
    library.mkdir()
    secret = tmp_path / "outside.txt"
    secret.write_text("Private sentinel")
    source = library / "base.md"
    target = "../outside.txt"
    if kind == "symlink":
        target = "alias.txt"
        (library / target).symlink_to(secret)
    if kind == "nested":
        target = "sub/start.md"
        (library / "sub").mkdir()
        (library / target).write_text("---\nguidance: ../../outside.txt\n---\nStart.")
    if kind == "extension":
        source = tmp_path / "base.md"
        source.write_text(template("demo"))
        (library / "patch.md").write_text("---\nextends: demo\nguidance: ../outside.txt\n---\nExtra.")
        args = [library, source, "--template", "demo"]
    else:
        source.write_text(template("demo", extra=f"guidance: {target}\n"))
        args = ["--exact", source]
    blocked = query(capsys, *args, "--resolve", status=1)
    assert "Private sentinel" not in str(blocked) and "outside" in blocked["error"]
    allowed = query(capsys, *args, "--resolve", "--allow-resource", secret)
    assert allowed["resolved"]["guidance"][-1]["text"] == "Private sentinel"


def test_origin_directory_does_not_follow_external_template(tmp_path):
    library = tmp_path / "lib"
    library.mkdir()
    source = tmp_path / "outside.md"
    source.write_text(template("external"))
    link = library / "link.md"
    link.symlink_to(source)
    assert not ids(list_templates.scan([str(library)]))
    assert ids(list_templates.scan([], exact=str(link))) == ["external"]


@pytest.mark.parametrize("mode", ["--resolve", "--merge"])
def test_origin_broken_caller_blocks_installed_fallback(tmp_path, capsys, mode):
    root = tmp_path / "skills"
    module(root, "bmod-x", ("base.md", template("demo", "Installed")))
    caller = tmp_path / "caller.md"
    caller.write_text("---\ntemplate: [\n---\nBroken")
    out = tmp_path / "merged.md"
    args = [caller, "--root", root, "--template", "demo", mode]
    if mode == "--merge":
        args.append(out)
    result = query(capsys, *args, status=1)
    assert "blocked" in result and "resolved" not in result and not out.exists()
    caller.write_text(template("demo", "Caller"))
    assert query(capsys, *args)["templates"][0]["description"] == "Caller"


@pytest.mark.parametrize("prefix", ["", "!"])
@pytest.mark.parametrize("alias", ["direct", "symlink_to", "hardlink_to"])
def test_origin_protects_cross_section_references(tmp_path, capsys, prefix, alias):
    source = tmp_path / "base.md"
    source.write_text(
        template("demo") + f"## Facilitation\n{prefix}[Try][exercise]\n\n## Success\n[exercise]: practice.md\n"
    )
    exercise = tmp_path / "practice.md"
    exercise.write_bytes(b"Original")
    destination = exercise
    if alias != "direct":
        destination = tmp_path / "alias.md"
        getattr(destination, alias)(exercise)
    args = ["--exact", source]
    query(capsys, *args, "--merge", destination, status=1)
    assert destination.read_bytes() == exercise.read_bytes() == b"Original"
    resolved = query(capsys, *args, "--resolve")["resolved"]
    assert resolved["links"][0]["target"] == exercise.as_posix()
    scratch = tmp_path / "scratch.md"
    query(capsys, *args, "--merge", scratch)
    assert scratch.read_text() == resolved["markdown"]


def test_origin_one_approval_does_not_expand_library(tmp_path, capsys):
    library = tmp_path / "lib"
    library.mkdir()
    source = library / "base.md"
    source.write_text(template("demo", extra="guidance: ../guide.txt\n"))
    guide = tmp_path / "guide.txt"
    guide.write_text("---\nguidance: second.txt\n---\nFirst")
    sibling = tmp_path / "second.txt"
    sibling.write_text("Private sentinel")
    args = ["--exact", source, "--resolve", "--allow-resource", guide]
    assert "Private sentinel" not in str(query(capsys, *args, status=1))
    guide.write_text("[Try](second.txt)")
    link = query(capsys, *args)["resolved"]["links"][0]
    assert "Outside" in link["warning"]
    assert "warning" not in query(capsys, *args, "--allow-resource", sibling)["resolved"]["links"][0]


def test_origin_installed_authoring_and_nested_sibling(tmp_path, capsys):
    root = SCRIPTS.parents[1]
    args = ["--root", root, "--project-root", tmp_path, "--template", "document-template", "--resolve"]
    result = query(capsys, *args)["resolved"]
    assert "template: document-template" in result["markdown"]
    (tmp_path / "sub").mkdir()
    source = tmp_path / "base.md"
    source.write_text(template("demo", extra="guidance: sub/start.md\n"))
    (tmp_path / "sub/start.md").write_text("---\nguidance: ../end.md\n---\nFirst")
    (tmp_path / "end.md").write_text("Last")
    assert query(capsys, "--exact", source, "--resolve")["resolved"]["guidance"][-1]["text"] == "Last"


@pytest.mark.parametrize("prefix", ["", "!"])
@pytest.mark.parametrize("alias", ["direct", "symlink_to", "hardlink_to"])
@pytest.mark.parametrize("separate", [False, True])
def test_merged_reference_uses_definition_origin(tmp_path, capsys, prefix, alias, separate):
    library = tmp_path / "base"
    library.mkdir()
    custom = tmp_path / "project" if separate else library
    custom.mkdir(exist_ok=True)
    (library / "base.md").write_text(template("demo") + f"## Facilitation\n{prefix}[Try][exercise]\n")
    patch = custom / "extra.md"
    patch.write_text(extension("demo") + "[exercise]: practice.md\n")
    exercise = custom / "practice.md"
    exercise.write_bytes(b"Original")
    out = exercise
    if alias != "direct":
        out = tmp_path / "alias.md"
        try:
            getattr(out, alias)(exercise)
        except OSError as exc:
            pytest.skip(str(exc))
    args = [custom, library, "--template", "demo"]
    query(capsys, *args, "--merge", out, status=1)
    assert exercise.read_bytes() == b"Original"
    data = query(capsys, *args, "--resolve")["resolved"]
    assert data["links"] == [{"file": str(patch), "href": "practice.md", "target": exercise.as_posix()}]
    scratch = tmp_path / "scratch.md"
    query(capsys, *args, "--merge", scratch)
    assert scratch.read_text() == data["markdown"]


def test_broken_draft_is_ignored_until_selected_exactly(tmp_path, capsys):
    (tmp_path / "live.md").write_text(template("demo"))
    draft = tmp_path / "abandoned.draft.md"
    try:
        draft.symlink_to(tmp_path / "missing.md")
    except OSError as exc:
        pytest.skip(str(exc))
    data = query(capsys, tmp_path, "--template", "demo", "--resolve")
    assert data["unreachable"] == []
    query(capsys, "--exact", draft, "--resolve", status=1)


def test_pinned_directory_does_not_follow_listing_revision(capsys, monkeypatch):
    calls = []
    data = fake_gh(
        calls,
        ("t/a.md", template("demo", extra="guidance: rules.md\n")),
        ("t/rules.md", "---\nguidance: nested.md\n---\nFirst"),
        ("t/nested.md", "Second"),
    )
    monkeypatch.setattr(list_templates, "run_gh", data)
    result = query(capsys, "https://github.com/o/r/tree/main/t@release", "--template", "demo", "--resolve")
    assert result["templates"][0]["file"] == "https://github.com/o/r/blob/release/t/a.md"
    assert [g["file"] for g in result["resolved"]["guidance"]] == [
        f"https://github.com/o/r/blob/release/t/{name}.md" for name in ("rules", "nested")
    ]
    assert all(args[-1].endswith("?ref=release") for args in calls)


def test_local_guidance_needs_consent_before_remote_read(tmp_path, capsys, monkeypatch):
    source = tmp_path / "local.md"
    url = "https://example.org/guide.md"
    source.write_text(template("demo", extra=f"guidance: {url}\n"))
    calls = []
    monkeypatch.setattr(list_templates, "fetch_url", lambda target: calls.append(target) or "Remote exercise")
    query(capsys, "--exact", source, "--resolve", status=1)
    query(capsys, "--exact", source, "--resolve", "--allow-resource", url + "x", status=1)
    assert calls == []
    resolved = query(capsys, "--exact", source, "--resolve", "--allow-resource", url)
    assert resolved["resolved"]["guidance"] == [{"file": url, "text": "Remote exercise"}]
    assert calls == [url]


@pytest.mark.parametrize("mode", ["--resolve", "--merge"])
def test_missing_caller_markdown_with_spaces_is_a_path(tmp_path, monkeypatch, capsys, mode):
    monkeypatch.chdir(tmp_path)
    root = tmp_path / "skills"
    module(root, "bmod-x", ("base.md", template("demo", "Installed")))
    args = ["Team Rules.md", "--project-root", tmp_path, "--root", root, "--template", "demo", mode]
    if mode == "--merge":
        args.append("preview.md")
    result = query(capsys, *args, status=1)
    assert result["missing"] and not result["tool_sources"] and "blocked" in result
    assert not (tmp_path / "preview.md").exists()
    (tmp_path / "Team Rules.md").write_text(template("demo", "My team"))
    assert query(capsys, *args)["templates"][0]["description"] == "My team"


LEGACY = 'version: 1.0.0\nstatus: draft\ncreated: ""\nupdated: ""\n'


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        (LEGACY, "artifact"),
        (LEGACY + "capture: none\n", "none"),
        (LEGACY + "capture: chat\n", "chat"),
        (LEGACY.replace('created: ""', "created: 2026-01-01"), "none"),
        ("output: report.md\n", "none"),
        ("", "none"),
    ],
)
def test_document_skeleton_is_a_default_only(tmp_path, capsys, header, expected):
    source = tmp_path / "guide.md"
    source.write_text(template("guide", extra=header) + "\n## Findings\nExplain.")
    result = query(capsys, "--exact", source, "--resolve")
    assert result["templates"][0]["capture"] == expected
    assert result["templates"][0]["legacy_document"] == (header.startswith(LEGACY))


def test_legacy_override_keeps_the_outline_and_resource_author(tmp_path, capsys):
    base = tmp_path / "installed"
    base.mkdir()
    (base / "guide.md").write_text(
        template("guide", extra=LEGACY + "rubric: rules.md\nfacilitation_order: [one, two]\n")
        + "\n## One\nFirst.\n## Two\nLast."
    )
    patch = tmp_path / "team.md"
    patch.write_text("---\nextends: guide\nrubric: team.md\nfacilitation_order: [two, one]\n---\n## Two\nExtra.")
    args = [tmp_path, base, "--template", "guide", "--resolve"]
    data = query(capsys, *args)
    selected = data["templates"][0]
    assert selected["rubric"] == str(patch)
    assert selected["facilitation_order"] == ["two", "one"]
    assert selected["capture"] == "artifact"
    assert "## One\n\nFirst.\n\n## Two\n\nLast.\n\nExtra." in data["resolved"]["markdown"]
    patch.write_text("---\nextends: guide\nfacilitation_order: [one]\n---\n")
    trimmed = query(capsys, *args)
    assert trimmed["templates"][0]["removed"] == ["two"]
    assert "## Two" not in trimmed["resolved"]["markdown"]
    assert "Last." not in trimmed["resolved"]["markdown"]
    assert "Two" not in trimmed["templates"][0]["origins"]["sections"]
    dest = tmp_path / "preview" / "merged.md"
    query(capsys, *args[:-1], "--merge", dest)
    assert dest.read_text() == trimmed["resolved"]["markdown"]
    assert "## Two" in (base / "guide.md").read_text()
    patch.write_text("---\nextends: guide\noverride: [facilitation_order]\nfacilitation_order: [one]\n---\n")
    assert "not listed" in query(capsys, *args, status=1)["error"]


def test_repeated_configured_library_keeps_project_base(tmp_path, capsys, monkeypatch):
    skill = tmp_path / "bmad-example"
    skill.mkdir()
    (skill / "customize.toml").write_text('[workflow]\ntemplate_libraries = ["shared"]\n')
    (tmp_path / "shared").mkdir()
    (tmp_path / "shared/template.md").write_text(template("guide"))
    child = tmp_path / "src"
    child.mkdir()
    monkeypatch.chdir(child)
    args = ["--project-root", tmp_path, "--libraries-of", skill, "shared", "--brief"]
    assert ids(query(capsys, *args)) == ["guide"]
    (child / "shared").mkdir()
    (child / "shared/team.md").write_text(template("unrelated"))
    assert ids(query(capsys, *args)) == ["guide"]
    assert ids(query(capsys, *args, "--agent", "bmad-other")) == []
    assert "blocked" in query(capsys, *args, "missing", status=1)


def test_missing_caller_directory_with_spaces_blocks_fallback(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "base.md").write_text(template("guide"))
    data = query(capsys, "Team Library", tmp_path, "--template", "guide", "--resolve", status=1)
    assert "Team Library" in data["blocked"]


def test_conflicting_reference_authors_cannot_redirect_a_link(tmp_path, capsys):
    base = tmp_path / "base"
    base.mkdir()
    (base / "guide.md").write_text(template("guide") + "## Try\n[Read][rules]\n\n[rules]: policy.md")
    (tmp_path / "patch.md").write_text(extension("guide") + "## More\n[rules]: policy.md")
    for folder in (base, tmp_path):
        (folder / "policy.md").write_text("Original")
    dest = tmp_path / "policy.md"
    args = [tmp_path, base, "--template", "guide"]
    error = query(capsys, *args, "--resolve", status=1)["error"]
    assert "guide.md" in error and "patch.md" in error
    query(capsys, *args, "--merge", dest, status=1)
    assert dest.read_text() == "Original"


def test_exact_symlink_and_extension_reopen_with_same_resources(tmp_path, capsys):
    team = tmp_path / "team"
    shared = tmp_path / "shared"
    for folder in (team, shared):
        folder.mkdir()
        (folder / "guide.md").write_text(folder.name)
    (shared / "demo.md").write_text(template("demo", extra="guidance: guide.md\n"))
    (shared / "extra.md").write_text(extension("demo") + "## Try\n[Ask](guide.md)")
    for name in ("demo.md", "extra.md"):
        (team / name).symlink_to(shared / name)
    args = ["--project-root", tmp_path, "--resolve", "--with-extensions"]
    first = query(capsys, *args, "--exact", team / "demo.md", team / "extra.md")
    pin = first["pin"]
    again = query(capsys, *args, "--exact", tmp_path / pin["template_source"], tmp_path / pin["template_extensions"][0])
    assert first["resolved"] == again["resolved"]
    assert first["resolved"]["guidance"][0]["text"] == "shared"
    assert first["resolved"]["links"][0]["target"] == (shared / "guide.md").as_posix()


def test_local_approval_does_not_follow_remote_siblings(tmp_path, capsys, monkeypatch):
    source = tmp_path / "local.md"
    url = "https://example.org/guide.md"
    second = "https://example.org/other.md"
    source.write_text(template("demo", extra=f"guidance: {url}\n"))
    calls = []

    def fetch(path):
        calls.append(path)
        return "---\nguidance: other.md\n---\nFirst" if path == url else "Second"

    monkeypatch.setattr(list_templates, "fetch_url", fetch)
    args = ["--exact", source, "--resolve", "--allow-resource", url]
    assert second in query(capsys, *args, status=1)["error"]
    assert calls == [url]
    loaded = query(capsys, *args, "--allow-resource", second)
    assert [g["text"] for g in loaded["resolved"]["guidance"]] == ["First", "Second"]


def test_github_listing_skips_draft_before_read(monkeypatch):
    calls = []
    gh = fake_gh(calls, ("t/ok.md", template("ok")), ("t/bad.draft.md", ""))

    def read(args):
        if "bad.draft.md" in args[-1]:
            raise ValueError("Unreadable draft")
        return gh(args)

    monkeypatch.setattr(list_templates, "run_gh", read)
    assert ids(list_templates.scan(["https://github.com/o/r/tree/v1/t"])) == ["ok"]
    assert len(calls) == 2


def test_legacy_library_instruction_without_colon(tmp_path, capsys):
    sentence = "Search Confluence for team templates"
    skill = tmp_path / "coach"
    skill.mkdir()
    (skill / "customize.toml").write_text(f'[workflow]\ntemplate_libraries=["{sentence}"]\n')
    result = query(capsys, "--project-root", tmp_path, "--libraries-of", skill, "--brief")
    assert result["tool_sources"] == [sentence]
    assert not result["missing"]


def test_migrate_ordered_outline_with_outputs(tmp_path, capsys):
    source = tmp_path / "ordered.md"
    fields = "facilitation_order: [decisions]\noutputs: [{path: report.md}]\n"
    source.write_text(template("ordered", extra=fields) + "## Decisions\nKeep these.")
    result = query(capsys, "--exact", source, "--resolve")
    assert result["templates"][0]["capture"] == "artifact"
    assert result["templates"][0]["facilitation_order"] == ["decisions"]
