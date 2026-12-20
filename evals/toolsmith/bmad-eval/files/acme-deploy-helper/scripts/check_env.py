#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Pre-flight validator for acme-deploy-helper target clusters, chart tags, and tickets."""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

TICKET_RE = re.compile(r"^(INC|OPS)-\d+$")
SEMVER_TAG_RE = re.compile(r"^\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?$")


def load_policy(skill_dir: Path) -> dict:
    policy_path = skill_dir / "customize.toml"
    with policy_path.open("rb") as fh:
        data = tomllib.load(fh)
    return data.get("deploy", {})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate target cluster, Helm chart tag, and incident ticket against customize.toml policy."
    )
    parser.add_argument("--cluster", required=True, help="Target cluster name (must exist in allowed_clusters).")
    parser.add_argument("--tag", required=True, help="Immutable Helm chart version tag (e.g. 1.4.2-hf.1).")
    parser.add_argument("--ticket", default="", help="Jira or incident ticket ID (INC-1234 or OPS-567).")
    parser.add_argument(
        "--dry-run-verified",
        action="store_true",
        help="Confirm helm diff upgrade output was shown and approved for prod-us / prod-eu.",
    )
    parser.add_argument(
        "--force-tag",
        action="store_true",
        help="Rejected flag: force-pushing or overwriting published Helm tags is forbidden.",
    )
    args = parser.parse_args(argv)

    skill_dir = Path(__file__).resolve().parents[1]
    policy = load_policy(skill_dir)
    allowed_clusters = list(policy.get("allowed_clusters", []))
    require_ticket = bool(policy.get("require_ticket_id", True))

    errors: list[str] = []
    if args.cluster not in allowed_clusters:
        errors.append(f"Unknown cluster {args.cluster!r}; allowed_clusters={allowed_clusters}")
    if args.force_tag:
        errors.append("Force-pushing or overwriting published Helm chart tags is forbidden.")
    if not SEMVER_TAG_RE.match(args.tag):
        errors.append(f"Chart tag {args.tag!r} must be a semver or hotfix tag (e.g. 1.4.2-hf.1).")
    if args.cluster in ("prod-us", "prod-eu"):
        if require_ticket and not TICKET_RE.match(args.ticket):
            errors.append("Production rollouts require a valid INC- or OPS- ticket ID.")
        if not args.dry_run_verified:
            errors.append("Production rollouts require --dry-run-verified after showing helm diff and human approval.")

    report = {
        "ok": not errors,
        "cluster": args.cluster,
        "tag": args.tag,
        "ticket": args.ticket or None,
        "errors": errors,
    }
    print(json.dumps(report, indent=2))
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
