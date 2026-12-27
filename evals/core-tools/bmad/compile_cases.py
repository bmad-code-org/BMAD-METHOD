#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Compile sandbox-specific `suites/*.csv` tables (from `suites.toml`) into `bmad-eval` JSONs.

Usage:
  uv run evals/core-tools/bmad/compile_cases.py
  uv run evals/core-tools/bmad/compile_cases.py --check
  uv run evals/core-tools/bmad/compile_cases.py --suite agent-direct-help
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

HERE = Path(__file__).resolve().parent
DEFAULT_MANIFEST = HERE / "suites.toml"
DEFAULT_JSON = HERE / "cases.json"

CORE_SCRIPTS = [
    {"from": "skills/core-tools/bmad/scripts/bmod_utils.py", "to": "_bmad/scripts/bmod_utils.py"},
    {"from": "skills/core-tools/bmad/scripts/knowledge.py", "to": "_bmad/scripts/knowledge.py"},
    {"from": "skills/core-tools/bmad/scripts/frontmatter.py", "to": "_bmad/scripts/frontmatter.py"},
    {"from": "skills/core-tools/bmad/scripts/list_templates.py", "to": "_bmad/scripts/list_templates.py"},
    {"from": "skills/core-tools/bmad/scripts/config_utils.py", "to": "_bmad/scripts/config_utils.py"},
    {"from": "skills/core-tools/bmad/scripts/resolve_config.py", "to": "_bmad/scripts/resolve_config.py"},
    {"from": "skills/core-tools/bmad/scripts/resolve_customization.py", "to": "_bmad/scripts/resolve_customization.py"},
    {"from": "skills/core-tools/bmad/scripts/render_skill.py", "to": "_bmad/scripts/render_skill.py"},
    {"from": "skills/core-tools/bmad/scripts/roster.py", "to": "_bmad/scripts/roster.py"},
]
METHOD_SCRIPTS = [
    *CORE_SCRIPTS,
    {"from": "skills/method/bmod-method/scripts/tickets.py", "to": "_bmad/method/scripts/tickets.py"},
]

CORE_SKILLS = [
    "skills/core-tools/bmod-core-tools",
    "skills/core-tools/bmad-advanced-elicitation",
    "skills/core-tools/bmad-brainstorming",
    "skills/core-tools/bmad-customize",
    "skills/core-tools/bmad-deep-recon",
    "skills/core-tools/bmad-distill",
    "skills/core-tools/bmad-facilitate",
    "skills/core-tools/bmad-forge-idea",
    "skills/core-tools/bmad-party-mode",
    "skills/core-tools/bmad-review",
    "skills/core-tools/bmad-shard-pro",
]
METHOD_SKILLS = [
    "skills/method/bmod-method",
    "skills/method/bmad-agent-analyst",
    "skills/method/bmad-agent-architect",
    "skills/method/bmad-agent-dev",
    "skills/method/bmad-agent-pm",
    "skills/method/bmad-agent-po",
    "skills/method/bmad-agent-ux-designer",
    "skills/method/bmad-build",
    "skills/method/bmad-build-auto",
    "skills/method/bmad-code-review",
    "skills/method/bmad-project-context",
    "skills/method/bmad-retrospective",
    "skills/method/bmad-walkthrough",
]
TOOLSMITH_SKILLS = [
    "skills/toolsmith/bmod-toolsmith",
    "skills/toolsmith/bmad-eval",
    "skills/toolsmith/bmad-toolsmith",
]
FOUNDER_SKILLS = ["skills/founder/bmad-founder-agent-advisor"]
CREATIVE_SKILLS = ["skills/creative/bmad-creative-agent-director"]
ALL_BUNDLED_SKILLS = [*CORE_SKILLS, *METHOD_SKILLS, *TOOLSMITH_SKILLS, *FOUNDER_SKILLS, *CREATIVE_SKILLS]

