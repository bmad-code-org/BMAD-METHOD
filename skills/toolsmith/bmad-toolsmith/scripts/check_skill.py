#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""check_skill: run Toolsmith's deterministic validation suite on a skill, module folder, or repo.

Detects old-format modules first, then runs init_skill --check, scan_paths, and scan_scripts on every skill
under <target>, runs scan_config_reads on every module root discovered from [bmod] records, optionally runs
each skill's unittest suite (--run-tests), and runs validate_bmod when --project-root holds installed records.

Usage:
  check_skill.py <target> [--project-root <folder>] [--root <skills-dir> ...]
                 [--any-name | --outside-bmad] [--allow RULE ...] [--run-tests]

Output, one JSON object on stdout:
  {"ok": bool, "target": str, "legacy_module": bool, "message": str|null,
   "skills": [{"skill", "path", "evals_dir", "tests_dir", "init_findings": [...], "path_findings": [...],
               "script_findings": [...]}],
   "config_reads": {"modules": [...], "unasked": [...], "unread": [...], "errors": [...]} | null,
   "bmod_validation": {"ok": bool, "output": str} | null,
   "tests": [{"skill", "dir", "ok", "output"}] | null,
   "counts": {"init": int, "paths": int, "scripts": int, "config_reads": int, "total": int}}
Exit 0 when clean, 1 when any check reports findings or fails, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from init_skill import check as init_check  # noqa: E402
from registry import default_roots  # noqa: E402
from registry import scan as scan_registry  # noqa: E402
from scan_config_reads import scan as scan_config_reads  # noqa: E402
from scan_paths import RULES as PATH_RULES  # noqa: E402
from scan_paths import scan_skill  # noqa: E402
from scan_scripts import scan_scripts  # noqa: E402

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}


def is_legacy_module(target: Path) -> bool:
    """Detect old-format modules directly under target (module.yaml, module-help.csv, or *-setup skill)."""
    if (target / "module.yaml").is_file() or (target / "module-help.csv").is_file():
        return True
    for child in target.iterdir():
        if not child.is_dir() or child.name in SKIP_DIRS or child.name.startswith("."):
            continue
        if child.name.endswith("-setup") and (child / "SKILL.md").is_file():
            return True
        if (child / "assets" / "module.yaml").is_file() or (child / "assets" / "module-help.csv").is_file():
            return True
    return False


def discover_skills(target: Path) -> list[Path]:
    if (target / "SKILL.md").is_file():
        return [target]
    found: list[Path] = []
    for child in sorted(target.rglob("SKILL.md"), key=lambda p: p.as_posix()):
        rel = child.relative_to(target)
        if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
            continue
        found.append(child.parent)
    return found


