# /// script
# requires-python = ">=3.11"
# dependencies = ["tomlkit>=0.13,<1"]
# ///
"""Build private, reproducible comparison inputs with the installed BMad resolver."""

from __future__ import annotations

import fnmatch
import importlib.util
import json
import shutil
import subprocess
from pathlib import Path

import tomlkit
from eval_common import contained, digest, inventory, unexpected_changes

ARMS = ("control", "candidate")
LAYERS = ("shipped", "team", "effective")


def freeze_core(selected: Path | None, snapshot: Path, previous: dict | None) -> dict:
    """Only the invocation or the runner's own installation can select executable helpers."""
    if selected is None:
        skills = Path(__file__).resolve().parents[2]
        if skills.name == "toolsmith" and skills.parent.name == "skills":
            skills = skills.parent / "core-tools"
        selected = skills / "bmad/scripts"
    scripts = selected.resolve()
    if not all((scripts / name).is_file() for name in ("config_utils.py", "resolve_customization.py")):
        raise ValueError("select trusted Core Tools helpers with --core-scripts")
    snapshot.mkdir()
    for script in scripts.glob("*.py"):
        shutil.copy2(script, snapshot / script.name)
    identity = {"core_scripts": str(scripts), "core_digest": digest(inventory(snapshot))}
    if previous is not None and any(previous.get(k) != v for k, v in identity.items()):
        raise ValueError("resume core helpers differ. Select the original trusted --core-scripts or start a new run.")
    return identity


def load_core(scripts: Path):
    path = scripts / "config_utils.py"
    spec = importlib.util.spec_from_file_location("_eval_config", path)
    if not spec or not spec.loader or not (scripts / "resolve_customization.py").is_file():
        raise ValueError("Select installed BMad helpers with --core-scripts")
    core = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(core)
    if not hasattr(core, "find_bmad_roots"):
        raise ValueError("Customization comparisons need newer helpers. Update BMad core and rerun bmad setup.")
    return core


def leaves(data, prefix=""):
    for key, value in data.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            yield from leaves(value, path)
        else:
            yield path, value


def apply_edit(data, op, item):
    """Edit the source, including one list entry or rule by zero-based index."""
    parts = item["key"].split(".")

    def key(obj, s):
        return int(s) if isinstance(obj, list) and s.isdecimal() else s

    try:
        for part in parts[:-1]:
            if op == "set" and isinstance(data, dict):
                data.setdefault(part, {})
            data = data[key(data, part)]
        last = key(data, parts[-1])
        if op == "remove":
            del data[last]
        else:
            data[last] = item["value"]
    except (KeyError, TypeError, IndexError, ValueError) as exc:
        raise ValueError(f"invalid source edit for {item['key']}") from exc


def validate(plan, skill):
    if not isinstance(plan, dict) or set(plan) - {
        "mode",
        "skill",
        "control",
        "candidate",
        "allow_outputs",
        "cases",
        "runs",
        "inputs",
        "siblings",
        "config",
    }:
        raise ValueError("invalid or unknown customization plan fields")
    if plan.get("mode", "customization") != "customization" or plan.get("skill", skill.name) != skill.name:
        raise ValueError("plan skill or mode does not match")
    for field in ("allow_outputs", "cases", "inputs", "siblings"):
        if not isinstance(plan.get(field, []), list) or any(
            not isinstance(v, str) or not v.strip() for v in plan.get(field, [])
        ):
            raise ValueError(f"{field} must be a list of names")
    if "cases" in plan and not plan["cases"]:
        raise ValueError("empty case selection")
    if type(plan.get("runs", 1)) is not int or plan.get("runs", 1) < 1:
        raise ValueError("runs must be a positive integer")
    if "config" in plan and (not isinstance(plan["config"], str) or not plan["config"]):
        raise ValueError("config must name a sanitized TOML fixture")
    cache = f"_bmad/render/{skill.name}/**"
    for dest in [
        *([plan["config"]] if "config" in plan else []),
        *(item for item in plan.get("allow_outputs", []) if item != cache),
        *plan.get("inputs", []),
    ]:
        if (
            Path(dest).is_absolute()
            or ".." in Path(dest).parts
            or dest.casefold().startswith(("_bmad/", "."))
            or "\\" in dest
        ):
            raise ValueError("use project-relative inputs and outputs outside private folders")
    control = plan.get("control")
    candidate = plan.get("candidate")
    if not isinstance(control, dict) or set(control) != {"layers"} or control["layers"] not in LAYERS:
        raise ValueError("control requires shipped, team or effective layers")
    if not isinstance(candidate, dict):
        raise ValueError("candidate required")
    if set(candidate) == {"layers"} and candidate["layers"] in LAYERS:
        return []
    if candidate.get("from") != "control" or set(candidate) - {"from", "remove", "set"}:
        raise ValueError("candidate must select layers or edit from control")
    edits = []
    for op in ("remove", "set"):
        if not isinstance(candidate.get(op, []), list):
            raise ValueError("edits must be arrays")
        for item in candidate.get(op, []):
            keys = {"file", "key", "scope"} | ({"value"} if op == "set" else set())
            if (
                not isinstance(item, dict)
                or set(item) != keys
                or any(not isinstance(item[k], str) or not item[k] for k in ("file", "key", "scope"))
            ):
                raise ValueError("each source edit needs scope, file, key and a value only for set")
            edits.append((op, item))
    if not edits:
        raise ValueError("no candidate edits")
    return edits