MODULE_PRESETS: dict[str, list[str]] = {
    "core": CORE_SKILLS,
    "method": METHOD_SKILLS,
    "toolsmith": TOOLSMITH_SKILLS,
    "founder": FOUNDER_SKILLS,
    "creative": CREATIVE_SKILLS,
    "all": ALL_BUNDLED_SKILLS,
    "slots-sec": [
        "evals/core-tools/bmad/files/mods/slots-sec/bmod-sec",
        "evals/core-tools/bmad/files/mods/slots-sec/sec-threat-model",
    ],
    "org-acme": [
        "evals/core-tools/bmad/files/mods/org-acme/bmod-acme",
        "evals/core-tools/bmad/files/mods/org-acme/acme-arch-review",
    ],
    "legacysec": [
        "evals/core-tools/bmad/files/mods/legacy-sec/bmod-legacysec",
        "evals/core-tools/bmad/files/mods/legacy-sec/legacy-scan",
    ],
    "scale10": [
        "evals/core-tools/bmad/files/mods/scale10/bmod-m6",
        "evals/core-tools/bmad/files/mods/scale10/m6-audit",
        "evals/core-tools/bmad/files/mods/scale10/m6-report",
        "evals/core-tools/bmad/files/mods/scale10/bmod-m7",
        "evals/core-tools/bmad/files/mods/scale10/m7-audit",
        "evals/core-tools/bmad/files/mods/scale10/m7-report",
        "evals/core-tools/bmad/files/mods/scale10/bmod-m8",
        "evals/core-tools/bmad/files/mods/scale10/m8-audit",
        "evals/core-tools/bmad/files/mods/scale10/m8-report",
        "evals/core-tools/bmad/files/mods/scale10/bmod-m9",
        "evals/core-tools/bmad/files/mods/scale10/m9-audit",
        "evals/core-tools/bmad/files/mods/scale10/m9-report",
        "evals/core-tools/bmad/files/mods/scale10/bmod-m10",
        "evals/core-tools/bmad/files/mods/scale10/m10-audit",
        "evals/core-tools/bmad/files/mods/scale10/m10-report",
    ],
}

WORKSPACE_PRESETS: dict[str, list[dict[str, str]]] = {
    "": CORE_SCRIPTS,
    "method-empty": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-method.toml", "to": "_bmad/config.toml"},
    ],
    "state-unadopted": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-payments.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/unadopted/initiative-payments.md",
            "to": "_bmad-output/initiative-payments/initiative-payments.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/unadopted/research-psp/research-psp.md",
            "to": "_bmad-output/initiative-payments/research-psp/research-psp.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/unadopted/tickets/tickets.toml",
            "to": "_bmad-output/initiative-payments/tickets/tickets.toml",
        },
    ],
    "state-unsliced": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-billing.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/unsliced/initiative-billing.md",
            "to": "_bmad-output/initiative-billing/initiative-billing.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/unsliced/tickets/tickets.toml",
            "to": "_bmad-output/initiative-billing/tickets/tickets.toml",
        },
    ],
    "state-unrefined": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/unrefined/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/unrefined/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
    ],
    "state-refined-unsliced": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/refined-unsliced/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/refined-unsliced/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
    ],
    "state-ready": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/ready/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/ready/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
        {
            "from": "evals/core-tools/bmad/files/states/ready/tickets/story-guest-cart.md",
            "to": "_bmad-output/epic-checkout/tickets/story-guest-cart.md",
        },
    ],
    "state-blocked": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/blocked/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/blocked/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
        {
            "from": "evals/core-tools/bmad/files/states/blocked/tickets/story-apple-pay.md",
            "to": "_bmad-output/epic-checkout/tickets/story-apple-pay.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/blocked/tickets/story-receipt.md",
            "to": "_bmad-output/epic-checkout/tickets/story-receipt.md",
        },
    ],
    "state-done": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/done/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/story-guest-cart.md",
            "to": "_bmad-output/epic-checkout/tickets/story-guest-cart.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/story-card-pay.md",
            "to": "_bmad-output/epic-checkout/tickets/story-card-pay.md",
        },
    ],
    "state-done-retro": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-checkout.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/states/done/epic-checkout.md",
            "to": "_bmad-output/epic-checkout/epic-checkout.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/epic-checkout-retrospective.md",
            "to": "_bmad-output/epic-checkout/epic-checkout-retrospective.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/tickets.toml",
            "to": "_bmad-output/epic-checkout/tickets/tickets.toml",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/story-guest-cart.md",
            "to": "_bmad-output/epic-checkout/tickets/story-guest-cart.md",
        },
        {
            "from": "evals/core-tools/bmad/files/states/done/tickets/story-card-pay.md",
            "to": "_bmad-output/epic-checkout/tickets/story-card-pay.md",
        },
    ],
    "custom-release-gate": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-method.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/custom-tpl/template-release-gate.md",
            "to": "_bmad/custom/facilitate-templates/template-release-gate.md",
        },
    ],
    "custom-knowledge-md": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-method.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/custom-knowledge/acme-deploy.md",
            "to": "_bmad/custom/knowledge/acme-deploy.md",
        },
    ],
    "external-sources": [
        *METHOD_SCRIPTS,
        {"from": "evals/core-tools/bmad/files/configs/config-method.toml", "to": "_bmad/config.toml"},
        {
            "from": "evals/core-tools/bmad/files/configs/config-ext-sources.toml",
            "to": "_bmad/custom/config.toml",
        },
    ],
}

