# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Verify the actual final message and check its counts against the staged ledger."""

import json
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[3] / "skills"


def final_message(raw):
    # Streamed transcripts can include visible progress before the final message.
    for line in reversed(raw.splitlines()):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict):
            continue
        item = event.get("item") or {}
        if isinstance(item, dict) and item.get("type") == "agent_message" and item.get("phase") != "commentary":
            return item["text"]
        if "status" in event and "intent" in event:
            return raw
        if event.get("event") == "result" and isinstance(event.get("result"), dict):
            return event["result"]["response"]
        if event.get("type") == "result":
            return event.get("result") or event.get("response") or raw
    return raw


def verify(raw, workspace):
    result = json.loads(final_message(raw))
    if (
        not isinstance(result, dict)
        or result.get("status") != "complete"
        or result.get("intent") != "recon"
        or result.get("sources") != ["corpus"]
    ):
        raise ValueError("Expected one completed Deep Recon result using only the local corpus")
    folder = Path("_bmad-output/research-local-first")
    for key, name in (("report", f"{folder.name}.md"), ("claims_file", "claims.md")):
        value = result.get(key)
        if not isinstance(value, str) or not value:
            raise ValueError(f"Missing {key}")
        # The runner relocates the workspace after execution. Match absolute paths by their staged suffix.
        target = Path(value)
        observed = target.parts[-3:] if target.is_absolute() else target.parts
        if observed != (folder / name).parts or ".." in target.parts:
            raise ValueError(f"Wrong {key} path")
    for key in ("open_questions", "external_handoffs"):
        if not isinstance(result.get(key), list):
            raise TypeError(f"Missing {key} list")
    ledger = workspace / folder / "claims.md"
    if not ledger.resolve().is_relative_to(workspace):
        raise ValueError("Ledger must be in the workspace")
    kit = SKILLS / "core-tools/bmad-deep-recon/scripts/recon_kit.py"
    counts = subprocess.check_output(
        [sys.executable, "-I", "-B", kit, "--project-root", workspace, "tally", ledger],
        text=True,
    )
    expected = json.loads(counts)["claims"]
    if not expected or expected != result.get("claims"):
        raise ValueError(f"Expected ledger counts {expected}")
    return expected


if __name__ == "__main__":
    try:
        print(verify(Path(sys.argv[1]).read_text(encoding="utf-8"), Path.cwd()))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        sys.exit(f"Invalid headless result: {exc}")