def sources(core, project, skill, layers, edits):
    roots = core.find_bmad_roots(project)
    if roots and roots[-1] != project:
        raise ValueError("--project-root must point to the active BMad project")
    roots = roots or (project,)
    remaining = list(edits)
    for personal in (False, True):
        if personal and layers != "effective":
            break
        for root in roots:
            level = "project" if root == project else "workspace"
            scope = level + ("-personal" if personal else "-team")
            suffix = ".user.toml" if personal else ".toml"
            for name in ("rules", skill.name):
                filename = name + suffix
                path = root / "_bmad" / "custom" / filename
                fallback = False
                if personal:
                    path, fallback = core._resolve_personal_custom_file(root, filename)
                if layers == "shipped":
                    continue
                if path and path.is_symlink():
                    raise ValueError(f"provide an explicit local copy of {filename}")
                data = (core.load_cross_boundary_toml(path) if fallback else core.load_toml(path)) if path else {}
                for edit in list(remaining):
                    op, item = edit
                    if (item["scope"], item["file"]) == (scope, filename):
                        apply_edit(data, op, item)
                        remaining.remove(edit)
                if data:
                    yield level, filename, scope, data, fallback
    if remaining:
        raise ValueError("edit does not target a selected layer of this skill")


def _render_digest(root: Path, skill: Path) -> str:
    # Each arm has a fresh render tree. Both levels of a generated link depend on the scratch path.
    manifests = list((root / "_bmad" / "render" / skill.name).glob("*/*/manifest.json"))
    if len(manifests) != 1:
        raise ValueError(f"Expected one rendered generation for {skill.name}")
    generation = manifests[0].parent
    outputs = {}
    for path in generation.rglob("*.md"):
        content = path.read_text(encoding="utf-8")
        for folder, token in (
            (generation, "{render-root}"),
            (root, "{project-root}"),
            (root.parent, "{workspace-root}"),
        ):
            content = content.replace(folder.as_posix(), token).replace(str(folder), token)
        outputs[path.relative_to(generation).as_posix()] = content
    return digest(outputs)


