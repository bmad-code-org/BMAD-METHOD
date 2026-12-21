#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Set up BMad in a fresh checkout or worktree of this repo.

Installs the full `core-tools`, `method`, and `toolsmith` skill sets from this checkout by default.
Pass `--minimal` for the lean core workflow subset, `--with <module>...` (e.g. `creative`,
`founder`) to include extra modules from this repo, or `--extra <source>`
(optionally `<source>:<skill1>,<skill2>`) to pull in external skill repos such as `../bmad-cis`.
Defaults can also be overridden via CLI flags or an optional gitignored `dogfood.toml` in the
worktree or main checkout:

    agents = ["claude-code", "codex"]
    with_modules = ["creative"]

    [[extras]]
    source = "../bmad-cis"

    [answers.method]
    repo_topology = "monorepo"

Can be run by hand, or via a post-checkout Git hook, to automatically apply to new worktrees.

To run it automatically, save this as an executable `post-checkout` file in the shared hooks folder
(`git rev-parse --git-common-dir`, usually `.git/hooks`; it is local, so every worktree uses it
and nothing is committed):

    #!/bin/sh
    # Git passes <previous HEAD> <new HEAD> <branch-checkout flag>. Two shapes mean "fresh":
    #  - an all-zero previous HEAD (git worktree add, git clone);
    #  - previous HEAD == new HEAD in a tree with no skills-lock.json yet (tools that add a
    #    detached worktree and then check out the branch). Ordinary branch switches are skipped.
    [ "$3" = "1" ] || exit 0
    case "$1" in
    *[!0]*)
        [ "$1" = "$2" ] && [ ! -e skills-lock.json ] || exit 0
        ;;
    esac
    [ -f tools/dogfood.py ] || exit 0
    exec uv run tools/dogfood.py

Testing the all-zero check alone is not enough: some tools (Orca's UI) create the worktree with no
checkout and then check out the branch, so the hook only ever sees previous HEAD == new HEAD.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

_TOOLS_DIR = str(Path(__file__).resolve().parent)
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)
from _common import reconfigure_stdio  # noqa: E402

DEFAULT_MODULES = ("core-tools", "method", "toolsmith")
MODULE_ALIASES = {
    "core": "core-tools",
    "bmm": "method",
}
MINIMAL_SKILLS = (
    "bmad",
    "bmod-method",
    "bmad-agent-po",
    "bmad-agent-dev",
    "bmad-code-review",
    "bmad-retrospective",
    "bmad-walkthrough",
)
DEFAULT_AGENTS = ("claude-code", "codex")
REQUIRED_SKILLS = ("bmad",)
SETTINGS = "dogfood.toml"
USER_CONFIG = Path("_bmad/custom/config.user.toml")


def fail(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)
    sys.exit(1)


def run(cmd: list[str], cwd: Path) -> str:
    # npx is npx.cmd on Windows, which CreateProcess does not find by its bare name.
    program = shutil.which(cmd[0]) or cmd[0]
    try:
        # git, npx and uv print UTF-8; without an encoding Windows decodes with its ANSI code page.
        done = subprocess.run([program, *cmd[1:]], cwd=cwd, capture_output=True, encoding="utf-8")
    except FileNotFoundError:
        fail(f"{cmd[0]} is required and was not found on PATH")
    if done.returncode != 0:
        fail(f"{' '.join(cmd)} failed:\n{(done.stderr or done.stdout).strip()}")
    return done.stdout


def local_settings(project_root: Path, main: Path | None) -> dict:
    for root in (project_root, main):
        path = root / SETTINGS if root else None
        if path and path.is_file():
            try:
                return tomllib.loads(path.read_text(encoding="utf-8-sig"))
            except (OSError, tomllib.TOMLDecodeError) as exc:
                fail(f"cannot read {path}: {exc}")
    return {}


def main_checkout(project_root: Path) -> Path | None:
    """The first entry of `git worktree list` is the main checkout; None when that is project_root itself."""
    listing = run(["git", "worktree", "list", "--porcelain"], project_root)
    first = next((line[len("worktree ") :] for line in listing.splitlines() if line.startswith("worktree ")), None)
    if first is None or Path(first).resolve() == project_root.resolve():
        return None
    return Path(first)


