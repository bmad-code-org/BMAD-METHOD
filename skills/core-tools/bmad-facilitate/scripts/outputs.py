#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Inspect a selected output set, stage authorized work, and verify saved bytes.

inspect is read-only unless --prepare is supplied. Conditions and approval are
human decisions. A review fingerprint identifies the checked bytes only.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import sys
import tempfile
import tomllib
from contextlib import ExitStack
from datetime import date
from pathlib import Path

import yaml

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

import progress  # noqa: E402

PREFIX = "bmad-facilitate-"
MARKDOWN = {".md", ".markdown"}
ERRORS = (OSError, ValueError, RuntimeError, yaml.YAMLError)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def target(root: Path, name: str) -> Path:
    """Require portable names and keep every child inside the chosen directory."""
    if not isinstance(name, str) or not name.strip() or "\\" in name or ":" in name:
        raise ValueError(f"Expected a relative output path, got {name!r}")
    current = root
    for part in name.split("/"):
        if part in ("", ".", "..") or part.casefold() == ".bmad-save.lock":
            raise ValueError(f"Invalid relative path: {name}")
        current = current / part
        if current.is_symlink():
            raise ValueError(f"Choose a path without symlinks: {current}")
    if not current.resolve().is_relative_to(root) or (current.exists() and not current.is_file()):
        raise ValueError(f"Expected a file inside {root}: {name}")
    return current


def template_from(source: str | None) -> tuple[dict, str, dict, str | None]:
    if not source:
        return {}, "", {}, None
    pin = {}
    pin_root = None
    if source == "-":
        result = json.load(sys.stdin)
        selected = result.get("resolved") if isinstance(result, dict) else None
        if not isinstance(selected, dict) or not isinstance(selected.get("markdown"), str):
            raise ValueError("Expected the successful --resolve JSON on stdin")
        text = selected["markdown"]
        if "pin" in result:
            pin = result["pin"]
            pin_root = result.get("pin_root")
            if pin_root is not None and (not isinstance(pin_root, str) or not Path(pin_root).is_absolute()):
                raise ValueError("Expected an absolute project root for the selection")
            if not isinstance(pin, dict) or set(pin) != {"template_source", "template_extensions"}:
                raise ValueError("Expected an exact template source and its extension list")
            if not isinstance(pin["template_source"], str) or not pin["template_source"].strip():
                raise ValueError("Expected a nonempty template source")
            progress.names(pin, "template_extensions")
    else:
        text = Path(source).read_text(encoding="utf-8-sig")
    return progress.markdown(text, "template")[0], text, pin, pin_root


