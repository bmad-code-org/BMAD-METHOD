# /// script
# requires-python = ">=3.11"
# dependencies = ["pytest>=8.0", "pyyaml>=6.0.2,<7"]
# ///
"""Tests for progress.py. Run: uv run --with pytest pytest tests/core-tools/bmad-facilitate/test_progress.py

What counts as settled, which order the count follows, and the exit code for a missing file.
"""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-facilitate/scripts/progress.py"
_SPEC = importlib.util.spec_from_file_location("progress", SCRIPT)
progress = importlib.util.module_from_spec(_SPEC)
sys.modules["progress"] = progress
_SPEC.loader.exec_module(progress)


@pytest.fixture
def project(tmp_path):
    return str(tmp_path)


DOC = """---
title: "Pilot"
---

# Pilot

## Table of Contents

## Summary
<!-- open -->

## Goal
Prove walkers send a report after every walk.

## Pilot customers
<!-- open -->
Muddy Paws.

## Risks
<!-- settled out: nothing in the pilot carries one -->

```
## Not a section
<!-- open -->
```
"""

TEMPLATE = "---\ntemplate: pilot\nfacilitation_order: [goal, pilot-customers, risks, summary]\n---\n\n## Summary\n<!-- open -->\n"


def test_a_section_without_its_open_marker_is_settled_and_one_settled_out_counts():
    assert progress.progress(DOC, TEMPLATE) == {
        "content": "sections",
        "open_markers": 2,
        "omissions": ["Risks"],
        "total": 4,
        "settled": 2,
        "open": ["Pilot customers", "Summary"],
        "place": 2,
        "missing": [],
        "extra": [],
    }


def test_without_a_template_the_documents_own_headings_are_the_order():
    found = progress.progress(DOC)
    assert (found["total"], found["open"], found["place"]) == (4, ["Summary", "Pilot customers"], 1)


def test_an_opening_comment_is_not_an_open_marker():
    doc = "## Goal\n<!-- opening: what the pilot proves -->\nProve it.\n"
    assert progress.progress(doc)["settled"] == 1


def test_a_section_the_order_lists_and_the_document_lacks_is_open():
    found = progress.progress("## Goal\nDone.\n", "---\nfacilitation_order: [goal, scope]\n---\n")
    assert (found["settled"], found["open"], found["place"], found["missing"]) == (1, ["scope"], 2, ["scope"])


@pytest.mark.parametrize("first, second", [("One.", "<!-- open -->"), ("<!-- open -->", "One.")])
def test_a_repeated_heading_is_open_while_any_copy_is(first, second):
    doc = f"## Point\n{first}\n\n## Point\n{second}\n"
    found = progress.progress(doc, "---\nfacilitation_order: [point]\n---\n")
    assert (found["total"], found["settled"]) == (1, 0)


def test_headings_that_replaced_the_templates_are_named():
    doc = "## Our approach\nDone.\n\n## Budget\n<!-- open -->\n"
    found = progress.progress(doc, "---\nfacilitation_order: [approach, budget]\n---\n")
    assert (found["missing"], found["extra"]) == (["approach"], ["Our approach"])


def test_all_settled_has_no_place():
    found = progress.progress("## Goal\nDone.\n")
    assert found["place"] is None
    assert found["settled"] == 1 and found["open_markers"] == 0
    assert not {"next_phase", "load", "required_sequence"}.intersection(found)


def test_open_sections_omit_finalize_gate():
    found = progress.progress(DOC, TEMPLATE)
    assert "next_phase" not in found
    assert "load" not in found
    assert "required_sequence" not in found


def test_empty_document_does_not_trigger_finalize():
    found = progress.progress("")
    assert found["total"] == 0
    assert "next_phase" not in found


