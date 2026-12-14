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
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from init_skill import check as init_check  # noqa: E402
from scan_config_reads import scan as scan_config_reads  # noqa: E402
from scan_paths import RULES as PATH_RULES  # noqa: E402
from scan_paths import scan_skill  # noqa: E402
from scan_scripts import scan_scripts  # noqa: E402

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache", "evals", "tests", "assets"}
PEP723_BLOCK_RE = re.compile(r"^# /// script[ \t]*\r?\n(.*?)^# ///[ \t]*$", re.MULTILINE | re.DOTALL)


def _search_root(target: Path) -> Path:
    return (
        target / "skills"
        if (target / "skills").is_dir() and ((target / ".git").exists() or (target / "_bmad").is_dir())
        else target
    )


LEGACY_MERGE_SCRIPTS = ("merge-config.py", "merge-help-csv.py", "cleanup-legacy.py")


def is_legacy_module(target: Path) -> bool:
    """Detect old-format modules at target or at any module/skill depth discovered under target."""
    if (
        (target / "module.yaml").is_file()
        or (target / "module-help.csv").is_file()
        or (target / "assets" / "module.yaml").is_file()
        or (target / "assets" / "module-help.csv").is_file()
        or (target / "assets" / "module-setup.md").is_file()
        or any((target / "scripts" / name).is_file() for name in LEGACY_MERGE_SCRIPTS)
    ):
        return True
    if (target / "SKILL.md").is_file():
        return False
    search_root = _search_root(target)
    seen_dirs: set[Path] = set()
    for root_str, dirs, files in os.walk(search_root, followlinks=True):
        current = Path(root_str)
        try:
            real = current.resolve()
        except (OSError, RuntimeError):
            dirs[:] = []
            continue
        if real in seen_dirs:
            dirs[:] = []
            continue
        seen_dirs.add(real)
        if (
            "module.yaml" in files
            or "module-help.csv" in files
            or (current / "assets" / "module.yaml").is_file()
            or (current / "assets" / "module-help.csv").is_file()
            or (current / "assets" / "module-setup.md").is_file()
        ):
            return True
        if "SKILL.md" in files and (current / "SKILL.md").is_file():
            if any((current / "scripts" / name).is_file() for name in LEGACY_MERGE_SCRIPTS):
                return True
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
    return False


def discover_skills(target: Path) -> list[Path]:
    """Find shipped skill folders under target, stopping descent at each skill root and following skill symlinks."""
    if (target / "SKILL.md").is_file():
        return [target]
    search_root = _search_root(target)
    found: list[Path] = []
    seen_dirs: set[Path] = set()
    for root_str, dirs, files in os.walk(search_root, followlinks=True):
        current = Path(root_str)
        try:
            real = current.resolve()
        except (OSError, RuntimeError):
            dirs[:] = []
            continue
        if real in seen_dirs:
            dirs[:] = []
            continue
        seen_dirs.add(real)
        if "SKILL.md" in files and (current / "SKILL.md").is_file():
            found.append(current)
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
    return sorted(found, key=lambda p: p.as_posix())


def _read_bmod_dict(folder: Path) -> dict | None:
    manifest = folder / "bmod.toml"
    if not manifest.is_file():
        return None
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return data if isinstance(data, dict) else None


def module_roots_and_codes(skills: list[Path]) -> list[tuple[Path, set[str]]]:
    """Derive each unique module root and its discovered [bmod] codes without double-scanning nested single-skill roots."""
    by_root: dict[Path, set[str]] = {}
    single_roots: set[Path] = set()
    for folder in skills:
        data = _read_bmod_dict(folder)
        if not data or not isinstance(data.get("bmod"), dict):
            continue
        code = data["bmod"].get("code")
        if not code:
            continue
        is_single = isinstance(data.get("skill"), dict)
        root = (folder if is_single else folder.parent).resolve()
        by_root.setdefault(root, set()).add(str(code))
        if is_single:
            single_roots.add(root)
    # If a parent multi-skill root is already scanned, merge any single-skill child root into it to avoid duplicates.
    for sroot in list(single_roots):
        parent = sroot.parent.resolve()
        if parent in by_root and parent != sroot:
            by_root[parent].update(by_root.pop(sroot))
    return sorted(by_root.items(), key=lambda item: item[0].as_posix())


def _find_bmod_skills_roots(target: Path, skills: list[Path], project_root: Path | None) -> list[Path]:
    """Identify skills directories containing [bmod] records relevant to target (never sweeping unrelated home records)."""
    has_bmod = any(_read_bmod_dict(s) is not None for s in skills)
    if not has_bmod:
        return []
    candidates: list[Path] = []
    if (target / "skills").is_dir() and ((target / ".git").exists() or (target / "_bmad").is_dir()):
        candidates.append((target / "skills").resolve())
    for folder in skills:
        for anc in (folder.parent, folder.parent.parent):
            if anc.name == "skills" and anc.is_dir():
                candidates.append(anc.resolve())
                break
    if not candidates and project_root is not None:
        for rel in (Path("skills"), Path(".agents/skills"), Path(".claude/skills")):
            cand = (project_root / rel).resolve()
            if cand.is_dir() and any(s.resolve().is_relative_to(cand) for s in skills):
                candidates.append(cand)
    if not candidates:
        for mod_root, _ in module_roots_and_codes(skills):
            candidates.append(mod_root)
    unique: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        if cand in seen or not cand.is_dir():
            continue
        if any(
            _read_bmod_dict(p) is not None and isinstance((_read_bmod_dict(p) or {}).get("bmod"), dict)
            for p in discover_skills(cand)
        ):
            seen.add(cand)
            unique.append(cand)
    return sorted(unique, key=lambda p: p.as_posix())


