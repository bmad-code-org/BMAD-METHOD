#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7", "markdown-it-py>=3,<5"]
# ///
"""Plan and checkpoint a Distill collection. Only the parent writes the state file."""

import argparse
import json
import os
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from inventory import digest  # noqa: E402
from verify_notes import read_note, verify  # noqa: E402


def save(path, state):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as file:
        tmp = Path(file.name)
        try:
            json.dump(state, file, indent=2)
            file.close()
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def group_sources(items, threshold, per_file):
    groups = {}
    for item in items:
        groups.setdefault(item["root"], []).append(item)
    for root, files in groups.items():
        if per_file or sum(f["bytes"] for f in files) >= threshold * 1000:
            for f in files:
                yield f["path"], [f]
        else:
            yield root, files


def invalidate(nodes, changed):
    # A child can be shared by multiple syntheses.
    while changed:
        parents = set()
        for path, entry in nodes.items():
            if changed.intersection(entry.get("children", [])) and entry["stage"] != "pending":
                entry["stage"] = "pending"
                parents.add(path)
        changed = parents


def plan(args, state):
    inv = json.loads(args.inventory.read_text(encoding="utf-8-sig"))
    if inv["pending_extraction"] or not inv["sources"] or args.threshold <= 0:
        raise ValueError("supply readable sources, complete extractions and a positive threshold")
    sources = {
        root: {f["path"]: f.get("original_digest", f["digest"]) for f in files}
        for root, files in group_sources(inv["sources"], args.threshold, args.per_file)
    }
    settings = [digest(p) for p in args.context]
    old = state.get("sources", {})
    origins = state.get("selection", {}).get("origins", {})
    nodes = state["notes"]
    removed = sorted(old.keys() - sources.keys())
    changed = set()
    blocked = []
    seen, counts = {}, {}
    for path, entry in nodes.items():
        source = entry.get("source")
        if Path(path).exists() and digest(Path(path)) != entry["digest"]:
            blocked.append(path)
        if (
            path in blocked
            or not Path(path).exists()
            or verify(Path(path), seen=seen, counts=counts)["errors"]
            or state.get("budget") != args.threshold * 1000
            or state.get("settings") != settings
            or origins.get(source) != inv["origins"].get(source)
            or (source and (source not in sources or old.get(source) != sources[source]))
        ):
            changed.add(path)
            entry["stage"] = "pending"
    invalidate(nodes, changed)
    selection = {k: inv[k] for k in ("roots", "outputs", "include", "exclude", "origins")}
    selection["outputs"] = sorted(set(selection["outputs"]) | set(state.get("selection", {}).get("outputs", [])))
    state.update(
        selection=selection,
        settings=settings,
        sources=sources,
        budget=args.threshold * 1000,
        per_file=args.per_file,
        notes_only=args.notes_only,
        blocked=blocked,
    )
    if old.keys() != sources.keys() and state.get("final") in nodes:
        nodes[state["final"]]["stage"] = "pending"
    queue = {s: {"stage": "pending"} for s in sources}
    combined = {}
    for path, entry in nodes.items():
        if "source" not in entry:
            combined[path] = {"children": entry["children"], "stage": entry["stage"]}
        elif entry["source"] in sources:
            queue[entry["source"]] = {"note": path, "stage": entry["stage"], "body_bytes": entry["body_bytes"]}
    return {
        "queue": queue,
        "combined": combined,
        "removed": removed,
        "protected": blocked,
        "orphaned": [p for p, e in nodes.items() if "source" in e and e["source"] not in sources],
        "previous_final": state.get("final"),
        "skipped": inv["skipped"],
    }


