"""Create and update a distilled note's frontmatter."""

import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-distill/scripts"
sys.path.insert(0, str(SCRIPTS))

import frontmatter  # noqa: E402


def write_header(note, source):
    command = [sys.executable, SCRIPTS / "set_frontmatter.py", note]
    subprocess.run([*command, "--title", "Title", "--description", "Summary", "--source", source], check=True)
    header, body = frontmatter.split(note.read_bytes().decode("utf-8"))
    return frontmatter.load(header), body


def test_create(tmp_path):
    source = tmp_path / "source.md"
    source.touch()
    note = tmp_path / "notes" / "note.md"
    note.parent.mkdir()
    original = b"# Note\r\n\r\nBody without a final newline"
    note.write_bytes(original)
    fields, body = write_header(note, source)
    assert fields["source"] == "../source.md"
    assert body.encode() == original


def test_update(tmp_path):
    note = tmp_path / "note.md"
    note.write_bytes(b"---\ntitle: Old\nowner: Alex\nsource_date: 2026-12-01\n---\n# Note\n")
    fields, body = write_header(note, "https://example.org/report")
    assert fields["title"] == "Title"
    assert fields["owner"] == "Alex"
    assert "source_date" not in fields
    assert body == "# Note\n"


def combine(overview, *children):
    if not overview.exists():
        overview.write_bytes(b"# Overview\r\n")
    command = [
        sys.executable,
        SCRIPTS / "set_frontmatter.py",
        overview,
        "--title",
        "Overview",
        "--description",
        "Summary",
    ]
    for child in children:
        command.extend(["--source-note", child])
    subprocess.run(command, check=True)
    header, body = frontmatter.split(overview.read_bytes().decode("utf-8"))
    assert body == "# Overview\r\n"
    return frontmatter.load(header)


def test_overview_links_to_notes_and_originals(tmp_path):
    notes = tmp_path / "notes"
    notes.mkdir()
    for name in ("first report.md", "second.md"):
        source = tmp_path / name
        source.touch()
        note = notes / name
        note.write_text("Body", encoding="utf-8")
        write_header(note, source)
    fields = combine(tmp_path / "overview.md", notes / "first report.md", notes / "second.md")
    assert fields["notes"] == ["notes/first report.md", "notes/second.md"]
    assert fields["sources"] == ["first report.md", "second.md"]


def test_combine_overviews_rebases_and_deduplicates_originals(tmp_path):
    groups = tmp_path / "groups"
    groups.mkdir()
    leaves = []
    for i in range(6):
        source = tmp_path / f"raw {i}.md"
        source.touch()
        leaf = groups / f"leaf-{i}.md"
        leaf.write_bytes(b"Body")
        write_header(leaf, source)
        leaves.append(leaf)
    first, second = groups / "first.md", groups / "second.md"
    combine(first, *leaves[:4])
    combine(second, *leaves[3:])
    master = tmp_path / "master.md"
    fields = combine(master, first, second)
    assert fields["sources"] == [f"raw {i}.md" for i in range(6)]
    assert fields["notes"] == ["groups/first.md", "groups/second.md"]
    original = master.read_bytes()
    assert b"sources:\r\n- raw 0.md" in original
    combine(master, first, second)
    assert master.read_bytes() == original