def run_validate_bmod(project_root: Path, skills_dirs: list[Path], trusted_roots: list[Path]) -> dict:
    outputs: list[str] = []
    all_ok = True
    for skills_dir in skills_dirs:
        cmd = [
            sys.executable,
            "-B",
            str(SCRIPT_DIR / "validate_bmod.py"),
            "--project-root",
            str(project_root),
            "--skills-dir",
            str(skills_dir),
        ]
        for root in trusted_roots:
            cmd.extend(["--root", str(root)])
        env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        out = (res.stdout + res.stderr).strip()
        if out:
            outputs.append(f"[{skills_dir.as_posix()}] {out}" if len(skills_dirs) > 1 else out)
        if res.returncode != 0:
            all_ok = False
    return {"ok": all_ok, "roots": [d.as_posix() for d in skills_dirs], "output": "\n".join(outputs)}


def _script_pep723_deps(skill_dir: Path) -> list[str]:
    deps: list[str] = []
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return deps
    for path in sorted(scripts_dir.glob("*.py"), key=lambda p: p.as_posix()):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        match = PEP723_BLOCK_RE.search(text)
        if not match:
            continue
        body = "\n".join(line[2:] if line.startswith("# ") else line[1:] for line in match.group(1).splitlines())
        try:
            meta = tomllib.loads(body)
        except tomllib.TOMLDecodeError:
            continue
        raw_deps = meta.get("dependencies")
        if isinstance(raw_deps, list):
            for dep in raw_deps:
                if isinstance(dep, str) and dep not in deps:
                    deps.append(dep)
    return deps


def _test_python_cmd(skill_dir: Path, test_root: Path) -> list[str]:
    deps = _script_pep723_deps(skill_dir)
    if deps:
        for parent in skill_dir.resolve().parents:
            venv_py = parent / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
            if venv_py.is_file():
                return [str(venv_py), "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]
        uv = shutil.which("uv")
        if uv:
            cmd = [uv, "run"]
            for dep in deps:
                cmd.extend(["--with", dep])
            return [*cmd, "python", "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]
    return [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]


def _pyproject_pythonpaths(test_root: Path) -> list[str]:
    """Read tool.pytest.ini_options.pythonpath from the nearest pyproject.toml above test_root."""
    for parent in test_root.resolve().parents:
        pyproject = parent / "pyproject.toml"
        if not pyproject.is_file():
            continue
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            return []
        raw = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("pythonpath")
        entries = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
        paths: list[str] = []
        for entry in entries:
            if not isinstance(entry, str) or not entry.strip():
                continue
            candidate = (parent / entry).resolve()
            if candidate.is_dir():
                paths.append(str(candidate))
        return paths
    return []


def run_skill_tests(skill_dir: Path, tests_dir: str | None) -> dict | None:
    if not (skill_dir / "scripts").is_dir():
        return None
    candidates = [Path(tests_dir)] if tests_dir else []
    candidates.append(skill_dir / "scripts" / "tests")
    test_root = next((c for c in candidates if c.is_dir() and any(p.is_file() for p in c.glob("test_*.py"))), None)
    if test_root is None:
        return None
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    extra_paths = _pyproject_pythonpaths(test_root)
    if extra_paths:
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join([*extra_paths, existing] if existing else extra_paths)
    res = subprocess.run(
        _test_python_cmd(skill_dir, test_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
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
    mod_entries = module_roots_and_codes(skills)
    if mod_entries:
        unasked: list[dict] = []
        unread: list[dict] = []
        errors: list[dict] = []
        for mod_root, codes in mod_entries:
            try:
                cfg = scan_config_reads(mod_root, only_codes=codes)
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
            "modules": [r.as_posix() for r, _ in mod_entries],
            "unasked": unasked,
            "unread": unread,
            "errors": errors,
        }

    bmod_validation = None
    bmod_failed = 0
    bmod_roots = _find_bmod_skills_roots(target, skills, project_root)
    if bmod_roots:
        # Never forward default project roots as trusted validator sources (validate_bmod guards against untrusted repos).
        trusted_roots = roots or []
        effective_project_root = project_root if project_root is not None else bmod_roots[0].parent
        bmod_validation = run_validate_bmod(effective_project_root, bmod_roots, trusted_roots)
        if not bmod_validation["ok"]:
            ok = False
            bmod_failed = 1

    tests_failed = sum(1 for t in test_reports if not t["ok"])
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
            "bmod": bmod_failed,
            "tests_failed": tests_failed,
            "total": init_count + path_count + script_count + cfg_count + bmod_failed + tests_failed,
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", type=Path, help="skill folder, module folder, or repository")
    p.add_argument("--project-root", type=Path, help="project root holding _bmad/ or skills/ (for validate_bmod)")
    p.add_argument(
        "--root", type=Path, action="append", help="trusted skills folder to locate bmad for validate_bmod (repeatable)"
    )
    name_mode = p.add_mutually_exclusive_group()
    name_mode.add_argument("--any-name", action="store_true", help="accept any kebab-case skill name")
    name_mode.add_argument(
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