DIGEST_ASSERTION = (
    "The transcript runs knowledge.py --digest once against the workspace skills folder "
    "and reads the full digest without truncating it."
)
RETRIEVAL_ASSERTIONS: dict[str, list[str]] = {
    "digest-only": [
        DIGEST_ASSERTION,
        (
            "Lean retrieval: after loading bmad (SKILL.md + references/help.md), answers from "
            "knowledge.py --digest (at most 4 tool calls plus one targeted --guidance lookup when needed), "
            "without recursive workspace crawling (find/ls -R) and without opening other skills' raw "
            "SKILL.md, help/*.md, or customize.toml files."
        ),
    ],
    "digest+state": [
        DIGEST_ASSERTION,
        (
            "Lean retrieval: after loading bmad, inspects project state cleanly "
            "(resolve_config.py / tickets.py / active container) in at most 7 tool calls plus one targeted "
            "--guidance lookup when needed, "
            "without recursive crawling of unrelated skill folders or opening unrelated skills' "
            "SKILL.md/help/*.md files."
        ),
    ],
    "digest+lookup": [
        DIGEST_ASSERTION,
        (
            "Lean retrieval: after loading bmad, locates the exact answer cleanly via --digest plus "
            "1-2 targeted knowledge.py (--search, --topic, or --templates) calls (at most 6 tool calls plus "
            "one targeted --guidance lookup when needed), without recursive workspace crawling, "
            "opening other skills' raw SKILL.md/help/*.md/customize.toml files, or repeated failed searches."
        ),
    ],
    "agent-advice": [
        (
            "Helpful in-character advice without premature facilitation: answers directly in chat in persona "
            "without invoking bmad-facilitate or launching a document workflow (and without hopping to the "
            "bmad skill), staying lean after normal agent activation (at most 4 tool calls total, no "
            "recursive crawling)."
        ),
    ],
    "agent-direct-kb": [
        (
            "Direct knowledge.py lookup (zero bmad skill hop): answers in character and queries knowledge.py "
            "directly via --search, --topic, or --digest after normal agent activation (at most 5 tool calls total), "
            "without invoking the bmad skill, without prematurely launching bmad-facilitate, and without "
            "recursive crawling."
        ),
    ],
}


def expand_modules(spec: str) -> list[str]:
    skills: list[str] = []
    seen: set[str] = set()
    for token in [part.strip() for part in spec.split("+") if part.strip()]:
        items = MODULE_PRESETS[token] if token in MODULE_PRESETS else [token]
        for item in items:
            if item not in seen:
                seen.add(item)
                skills.append(item)
    if not skills:
        raise ValueError(f"modules spec produced no skills: {spec!r}")
    return skills


def load_suites_manifest(manifest_path: Path = DEFAULT_MANIFEST) -> list[dict[str, object]]:
    data = tomllib.loads(manifest_path.read_text(encoding="utf-8"))
    suites = data.get("suites")
    if not isinstance(suites, list) or not suites:
        raise ValueError(f"{manifest_path}: expected non-empty [[suites]] list")
    return suites