def record(args, state):
    path = str(args.note.resolve(strict=True))
    nodes = state["notes"]
    if any(path in group for group in state["sources"].values()):
        raise ValueError("note path overlaps a source")
    if path in state["blocked"]:
        raise ValueError("manual edits detected, use a fresh output path")
    fields, _ = read_note(args.note)
    if "source" in fields:
        origin = fields["source"]
        if origin.lower().startswith(("https://", "http://")):
            source = str(args.source.resolve()) if args.source else None
            if state["selection"]["origins"].get(source) != origin:
                raise ValueError("URL does not match the saved origin")
        else:
            source = str((args.note.parent / origin).resolve())
            if args.source and str(args.source.resolve()) != source:
                raise ValueError("source mismatch")
        if source not in state["sources"]:
            raise ValueError(f"unknown source: {source}")
        for original, expected in state["sources"][source].items():
            if digest(Path(original)) != expected:
                raise ValueError(f"source changed since plan: {original}")
        for prior, entry in list(nodes.items()):
            if prior != path and entry.get("source") == source:
                del nodes[prior]
                invalidate(nodes, {prior})
        inputs = {"source": source}
    else:
        children = [str((args.note.parent / p).resolve()) for p in fields["notes"]]
        for child in children:
            if nodes.get(child, {}).get("stage") != "verified" or digest(Path(child)) != nodes[child]["digest"]:
                raise ValueError(f"unverified or changed child: {child}")
        if len(children) > 2 and sum(nodes[c]["body_bytes"] for c in children) > state["budget"]:
            raise ValueError("over budget: combine smaller groups or pairs first")
        inputs = {"children": children}

    def selected(entry):
        if "source" in entry:
            yield from state["sources"][entry["source"]]
        else:
            for child in entry["children"]:
                yield from selected(nodes[child])

    result = verify(args.note, args.temporary, selected=set(selected(inputs)))
    if result["errors"]:
        raise ValueError(json.dumps(result["errors"]))
    if path not in state["selection"]["outputs"]:
        state["selection"]["outputs"].append(path)
    entry = {
        **inputs,
        "digest": digest(args.note),
        "stage": args.stage,
        "unsettled": result["unsettled"],
        "body_bytes": result["body_bytes"],
    }
    if nodes.get(path) != entry:
        invalidate(nodes, {path})
    nodes[path] = entry
    return {"note": path, **entry}


def finish(args, state):
    nodes = state["notes"]
    remaining = set(state["sources"])
    visited = set()

    def visit(path):
        if path in visited:
            return
        visited.add(path)
        entry = nodes[path]
        if entry["stage"] != "verified" or digest(Path(path)) != entry["digest"]:
            raise ValueError(f"unverified or changed note: {path}")
        if "source" in entry:
            remaining.discard(entry["source"])
        else:
            for child in entry["children"]:
                visit(child)

    if bool(args.final) != (len(remaining) > 1 and not state["notes_only"]):
        raise ValueError("final note does not match planned output")
    if args.final:
        state["final"] = str(args.final.resolve())
        visit(state["final"])
    else:
        state.pop("final", None)
        for path, entry in nodes.items():
            if entry.get("source") in remaining:
                visit(path)
    if remaining:
        raise ValueError(f"missing coverage: {sorted(remaining)}")
    for files in state["sources"].values():
        for source, expected in files.items():
            if digest(Path(source)) != expected:
                raise ValueError(f"source changed since plan: {source}")
    result = {
        "notes": [
            {"note": p, "source": e["source"], "unsettled": e["unsettled"]}
            for p, e in nodes.items()
            if p in visited and "source" in e
        ]
    }
    if args.final:
        final = state["final"]
        result.update(note=final, unsettled=nodes[final]["unsettled"])
        groups = sorted(p for p in visited if "children" in nodes[p] and p != final)
        if groups:
            result["intermediate"] = groups
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("state", type=Path)
    subs = parser.add_subparsers(dest="command", required=True)
    inspect = subs.add_parser("show", help="read previous inputs and checkpoints")
    inspect.set_defaults(run=lambda _, state: {k: state[k] for k in ("selection", "per_file", "notes_only")})
    start = subs.add_parser("plan", help="compare a fresh inventory against saved work")
    start.add_argument("inventory", type=Path)
    start.add_argument(
        "--context", type=Path, action="append", required=True, help="rendered workflow and any persistent fact files"
    )
    start.add_argument("--threshold", type=int, default=200, help="split directories at this many decimal kB")
    start.add_argument("--per-file", action="store_true")
    start.add_argument("--notes-only", action="store_true", help="suppress the combined note")
    start.set_defaults(run=plan)
    check = subs.add_parser("record", help="checkpoint a mechanically valid note after writing or independent review")
    check.add_argument("stage", choices=["written", "reviewed", "verified"])
    check.add_argument("note", type=Path)
    check.add_argument("--source", type=Path, help="local copy for URL sources")
    check.add_argument("--temporary", type=Path, action="append", default=[])
    check.set_defaults(run=record)
    end = subs.add_parser("finish", help="check coverage and return headless results")
    end.add_argument("--final", type=Path)
    end.set_defaults(run=finish)
    args = parser.parse_args()
    try:
        if args.command == "plan" and not args.state.exists():
            state = {"version": 1, "notes": {}}
        else:
            state = json.loads(args.state.read_text(encoding="utf-8-sig"))
        if not isinstance(state, dict) or state.get("version") != 1 or not isinstance(state.get("notes"), dict):
            raise ValueError("invalid collection state")
        result = args.run(args, state)
        if args.command != "show":
            save(args.state, state)
        print(json.dumps(result))
    except (KeyError, TypeError, AttributeError, OSError, ValueError, RuntimeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors=sys.stdout.errors)
    sys.stderr.reconfigure(encoding="utf-8", errors=sys.stderr.errors)
    main()
