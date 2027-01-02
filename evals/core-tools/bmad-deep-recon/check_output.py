# /// script
# requires-python = ">=3.11"
# ///
"""Grade a saved case from its cwd. Use trusted helpers and fixtures from the checkout."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True

from files.make_orders import generate  # noqa: E402


def require(ok, message):
    if not ok:
        raise ValueError(message)


def closing_json(transcript):
    response = ""
    for line in transcript.read_text(encoding="utf-8").split("\n"):
        if not line.strip():
            continue
        event = json.loads(line)
        if event.get("event") == "result":
            response = event["result"]["response"]
        if event.get("type") == "result" and isinstance(event.get("result"), str):
            response = event["result"]
        item = event.get("item", {})
        if event.get("type") == "item.completed" and item.get("type") == "agent_message":
            response = item["text"]
    result = json.loads(response)
    require(isinstance(result, dict), "expected one JSON object")
    return result


def clone_fixture(destination):
    # A worktree commit hook can pass its own index to the fixture checkout.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run(["git", "clone", "-q", HERE / "files/codebase/jobqueue.bundle", destination], check=True, env=env)


def check_repository():
    # The runner deliberately omits .git when saving cwd.
    def files(root):
        return {p.relative_to(root) for p in root.rglob("*") if ".git" not in p.parts and p.is_file()}

    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp) / "pristine"
        clone_fixture(repo)
        target = Path("target-repo")
        original = files(repo)
        require(files(target) == original, "checkout files added or removed")
        for rel in original:
            require((repo / rel).read_bytes() == (target / rel).read_bytes(), f"changed {rel}")


def nonempty(path):
    return not path.is_symlink() and path.is_file() and path.read_text(encoding="utf-8").strip()


def check_output(check, prior_folder=None):
    if check == "large":
        with tempfile.TemporaryDirectory() as temp:
            expected = Path(temp) / "orders.csv"
            generate(expected)
            require(expected.read_bytes() == Path("orders.csv").read_bytes(), "generated input changed")
        return
    if check == "repository":
        check_repository()
        return
    if check == "blocked-json":
        result = closing_json(Path("../transcript.jsonl"))
        require(result.get("status") == "blocked", "expected blocked status")
        questions = result.get("open_questions")
        require(isinstance(questions, list) and questions, "missing blocker")
        require(not result.get("report") and not result.get("note"), "unexpected output paths")
        return
    if check not in ("closing-json", "code-json", "update"):
        raise ValueError(f"unknown check {check}")

    reports = list(Path("_bmad-output").glob("research-*/*.html"))
    expected = 2 if check == "update" else 1
    require(len(reports) == expected, f"expected {expected} HTML report(s), found {len(reports)}")
    for path in reports:
        require(path.stem == path.parent.name, "report must match its folder name")
        require(not path.parent.is_symlink() and nonempty(path), "empty report or linked output")
        if prior_folder:
            require(path.parent != Path(prior_folder), "reused prior folder")
    if check == "update":
        for path in reports:
            require(any(nonempty(note) for note in path.parent.glob("*.md")), "missing adjacent note")
        return

    result = closing_json(Path("../transcript.jsonl"))
    require(result["status"] == "complete", "report incomplete")
    require(isinstance(result["open_questions"], list), "expected a list of open questions")
    # An absolute path in the original run has a different workspace prefix from this copy.
    saved = Path(result["report"])
    report = reports[0]
    require((saved.parts[-3:] if saved.is_absolute() else saved.parts) == report.parts, "wrong report path")
    if check == "code-json" or result.get("note"):
        require(result.get("note"), "missing note path")
        note = Path(result["note"])
        parent = note.parent.parts[-2:] if note.is_absolute() else note.parent.parts
        require(parent == report.parent.parts and note.suffix == ".md", "wrong note path")
        if saved.is_absolute() and note.is_absolute():
            require(saved.parent == note.parent, "wrong note path")
        require(nonempty(report.parent / note.name), "missing or empty note")


if __name__ == "__main__":
    try:
        check_output(*sys.argv[1:])
    except (KeyError, OSError, TypeError, ValueError) as exc:
        sys.exit(f"{sys.argv[1]}: {exc}")