def module_roots(skills: list[Path]) -> list[Path]:
    """Derive each unique module root from discovered [bmod] records."""
    roots: list[Path] = []
    seen: set[Path] = set()
    for folder in skills:
        manifest = folder / "bmod.toml"
        if not manifest.is_file():
            continue
        try:
            data = tomllib.loads(manifest.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            continue
        if not isinstance(data.get("bmod"), dict):
            continue
        # Single-skill module (record+skill): scan the skill folder itself; multi-skill record: its parent folder.
        root = folder if isinstance(data.get("skill"), dict) else folder.parent
        resolved = root.resolve()
        if resolved not in seen:
            seen.add(resolved)
            roots.append(resolved)
    return sorted(roots, key=lambda p: p.as_posix())


def run_validate_bmod(project_root: Path, roots: list[Path]) -> dict:
    cmd = [sys.executable, str(SCRIPT_DIR / "validate_bmod.py"), "--project-root", str(project_root)]
    for root in roots:
        cmd.extend(["--root", str(root)])
    res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    output = (res.stdout + res.stderr).strip()
    return {"ok": res.returncode == 0, "output": output}


def run_skill_tests(skill_dir: Path, tests_dir: str | None) -> dict | None:
    if not (skill_dir / "scripts").is_dir():
        return None
    candidates = [Path(tests_dir)] if tests_dir else []
    candidates.append(skill_dir / "scripts" / "tests")
    test_root = next((c for c in candidates if c.is_dir() and any(c.glob("test_*.py"))), None)
    if test_root is None:
        return None
    res = subprocess.run(
        [sys.executable, "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    output = (res.stdout + res.stderr).strip()
    return {"skill": skill_dir.name, "dir": test_root.as_posix(), "ok": res.returncode == 0, "output": output}


def run_checks(
    target: Path,
    *,
    project_root: Path | None = None,
    roots: list[Path] | None = None,
    any_name: bool = False,
    outside_bmad: bool = False,
    allow: tuple[str, ...] = (),
    run_tests: bool = False,
) -> dict:
    if is_legacy_module(target):
        return {
            "ok": False,
            "target": target.as_posix(),
            "legacy_module": True,
            "message": "old-format module: convert it with the migrate mode",
            "skills": [],
            "config_reads": None,
            "bmod_validation": None,
            "tests": None,
            "counts": {"init": 0, "paths": 0, "scripts": 0, "config_reads": 0, "total": 1},
        }

    skills = discover_skills(target)
    if not skills:
        raise ValueError(f"no SKILL.md found under {target}")

    skill_reports: list[dict] = []
    test_reports: list[dict] = []
    ok = True
    init_count = path_count = script_count = 0

    for skill_dir in skills:
        init_res = init_check(skill_dir, any_name, outside_bmad=outside_bmad)
        path_res = scan_skill(skill_dir, allow=allow)
        script_res = scan_scripts(skill_dir)
        init_count += len(init_res["findings"])
        path_count += len(path_res["findings"])
        script_count += len(script_res["findings"])
        if init_res["findings"] or path_res["findings"] or script_res["findings"]:
            ok = False
        skill_reports.append(
            {
                "skill": skill_dir.name,
                "path": skill_dir.as_posix(),
                "evals_dir": init_res["evals_dir"],
                "tests_dir": init_res["tests_dir"],
                "init_findings": init_res["findings"],
                "path_findings": path_res["findings"],
                "script_findings": script_res["findings"],
            }
        )
        if run_tests:
            test_res = run_skill_tests(skill_dir, init_res["tests_dir"])
            if test_res is not None:
                test_reports.append(test_res)
                if not test_res["ok"]:
                    ok = False

    config_reads = None
    cfg_count = 0
    mod_roots = module_roots(skills)
    if mod_roots:
        unasked: list[dict] = []
        unread: list[dict] = []
        errors: list[dict] = []
        for mod_root in mod_roots:
            try:
                cfg = scan_config_reads(mod_root)
            except (OSError, ValueError, SystemExit) as exc:
                errors.append({"root": mod_root.as_posix(), "error": str(exc)})
                ok = False
                continue
            if cfg is None:
                errors.append({"root": mod_root.as_posix(), "error": "no module record parsed at module root"})
                ok = False
                continue
            unasked.extend(cfg["unasked"])
            unread.extend(cfg["unread"])
        cfg_count = len(unasked) + len(unread) + len(errors)
        if cfg_count:
            ok = False
        config_reads = {
            "modules": [r.as_posix() for r in mod_roots],
            "unasked": unasked,
            "unread": unread,
            "errors": errors,
        }

    bmod_validation = None
    if project_root is not None:
        scan_roots = roots or default_roots(project_root)
        reg = scan_registry(project_root, scan_roots)
        active_roots = [Path(r["path"]) for r in reg["roots"] if r["exists"]]
        if reg["records"] and active_roots:
            bmod_validation = run_validate_bmod(project_root, active_roots)
            if not bmod_validation["ok"]:
                ok = False

    return {
        "ok": ok,
        "target": target.as_posix(),
        "legacy_module": False,
        "message": None,
        "skills": skill_reports,
        "config_reads": config_reads,
        "bmod_validation": bmod_validation,
        "tests": test_reports if run_tests else None,
        "counts": {
            "init": init_count,
            "paths": path_count,
            "scripts": script_count,
            "config_reads": cfg_count,
            "total": init_count + path_count + script_count + cfg_count,
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", type=Path, help="skill folder, module folder, or repository")
    p.add_argument("--project-root", type=Path, help="project root holding _bmad/ (for validate_bmod)")
    p.add_argument("--root", type=Path, action="append", help="active skills folder for validate_bmod (repeatable)")
    p.add_argument("--any-name", action="store_true", help="accept any kebab-case skill name")
    p.add_argument(
        "--outside-bmad",
        action="store_true",
        help="reject bmad- names and require multi-skill module members to carry their module code prefix",
    )
    p.add_argument(
        "--allow", action="append", default=[], metavar="RULE", help="suppress a scan_paths rule (repeatable)"
    )
    p.add_argument("--run-tests", action="store_true", help="discover and run each skill's unittest suite")
    args = p.parse_args(argv)
    if not args.target.is_dir():
        p.error(f"not a directory: {args.target}")
    if args.project_root is not None and not args.project_root.is_dir():
        p.error(f"not a directory: {args.project_root}")
    unknown = sorted(set(args.allow) - PATH_RULES)
    if unknown:
        p.error(f"unknown rule(s): {', '.join(unknown)}; rules: {', '.join(sorted(PATH_RULES))}")
    try:
        result = run_checks(
            args.target.resolve(),
            project_root=args.project_root.resolve() if args.project_root else None,
            roots=[r.resolve() for r in args.root] if args.root else None,
            any_name=args.any_name,
            outside_bmad=args.outside_bmad,
            allow=tuple(args.allow),
            run_tests=args.run_tests,
        )
    except ValueError as exc:
        print(f"check_skill: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