def inventory(root: Path, meta: dict, args, pin: dict, pin_root: str | None) -> dict:
    entries = meta.get("outputs", [])
    if not isinstance(entries, list) or ("outputs" in meta and not entries):
        raise ValueError("outputs must be a nonempty list")
    paths, conditional, definitions = [], {}, {}
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            raise ValueError("Each output needs a path")
        name = entry["path"]
        target(root, name)
        if "when" in entry:
            if not paths or not isinstance(entry["when"], str) or not entry["when"].strip():
                raise ValueError(f"{name}: keep the primary unconditional and supply text for each condition")
            conditional[name] = entry["when"]
        if "definition" in entry:
            definition = entry["definition"]
            if not isinstance(definition, str) or not definition.strip():
                raise ValueError(f"{name}: expected a definition path")
            if "://" not in definition and args.template != "-":
                definition = str((Path(args.template).parent / definition).resolve())
            definitions[name] = definition
        paths.append(name)
    if not paths and args.slug is not None:
        paths.append(root.name + ".md")
    if not paths and not args.primary:
        raise ValueError("Supply --primary with a filename or resolve an outputs list")
    if args.primary:
        if paths and args.primary != paths[0]:
            raise ValueError(f"Declared primary is {paths[0]}. Resolve any change of filename first.")
        if not paths:
            paths.append(args.primary)
    primary = paths[0]
    if args.authoring and Path(primary).suffix.lower() not in MARKDOWN:
        raise ValueError("Author the template in a Markdown file")
    folder = primary.rpartition("/")[0]
    for name in progress.companion_names(meta, primary):
        paths.append(f"{folder}/{name}" if folder else name)
    saved = []
    header = {}
    source = target(root, primary)
    if args.prepare != "create" and source.is_file() and source.suffix.lower() in MARKDOWN and not args.authoring:
        try:
            header, _ = progress.markdown(source.read_text(encoding="utf-8-sig"), primary)
            saved = progress.names(header, "artifacts")
        except ValueError:
            # examine() reports malformed input alongside the other files.
            pass
        if saved and not args.template and saved[0] == primary:
            paths.extend(name for name in saved[1:] if name not in args.add)
    if (args.prepare or pin) and "template_source" in header:
        # Older drafts can record absolute local paths. Keep their spelling on update.
        def portable(name: str) -> str:
            if pin_root and "://" not in name and Path(name).is_relative_to(pin_root):
                return Path(name).relative_to(pin_root).as_posix()
            return name

        source_name = header["template_source"]
        extensions = progress.names(header, "template_extensions")
        if not isinstance(source_name, str) or pin != {
            "template_source": portable(source_name),
            "template_extensions": [portable(name) for name in extensions],
        }:
            raise ValueError(
                "Restore the pinned source and extensions. Pipe their --exact --resolve result before editing."
            )
        pin = {"template_source": source_name, "template_extensions": extensions}
    managed = {}
    if args.managed or args.slug is not None:
        if args.authoring:
            raise ValueError("Authored templates keep their own frontmatter")
        identity = {}
        if args.template:
            identity["template"] = meta.get("template")
            if "version" in meta:
                identity["template_version"] = meta["version"]
            if any(not isinstance(v, str) or not v.strip() for v in identity.values()):
                raise ValueError("Supply a template ID and a nonempty version when declared")
        managed = {name: identity | pin for name in paths if Path(name).suffix.lower() in MARKDOWN}
    paths.extend(args.add)
    seen = set()
    if args.reuse and not args.authoring:
        raise ValueError("--reuse is for existing authoring resources")
    for name in paths + args.reuse:
        path = target(root, name)
        key = name.casefold()
        if key in seen or any(key.startswith(p + "/") or p.startswith(key + "/") for p in seen):
            raise ValueError(f"Colliding output paths: {name}")
        seen.add(key)
        if any(parent.exists() and not parent.is_dir() for parent in path.parents):
            raise ValueError(f"A file blocks the destination for {name}")
    include, exclude = set(args.include), set(args.exclude)
    if include & exclude or (include | exclude) - conditional.keys():
        raise ValueError("Use --include or --exclude once per declared conditional file")
    # A missing name can mean an undecided or newly introduced condition. Never infer exclusion.
    include.update(name for name in conditional if name in saved and name not in exclude)
    pending = [name for name in conditional if name not in include | exclude]
    selected = [name for name in paths if name not in exclude and name not in pending]
    reused = {name: digest(target(root, name).read_bytes()) for name in args.reuse}
    return {
        "primary": primary,
        "selected": selected,
        "conditions": conditional,
        "pending": pending,
        "excluded": sorted(exclude),
        "definitions": definitions,
        "authoring": args.authoring,
        "managed": managed,
        "pin": pin if "template_source" in header else {},
        "legacy_inventory": bool(header) and "artifacts" not in header and primary not in managed,
        "reused": reused,
    }


def snapshot(root: Path, plan: dict) -> dict[str, str | None]:
    if root.resolve() != root:
        raise ValueError(f"Destination changed: {root}")
    for name, expected in plan["reused"].items():
        if digest(target(root, name).read_bytes()) != expected:
            raise ValueError(f"Reused resource {name} changed. Inspect and review again.")
    state = {}
    for name in plan["selected"]:
        path = target(root, name)
        state[name] = digest(path.read_bytes()) if path.exists() else None
    return state


def reject_number(value: str):
    raise ValueError(f"Invalid JSON number {value}")


def metadata_errors(meta: dict, expected: dict) -> list[str]:
    errors = []
    if not isinstance(meta.get("title"), str) or not meta["title"].strip():
        errors.append("title")
    if meta.get("status") not in ("draft", "final"):
        errors.append("status")
    try:
        if date.fromisoformat(meta["updated"]).isoformat() != meta["updated"]:
            errors.append("updated")
    except (KeyError, TypeError, ValueError):
        errors.append("updated")
    if not isinstance(meta.get("sources"), list):
        errors.append("sources")
    errors.extend(key for key, value in expected.items() if meta.get(key) != value)
    return errors


