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


def combine(note, *children, success=True):
    if not note.exists():
        note.write_bytes(b"Summary\r\n")
    cmd = [sys.executable, SCRIPTS / "set_frontmatter.py", note, "--title", "Summary", "--description", "Synopsis"]
    for child in children:
        cmd.extend(["--source-note", child])
    proc = subprocess.run(cmd, capture_output=True)
    assert proc.returncode == (0 if success else 2), proc.stderr
    return frontmatter.load(frontmatter.split(note.read_text(encoding="utf-8"))[0])


def test_hierarchical_provenance_at_scale(tmp_path):
    leaves = tmp_path / "leaves"
    leaves.mkdir()
    groups = []
    for i in range(5):
        children = []
        for j in range(28):
            source = tmp_path / f"raw {i}-{j}.md"
            source.touch()
            child = leaves / f"child {i}-{j}.md"
            child.write_text(
                frontmatter.dump(
                    dict(source="../" + source.name, distilled="2026-06-01", title="Child", description="Memo")
                )
                + "Body",
                encoding="utf-8",
            )
            children.append(child)
        group = tmp_path / f"group-{i}.md"
        fields = combine(group, *children, children[0])
        assert len(fields["notes"]) == len(fields["sources"]) == 28
        assert fields["sources"][0] == f"raw {i}-0.md"
        original = group.read_bytes()
        assert b"notes:\r\n- " in original
        combine(group, *children)
        assert group.read_bytes() == original
        groups.append(group)
    master = tmp_path / "master.md"
    fields = combine(master, *groups)
    assert fields["notes"] == [p.name for p in groups]
    assert "sources" not in fields
    assert master.stat().st_size < 1000
    old = groups[0].read_bytes()
    combine(groups[0], master, groups[1], success=False)
    assert groups[0].read_bytes() == old
    combine(master, groups[0], groups[0], success=False)


def test_metadata_defaults_protect_existing_and_reserved(tmp_path):
    note = tmp_path / "note.md"
    note.write_bytes(b"---\nowner: Alex\n---\nBody")
    cmd = [
        sys.executable,
        SCRIPTS / "set_frontmatter.py",
        note,
        "--title",
        "Note",
        "--description",
        "Memo",
        "--source",
        "https://example.org",
        "--default",
        "owner=Pat",
        "--default",
        "type=notes",
    ]
    subprocess.run(cmd, check=True)
    fields = frontmatter.load(frontmatter.split(note.read_text(encoding="utf-8"))[0])
    assert (fields["owner"], fields["type"]) == ("Alex", "notes")
    assert subprocess.run([*cmd, "--default", "source=other"], capture_output=True).returncode == 2