def configured_output_folder(project_root: Path) -> str | None:
    path = project_root / USER_CONFIG
    if not path.is_file():
        return None
    try:
        value = tomllib.loads(path.read_text(encoding="utf-8-sig")).get("core", {}).get("output_folder")
    except (OSError, tomllib.TOMLDecodeError):
        return None
    return value if isinstance(value, str) and value else None


def discover_module_skills(repo_root: Path, modules: list[str] | tuple[str, ...]) -> list[str]:
    """Discover direct `<repo_root>/skills/<module>/<skill>/SKILL.md` skills for the named modules."""
    skills_root = repo_root / "skills"
    if not skills_root.is_dir():
        fail(f"cannot discover module skills: {skills_root} does not exist")
    available = sorted(p.name for p in skills_root.iterdir() if p.is_dir())
    found: list[str] = []
    seen: set[str] = set()
    for raw in modules:
        mod = MODULE_ALIASES.get(raw, raw)
        mod_dir = skills_root / mod
        if not mod_dir.is_dir():
            fail(f"unknown module {raw!r} under {skills_root}; available: {', '.join(available)}")
        for child in sorted(mod_dir.iterdir()):
            if child.is_dir() and (child / "SKILL.md").is_file() and child.name not in seen:
                seen.add(child.name)
                found.append(child.name)
    return found


def discover_source_skills(source_dir: Path) -> list[str]:
    """Discover skill folders in an external local repo (flat `skills/<skill>`, grouped `skills/<mod>/<skill>`, or top-level)."""
    candidates: list[Path] = []
    skills_root = source_dir / "skills"
    if skills_root.is_dir():
        for child in sorted(skills_root.iterdir()):
            if not child.is_dir():
                continue
            if (child / "SKILL.md").is_file():
                candidates.append(child)
            else:
                for grandchild in sorted(child.iterdir()):
                    if grandchild.is_dir() and (grandchild / "SKILL.md").is_file():
                        candidates.append(grandchild)
    else:
        for child in sorted(source_dir.iterdir()):
            if child.is_dir() and not child.name.startswith(".") and (child / "SKILL.md").is_file():
                candidates.append(child)
    seen: set[str] = set()
    names: list[str] = []
    for path in candidates:
        if path.name not in seen:
            seen.add(path.name)
            names.append(path.name)
    return names


def resolve_local_source(raw: str, project_root: Path, main: Path | None) -> Path | None:
    """Resolve a local path source relative to project_root or main checkout; return None for remote refs."""
    expanded = Path(raw).expanduser()
    if expanded.is_absolute():
        return expanded.resolve() if expanded.is_dir() else None
    looks_local = raw.startswith((".", "~")) or "/" not in raw or (project_root / expanded).is_dir()
    for base in (project_root, main):
        if base is None:
            continue
        candidate = (base / expanded).resolve()
        if candidate.is_dir():
            return candidate
    if looks_local and raw.startswith((".", "~")):
        fail(f"extra source {raw!r} not found relative to {project_root}" + (f" or {main}" if main else ""))
    return None


def parse_extra_spec(spec: str) -> tuple[str, list[str] | None]:
    """Parse `<source>` or `<source>:<skill1>,<skill2>` (preserving URLs, ports, SSH git remotes, and Windows drives)."""
    if ":" not in spec:
        return spec, None
    # Split on the last colon only when the suffix looks like a skill list (never a path, URL port, or Windows drive).
    idx = spec.rfind(":")
    prefix, suffix = spec[:idx], spec[idx + 1 :]
    if (
        not prefix
        or not suffix
        or "/" in suffix
        or "\\" in suffix
        or suffix.isdigit()
        or (len(prefix) == 1 and prefix.isalpha())
    ):
        return spec, None
    if prefix in {"http", "https", "ssh", "git"}:
        return spec, None
    skills = [part.strip() for part in suffix.split(",") if part.strip()]
    return (prefix, skills) if skills else (spec, None)


