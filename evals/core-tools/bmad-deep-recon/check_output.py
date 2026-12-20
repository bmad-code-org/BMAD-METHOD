# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Grade a saved case from its cwd. Use trusted helpers and fixtures from the checkout."""

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parents[2] / "skills/core-tools/bmad-deep-recon/scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True

import recon_kit  # noqa: E402
from files.make_orders import generate  # noqa: E402

COMMIT = "4eda38ba1684ca99fc29044e0b4179f020e3052f"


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
    response = response.strip().removesuffix("```").rstrip()
    for match in re.finditer(r"\{", response):
        try:
            return json.loads(response[match.start() :])
        except json.JSONDecodeError:
            continue
    raise ValueError("missing final JSON object")


def check_repository(check, report):
    # The runner deliberately omits .git when saving cwd.
    with tempfile.TemporaryDirectory() as temp:
        repo = Path(temp) / "pristine"
        subprocess.run(["git", "clone", "-q", HERE / "files/codebase/jobqueue.bundle", repo], check=True)
        if check == "anchors":
            args = ["anchors", str(report), "--repo", str(repo), "--at", COMMIT]
            require(recon_kit.main(args) == 0, "unresolved code citation")
            require(COMMIT[:7] in report.read_text(encoding="utf-8"), "no citation at the pinned commit")
        else:
            for path in repo.rglob("*"):
                rel = path.relative_to(repo)
                if ".git" not in rel.parts and path.is_file():
                    require(path.read_bytes() == (Path("target-repo") / rel).read_bytes(), f"changed {rel}")


def check_output(check):
    if check == "large":
        with tempfile.TemporaryDirectory() as temp:
            expected = Path(temp) / "orders.csv"
            generate(expected)
            require(expected.read_bytes() == Path("orders.csv").read_bytes(), "generated input changed")
        return
    folders = list(Path("_bmad-output").glob("research-*"))
    require(len(folders) == 1, f"expected one research folder, found {len(folders)}")
    folder = folders[0]
    report = folder / f"{folder.name}.md"
    ledger = (folder / "claims.md").read_text(encoding="utf-8")
    fields, body = recon_kit.frontmatter.split(report.read_text(encoding="utf-8"))
    meta = recon_kit.frontmatter.load(fields, typed=True)
    totals = recon_kit.tally_text("claims.md", ledger)
    counts = totals["claims"]
    if check == "report":
        require(meta.get("status") == "complete" and body.strip(), "empty or unfinished report")
        require(meta.get("created") and meta.get("updated"), "missing report dates")
        require((folder / "brief.md").read_text(encoding="utf-8").strip(), "empty brief")
    elif check == "ledger":
        require(counts.get("verified", 0) > 0, "no verified claims")
        require(meta.get("claims") == counts, f"report counts differ from {counts}")
    elif check == "closing-json":
        result = closing_json(Path("../transcript.jsonl"))
        require(result["status"] == "complete" and result["claims"] == counts, "wrong status or tally")
        for key, path in [("report", report), ("claims_file", folder / "claims.md")]:
            require(Path(result[key]).parts[-3:] == path.parts, f"incorrect {key}")
        for sources in (result["sources"], meta["sources"]):
            require(isinstance(sources, list) and all(isinstance(s, str) for s in sources), "expected source names")
        require(set(result["sources"]) == set(meta["sources"]), "closing sources differ")
    elif check in ("corpus", "codebase", "web"):
        require(isinstance(meta["sources"], list) and check in meta["sources"], f"missing source: {check}")
        if check == "codebase":
            require(meta["commit"] == COMMIT and meta["branch"] == "main", "wrong revision")
        if check == "corpus":
            require(meta.get("corpus_paths"), "missing corpus paths")
    elif check == "currency":
        for text in [body, ledger]:
            for amount in ["1655", "2960"]:
                require(
                    re.search(rf"(?<![\d,]){amount}\b", re.sub(r"(?<=\d),(?=\d)", "", text)), f"missing {amount} USD"
                )
    elif check == "provenance":
        require(totals["by_type"].get("source"), "missing source log")
    elif check == "resume":
        original = HERE / "files/resume"
        require(folder.name == "research-contract", "created a different run")
        require(ledger.startswith((original / "claims.md").read_text(encoding="utf-8")), "rewrote ledger")
        require(counts.get("verified", 0) >= 2, "missing new verified claim")
    elif check == "quick-source-limit":
        sources = len(recon_kit.appendix_rows(body))
        require(sources <= 10, f"quick report cites {sources} sources, maximum 10")
    elif check == "citations":
        require("## Source appendix" in body and "## Staleness map" in body, "missing web sections")
        require(recon_kit.appendix_rows(body), "no web sources")
        require(recon_kit.main(["citations", str(report), "--web"]) == 0, "broken citations")
    elif check in ("anchors", "repository"):
        check_repository(check, report)
    else:
        raise ValueError(f"unknown check {check}")


if __name__ == "__main__":
    try:
        check_output(sys.argv[1])
    except (KeyError, OSError, ValueError) as exc:
        sys.exit(f"{sys.argv[1]}: {exc}")