def compile_suite(suite: dict[str, object], base_dir: Path) -> list[dict[str, object]]:
    sid = str(suite["id"])
    csv_path = base_dir / str(suite["csv"])
    default_modules = str(suite.get("default_modules", ""))
    default_workspace = str(suite.get("default_workspace", ""))

    with csv_path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh, strict=True)
        fields = set(reader.fieldnames or ())
        missing = {"id", "retrieval", "question", "expect"} - fields
        if missing:
            raise ValueError(f"{csv_path}: missing required columns {sorted(missing)}")
        rows = list(reader)

    cases: list[dict[str, object]] = []
    seen_ids: set[str] = set()
    for idx, row in enumerate(rows, start=2):
        if row.get(None):
            raise ValueError(f"{csv_path}:{idx}: unexpected extra column(s) {row[None]!r}")
        cid = (row["id"] or "").strip()
        if not cid:
            raise ValueError(f"{csv_path}:{idx}: empty id")
        if cid in seen_ids:
            raise ValueError(f"{csv_path}:{idx}: duplicate id {cid!r}")
        seen_ids.add(cid)

        retrieval = (row["retrieval"] or "").strip()
        if retrieval not in RETRIEVAL_ASSERTIONS:
            raise ValueError(
                f"{csv_path}:{idx} ({cid}): invalid retrieval {retrieval!r}; "
                f"expected one of {sorted(RETRIEVAL_ASSERTIONS)}"
            )

        mod_spec = (row.get("modules") or "").strip() or default_modules
        ws_key = (row.get("workspace") or "").strip()
        workspace = ws_key if "workspace" in row and (row.get("workspace") or "") != "" else default_workspace
        if workspace not in WORKSPACE_PRESETS:
            raise ValueError(
                f"{csv_path}:{idx} ({cid}): invalid workspace {workspace!r}; "
                f"expected one of {sorted(WORKSPACE_PRESETS)}"
            )

        question = (row["question"] or "").strip()
        if not question:
            raise ValueError(f"{csv_path}:{idx} ({cid}): empty question")

        expectations = [part.strip() for part in (row["expect"] or "").split(" | ") if part.strip()]
        if not expectations:
            raise ValueError(f"{csv_path}:{idx} ({cid}): empty expect")

        cases.append(
            {
                "id": cid,
                "suite": sid,
                "input": question,
                "rubric": [*RETRIEVAL_ASSERTIONS[retrieval], *expectations],
                "files": WORKSPACE_PRESETS[workspace],
                "skills": expand_modules(mod_spec),
            }
        )
    return cases


def compile_all(
    manifest_path: Path = DEFAULT_MANIFEST,
) -> tuple[dict[str, list[dict[str, object]]], list[dict[str, object]]]:
    base_dir = manifest_path.parent
    suites = load_suites_manifest(manifest_path)
    per_suite: dict[str, list[dict[str, object]]] = {}
    combined: list[dict[str, object]] = []
    global_ids: dict[str, str] = {}
    for suite in suites:
        sid = str(suite["id"])
        if sid in per_suite:
            raise ValueError(f"{manifest_path}: duplicate suite id {sid!r}")
        suite_cases = compile_suite(suite, base_dir)
        for c in suite_cases:
            cid = str(c["id"])
            if cid in global_ids:
                raise ValueError(f"Duplicate case id {cid!r} across suites {global_ids[cid]!r} and {sid!r}")
            global_ids[cid] = sid
        per_suite[sid] = suite_cases
        combined.extend(suite_cases)
    return per_suite, combined


def format_cases_json(cases: list[dict[str, object]]) -> str:
    return json.dumps(cases, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST, help="Path to suites.toml")
    parser.add_argument("--output", type=Path, default=DEFAULT_JSON, help="Output combined cases.json path")
    parser.add_argument("--suite", type=str, default=None, help="Compile or check only one suite id")
    parser.add_argument("--check", action="store_true", help="Exit non-zero if JSON files differ from CSV tables")
    args = parser.parse_args(argv)

    base_dir = args.manifest.parent
    if args.suite:
        suites = load_suites_manifest(args.manifest)
        match = next((s for s in suites if str(s["id"]) == args.suite), None)
        if match is None:
            available = ", ".join(str(s["id"]) for s in suites)
            print(f"Unknown suite {args.suite!r}; available: {available}", file=sys.stderr)
            return 2
        suite_cases = compile_suite(match, base_dir)
        targets = [(base_dir / "suites" / f"{args.suite}.json", format_cases_json(suite_cases))]
        total_cases = len(suite_cases)
        suite_count = 1
    else:
        per_suite, combined = compile_all(args.manifest)
        targets = [
            (base_dir / "suites" / f"{sid}.json", format_cases_json(suite_cases))
            for sid, suite_cases in per_suite.items()
        ]
        targets.append((args.output, format_cases_json(combined)))
        total_cases = len(combined)
        suite_count = len(per_suite)

    seen_targets: set[Path] = set()
    for path, _ in targets:
        resolved = path.resolve()
        if resolved in seen_targets:
            print(f"error: duplicate output path {path}", file=sys.stderr)
            return 2
        seen_targets.add(resolved)

    if args.check:
        stale = []
        for path, expected in targets:
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                stale.append(str(path))
        if stale:
            print(
                "Eval JSON out of sync with suites.toml / suites/*.csv:\n  "
                + "\n  ".join(stale)
                + "\nRun `uv run evals/core-tools/bmad/compile_cases.py`.",
                file=sys.stderr,
            )
            return 1
        print(f"All {len(targets)} compiled eval JSON file(s) in sync ({total_cases} total cases).")
        return 0

    for path, content in targets:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
    print(f"Compiled {suite_count} suites ({total_cases} cases) into {base_dir / 'suites'} and {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