def resolve_extras(
    cli_extras: list[str] | None,
    settings: dict,
    project_root: Path,
    main: Path | None,
) -> list[tuple[str, list[str]]]:
    """Build `(source, skills)` pairs for external skill repos from `dogfood.toml` and `--extra`."""
    raw_entries: list[tuple[str, list[str] | None]] = []
    for entry in settings.get("extras", []):
        if isinstance(entry, str):
            raw_entries.append(parse_extra_spec(entry))
        elif isinstance(entry, dict) and entry.get("source"):
            skills_val = entry.get("skills")
            skills_list = list(skills_val) if isinstance(skills_val, list) and skills_val else None
            raw_entries.append((str(entry["source"]), skills_list))
        else:
            fail(f"invalid [[extras]] entry in {SETTINGS}: {entry!r}")
    for spec in cli_extras or []:
        raw_entries.append(parse_extra_spec(spec))

    resolved: list[tuple[str, list[str]]] = []
    for raw_source, explicit_skills in raw_entries:
        local_dir = resolve_local_source(raw_source, project_root, main)
        if local_dir is not None:
            skills = explicit_skills or discover_source_skills(local_dir)
            if not skills:
                fail(f"no skills found under extra source {local_dir}")
            resolved.append((str(local_dir), skills))
        else:
            resolved.append((raw_source, explicit_skills or ["*"]))
    return resolved


def resolve_primary_skills(args: argparse.Namespace, settings: dict, discovery_root: Path) -> list[str]:
    """Select the primary skill list: `--minimal`, `--skills`, `--modules`, or default `core-tools` + `method` + `toolsmith` (+ `--with`)."""
    cli_minimal = bool(args.minimal)
    cli_explicit = any((args.skills, args.modules, args.with_modules))
    if cli_minimal and cli_explicit:
        fail("--minimal cannot be combined with --skills, --modules, or --with")
    if args.skills and (args.modules or args.with_modules):
        fail("--skills cannot be combined with --modules or --with")

    if cli_minimal:
        return list(MINIMAL_SKILLS)
    if args.skills:
        return list(args.skills)
    if args.modules:
        modules = list(args.modules)
        for extra_mod in args.with_modules or []:
            if extra_mod not in modules:
                modules.append(extra_mod)
        return discover_module_skills(discovery_root, modules)
    if args.with_modules:
        modules = list(DEFAULT_MODULES)
        for extra_mod in args.with_modules:
            if extra_mod not in modules:
                modules.append(extra_mod)
        return discover_module_skills(discovery_root, modules)

    # Fall back to dogfood.toml settings, then default full core-tools + method + toolsmith.
    if settings.get("minimal") and (settings.get("skills") or settings.get("modules") or settings.get("with_modules")):
        fail(f"{SETTINGS}: minimal cannot be combined with skills, modules, or with_modules")
    if settings.get("skills") and (settings.get("modules") or settings.get("with_modules")):
        fail(f"{SETTINGS}: skills cannot be combined with modules or with_modules")
    if settings.get("minimal"):
        return list(MINIMAL_SKILLS)
    if settings.get("skills"):
        return list(settings["skills"])
    modules = list(settings.get("modules") or DEFAULT_MODULES)
    for extra_mod in settings.get("with_modules", []):
        if extra_mod not in modules:
            modules.append(extra_mod)
    return discover_module_skills(discovery_root, modules)


def reset(project_root: Path, main: Path | None) -> None:
    """Remove the skills the lock file records, `_bmad` and the lock; keep `_bmad-output` and dogfood.toml."""
    if main is None:
        fail("--reset only runs in a secondary worktree: the main checkout's _bmad/custom holds the ticket path")
    lock = project_root / "skills-lock.json"
    try:
        installed = list(json.loads(lock.read_text(encoding="utf-8-sig"))["skills"])
    except (OSError, ValueError, KeyError):
        installed = []
    # `npx skills remove` also deletes from this repo's own tracked skills/ folder, so remove the
    # installed copies (agent folders are dot-prefixed, so skills/ is never matched) ourselves.
    copies = [path for name in installed for path in project_root.glob(f".*/skills/{name}")]
    for path in (*copies, project_root / "_bmad", lock):
        if path.is_symlink() or path.is_file():
            path.unlink()
        elif path.exists():
            shutil.rmtree(path)
    print(f"reset: removed {len(installed)} skills, _bmad and skills-lock.json")