def examine(root: Path, plan: dict, *, initial: bool = False) -> dict:
    """Collect findings across the entire set, including extras in each Markdown file."""
    findings, manual, documents, invalid = [], [], {}, []
    version_drift = {}
    state = snapshot(root, plan)
    for name in plan["pending"]:
        findings.append(f"{name}: unresolved condition")
    for name, fingerprint in state.items():
        definition = plan["definitions"].get(name)
        if definition and "://" not in definition and not Path(definition).is_file():
            findings.append(f"{name}: missing output definition {definition}")
        if fingerprint is None:
            findings.append(f"{name}: missing")
            continue
        path = target(root, name)
        suffix = path.suffix.lower()
        try:
            raw = path.read_bytes()
            if digest(raw) != fingerprint:
                raise ValueError("changed during inspection")
            if not raw.strip():
                raise ValueError("empty")
            if suffix in MARKDOWN:
                meta, body = progress.markdown(raw.decode("utf-8-sig"), name)
                authored = plan["authoring"] and name == plan["primary"]
                structure = progress.structure(body, [], authoring=authored)
                status = meta.get("status")
                if authored:
                    status = "draft" if structure["open_markers"] else None
                    if (
                        not all(isinstance(meta.get(k), str) and meta[k].strip() for k in ("template", "description"))
                        or not body.strip()
                    ):
                        findings.append(f"{name}: supply a template ID, description and coaching")
                documents[name] = {
                    "status": status,
                    "template": meta.get("template"),
                    "artifacts": progress.names(meta, "artifacts"),
                    **structure,
                }
                if authored:
                    manual.append(name)
                elif structure["content"] == "empty":
                    findings.append(f"{name}: empty body")
                if structure["open_markers"] or structure["omissions"]:
                    findings.append(f"{name}: unresolved open or omission markers")
                if status == "draft":
                    findings.append(f"{name}: draft")
                managed = name in plan.get("managed", {})
                expected = plan["managed"].get(name, {})
                if managed and meta.get("template") == expected.get("template"):
                    recorded, current = meta.get("template_version"), expected.get("template_version")
                    # Only the initial destination can establish an older version. Never trust a staged substitution.
                    original = initial or recorded == plan.get("recorded_versions", {}).get(name)
                    if original and current and isinstance(recorded, str) and recorded.strip() and recorded != current:
                        version_drift[name] = {"recorded": recorded, "current": current}
                        expected = {**expected, "template_version": recorded}
                errors = metadata_errors(meta, expected) if managed else []
                if name == plan["primary"] and not managed:
                    errors.extend(k for k, v in plan.get("pin", {}).items() if meta.get(k) != v)
                if name == plan["primary"] and not authored and meta.get("artifacts") != plan["selected"]:
                    if "artifacts" in meta or (
                        status in ("draft", "final") and len(state) > 1 and not plan.get("legacy_inventory")
                    ):
                        if managed:
                            errors.append("artifacts")
                        else:
                            findings.append(f"{name}: record the selected paths in artifacts")
                if errors:
                    invalid.append(name)
                    findings.append(f"{name}: fix managed frontmatter: {', '.join(errors)}")
            elif suffix == ".json":
                json.loads(raw.decode("utf-8-sig"), parse_constant=reject_number)
            elif suffix == ".toml":
                tomllib.loads(raw.decode("utf-8-sig"))
            elif suffix in {".yaml", ".yml"}:
                yaml.safe_load(raw.decode("utf-8-sig"))
            else:
                manual.append(name)
        except ERRORS as exc:
            invalid.append(name)
            findings.append(f"{name}: {exc}")
    return {
        "invalid": invalid,
        "version_drift": version_drift,
        "files": state,
        "documents": documents,
        "findings": findings,
        "format_checks_needed": manual,
    }


