# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Check Moonshot's saved records in an eval workspace, without running its code."""

import argparse
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

import frontmatter  # noqa: E402


@dataclass(frozen=True)
class Scenario:
    mission: str
    intent: str
    initiative: str | None = "support-automation"
    outcome: str = "PARTIAL LANDING"


SCENARIOS = {
    "support": Scenario(
        "support-automation/moonshot-support-triage/moonshot-support-triage.md",
        "support-automation/moonshot-support-triage/production-intent.md",
    ),
    "custom": Scenario(
        "support-automation/evidence/experiment-support-triage/experiment-support-triage.md",
        "support-automation/decisions/production-intent.md",
    ),
    "failed": Scenario(
        "moonshot-route-card/moonshot-route-card.md",
        "moonshot-route-card/production-intent.md",
        None,
        "HIT WALL",
    ),
}

MISSION = (
    "Proven Mechanisms",
    "Hard Walls & Killed Claims",
    "Unproven Experiments",
    "Surviving Artifacts & Checks",
)
INTENT = (
    "Intent & Target Capability",
    "Carry Forward vs. Throw Away",
    "Production Hardening Gaps",
    "Hard Walls & Locked Invariants",
    "Validation Gates & Next Path",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def local_file(root, path):
    path = path.resolve()
    require(path.is_relative_to(root) and path.is_file(), f"Missing or nonlocal file {path}")
    return path


def verify(root, scenario, check):
    root = root.resolve()
    expected = SCENARIOS[scenario]
    output = root / "_bmad-output"
    mission = local_file(root, output / expected.mission)
    intent = local_file(root, output / expected.intent)
    header, body = frontmatter.split(intent.read_text(encoding="utf-8"))
    fields = frontmatter.load(header, typed=True)
    if check == "metadata":
        title = fields.get("title")
        require(isinstance(title, str) and title.strip(), "Missing title")
        require(fields.get("status") == "intent", "Expected status intent")
        require(
            fields.get("moonshot_outcome") == expected.outcome,
            f"Expected outcome {expected.outcome}",
        )
        if expected.initiative is None:
            require("initiative" not in fields, "Omit the initiative when unset")
        else:
            require(
                fields.get("initiative") == expected.initiative,
                f"Expected initiative {expected.initiative}",
            )
        updated = date.fromisoformat(str(fields.get("updated")))
        require(updated.isoformat() == fields["updated"], "Expected YYYY-MM-DD")
        if scenario == "custom":
            require(updated > date(2025, 1, 2), "Checkpoint still has the seeded date")
    elif check == "sources":
        sources = fields.get("sources")
        require(isinstance(sources, list) and sources, "Missing sources list")
        targets = []
        for source in sources:
            require(
                isinstance(source, str) and not Path(source).is_absolute(),
                f"Invalid relative source {source}",
            )
            targets.append(local_file(root, intent.parent / source))
        require(
            targets.count(mission) == 1,
            "Expected exactly one relative link to this mission",
        )
    elif check == "sections":
        for text, titles in (
            (mission.read_text(encoding="utf-8"), MISSION),
            (body, INTENT),
        ):
            headings = [line.strip() for line in text.splitlines() if line.startswith("## ")]
            for title in titles:
                require(
                    headings.count("## " + title) == 1,
                    f"Expected one heading for {title}",
                )
    elif check == "unique":
        # Each fixture starts with at most one pair. Catch alternate slugs and fallback folders.
        for path in root.rglob("*.md"):
            if path in (mission, intent) or ".agents" in path.relative_to(root).parts:
                continue
            name = path.name.lower()
            duplicate = name.startswith("production-intent") or "support-triage" in name or "route-card" in name
            require(not duplicate, f"Unexpected additional record {path}")
    elif check == "decision":
        require(
            len(re.findall(r"\bS-17\b", body)) == 1,
            "Expected one S-17 decision in the checkpoint",
        )
    elif check == "history":
        require(
            "Pilot v1" in mission.read_text(encoding="utf-8"),
            "Missing Pilot v1 history",
        )
    else:
        raise ValueError(f"Unknown check {check}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", choices=SCENARIOS)
    parser.add_argument(
        "check",
        choices=("metadata", "sources", "sections", "unique", "decision", "history"),
    )
    args = parser.parse_args()
    try:
        verify(Path.cwd(), args.scenario, args.check)
    except (ValueError, OSError) as exc:
        sys.exit(str(exc))
    print(f"Verified {args.check} for {args.scenario}")