def test_companions_tracked_when_declared(tmp_path, project, capsys):
    doc = tmp_path / "brief-alpha.md"
    doc.write_text("## Goal\nDone.\n", encoding="utf-8")
    tpl = tmp_path / "template.md"
    tpl.write_text(
        '---\ntemplate: brief\nfacilitation_order: [goal]\ncompanions: [CAST.md, "{id}-{slug}-notes.md"]\n---\n',
        encoding="utf-8",
    )
    (tmp_path / "CAST.md").write_text("# Cast\n", encoding="utf-8")
    assert progress.main(["--project-root", project, str(doc), str(tpl)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert "next_phase" not in out
    assert out["companions"] == {
        "expected": ["CAST.md", "brief-alpha-notes.md"],
        "present": ["CAST.md"],
        "missing": ["brief-alpha-notes.md"],
    }


def test_companions_omitted_when_undeclared(tmp_path, project, capsys):
    (tmp_path / "d.md").write_text("## Goal\nDone.\n", encoding="utf-8")
    (tmp_path / "t.md").write_text("---\ntemplate: t\nfacilitation_order: [goal]\n---\n", encoding="utf-8")
    assert progress.main(["--project-root", project, str(tmp_path / "d.md"), str(tmp_path / "t.md")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert "companions" not in out


def test_help_exits_zero():
    import pytest

    with pytest.raises(SystemExit) as exc:
        progress.main(["--help"])
    assert exc.value.code == 0


def test_main_prints_json_and_a_missing_file_exits_2(tmp_path, project, capsys):
    (tmp_path / "d.md").write_text(DOC)
    (tmp_path / "t.md").write_text(TEMPLATE)
    assert progress.main(["--project-root", project, str(tmp_path / "d.md"), str(tmp_path / "t.md")]) == 0
    assert json.loads(capsys.readouterr().out)["settled"] == 2
    assert progress.main(["--project-root", project, str(tmp_path / "nope.md")]) == 2


def test_a_byte_order_mark_does_not_hide_the_templates_order(tmp_path, project, capsys):
    (tmp_path / "d.md").write_text(DOC, encoding="utf-8-sig")
    (tmp_path / "t.md").write_text(TEMPLATE, encoding="utf-8-sig")
    assert progress.main(["--project-root", project, str(tmp_path / "d.md"), str(tmp_path / "t.md")]) == 0
    assert json.loads(capsys.readouterr().out)["place"] == 2


def test_runs_without_project_root_or_shared_scripts(tmp_path):
    (tmp_path / "d.md").write_text(DOC)
    result = subprocess.run(
        [sys.executable, str(SCRIPT), str(tmp_path / "d.md")],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["total"] == 4


def test_open_extra_heading_counts_and_markers_outside_the_outline_remain_visible():
    report = progress.progress(
        "<!-- open: top -->\n## Table of Contents\n<!-- open -->\n## A\nDone.\n## B\n<!-- open -->",
        "---\nfacilitation_order: [a]\n---\n",
    )
    assert report["open_markers"] == 3
    assert report["extra"] == report["open"] == ["B"]
    assert (report["total"], report["settled"], report["place"]) == (2, 1, 2)
    assert "next_phase" not in report


@pytest.mark.parametrize("body", ["", "# Just a title\n", "---\nstatus: draft\n---\n", "## A\n<!-- open -->"])
def test_no_substantive_content_is_distinct_from_heading_free_work(body):
    assert progress.progress(body)["content"] == "empty"
    report = progress.progress("Walk away. Reconsider after two paying orders.")
    assert report["content"] == "unsectioned"
    assert report["total"] == 0 and "next_phase" not in report


@pytest.mark.parametrize("bad", [b"---\na: [\n---\nContent", b"---\na: unfinished\n", b"\xff"])
@pytest.mark.parametrize("which", [0, 1])
def test_bad_metadata_or_encoding_in_either_input_is_a_json_error(tmp_path, capsys, bad, which):
    files = [tmp_path / name for name in ("record.md", "template.md")]
    for path in files:
        path.write_text("Plain Markdown.")
    files[which].write_bytes(bad)
    assert progress.main(list(map(str, files))) == 2
    result = json.loads(capsys.readouterr().out)
    assert result.keys() == {"error"} and ("UTF-8" in result["error"] or "frontmatter" in result["error"])


def test_heading_parity_with_template_resolution():
    source = SCRIPT.parents[2] / "bmad/scripts/list_templates.py"
    sys.path.insert(0, str(source.parent))
    try:
        spec = importlib.util.spec_from_file_location("catalog_parity", source)
        listing = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(listing)
    finally:
        sys.path.pop(0)
    body = """## Table of Contents
  ## Café — What's next? ##
Some facts.
<!--
## Hidden
<!-- open -->
~~~
## Fenced
<!-- open -->
~~~
````md
```
## Still fenced
````
## C#
First appearance.
## C#
<!-- open -->
"""
    order = listing.section_ids(body)
    assert order == ["café--whats-next", "c", "c"]
    found = progress.structure(body, list(dict.fromkeys(order)))
    assert found["total"] == 2 and not found["missing"] and not found["extra"]
    assert found["open"] == ["C#"] and found["open_markers"] == 1


@pytest.mark.parametrize("level", range(1, 7))
def test_headings_alone_are_empty(level):
    assert progress.progress("# Title\n## Scope\n" + "#" * level + "\tConstraints")["content"] == "empty"


def test_inline_code_examples_are_not_markers():
    body = "Use `<!-- open -->` and ``<!-- settled out: example -->``. <!-- open: real -->"
    report = progress.progress(body)
    assert report["open_markers"] == 1
    assert report["omissions"] == []
    assert progress.progress(body, authoring=True)["open"] == ["real"]


def test_marker_on_heading_is_counted_without_changing_its_identity():
    report = progress.progress("## Decision <!-- open -->\nTentative.", "---\nfacilitation_order: [decision]\n---")
    assert report["open"] == ["Decision"]
    assert report["open_markers"] == 1 and not report["missing"] and not report["extra"]


def test_authoring_uses_named_work_independently_of_headings_and_fenced_examples(tmp_path):
    path = tmp_path / "template-practice.md"
    path.write_text(
        "---\ntemplate: practice\ndescription: Rehearse.\n---\n"
        "<!-- open: Trial the exit cue -->\n## Character\nBe a listener.\n"
        "## Output\n```markdown\n## Plan\n<!-- open: an example -->\n```\n"
        "<!-- open: Check owner --> <!-- open -->\n"
    )
    result = subprocess.run(
        [sys.executable, "-B", SCRIPT, path, "--authoring"], capture_output=True, text=True, check=True
    )
    assert json.loads(result.stdout) == {
        "open": ["Trial the exit cue", "Check owner"],
        "unnamed": 1,
        "open_markers": 3,
        "omissions": [],
    }
    assert progress.progress("Follow the last exchange.", TEMPLATE, authoring=True)["open"] == []


@pytest.mark.parametrize("directory", ["../outside", "link"])
def test_companion_escape_has_no_inventory(tmp_path, capsys, directory):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "notes.md").write_text("Private.")
    folder = tmp_path / "run"
    folder.mkdir()
    if directory == "link":
        try:
            (folder / directory).symlink_to(outside, target_is_directory=True)
        except OSError:
            pytest.skip("Directory symlinks unavailable")
    doc, template = folder / "doc.md", folder / "template.md"
    doc.write_text("Draft.")
    template.write_text(f"---\ncompanions: [{directory}/notes.md]\n---\n")
    assert progress.main([str(doc), str(template)]) == 2
    result = json.loads(capsys.readouterr().out)
    assert set(result) == {"error"}
    assert "document folder" in result["error"]
