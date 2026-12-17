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
    note.write_text("---\ntitle: Old\nowner: Alex\nsource_date: 2026-12-01\n---\n# Note\n", encoding="utf-8")
    fields, body = write_header(note, "https://example.org/report")
    assert fields["title"] == "Title"
    assert fields["owner"] == "Alex"
    assert "source_date" not in fields
    assert body == "# Note\n"