def inspect(args) -> dict:
    root = args.root.expanduser().resolve()
    meta, text, pin, pin_root = template_from(args.template)
    if args.slug is not None:
        if args.primary is not None or args.prepare in ("update", "resume") or "output" in meta:
            raise ValueError("Use --slug only for a new default destination without a primary override")
        parts = (meta.get("template"), args.slug)
        if any(not isinstance(s, str) or not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", s) for s in parts):
            raise ValueError("Use a template ID and slug of lowercase letters, numbers and single hyphens")
        root = root / "-".join(parts)
        if root.is_symlink() or (root.exists() and not root.is_dir()):
            raise ValueError(f"Choose a run folder without conflicts or symlinks: {root}")
    plan = inventory(root, meta, args, pin, pin_root)
    identities = destination_ids(root, plan) if args.prepare else {}
    report = examine(root, plan, initial=True)
    result = {"root": str(root), **plan, **report}
    if report["version_drift"]:
        plan["recorded_versions"] = {name: drift["recorded"] for name, drift in report["version_drift"].items()}
        result["managed"] = plan["managed"].copy()
        for name, version in plan["recorded_versions"].items():
            result["managed"][name] = {**plan["managed"][name], "template_version": version}
    if not args.prepare:
        return result
    current = report["files"]
    existing = {name for name, value in current.items() if value is not None}
    primary = plan["primary"]
    if args.prepare != "create":
        if primary not in existing:
            raise ValueError(f"{primary} is missing. Use Create for new work.")
        if args.prepare == "resume":
            status = report["documents"].get(primary, {}).get("status")
            if status == "final":
                raise ValueError(f"{primary} is final. Select Update or a different destination.")
            if args.authoring and status != "draft":
                raise ValueError(f"{primary}: no open authoring decisions. Check the source before editing.")
    elif existing:
        raise ValueError(
            f"Protect existing files: {', '.join(sorted(existing))}. Choose a new destination or authorize an edit."
        )
    if set(args.edit) - (existing - {primary}) or (args.prepare == "create" and args.edit):
        raise ValueError("--edit is only for existing selected companions on Resume or Update")
    for name in existing:
        if Path(name).suffix.lower() in MARKDOWN and name not in report["documents"]:
            raise ValueError(f"{name}: fix unreadable Markdown before editing")
    work = Path(tempfile.mkdtemp(prefix=PREFIX)).resolve()
    try:
        stage = work / "files"
        stage.mkdir()
        for name in [*current, *plan["reused"]]:
            dest = target(stage, name)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if name in existing or name in plan["reused"]:
                shutil.copyfile(target(root, name), dest)
        if text:
            (work / "template.md").write_text(text, encoding="utf-8", newline="\n")
        if snapshot(stage, plan) != current:
            raise ValueError("Destination changed while staging. Inspect again.")
        state = {
            "root": str(root),
            "plan": plan,
            "before": current,
            "identities": identities,
            "work": str(work),
            "protected": sorted(
                name for name in existing if report["documents"].get(name, {}).get("status") != "draft"
            ),
            "read_only": sorted(existing - {primary} - set(args.edit)),
        }
        write_state(work, state)
        return {**result, "work": str(work), "stage": str(stage), "read_only": state["read_only"]}
    except BaseException:
        shutil.rmtree(work)
        raise


def write_state(work: Path, state: dict) -> None:
    with tempfile.NamedTemporaryFile(dir=work, delete=False) as temp:
        pending = Path(temp.name)
        temp.write(json.dumps(state).encode())
    pending.replace(work / "state.json")


def identity(path: Path) -> list[int] | None:
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    return [info.st_dev, info.st_ino, info.st_mode, info.st_uid, info.st_gid, info.st_nlink, info.st_mtime_ns]


def destination_ids(root: Path, plan: dict) -> dict:
    return {name: identity(target(root, name)) for name in [*plan["selected"], *plan["reused"]]}


def publish(path: Path, data: bytes, before: str | None, identities, backup: Path, name: str) -> None:
    """Publish complete bytes, retaining the original inode until the set verifies."""
    expected = identities[name]
    temporary = backup.with_suffix(".new")
    try:
        with temporary.open("xb") as stream:
            stream.write(data)
        temporary.chmod(0o600)
        if before is not None:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError(f"Expected a single regular file: {path}")
            if not info.st_mode & 0o222 or not os.access(path, os.W_OK):
                raise ValueError(f"Read-only destination: {path}")
            if os.name == "posix":
                if info.st_uid != os.geteuid() or info.st_mode & (stat.S_ISUID | stat.S_ISGID):
                    raise ValueError(f"Cannot safely replace owner or special mode: {path}")
                if temporary.stat().st_gid != info.st_gid:
                    os.chown(temporary, -1, info.st_gid)
            temporary.chmod(stat.S_IMODE(info.st_mode))
            if identity(temporary)[2:5] != expected[2:5]:
                raise ValueError(f"Cannot preserve mode or ownership: {path}")
            # Both installation and rollback need hard links on this volume.
            probe = backup.with_suffix(".probe")
            os.link(temporary, probe)
            probe.unlink()
            if identity(path) != expected or digest(path.read_bytes()) != before:
                raise ValueError(f"{path} changed. Inspect again before updating.")
            # Capture the actual displaced file, even if an editor won the race after the check.
            os.replace(path, backup)
            if identity(backup) != expected or digest(backup.read_bytes()) != before:
                raise ValueError(f"{path} changed before replacement")
        # Publish only into a vacant name. A competing creation must survive.
        identities[name] = identity(temporary)
        os.link(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def workspace(path: Path) -> tuple[Path, dict]:
    work = path.resolve()
    if work.parent != Path(tempfile.gettempdir()).resolve() or not work.name.startswith(PREFIX):
        raise ValueError("Expected the work folder returned by --prepare")
    state = json.loads((work / "state.json").read_text(encoding="utf-8-sig"))
    if not isinstance(state, dict) or state.get("work") != str(work):
        raise ValueError("Workspace mismatch")
    return work, state


def verify_save(work: Path, state: dict) -> None:
    if destination_ids(Path(state["root"]), state["plan"]) != state.get("identities"):
        raise ValueError("Destination changed. Withhold handoff and inspect again.")
    for directory in (Path(state["root"]), work / "files"):
        if "final" not in state or snapshot(directory, state["plan"]) != state["before"]:
            raise ValueError("No matching save. Withhold handoff and check the selected files again.")


def result(args) -> dict:
    """Separate fulfillment of the request from the state of any saved files."""
    goal = args.goal
    artifact = "none"
    paths = {}
    changed = False
    if args.work:
        if goal not in ("draft", "final"):
            raise ValueError("A response or validation cannot claim a saved output")
        work, state = workspace(args.work)
        verify_save(work, state)
        changed = state.get("changed", False)
        artifact = "final" if state["final"] else "draft"
        if artifact == "final" and goal == "draft":
            raise ValueError("A final save exceeded the draft request. Report the changed paths.")
        root = Path(state["root"])
        saved = [str(root / name) for name, value in state["before"].items() if value is not None]
        paths = {"document": saved[0], "companions": saved[1:]}

    if args.delivery and (goal != "final" or artifact != "final"):
        raise ValueError("Delivery requires a verified final save")
    usable = args.usable or artifact == "final"
    ready = usable and not args.gap and (goal in ("response", "validate") or artifact == goal)
    complete = ready and all(item == "sent" for item in args.delivery)
    return {
        "status": "complete" if complete else "partial" if usable else "blocked",
        "artifact_status": artifact,
        **paths,
        "handoff_ready": ready and "pending" in args.delivery and "failed" not in args.delivery,
        "hook_ready": complete and artifact == "final" and changed,
    }


def work_action(args) -> dict:
    work, state = workspace(args.work)
    if args.action == "discard":
        shutil.rmtree(work)
        return {"discarded": str(work)}
    root, plan, stage = Path(state["root"]), state["plan"], work / "files"
    if args.action == "verify":
        if not state.get("final"):
            raise ValueError("No matching final save. Withhold handoff and check the selected files again.")
        verify_save(work, state)
        return {"verified": state["before"], "root": str(root)}
    report = examine(stage, plan)
    files = report["files"]
    for name in state["read_only"]:
        if files[name] != state["before"][name]:
            raise ValueError(f"{name} is read-only. Restore it or confirm an update before editing.")
    fingerprint = digest(json.dumps([plan, files], sort_keys=True).encode())
    if args.action == "check":
        return {**report, "fingerprint": fingerprint}
    before_files = state["before"]
    removed = [name for name in files if before_files[name] and not files[name]]
    if removed:
        raise ValueError(f"Restore missing staged files before saving: {removed}")
    if args.final is not None:
        if plan["authoring"] and plan["primary"].lower().endswith(".draft.md"):
            raise ValueError("Publish under a new library filename without .draft.md")
        if args.final != fingerprint:
            raise ValueError("Review is stale. Run check after the latest edit.")
        if report["findings"]:
            raise ValueError("Resolve before final save: " + ", ".join(report["findings"]))
        if set(args.checked) != set(report["format_checks_needed"]):
            raise ValueError(f"Confirm each external format check with --checked: {report['format_checks_needed']}")
    else:
        if files[plan["primary"]] is None:
            raise ValueError("Supply the primary draft before saving")
        if plan["authoring"]:
            if not plan["primary"].lower().endswith(".draft.md"):
                raise ValueError("Use a .draft.md filename to keep unfinished templates out of discovery")
            if not report["documents"].get(plan["primary"], {}).get("open"):
                raise ValueError("Name the next authoring decision in an <!-- open: ... --> marker")
        if (
            state.get("final")
            or plan["primary"] in state["protected"]
            or any(files[name] != before_files[name] for name in state["protected"])
        ):
            raise ValueError("Protect the final version. Save a draft separately.")
        for name in report["invalid"]:
            if files[name] != before_files[name]:
                raise ValueError(f"Fix the invalid draft format before saving: {name}")
        if any(
            doc["status"] == "final" and files[name] != before_files[name] for name, doc in report["documents"].items()
        ):
            raise ValueError("Mark drafts accurately before saving")
    if snapshot(root, plan) != before_files:
        raise ValueError("Destination changed. Preserve the new work and inspect again.")
    changed = [name for name in [*plan["selected"][1:], plan["primary"]] if before_files[name] != files[name]]
    retained = set()
    with ExitStack() as locks:
        # Lock by destination directory, even when two runs use different roots.
        directories = {}
        for name in state["identities"] if changed else []:
            parent = target(root, name).parent
            if name not in changed and not parent.is_dir():
                continue
            if parent not in directories:
                parent.mkdir(parents=True, exist_ok=True)
                lock = parent / ".bmad-save.lock"
                try:
                    lock.mkdir(mode=0o700)
                except FileExistsError as exc:
                    raise ValueError(f"Save lock exists: {lock}. Inspect before retrying.") from exc
                locks.callback(release_lock, lock, retained)
                directories[parent] = lock
        if snapshot(root, plan) != before_files or destination_ids(root, plan) != state["identities"]:
            raise ValueError("Destination changed. Preserve the new work and inspect again.")
        commit_files(work, state, files, changed, directories, retained, args.final is not None)
    return {
        "saved": [n for n in files if files[n]],
        "changed": changed,
        "version_drift": report["version_drift"],
        "root": str(root),
        "final": state["final"],
        "findings": report["findings"],
    }


def release_lock(lock, retained):
    if lock not in retained:
        lock.rmdir()


def restore(path, backup, installed, content):
    """Only discard our own publication. Never overwrite a concurrent editor during rollback."""
    current = identity(path)
    if current is not None:
        if current != installed or digest(path.read_bytes()) != content:
            raise ValueError("changed during save")
        displaced = backup.with_suffix(".rollback")
        os.replace(path, displaced)
        if identity(displaced) != installed or digest(displaced.read_bytes()) != content:
            # Another file arrived between inspection and removal. Return it if the name is still free.
            os.link(displaced, path, follow_symlinks=False)
            displaced.unlink()
            raise ValueError("changed during rollback")
        displaced.unlink()
    if identity(backup) is not None:
        os.link(backup, path, follow_symlinks=False)
        backup.unlink()


def commit_files(work, state, files, changed, directories, retained, final):
    root, plan = Path(state["root"]), state["plan"]
    originals = state["identities"]
    expected = originals.copy()
    attempted = {}
    updated = None

    def discard_backups():
        for backup in attempted.values():
            backup.unlink(missing_ok=True)

    step = "verification"
    try:
        for name in changed:
            step = name
            data = target(work / "files", name).read_bytes()
            if digest(data) != files[name]:
                raise ValueError(f"Staged file changed: {name}")
            path = target(root, name)
            backup = directories[path.parent] / str(len(attempted))
            attempted[name] = backup
            publish(path, data, state["before"][name], expected, backup, name)
        step = "verification"
        if snapshot(root, plan) != files or destination_ids(root, plan) != expected:
            raise ValueError("Saved files changed during verification")
        for name, backup in attempted.items():
            if originals[name] is not None and (
                identity(backup) != originals[name] or digest(backup.read_bytes()) != state["before"][name]
            ):
                raise ValueError(f"{name} changed during save")
        # A native draft can become final without a byte change. A final retry earns no new authority.
        draft_changed = not state.get("final") and state.get("changed", False)
        updated = dict(state, before=files, final=final, identities=expected, changed=bool(changed) or draft_changed)
        write_state(work, updated)
        state.update(updated)
    except BaseException as exc:
        # Replacement can succeed before cancellation reaches the caller.
        try:
            committed = updated is not None and workspace(work)[1] == updated
        except ERRORS:
            # A lost receipt workspace must not prevent rollback from the destination backups.
            committed = False
        if committed:
            discard_backups()
            raise
        remaining = []
        for name, backup in reversed(attempted.items()):
            temporary = backup.with_suffix(".new")
            try:
                path = target(root, name)
                current = identity(path)
                if current != originals[name] or identity(backup) is not None:
                    installed = expected[name]
                    if current and installed and current == identity(temporary):
                        # Failed cleanup left the staging link on a new file.
                        installed = installed.copy()
                        installed[5] += 1
                    restore(path, backup, installed, files[name])
            except BaseException as failure:
                remaining.append(f"{name}: {failure}")
            for leftover in (backup, temporary, backup.with_suffix(".probe"), backup.with_suffix(".rollback")):
                if identity(leftover) is not None:
                    retained.add(backup.parent)
                    remaining.append(f"Check recovery file at {leftover}")
        message = (
            f"Save interrupted at {step}. Attempted: {', '.join(attempted) or 'none'}. "
            f"Rollback failures: {', '.join(remaining) or 'none'}. "
            f"Check destination before retrying. {exc}"
        )
        if isinstance(exc, ERRORS):
            raise ValueError(message) from exc
        print(message, file=sys.stderr)
        raise
    discard_backups()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(required=True, dest="action")
    listing = actions.add_parser("inspect", help="read the inventory and optionally stage selected work")
    listing.add_argument("root", type=Path, help="destination directory")
    listing.add_argument("--template", help="effective Markdown file, or - for --resolve JSON on stdin")
    listing.add_argument("--primary", help="relative primary filename when the template has no outputs list")
    listing.add_argument("--slug", help="create a managed <template>-<slug> directory under root on save")
    listing.add_argument("--managed", action="store_true", help="check managed Markdown metadata at an existing path")
    for flag, help_text in [
        ("include", "applicable conditional file"),
        ("exclude", "inapplicable conditional file"),
        ("add", "additional requested output, such as a view"),
        ("reuse", "existing resource to stage read-only outside the authored output set"),
        ("edit", "explicitly authorized existing companion"),
    ]:
        listing.add_argument("--" + flag, action="append", default=[], help=help_text + " (repeatable)")
    listing.add_argument(
        "--authoring", action="store_true", help="the primary is a reusable template with its own metadata"
    )
    listing.add_argument("--prepare", choices=["create", "resume", "update"], help="create a temporary working copy")
    outcome = actions.add_parser("result", help="check completion without writing or running actions")
    outcome.add_argument("goal", choices=["response", "validate", "draft", "final"], help="requested result")
    outcome.add_argument("--work", type=Path, help="workspace after a successful save, before discard")
    outcome.add_argument("--usable", action="store_true", help="returning a useful response, findings or draft")
    outcome.add_argument("--gap", action="store_true", help="a required part remains unresolved")
    outcome.add_argument(
        "--delivery",
        choices=["pending", "sent", "failed"],
        action="append",
        default=[],
        help="state of each authorized delivery of the saved final files (repeatable)",
    )
    for action, description in [
        ("check", "inspect staged files and return their fingerprint"),
        ("save", "publish staged drafts or reviewed final files"),
        ("verify", "verify the final saved bytes before handoff"),
        ("discard", "remove this temporary workspace only"),
    ]:
        command = actions.add_parser(action, help=description)
        command.add_argument("work", type=Path)
        if action == "save":
            command.add_argument(
                "--checked", action="append", default=[], help="file verified with a format-specific check (repeatable)"
            )
            mode = command.add_mutually_exclusive_group(required=True)
            mode.add_argument("--draft", action="store_true")
            mode.add_argument("--final", metavar="FINGERPRINT")
    args = parser.parse_args(argv)
    try:
        action = {"inspect": inspect, "result": result}.get(args.action, work_action)
        print(json.dumps(action(args), ensure_ascii=False, indent=2))
        return 0
    except (*ERRORS, KeyError, TypeError) as exc:
        print(json.dumps({"error": str(exc)}))
        return 1


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.exit(main())