def install_skills(project_root: Path, source: str, skills: list[str], agents: list[str]) -> None:
    cli = ["skills"] if shutil.which("skills") else ["npx", "--yes", "skills"]
    run([*cli, "add", source, "-s", *skills, "-a", *agents, "-y"], project_root)
    label = "all skills" if skills == ["*"] else f"{len(skills)} skills"
    print(f"installed {label} from {source}")


def _flatten_answer_table(table: dict, prefix: str = "") -> list[tuple[str, str]]:
    """Flatten nested TOML answer tables into dotted `(key, value)` pairs."""
    items: list[tuple[str, str]] = []
    for key, val in table.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(val, str):
            items.append((full_key, val))
        elif isinstance(val, dict):
            items.extend(_flatten_answer_table(val, full_key))
    return items


def _toml_string(val: str) -> str:
    """Serialize a string as a valid TOML 1.0 basic string (preserving Unicode scalars like emoji)."""
    return json.dumps(val, ensure_ascii=False).replace("\x7f", "\\u007f")


def load_known_answers(settings: dict) -> dict[tuple[str, str], str]:
    """Load default answers from `tools/dogfood-answers.toml` merged with `[answers]` from `dogfood.toml`."""
    answers: dict[tuple[str, str], str] = {}
    default_file = Path(__file__).with_name("dogfood-answers.toml")
    if default_file.is_file():
        data = tomllib.loads(default_file.read_text(encoding="utf-8-sig"))
        for mod, table in (data.get("modules") or {}).items():
            if isinstance(table, dict):
                for key, val in _flatten_answer_table(table):
                    answers[(mod, key)] = val
    for mod, table in (settings.get("answers") or {}).items():
        if isinstance(table, dict):
            for key, val in _flatten_answer_table(table):
                answers[(mod, key)] = val
    return answers


def format_module_answers_toml(answers: dict[tuple[str, str], str]) -> str:
    """Render `(module, key) -> value` pairs as a TOML `[modules.<module>]` document."""
    by_module: dict[str, list[tuple[str, str]]] = {}
    for (mod, key), val in sorted(answers.items()):
        by_module.setdefault(mod, []).append((key, val))
    lines: list[str] = []
    for mod, pairs in by_module.items():
        lines.append(f"[modules.{mod}]")
        for key, val in pairs:
            lines.append(f"{key} = {_toml_string(val)}")
        lines.append("")
    return "\n".join(lines)


def setup_bmad(project_root: Path, settings: dict) -> None:
    found = sorted(project_root.glob(".*/skills/bmad/scripts/setup.py"))
    if not found:
        fail("the install left no .*/skills/bmad/scripts/setup.py")
    # Agents that share a skills folder symlink to one copy; keep one script per real file.
    copies: dict[Path, Path] = {}
    for script in found:
        copies.setdefault(script.resolve(), script)
    scripts = list(copies.values())
    skill = scripts[0].parents[1]
    base_cmd = [
        "uv", "run", "--no-cache", str(scripts[0]),
        "--project-root", str(project_root),
        "--skill", str(skill),
        *[arg for script in scripts for arg in ("--root", str(script.parents[2]))],
    ]  # fmt: skip

    pending_raw = json.loads(run([*base_cmd, "--list-config-questions"], project_root))
    pending = pending_raw if isinstance(pending_raw, list) else []
    known = load_known_answers(settings)
    resolved_answers: dict[tuple[str, str], str] = {}
    for item in pending:
        mod, key = item["module"], item["key"]
        resolved_answers[(mod, key)] = known.get((mod, key), item.get("default", ""))

    tmp_path: Path | None = None
    try:
        setup_cmd = list(base_cmd)
        if resolved_answers:
            fd, raw_name = tempfile.mkstemp(prefix="dogfood-answers-", suffix=".toml")
            os.close(fd)
            tmp_path = Path(raw_name)
            tmp_path.write_text(format_module_answers_toml(resolved_answers), encoding="utf-8", newline="\n")
            setup_cmd.extend(["--module-answers", str(tmp_path)])
        result = run(setup_cmd, project_root)
    finally:
        if tmp_path is not None and tmp_path.exists():
            tmp_path.unlink()

    report = json.loads(result)
    print(f"_bmad: {report.get('status', 'done')}")
    issues = [*report.get("problems", []), *report.get("unmet_requirements", [])]
    if issues:
        fail("setup reported:\n" + "\n".join(json.dumps(issue) for issue in issues))


