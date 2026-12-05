#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Verify that structural skill, template, and routing changes update help and help evals.

Catches PR/commit diffs that:
- Add, remove, or rename a skill folder under `skills/` (`SKILL.md` or root `bmod.toml`)
- Add, remove, or rename a shipped document template (`doc-templates/*.md` or `assets/template-*.md`)
- Modify `[[routes]]` in a module's `help/routing.toml`

without updating:
1. The owning module/skill help (`help/routing.toml`, `bmod.toml` `[skill.help]`, `help/*.md`, or `retired.toml` on removals)
2. `evals/core-tools/bmad/cases.json`

Pure prose edits inside skill instructions or existing templates do not trigger this check.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from _common import reconfigure_stdio  # noqa: E402

EVAL_CASES_PATH = "evals/core-tools/bmad/cases.json"


def _merge_base(repo_root: Path, base_ref: str) -> str:
    res = subprocess.run(
        ["git", "merge-base", base_ref, "HEAD"],
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if res.returncode != 0 or not res.stdout.strip():
        raise RuntimeError(res.stderr.strip() or f"fatal: {base_ref}...HEAD: no merge base")
    return res.stdout.strip()


def _resolve_diff_refs(
    repo_root: Path, *, base_ref: str | None = None, staged: bool = False, working_tree: bool = False
) -> tuple[str | None, str | None]:
    """Return `(base_snapshot_ref, head_snapshot_ref)` where `None` means read from disk and `':0'` means index."""
    if staged:
        return "HEAD", ":0"
    if base_ref and working_tree:
        return _merge_base(repo_root, base_ref), None
    if base_ref:
        return _merge_base(repo_root, base_ref), "HEAD"
    return "HEAD", None


def _read_toml_snapshot(repo_root: Path, rel_path: str, ref: str | None) -> dict | None:
    if ref is None:
        target = repo_root / rel_path
        if not target.is_file():
            return None
        try:
            return tomllib.loads(target.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            return None
    spec = f":{rel_path}" if ref == ":0" else f"{ref}:{rel_path}"
    res = subprocess.run(
        ["git", "show", spec], cwd=repo_root, capture_output=True, text=True, encoding="utf-8-sig", check=False
    )
    if res.returncode != 0:
        return None
    try:
        return tomllib.loads(res.stdout)
    except tomllib.TOMLDecodeError:
        return None


def _parse_git_name_status_z(output: str) -> list[tuple[str, str]]:
    """Parse NUL-delimited `git diff -z --name-status` output safely for arbitrary filenames."""
    tokens = output.split("\0")
    entries: list[tuple[str, str]] = []
    i = 0
    while i < len(tokens):
        status_token = tokens[i]
        if not status_token:
            i += 1
            continue
        status = status_token[0]
        if status in {"R", "C"}:
            if i + 2 >= len(tokens):
                break
            old_path, new_path = tokens[i + 1], tokens[i + 2]
            if status == "R":
                entries.append(("D", old_path))
                entries.append(("A", new_path))
            else:
                entries.append(("A", new_path))
            i += 3
        else:
            if i + 1 >= len(tokens):
                break
            entries.append((status, tokens[i + 1]))
            i += 2
    return entries


def _git_name_status(
    repo_root: Path, *, base_ref: str | None = None, staged: bool = False, working_tree: bool = False
) -> list[tuple[str, str]]:
    cmd = ["git", "diff", "-z", "--name-status", "--find-renames"]
    if staged:
        cmd.append("--cached")
    elif base_ref and working_tree:
        cmd.append(_merge_base(repo_root, base_ref))
    elif base_ref:
        cmd.append(f"{base_ref}...HEAD")
    else:
        cmd.append("HEAD")
    res = subprocess.run(
        cmd,
        cwd=repo_root,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="surrogateescape",
        check=False,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or f"git diff failed with exit {res.returncode}")

    return _parse_git_name_status_z(res.stdout)


def routing_routes_changed(
    repo_root: Path, rel_path: str, base_snapshot: str | None, head_snapshot: str | None
) -> bool:
    """Compare parsed `[[routes]]` between `base_snapshot` and `head_snapshot` TOML."""
    base_data = _read_toml_snapshot(repo_root, rel_path, base_snapshot)
    head_data = _read_toml_snapshot(repo_root, rel_path, head_snapshot)
    if base_data is None or head_data is None:
        return True
    return base_data.get("routes") != head_data.get("routes")


def skill_help_changed(repo_root: Path, rel_path: str, base_snapshot: str | None, head_snapshot: str | None) -> bool:
    """Return True when `[skill.help]` exists in head and is new or modified relative to base."""
    head_data = _read_toml_snapshot(repo_root, rel_path, head_snapshot)
    if not isinstance(head_data, dict):
        return False
    head_skill = head_data.get("skill")
    head_help = head_skill.get("help") if isinstance(head_skill, dict) else None
    if not isinstance(head_help, dict):
        return False
    base_data = _read_toml_snapshot(repo_root, rel_path, base_snapshot)
    if not isinstance(base_data, dict):
        return True
    base_skill = base_data.get("skill")
    base_help = base_skill.get("help") if isinstance(base_skill, dict) else None
    return head_help != base_help


def _parse_file_specs(specs: list[str]) -> list[tuple[str, str]]:
    entries: list[tuple[str, str]] = []
    for spec in specs:
        if ":" in spec and spec.split(":", 1)[0] in {"A", "M", "D"}:
            status, path = spec.split(":", 1)
            entries.append((status, path.lstrip("/")))
        else:
            entries.append(("M", spec.lstrip("/")))
    return entries


def _is_doc_template(rel_path: str) -> bool:
    p = Path(rel_path)
    if len(p.parts) < 4 or p.parts[0] != "skills" or p.suffix != ".md":
        return False
    # Toolsmith shape scaffolding assets are templates for authoring modules, not runtime facilitated docs.
    if "shapes" in p.parts:
        return False
    name = p.name
    if "rubric" in name.lower():
        return False
    return (p.parent.name == "doc-templates" and name.startswith("template-")) or (
        p.parent.name == "assets" and name.startswith("template-")
    )


def _skill_dir_parts(rel_path: str) -> tuple[str, str] | None:
    """Return (group, skill_folder) if rel_path points at skills/<group>/<skill>/... else None."""
    p = Path(rel_path)
    if len(p.parts) >= 4 and p.parts[0] == "skills":
        return (p.parts[1], p.parts[2])
    return None


def _has_skill_help_section(bmod_path: Path) -> bool:
    if not bmod_path.is_file():
        return False
    try:
        data = tomllib.loads(bmod_path.read_text(encoding="utf-8-sig"))
    except tomllib.TOMLDecodeError:
        return False
    skill = data.get("skill")
    return isinstance(skill, dict) and isinstance(skill.get("help"), dict)


def _has_skill_help_in_snapshot(repo_root: Path, rel_path: str, snapshot: str | None) -> bool:
    data = _read_toml_snapshot(repo_root, rel_path, snapshot)
    if not isinstance(data, dict):
        return False
    skill = data.get("skill")
    return isinstance(skill, dict) and isinstance(skill.get("help"), dict)


def _find_group_record(repo_root: Path, group: str, skill_folder: str) -> str | None:
    """Find the module record folder name owning (group, skill_folder), e.g., bmod-method or single-skill."""
    group_dir = repo_root / "skills" / group
    skill_bmod = group_dir / skill_folder / "bmod.toml"
    if skill_bmod.is_file():
        try:
            data = tomllib.loads(skill_bmod.read_text(encoding="utf-8-sig"))
            skill = data.get("skill")
            if isinstance(skill, dict) and skill.get("bmod"):
                return str(skill["bmod"])
            if isinstance(data.get("bmod"), dict):
                return skill_folder
        except tomllib.TOMLDecodeError:
            pass
    if group_dir.is_dir():
        for child in sorted(group_dir.iterdir()):
            if child.is_dir() and child.name.startswith("bmod-"):
                return child.name
    return None


def _help_touched_for(
    repo_root: Path,
    changed_by_path: dict[str, str],
    group: str,
    skill_folder: str,
    *,
    allow_retired: bool = False,
    skill_help_checker=None,
) -> bool:
    record = _find_group_record(repo_root, group, skill_folder)
    skill_help_prefix = f"skills/{group}/{skill_folder}/help/"
    prefixes = {skill_help_prefix}
    if record:
        prefixes.add(f"skills/{group}/{record}/help/")

    for path, status in changed_by_path.items():
        if any(path.startswith(pref) for pref in prefixes):
            if allow_retired and status == "D" and path.startswith(skill_help_prefix):
                continue
            return True
        if allow_retired and record and path == f"skills/{group}/{record}/retired.toml" and status in {"A", "M"}:
            return True
        if path == f"skills/{group}/{skill_folder}/bmod.toml" and status in {"A", "M"}:
            if skill_help_checker is not None:
                if skill_help_checker(path, status):
                    return True
            elif _has_skill_help_section(repo_root / path):
                return True
    return False


def check_freshness(
    repo_root: Path,
    entries: list[tuple[str, str]],
    *,
    route_checker=None,
    skill_help_checker=None,
) -> list[str]:
    """Return human-readable violation strings for stale help/evals."""
    changed_by_path: dict[str, str] = {}
    for status, path in entries:
        # Preserve A/D over M if same file appears twice, otherwise store last.
        changed_by_path[path] = status

    changed_evals = EVAL_CASES_PATH in changed_by_path

    triggers: list[tuple[str, str, str, bool]] = []  # (reason, group, folder, allow_retired)
    seen_skills: set[tuple[str, str, str]] = set()

    for status, path in entries:
        parts = _skill_dir_parts(path)
        if not parts:
            continue
        group, folder = parts
        p = Path(path)

        # 1. Skill folder added/removed/renamed (`SKILL.md` or root `bmod.toml` A/D).
        if len(p.parts) == 4 and p.name in {"SKILL.md", "bmod.toml"} and status in {"A", "D"}:
            if folder.startswith("bmod-") and p.name == "SKILL.md":
                continue
            key = (status, group, folder)
            if key not in seen_skills:
                seen_skills.add(key)
                verb = "added" if status == "A" else "removed"
                triggers.append((f"Skill {verb}: skills/{group}/{folder}", group, folder, status == "D"))

        # 2. Shipped document template added/removed/renamed.
        if _is_doc_template(path) and status in {"A", "D"}:
            verb = "added" if status == "A" else "removed"
            triggers.append((f"Template {verb}: {path}", group, folder, False))

        # 3. Module routing.toml `[[routes]]` edited.
        if len(p.parts) == 5 and p.parts[3] == "help" and p.name == "routing.toml" and status in {"A", "M", "D"}:
            if route_checker is None or route_checker(path, status):
                triggers.append((f"Routing updated: {path}", group, folder, False))

    if not triggers:
        return []

    problems: list[str] = []
    for reason, group, folder, allow_retired in triggers:
        if not _help_touched_for(
            repo_root,
            changed_by_path,
            group,
            folder,
            allow_retired=allow_retired,
            skill_help_checker=skill_help_checker,
        ):
            problems.append(
                f"{reason} — update owning help (`help/routing.toml`, `[skill.help]` in `bmod.toml`, or `help/*.md`)."
            )

    if not changed_evals:
        summary = "; ".join(t[0] for t in triggers)
        problems.append(f"Help-affecting change ({summary}) requires updating `{EVAL_CASES_PATH}`.")
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo-root", default=None, help="Repository root (defaults to script's repo root)")
    parser.add_argument("--base-ref", default=None, help="Git base ref for diff (e.g. origin/dev)")
    parser.add_argument("--staged", action="store_true", help="Inspect staged changes (`git diff --cached`)")
    parser.add_argument(
        "--working-tree",
        action="store_true",
        help="With `--base-ref`, diff merge-base against the working tree instead of `...HEAD`",
    )
    parser.add_argument("--files", nargs="*", help="Explicit changed files (optionally prefixed with A:/M:/D:)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON result")
    args = parser.parse_args(argv)

    repo_root = Path(args.repo_root).resolve() if args.repo_root else Path(__file__).resolve().parents[1]

    if args.files is not None:
        entries = _parse_file_specs(args.files)
        route_checker = lambda _path, _status: True  # noqa: E731
        skill_help_checker = None
    else:
        try:
            entries = _git_name_status(
                repo_root, base_ref=args.base_ref, staged=args.staged, working_tree=args.working_tree
            )
            base_snapshot, head_snapshot = _resolve_diff_refs(
                repo_root, base_ref=args.base_ref, staged=args.staged, working_tree=args.working_tree
            )
        except RuntimeError as exc:
            print(f"check_help_freshness error: {exc}", file=sys.stderr)
            return 2

        def route_checker(path: str, status: str) -> bool:
            if status in {"A", "D"}:
                return True
            return routing_routes_changed(repo_root, path, base_snapshot, head_snapshot)

        def skill_help_checker(path: str, status: str) -> bool:
            if status == "A":
                return _has_skill_help_in_snapshot(repo_root, path, head_snapshot)
            return skill_help_changed(repo_root, path, base_snapshot, head_snapshot)

    problems = check_freshness(repo_root, entries, route_checker=route_checker, skill_help_checker=skill_help_checker)
    if args.json:
        print(json.dumps({"ok": not problems, "problems": problems}, indent=2))
    elif problems:
        print("Help freshness check failed:", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
    else:
        print("Help freshness check passed.")
    return 1 if problems else 0


if __name__ == "__main__":
    reconfigure_stdio()
    raise SystemExit(main())
