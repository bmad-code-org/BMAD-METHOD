#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["tomlkit>=0.13,<1"]
# ///
"""Save a confirmed personal working preference without exposing the note in arguments or output."""

from __future__ import annotations

import argparse
import json
import os
import sys
import tomllib
from pathlib import Path

import tomlkit

sys.dont_write_bytecode = True
KEY = "working_preferences"


def edited(data: bytes, value: str | None, *, inherited: bool = False) -> bytes:
    from config_utils import drop_inherited_selection, toml_equal

    text = data.decode("utf-8-sig")
    expected = tomllib.loads(text)
    document = tomlkit.parse(text)
    if inherited:
        drop_inherited_selection(expected)
        drop_inherited_selection(document)
    if "core" not in document:
        document.add("core", tomlkit.table())
    if not isinstance(expected.setdefault("core", {}), dict):
        raise ValueError("invalid core settings")
    if value is None:
        if KEY not in document["core"]:
            raise ValueError("no local setting")
        del document["core"][KEY]
        del expected["core"][KEY]
    else:
        # TOML normalizes CRLF in multiline strings. Use escapes when the note contains a literal CR.
        document["core"][KEY] = tomlkit.string(value, multiline="\n" in value and "\r" not in value)
        expected["core"][KEY] = value
    result = tomlkit.dumps(document)
    if not toml_equal(tomllib.loads(result), expected):
        raise ValueError("unexpected TOML change")
    return result.encode("utf-8-sig" if data.startswith(b"\xef\xbb\xbf") else "utf-8")


def save(project: Path, previous: str | None, value: str | None) -> dict:
    scripts = project / "_bmad/scripts"
    if not (scripts / "config_utils.py").is_file():
        raise SystemExit("Refresh this project's shared scripts with bmad setup.")
    sys.path.insert(0, str(scripts))
    import config_utils as config

    if not hasattr(config, "drop_inherited_selection"):
        raise SystemExit("Refresh this project's shared scripts with bmad setup.")
    worktree = config.find_worktree_boundary()
    if worktree and not project.is_relative_to(worktree):
        raise SystemExit("Set up the active worktree locally. The main checkout is read-only.")
    target = config.project_user_config_path(project)
    try:
        with config.config_lock(target, config.worktree_fallback_user_config_candidate(project)):
            config.require_private_config(target)
            return save_locked(config, project, target, previous, value)
    except config.ConfigError as error:
        raise SystemExit(str(error)) from error


def save_locked(config, project: Path, target: Path, previous: str | None, value: str | None) -> dict:
    roots = config.find_bmad_roots(project) or (project,)
    source = config.worktree_fallback_user_config_candidate(project) or target
    if source.resolve() != source or (source.exists() and not source.is_file()):
        raise SystemExit("Use a regular personal settings file.")
    original = source.read_bytes() if source.exists() else None
    current, scope = config.preference_source(roots)
    if current != previous:
        raise SystemExit("The personal preference changed. Review the current note before saving.")
    if value is None and scope != "project":
        return {"saved": False, "removed": False, "effective_source": scope}
    if source != target and original is not None and KEY in tomllib.loads(original.decode("utf-8-sig")).get("core", {}):
        config.require_private_config(source)
    result = edited(original or b"", value, inherited=source != target)
    target.parent.mkdir(parents=True, exist_ok=True)
    with config.staging_path(target) as temporary:
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(result)
            config.require_private_config(target)
            if (source != target and target.exists()) or (source.read_bytes() if source.exists() else None) != original:
                raise SystemExit("Settings changed during the edit. Review them before saving.")
            os.replace(temporary, target)
        finally:
            temporary.unlink(missing_ok=True)
    effective, scope = config.preference_source(roots)
    if (
        target.read_bytes() != result
        or (value is None and scope == "project")
        or (value is not None and effective != value)
    ):
        raise SystemExit("Could not verify the saved preference. Check local settings before retrying.")
    return {"saved": True, "removed": value is None, "effective_source": scope}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", type=Path, required=True, help="local project containing _bmad/")
    parser.epilog = "Provide JSON on stdin with previous and value. Use null for an absent or removed note."
    args = parser.parse_args()
    try:
        request = json.loads(sys.stdin.buffer.read().decode("utf-8-sig"))
        if not isinstance(request, dict) or set(request) != {"previous", "value"}:
            parser.error("supply previous and value on stdin")
        for item in request.values():
            if item is not None and not (isinstance(item, str) and item.strip()):
                parser.error("use a nonblank note or null")
        outcome = save(args.project_root.resolve(), request["previous"], request["value"])
    except json.JSONDecodeError:
        parser.error("Pipe one JSON object with previous and value into this command on stdin.")
    except (ValueError, TypeError, OSError, tomlkit.exceptions.TOMLKitError):
        print("Cannot safely edit the personal settings. Check the local file and permissions.", file=sys.stderr)
        return 1
    print(json.dumps(outcome))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
    sys.exit(main())