def copy_custom(project_root: Path, source: Path) -> None:
    """Copy source's files into _bmad/custom, leaving any file that already exists."""
    dest = project_root / "_bmad" / "custom"
    copied = 0
    for path in sorted(source.rglob("*")):
        target = dest / path.relative_to(source)
        if path.is_dir():
            target.mkdir(parents=True, exist_ok=True)
        elif not target.exists():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
            copied += 1
    print(f"custom: copied {copied} files from {source}")


def point_tickets(project_root: Path, main: Path | None) -> None:
    target = project_root / USER_CONFIG
    if configured_output_folder(project_root):
        print(f"tickets: {USER_CONFIG} already sets output_folder")
        return
    folder = configured_output_folder(main) if main else None
    if not folder:
        print("tickets: no local configuration; using the default _bmad-output")
        return
    if target.exists():
        print(f"tickets: {USER_CONFIG} exists without output_folder; left alone")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"[core]\noutput_folder = {json.dumps(folder)}\n", encoding="utf-8", newline="\n")
    print(f"tickets: output_folder = {folder}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--project-root", type=Path, default=Path.cwd(), help="the checkout to prepare; default cwd")
    parser.add_argument("--source", help="where `npx skills add` installs from; default the project root")
    parser.add_argument("--minimal", action="store_true", help="install only the minimal core+method workflow subset")
    parser.add_argument(
        "--modules",
        nargs="+",
        help="in-repo skill modules to install (replaces default core-tools + method + toolsmith)",
    )
    parser.add_argument(
        "--with",
        dest="with_modules",
        nargs="+",
        help="extra in-repo modules to add alongside core-tools + method + toolsmith (e.g. creative founder)",
    )
    parser.add_argument("--skills", nargs="+", help="explicit skill names to install")
    parser.add_argument(
        "--extra",
        action="append",
        metavar="SOURCE[:SKILL1,SKILL2]",
        help="extra local or remote skill source to install (repeatable)",
    )
    parser.add_argument("--agents", nargs="+", help="agents to install for")
    parser.add_argument("--custom-from", type=Path, help="a folder whose files are copied into _bmad/custom")
    parser.add_argument("--reset", action="store_true", help="first remove the installed skills and _bmad")
    args = parser.parse_args(argv)

    project_root = args.project_root.resolve()
    main_dir = main_checkout(project_root)
    settings = local_settings(project_root, main_dir)
    source = args.source or settings.get("source") or str(project_root)
    source_path = Path(source).expanduser()
    resolved_source = source_path if source_path.is_absolute() else (project_root / source_path)
    if resolved_source.is_dir():
        discovery_root = resolved_source.resolve()
        source = str(discovery_root)
    else:
        discovery_root = project_root
    skills = resolve_primary_skills(args, settings, discovery_root)
    extras = resolve_extras(args.extra, settings, project_root, main_dir)
    agents = list(args.agents or settings.get("agents") or DEFAULT_AGENTS)
    custom_from = args.custom_from or settings.get("custom_from")
    if custom_from:
        custom_from = Path(custom_from).expanduser().resolve()
        if not custom_from.is_dir():
            fail(f"custom_from {custom_from} is not a directory")
    has_wildcard_extra = any("*" in ext_skills for _, ext_skills in extras)
    all_primary_and_extra = set(skills) | {s for _, ext_skills in extras for s in ext_skills}
    missing = [skill for skill in REQUIRED_SKILLS if skill not in all_primary_and_extra]
    if missing and not has_wildcard_extra:
        fail(f"the skill list is missing {', '.join(missing)}, which setup needs to build _bmad")

    if args.reset:
        reset(project_root, main_dir)
    install_skills(project_root, source, skills, agents)
    for extra_source, extra_skills in extras:
        install_skills(project_root, extra_source, extra_skills, agents)
    setup_bmad(project_root, settings)
    if custom_from:
        copy_custom(project_root, custom_from)
    point_tickets(project_root, main_dir)
    return 0


if __name__ == "__main__":
    reconfigure_stdio()
    sys.exit(main())