def shared_inputs(plan, project, scripts, root):
    """Freeze the approved config, helpers and extra inputs once for all arms and siblings."""
    shutil.copytree(scripts, root / "_bmad/scripts")
    config = root / "_bmad" / "config.toml"
    if plan.get("config"):
        shutil.copy2(contained(project, plan["config"]), config)
    else:
        config.touch()
    for name in plan.get("inputs", []):
        dest = contained(root, name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(contained(project, name), dest)
    return root


def arm(core, shared, project, skill, base, layers, edits):
    root = shutil.copytree(shared, base / "project")
    defaults = core.load_toml(skill / "customize.toml", required=True)
    origins = {}
    for key, _ in leaves(defaults):
        origins[key] = ["shipped"]
    for level, name, scope, data, fallback in sources(core, project, skill, layers, edits):
        folder = root if level == "project" else base
        path = folder / "_bmad" / "custom" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        origin = f"{scope}/{name}" + (" (linked fallback)" if fallback else "")
        if name in core.CUSTOM_RULES_FILES:
            selected = []
            for index, (rule_id, patterns, surface, payload) in enumerate(core._parse_rules_data(data, path=path)):
                if not any(fnmatch.fnmatchcase(skill.name, p) for p in patterns) or (
                    surface and surface not in defaults
                ):
                    continue
                selected.append(data["rules"][index])
                for key, _ in leaves(payload):
                    if key in origins:
                        origins[key].append(f"{origin}#{rule_id or index}")
            data = {"rules": selected}
            if not selected:
                continue
        else:
            for key, _ in leaves(data):
                origins.setdefault(key, []).append(origin)
        path.write_text(tomlkit.dumps(data), encoding="utf-8", newline="\n")
    roots = core.find_bmad_roots(root)
    expected = (base, root) if (base / "_bmad").exists() else (root,)
    if roots != expected:
        raise ValueError("scratch roots differ from the selected workspace and project")
    report = core.check_customization(roots, skill)
    if not report["ok"]:
        raise ValueError(
            f"invalid customization for {skill.name}: "
            + ", ".join(str(e.get("key") or e.get("kind") or "invalid setting") for e in report["errors"])
        )
    merged = core.load_customization_for_roots(roots, skill)
    values = dict(leaves(merged))
    duplicates = {
        key: len(v) - len({digest(i) for i in v})
        for key, v in values.items()
        if isinstance(v, list) and len(v) != len({digest(i) for i in v})
    }
    view = {
        "sources": {key: v for key, v in origins.items() if v != ["shipped"]},
        "duplicates": duplicates,
        "warnings": [w.get("kind", "warning") for w in report["warnings"]],
    }
    refs = core._extract_concrete_file_refs(merged)
    for ref in refs:
        if not contained(root, ref).is_file():
            raise ValueError("file: input absent from staged project. Include an approved relative input in the plan.")
    view["masked"] = {
        key: origin[:-1]
        for key, origin in view["sources"].items()
        if len(origin) > 1 and not isinstance(values.get(key), list)
    }
    if (skill / "workflow.md").is_file() and "render_skill.py" in (skill / "SKILL.md").read_text(encoding="utf-8"):
        result = subprocess.run(
            [
                "uv",
                "run",
                "--no-project",
                str(root / "_bmad/scripts/render_skill.py"),
                "--project-root",
                str(root),
                "--skill",
                str(skill),
                "--require-version",
                "2",
            ],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=90,
        )
        if result.returncode:
            raise ValueError(f"{skill.name} failed to render in {base.name}. Check selectors and required config.")
        view["rendered"] = _render_digest(root, skill)
        shutil.rmtree(root / "_bmad" / "render", ignore_errors=True)
    for key, value in values.items():
        values[key] = (
            json.dumps(value, sort_keys=True, default=str)
            .replace(str(root), "{project-root}")
            .replace(str(base), "{workspace-root}")
        )
    return view, values


def prepare(plan, skill, project, scripts, scratch, *, show_keys=()):
    edits = validate(plan, skill)
    shared = shared_inputs(plan, project, scripts, scratch / "shared")
    core = load_core(scripts)
    return compare_layers(core, shared, plan, skill, project, scratch, edits, show_keys)


def compare_layers(core, shared, plan, skill, project, scratch, edits, show_keys=()):
    report = {}
    values = {}
    dirs = {}
    for side in ARMS:
        layers = plan[side].get("layers", plan["control"]["layers"])
        dirs[side] = scratch / side
        report[side], values[side] = arm(
            core, shared, project, skill, dirs[side], layers, edits if side == "candidate" else []
        )
    a, b = (values[name] for name in ARMS)
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    for key in show_keys:
        if key not in a and key not in b:
            raise ValueError(f"unknown effective key: {key}")
        for side in ARMS:
            report[side].setdefault("values", {})[key] = json.loads(values[side].get(key, "null"))
    report["changed_keys"] = changed
    report["render_changed"] = report["control"].get("rendered") != report["candidate"].get("rendered")
    report["equivalent"] = not changed and not report["render_changed"]
    report["scope"] = "resolved inputs only"
    report["siblings"] = {}
    for i, path in enumerate(plan.get("siblings", [])):
        sibling = contained(project, path)
        scoped = {k: v for k, v in plan.items() if k not in ("siblings", "skill")}
        if edits and not all(item["file"] in core.CUSTOM_RULES_FILES for _, item in edits):
            raise ValueError("sibling checks require a rule change or layer comparison")
        result, _ = compare_layers(
            core, shared, scoped, sibling, project, scratch / f"sibling-{i}", validate(scoped, sibling)
        )
        report["siblings"][sibling.name] = {k: result[k] for k in ("changed_keys", "control", "candidate")}
    report["identity"] = digest([plan, {side: inventory(folder) for side, folder in dirs.items()}])
    return report, dirs


def stage(base, cwd):
    for src in (base / "project").iterdir():
        target = cwd / src.name
        if target.exists() and (
            not src.is_dir()
            or not target.is_dir()
            or src.name == "_bmad"
            or inventory(src).keys() & inventory(target).keys()
        ):
            raise ValueError(f"customization inputs collide with fixture root {src.name}")
        if src.is_dir():
            shutil.copytree(src, target, dirs_exist_ok=True)
        else:
            shutil.copy2(src, target)
    if (base / "_bmad").is_dir():
        shutil.copytree(base / "_bmad", cwd.parent / "_bmad")


def unexpected_writes(case_dir, allowed):
    before, after = (
        json.loads((case_dir / f"{stage}.json").read_text(encoding="utf-8-sig")) for stage in ("before", "after")
    )
    return unexpected_changes(before, after, allowed)
