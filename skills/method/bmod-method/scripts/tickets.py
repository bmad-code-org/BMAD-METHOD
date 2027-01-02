#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Manage a BMad ticket tree. Use a command's --help for its inputs and output.

Use context to resume one item without loading a board or contacting a tracker.
Use status, next, or trace on a program, initiative, epic, or backlog folder.
For a single ticket, use find. With no folder, the active initiative comes from the
project's merged BMad config. Use --project-root for a store outside the project.

The ticket layout and state rules are in tools/ticket-tree-rules.md. The Method
module's assets/tickets-template.toml shows how to write a breakdown and its dependencies.

Each command prints one JSON object. Exit 1 indicates invalid data or an operation
that failed. Exit 2 indicates invalid arguments or an operation the store forbids.
"""

import argparse
import codecs
import contextlib
import importlib.util
import json
import os
import re
import stat
import sys
import time
import tomllib
import unicodedata
from datetime import date
from functools import cache
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
from uuid import uuid4

sys.dont_write_bytecode = True

STATUSES = ("draft", "ready-for-dev", "in-progress", "in-review", "built", "done", "blocked", "dropped")
STATES = ("backlog", "in-progress", "review", "done", "dropped")
CONTAINER_STATUSES = ("in-progress", "done", "dropped")
STATE_OF = {
    "": "backlog",
    "draft": "backlog",
    "ready-for-dev": "backlog",
    "in-progress": "in-progress",
    "blocked": "in-progress",
    "in-review": "review",
    "built": "review",
    "done": "done",
    "dropped": "dropped",
}
LEAF_TYPES = ("story", "spike", "bug")
CONTAINER_TYPES = ("program", "initiative", "epic")
CONTAINER_DIR_RE = re.compile(rf"^(?:{'|'.join(CONTAINER_TYPES)})-[^/]+$")
NAME_RE = re.compile(r"^(story|spike|bug)-(.+)\.md$")
ID_RE = re.compile(r"^[0-9A-Za-z]+$")
CROSS_RE = re.compile(r"^([0-9A-Za-z]+)\.([0-9A-Za-z]+)$")
EPIC_RE = re.compile(r"^epic-[^/]+$")
BREAKDOWN = "tickets.toml"
TICKETS = "tickets"
TABLES = ("initiative", "epic", "entry")
ENTRY_TEXT = ("title", "description", "verify", "risk", "unknown")
ENTRY_LISTS = ("covers", "okrs", "invariants", "context", "references", "notes")
ENTRY_FLAGS = ("hitl", "refine", "plan_checkpoint", "done_checkpoint")
ENTRY_KEYS = ("type", "title", "description", "verify", "covers", "okrs", "invariants", "context", "after", "hitl",
              "risk", "estimate", "unknown", "references", "notes", "refine", "plan_checkpoint", "done_checkpoint")  # fmt: skip
PLAN_FIELDS = ("status", "assignee", "blocked_at", "blocked_reason")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)  # a template's example sits in one
FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
FENCE_CLOSE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$")
SPEC_SECTIONS = ("requirements", "capabilities", "capabilities matrix")
DECLARED_ID_RE = re.compile(
    r"^(?=[A-Z0-9.-]*[0-9])(?:[A-Z][A-Z0-9]{0,5}(?:-[A-Z0-9]+)+|R[0-9]+[A-Za-z]?|(?!E2E\b)E[0-9]+[A-Za-z]?)(?:\.[0-9]+)?(?![0-9A-Za-z_-]|\.[0-9A-Za-z])"
)
LEGACY_CONSTRAINT_RE = re.compile(r"^C[0-9]+[A-Za-z]?(?![0-9A-Za-z_-]|\.[0-9A-Za-z])")
DECL_SEP_RE = re.compile(r"^[`*]*[ \t]*(?:[:(—–]|--(?![A-Za-z0-9])|-[ \t])")
# Only explicit requirement IDs can introduce prose without a separator. TLS-1.3 and SHA-256 also match DECLARED_ID_RE.
REQ_TEXT_RE = re.compile(r"^(?:E[0-9]+-)?REQ-[0-9]+(?:\.[0-9]+)?[`*]*(?:\.?\s|[：（])")
SUB_ID_RE = re.compile(r"^(.+)\.[0-9]+$")
OKR_RE = re.compile(r"\b(OKR-\d+)\b")
PARKED_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*[ \t]*)?(?:Parked|Dropped)(?:\*\*)?:[ \t]*(.+)$", re.M | re.I)
TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|?$")
UNKNOWN_RE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?Unknown:[ \t]*(\S.*)$", re.M)


class TicketError(Exception):
    """`data` is added to the error object the command prints."""

    def __init__(self, message: str, **data):
        super().__init__(message)
        self.data = data


class NoMatch(TicketError):
    pass


class StoreRefusal(Exception):
    pass


# ---------------------------------------------------------------- frontmatter


def parse_frontmatter(text: str, where: str) -> dict:
    """The frontmatter, typed: whole numbers, `true`, `false` and null, every other scalar as text (`1.10` names
    entry 10 in epic 1, not the number 1.1, and a date is the text it was written as); an absent value as `""`."""
    try:
        block, _ = frontmatter.split(text)
    except ValueError:
        return {}
    try:
        data = frontmatter.load(block, typed=True)
    except ValueError as e:
        error = e.__cause__
        if error is None:
            raise TicketError(f"{where}: frontmatter is not `key: value` lines") from e
        mark = getattr(error, "problem_mark", None)  # its line counts from the block, which starts after `---`
        at = f" at line {mark.line + 2}" if mark else ""
        raise TicketError(
            f"{where}: frontmatter is not valid YAML{at}: {getattr(error, 'problem', None) or error}"
        ) from e
    return {key: "" if value is None else value for key, value in data.items()}


def body_of(text: str) -> str:
    """The text after the frontmatter, or all of it when there is none."""
    try:
        return frontmatter.split(text)[1]
    except ValueError:
        return text


def visible_body(text: str) -> str:
    return COMMENT_RE.sub("", body_of(text))


def _list(value, where: str) -> list:
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise TicketError(f"{where}: after must be a list")
    return value


def _str_list(value, where: str, field: str, default: list[str] | None = None) -> list[str]:
    if value in (None, ""):
        return default or []
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise TicketError(f"{where}: {field} must be a list of strings")
    return value


def _flag(value) -> bool:
    return str(value).lower() == "true"


def _one_of(value, allowed: tuple, where: str, field: str):
    """`value` when it is absent (`""`) or one of `allowed`; else the error naming them."""
    if value not in ("", *allowed):
        raise TicketError(f"{where}: {field} {value!r} is not one of {', '.join(allowed)}")
    return value


# ---------------------------------------------------------------- loading


def read_text(path: Path) -> str:
    # utf-8-sig: Windows editors can save a byte-order mark, which would hide the frontmatter.
    return path.read_text(encoding="utf-8-sig")


def tickets_dir(folder: Path) -> Path:
    """Where a folder's `tickets.toml`, child container folders, leaf files, and plans are: `<folder>/tickets/`
    for a container, the folder itself for a backlog, which has no file of its own."""
    if not (folder / f"{folder.name}.md").is_file() and not (folder / TICKETS).is_dir():
        return folder
    if (folder / BREAKDOWN).is_file() or any(
        NAME_RE.match(p.name) or (CONTAINER_DIR_RE.match(p.name) and p.is_dir()) for p in folder.iterdir()
    ):
        raise TicketError(
            f"{folder.name} uses the earlier layout, its tickets beside {folder.name}.md instead of in "
            f"{folder.name}/{TICKETS}/; `bmad migrate` moves it"
        )
    return folder / TICKETS


def is_container(folder: Path) -> bool:
    return tickets_dir(folder) != folder


def shown(folder: Path) -> str:
    """A folder's tickets as messages name them: `epic-cart/tickets`, or `backlog`."""
    return f"{folder.name}/{TICKETS}" if tickets_dir(folder) != folder else folder.name


def container_of(folder: Path) -> Path:
    """A `tickets/` folder given as `<dir>` stands for the folder that holds it."""
    if folder.name == TICKETS:
        return folder.parent
    canonical = folder.parent / TICKETS
    if folder.name.lower() == TICKETS and folder.is_dir() and canonical.is_dir() and canonical.samefile(folder):
        return folder.parent
    return folder


def load_breakdown(folder: Path) -> dict:
    path = tickets_dir(folder) / BREAKDOWN
    if not path.is_file():
        return {}
    where = f"{shown(folder)}/{BREAKDOWN}"
    try:
        data = tomllib.loads(read_text(path))
    except tomllib.TOMLDecodeError as e:
        raise TicketError(f"{where}: {e}") from e
    floor = data.get("next_id", 0)
    if isinstance(floor, bool) or not isinstance(floor, int):
        raise TicketError(f"{where}: `next_id` must be a whole number")
    kinds = [f"[[{t}]]" for t in TABLES if t in data]
    if len(kinds) > 1:
        raise TicketError(f"{where}: a breakdown holds one kind of table, not {' and '.join(kinds)}")
    for table in TABLES:
        rows = data.get(table, [])
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
            raise TicketError(f"{where}: write `[[{table}]]` tables, one per {table}")
        for r in rows:
            for key in (*ENTRY_LISTS, "after"):
                if not isinstance(r.get(key, []), list):
                    raise TicketError(f"{where}: `{key}` must be a list")
            r["id"] = _id(r.get("id"))
            if r["id"] is None:
                raise TicketError(f"{where}: every {table} needs an `id`: a number, or letters and digits")
            if table == "entry":
                for a in r.get("after", []):
                    # TOML reads a bare `1.10` as the number 1.1, so the dotted id would silently point at 1.1.
                    if isinstance(a, bool) or not isinstance(a, (int, str)):
                        raise TicketError(
                            f"{where}: entry {r['id']} `after` {a!r} is not an id; write a sibling's id as a number "
                            'and a dotted or named id in quotes, like "1.10"'
                        )
            else:
                if not isinstance(r.get("slug"), str) or not r["slug"]:
                    raise TicketError(f"{where}: {table} {r['id']} needs a `slug`")
                for a in r.get("after", []):
                    if not isinstance(a, dict) or (_id(a.get(table)) is None and not isinstance(a.get(table), str)):
                        raise TicketError(
                            f'{where}: an {table}\'s `after` takes tables: [{{ {table} = <id or slug>, needs = "..." }}]'
                        )
    return data


def _id(value):
    """An id as the tree compares it, else None: a number, or letters and digits; digits alone are the number."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    # A frontmatter value of true or false is read as a boolean, so neither can be an id.
    if isinstance(value, str) and ID_RE.match(value) and value not in ("true", "false"):
        return int(value) if value.isdigit() else value
    return None


def load_container(folder: Path) -> dict:
    path = folder / f"{folder.name}.md"
    if not path.is_file():
        raise TicketError(f"{folder.name}: no {path.name}")
    where = f"{folder.name}/{path.name}"
    text = read_text(path)
    fm = parse_frontmatter(text, where)
    kind = fm.get("type")
    if kind not in CONTAINER_TYPES:
        raise TicketError(f"{where}: type {kind!r} is not one of {', '.join(CONTAINER_TYPES)}")
    status = _one_of(fm.get("status", ""), CONTAINER_STATUSES, where, "status")
    return {
        "slug": folder.name,
        "type": kind,
        "document": (text, fm),
        "title": str(fm.get("title", "") or ""),
        "tracker_id": str(fm.get("tracker_id", "") or ""),
        "assignee": str(fm.get("assignee", "") or ""),
        "status": status,
        "refined": str(fm.get("refined", "")).lower() != "false",
        "covers": _str_list(fm.get("covers"), where, "covers") if "covers" in fm else None,
        "okrs": _str_list(fm.get("okrs"), where, "okrs"),
        "raw_after": _list(fm.get("after"), f"{folder.name}.md"),
    }


def file_unknown(text: str) -> str:
    """The `Unknown:` lines of a leaf file's body, as `pull` writes an entry's `unknown` into Notes."""
    body = visible_body(text)
    return "; ".join(m.group(1).strip() for m in UNKNOWN_RE.finditer(body))


def load_folder(
    folder: Path, breakdown: dict, problems: list[str], reserved: dict[str, list], *, strict: bool = True
) -> list[dict]:
    """One row per ticket in a folder, in build order: every breakdown entry, joined to its
    leaf file when one exists, then leaf files the breakdown does not list. Plans then set
    the status fields of the rows they join; the ids of plans that join nothing go in `reserved`
    under the folder's name, so `next_id` never gives one out again."""
    where, at = folder.name, shown(folder)
    rows = {}
    for e in breakdown.get("entry", []):
        n, kind = e["id"], e.get("type")
        if kind not in LEAF_TYPES:
            raise TicketError(f"{at}/{BREAKDOWN}: entry {n} type {kind!r} is not one of {', '.join(LEAF_TYPES)}")
        if n in rows:
            raise TicketError(f"{at}/{BREAKDOWN}: two entries with id {n}")
        lists = {key: [str(v) for v in e.get(key, [])] for key in ENTRY_LISTS}
        rows[n] = {
            **lists,
            **{key: str(e.get(key, "")) for key in ENTRY_TEXT},
            "epic": where,
            "id": n,
            "file": None,
            "type": kind,
            "tracker_id": "",
            "status": "",
            "tracker_status": "",
            "state": "planned",
            "assignee": "",
            "refined": False,
            "refine": kind == "bug" or _flag(e.get("refine", False)),
            "hitl": _flag(e.get("hitl", False)),
            "plan_checkpoint": _flag(e.get("plan_checkpoint", False)),
            "done_checkpoint": _flag(e.get("done_checkpoint", False)),
            "entry_covers": lists["covers"],
            "file_covers": None,
            "estimate": e.get("estimate", ""),
            "blocked_at": "",
            "blocked_reason": "",
            "raw_after": _list(e.get("after"), f"{at}/{BREAKDOWN} entry {n}"),
            "entry_after": None,
        }
    unlisted, stray, plans = {}, [], []
    seen = {}
    invalid_seen = set()
    for path in sorted(tickets_dir(folder).glob("*.md")):
        text = read_text(path)
        source = f"{at}/{path.name}"
        fm = parse_frontmatter(text, source)
        if not fm and text.startswith("---") and NAME_RE.match(path.name):
            raise TicketError(f"{source}: frontmatter does not close")
        if fm.get("type") not in LEAF_TYPES:
            if "ticket" in fm:
                plans.append((path.name, text, fm))
            elif "type" in fm and NAME_RE.match(path.name):
                message = f"{source}: type {fm.get('type')!r} is not one of {', '.join(LEAF_TYPES)}"
                if strict:
                    raise TicketError(message)
                problems.append(message)
                n = _id(fm.get("id"))
                if n is not None:
                    if n in seen:
                        problems.append(f"{seen[n]} and {path.name} share the id {n}")
                    else:
                        seen[n] = path.name
                        invalid_seen.add(n)
                        if n in rows:
                            rows[n]["invalid_leaf"] = message
            continue
        status = _one_of(fm.get("status", ""), STATUSES, source, "status")
        tracker_status = _one_of(fm.get("tracker_status", ""), STATES, source, "tracker_status")
        n = _id(fm.get("id"))
        if n is not None:
            if n in seen:
                if n in invalid_seen and not strict:
                    problems.append(f"{seen[n]} and {path.name} share the id {n}")
                    if n in rows:
                        rows[n].pop("invalid_leaf", None)
                else:
                    raise TicketError(f"{seen[n]} and {path.name} share the id {n}")
            seen[n] = path.name
            invalid_seen.discard(n)
        row = rows.get(n)
        if row is None:
            row = {"epic": where, "id": n, "entry_covers": None, "entry_after": None, "refine": True}
            if n is None:
                stray.append(row)
            else:
                unlisted[n] = row
        else:
            row["entry_after"] = row["raw_after"]
            row["entry_hitl"] = row["hitl"]
        covers = [str(c) for c in fm["covers"]] if isinstance(fm.get("covers"), list) else None
        row.update(
            file=path.name,
            document=(text, fm),
            type=fm["type"],
            tracker_id=str(fm.get("tracker_id") or ""),
            title=str(fm.get("title") or row.get("title", "")),
            status=status,
            tracker_status=tracker_status,
            reviewed_build=fm.get("reviewed_build"),
            assignee=str(fm.get("assignee") or ""),
            refined=_flag(fm.get("refined")),
            refine=row["refine"] or fm["type"] == "bug",
            hitl=_flag(fm.get("hitl")),
            file_covers=covers,
            covers=covers if covers is not None else row.get("covers", []),
            estimate=fm.get("estimate", row.get("estimate", "")),
            risk=fm["risk"] if isinstance(fm.get("risk"), str) else row.get("risk", ""),
            blocked_at=fm.get("blocked_at", ""),
            blocked_reason=str(fm.get("blocked_reason") or ""),
            unknown=file_unknown(text),
            raw_after=_list(fm.get("after"), source),
        )
        for key in ("okrs", "invariants", "context"):
            row[key] = _str_list(fm.get(key), source, key, row.get(key))
    out = list(rows.values()) + [unlisted[n] for n in sorted(unlisted, key=lambda n: (isinstance(n, str), n))] + stray
    reserved[where] = join_plans(out, plans, at, problems)
    for row in out:
        if row["file"] or row.get("plan"):
            row["state"] = board_state(row)
    return out


def board_state(row: dict) -> str:
    """Use the same readiness rules for a leaf and its joined result."""
    local = STATE_OF[row["status"]]
    if connection["store"] == "repo":
        return local
    tracker = row["tracker_status"]
    if not tracker:
        return "in-progress" if local in ("review", "done") else local
    if tracker == "review" and row.get("plan"):
        if row["status"] in ("draft", "ready-for-dev", "in-progress", "blocked", "in-review"):
            return "in-progress"
        if row.get("build_id") and row["build_id"] != row.get("reviewed_build"):
            return "in-progress"
    return tracker


def join_plans(rows: list[dict], plans: list[tuple[str, str, dict]], where: str, problems: list[str]) -> list:
    """Set each plan's status fields on the one row its `ticket` names; a bad plan is a problem, not an error.
    Returns the ids of plans that name no row: a plan left behind when its entry was deleted still holds
    that id, and a new entry given it would read the old plan's status as its own."""
    if not plans:
        return []
    by_id = {r["id"]: r for r in rows if r["id"] is not None}
    by_stem = {r["file"][:-3]: r for r in rows if r["file"]}
    orphans = []
    for name, text, fm in plans:
        number = _id(fm["ticket"])
        ticket = number if number is not None else fm["ticket"]
        row = by_id.get(number)
        if row is None and isinstance(ticket, str):
            row = by_stem.get(ticket)
        if row is None:
            problems.append(
                f"{where}/{name}: ticket {ticket!r} names no entry or leaf file in {where}; skipped. "
                "Set ticket to the local entry ID or file stem."
            )
            if number is not None:
                orphans.append(number)
            continue
        if "plan" in row:
            raise TicketError(f"{where}/{row['plan']} and {name} are both plans for ticket {ticket!r}")
        fields = {k: str(fm.get(k, "") or "") for k in PLAN_FIELDS}
        if "assignee" not in fm or (connection["store"] != "repo" and row["tracker_id"]):
            fields["assignee"] = row.get("assignee", "")
        try:
            _one_of(fields["status"], STATUSES, f"{where}/{name}", "status")
        except TicketError as e:
            problems.append(f"{e}; the ticket reads as blocked until the plan is fixed")
            fields.update(status="blocked", blocked_reason=f"{name} has an unknown status {fields['status']!r}")
        row.update(plan=name, plan_document=(text, fm), **fields)
        if row["status"] == "built":
            row["build_id"] = fm.get("build_id")
    return orphans


def epic_folders(initiative: Path) -> list[Path]:
    td = tickets_dir(initiative)
    if not td.is_dir():
        return []
    return sorted(
        d
        for d in td.glob("epic-*")
        if d.is_dir() and ((d / f"{d.name}.md").is_file() or (tickets_dir(d) / BREAKDOWN).is_file())
    )


def _child_container_target(child: Path) -> Path | None:
    if not child.is_dir():
        return None
    if child.is_symlink():
        if (child / f"{child.name}.md").is_file():
            return child
        target = child.resolve()
        if (target / f"{target.name}.md").is_file() or (tickets_dir(target) / BREAKDOWN).is_file():
            return target
        return None
    if (child / f"{child.name}.md").is_file() or (tickets_dir(child) / BREAKDOWN).is_file():
        return child
    return None


def initiative_folders(parent: Path) -> list[Path]:
    td = tickets_dir(parent)
    if not td.is_dir():
        return []
    return sorted(d for d in td.glob("initiative-*") if _child_container_target(d) is not None)


def _safe_frontmatter(path: Path) -> dict:
    try:
        return parse_frontmatter(read_text(path), path.name)
    except (OSError, UnicodeDecodeError, TicketError):
        return {}


def read_header(folder: Path, *, strict: bool = True) -> tuple[dict | None, dict]:
    """Read a folder's own ticket and breakdown. Leaf commands tolerate older untyped initiatives."""
    breakdown = load_breakdown(folder)
    root = None
    if is_container(folder):
        if strict or "initiative" in breakdown or folder.name.startswith("program-"):
            root = load_container(folder)
        elif _safe_frontmatter(folder / f"{folder.name}.md").get("type") == "program":
            root = load_container(folder)
    return root, breakdown


def is_parent(folder: Path, root: dict | None, breakdown: dict) -> bool:
    if root and root["type"] == "program":
        if "epic" in breakdown or "entry" in breakdown:
            raise TicketError(f"{shown(folder)}/{BREAKDOWN}: a program holds initiatives, not epics or entries")
        return True
    return "initiative" in breakdown


def load_tree(folder: Path, *, header: tuple | None = None, strict: bool = True) -> dict:
    """The folder asked about plus every epic its tickets can name."""
    root, breakdown = header or read_header(folder, strict=False)
    if is_parent(folder, root, breakdown):
        slugs = [c["slug"] for c in breakdown.get("initiative", [])]
        slugs += [d.name for d in initiative_folders(folder) if d.name not in slugs]
        kind = "program" if root and root["type"] == "program" else "parent initiative"
        hint = f"; name one of them: {', '.join(slugs)}" if slugs else ""
        raise TicketError(f"{folder.name}: a {kind} holds initiatives{hint}")
    epics = epic_folders(folder)
    scope, initiative = folder.name, None
    if epics or "epic" in breakdown:
        scope, initiative = None, folder
    elif folder.parent.name == TICKETS:
        holder = folder.parent.parent
        siblings = epic_folders(holder)
        if folder in siblings:
            initiative, epics = holder, siblings
    # A single epic can depend on a sibling. Resolve against the whole initiative but report only its scope.
    listed = []
    if initiative:
        parent_breakdown = breakdown if initiative == folder else load_breakdown(initiative)
        listed = parent_breakdown.get("epic", [])
    order = {e["slug"]: i for i, e in enumerate(listed)}
    epics.sort(key=lambda d: (order.get(d.name, len(order)), d.name))
    folders = epics if folder in epics else [*epics, folder]
    epic_ids = {}
    for e in listed:
        if e["id"] in epic_ids.values():
            raise TicketError(f"{shown(initiative)}/{BREAKDOWN}: two epics with id {e['id']}")
        if e["slug"] in epic_ids:
            raise TicketError(f"{shown(initiative)}/{BREAKDOWN}: two epics with slug {e['slug']}")
        epic_ids[e["slug"]] = e["id"]
    problems = {f.name: [] for f in folders}
    reserved: dict[str, list] = {}
    breakdowns = {f.name: breakdown if f == folder else load_breakdown(f) for f in folders}
    tickets = [
        t for f in folders for t in load_folder(f, breakdowns[f.name], problems[f.name], reserved, strict=strict)
    ]
    for t in tickets:
        t["key"] = f"{t['epic']}/{t['id']}" if t["id"] is not None else f"{t['epic']}/{t['file']}"
    tree = {
        "root": root,
        "scope": scope,
        "initiative": initiative,
        "folders": {f.name: f for f in folders},
        "epic_ids": epic_ids,
        "listed": listed,
        "floors": {slug: data.get("next_id", 0) for slug, data in breakdowns.items()},
        "containers": {f.name: root if f == folder and root else load_container(f) for f in epics},
        "tickets": tickets,
        "problems": [p for group in problems.values() for p in group],
        "folder_problems": problems,
        "reserved_ids": reserved,
    }
    _resolve(tree)
    return tree


def _resolve(tree: dict) -> None:
    tickets, containers = tree["tickets"], tree["containers"]
    by_key = {t["key"]: t for t in tickets}
    slugs = {i: slug for slug, i in tree["epic_ids"].items()}
    ids = {}
    for key, row in (*containers.items(), *by_key.items()):
        tid = row["tracker_id"].lower()
        if not tid:
            continue
        if tid in ids:
            raise TicketError(f"tracker_id {tid!r} is on more than one ticket: {ids[tid]}, {key}")
        ids[tid] = key
    tree["tracked"] = {tid: by_key[key] for tid, key in ids.items() if key in by_key}

    # Numeric sibling IDs stay integers. A quoted number is a tracker ID.
    siblings = {}
    for t in tickets:
        if t["id"] is not None:
            siblings[t["epic"], t["id"]] = t["key"]
        if name := t["file"]:
            siblings[t["epic"], name] = siblings[t["epic"], name[:-3]] = t["key"]

    def resolve(t, refs, where):
        keys = []
        for ref in refs:
            text = str(ref)
            key = None
            if "id" in t and type(ref) in (int, str):
                key = siblings.get((t["epic"], ref))
                if key is None and isinstance(ref, int):
                    raise TicketError(f"{where}: after {ref!r} names no entry in {t['epic']}")
            m = CROSS_RE.match(text)
            slug = slugs.get(_id(m.group(1))) if m else None
            if key is None and slug:
                key = f"{slug}/{_id(m.group(2))}"
                if key not in by_key:
                    raise TicketError(f"{where}: after {ref!r} names no entry in {slug}")
            if key is None and EPIC_RE.match(text):
                if text in tree["epic_ids"] and text not in containers:
                    raise TicketError(
                        f"{where}: after {ref!r} names an epic {BREAKDOWN} lists that has no folder yet; "
                        f"create {TICKETS}/{text}/{text}.md first"
                    )
                if text not in containers:
                    raise TicketError(f"{where}: after {ref!r} names no epic in this initiative")
                key = text
            if key is None:
                key = ids.get(text.lower())
            if key is None and m:
                raise TicketError(f"{where}: after {ref!r} names no epic id in this initiative's {BREAKDOWN}")
            if key is None and NAME_RE.match(text if text.endswith(".md") else f"{text}.md"):
                raise TicketError(
                    f"{where}: after {ref!r} matches no ticket in {t['epic']}; a file name names a pulled ticket in the "
                    "same folder only: use the entry's id, or move a backlog ticket into the epic as an entry"
                )
            if key is None:
                raise TicketError(f"{where}: after {ref!r} matches no ticket")
            if key not in keys:
                keys.append(key)
        return keys

    graph = {}
    for slug, c in containers.items():
        c["after"] = resolve({"epic": slug}, c.pop("raw_after"), f"{slug}.md")
        graph[slug] = list(c["after"])
    at = {name: shown(f) for name, f in tree["folders"].items()}
    for t in tickets:
        where = f"{at[t['epic']]}/{t['file']}" if t["file"] else f"{at[t['epic']]}/{BREAKDOWN} entry {t['id']}"
        t["after"] = resolve(t, t.pop("raw_after"), where)
        planned = t.pop("entry_after")
        t["gated_by"] = containers.get(t["epic"], {}).get("after", [])
        graph[t["key"]] = t["after"] + t["gated_by"]
        if t["epic"] in containers:
            graph[t["epic"]].append(t["key"])
        entry_hitl = t.pop("entry_hitl", None)
        t["drift"] = {}
        if planned is not None:
            entry_after = resolve(t, planned, where)
            if sorted(entry_after) != sorted(t["after"]):
                t["drift"]["after"] = {"file": t["after"], "entry": entry_after}
            if entry_hitl != t["hitl"]:
                t["drift"]["hitl"] = {"file": t["hitl"], "entry": entry_hitl}
    tree["order"] = dependency_order(graph)


def dependency_order(graph: dict) -> list[str]:
    """Sort prerequisites first. Report a cycle in the same direction as the authored after links."""
    try:
        return list(TopologicalSorter(graph).static_order())
    except CycleError as exc:
        raise TicketError("cycle through " + " -> ".join(reversed(exc.args[1]))) from None


# ---------------------------------------------------------------- views


def in_scope(tree: dict) -> list[dict]:
    return [t for t in tree["tickets"] if tree["scope"] in (None, t["epic"])]


def classify(tree: dict) -> dict:
    blocked = {t["key"] for t in tree["tickets"] if t["status"] == "blocked" or t["blocked_at"]}
    # Epic gates require completion. Ticket dependencies also accept review.
    done = {t["key"] for t in tree["tickets"] if t["state"] == "done"} - blocked
    done.update(slug for slug, c in tree["containers"].items() if c["status"] == "done")
    met = done | {t["key"] for t in tree["tickets"] if t["state"] == "review" and t["key"] not in blocked}
    groups = {"ready_to_refine": [], "ready_to_start": [], "in_progress": [], "blocked": []}
    for t in in_scope(tree):
        s = t["state"]
        if s == "dropped" or t["key"] in done:
            continue
        unmet = [b for b in t["after"] if b not in met] + [b for b in t["gated_by"] if b not in done]
        if t["key"] in blocked:
            t["waiting_on"] = unmet
            groups["blocked"].append(t)
        elif s in ("in-progress", "review"):
            groups["in_progress"].append(t)
        elif unmet:
            t["waiting_on"] = unmet
            groups["blocked"].append(t)
        elif t["refine"] and not t["refined"]:
            groups["ready_to_refine"].append(t)  # refining is where its unknown gets settled
        elif t.get("unknown"):
            groups["blocked"].append(t)
        else:
            groups["ready_to_start"].append(t)
    return groups


def longest_remaining_chain(tree: dict) -> list[str]:
    remaining = {t["key"]: t for t in tree["tickets"] if t["state"] not in ("done", "dropped")}
    depth, previous = {}, {}
    for key in tree["order"]:
        if key not in remaining:
            continue
        t = remaining[key]
        candidates = (k for k in t["after"] + t["gated_by"] if k in depth)
        previous[key] = max(candidates, key=depth.get, default=None)
        depth[key] = depth.get(previous[key], 0) + 1

    ends = (t["key"] for t in in_scope(tree) if t["key"] in remaining)
    end = max(ends, key=depth.get, default=None)
    chain = []
    while end is not None:
        chain.append(ref(end, None, tree))
        end = previous[end]
    return chain[::-1]


def ref(key: str, epic: str | None, tree: dict) -> str | int:
    """A key as the plan writes it: a sibling's id, `<epic id>.<id>` elsewhere, an epic's slug."""
    slug, _, n = key.partition("/")
    if not n:
        return slug
    if _id(n) is None:
        return key
    if slug == epic:
        return _id(n)
    if slug in tree["epic_ids"]:
        return f"{tree['epic_ids'][slug]}.{n}"
    return key


def declared_after(tree: dict) -> dict:
    """Each epic the initiative's `tickets.toml` lists, in build order, with its `after` as `[{epic, needs}]`."""
    if not tree["initiative"]:
        return {}
    listed = tree["listed"]
    slugs = [e["slug"] for e in listed]
    by_id = {i: slug for slug, i in tree["epic_ids"].items()}
    out = {}
    for e in listed:
        out[e["slug"]] = []
        for a in e.get("after", []):
            needed = by_id.get(_id(a.get("epic")), a.get("epic"))
            if needed not in slugs:
                raise TicketError(
                    f"{shown(tree['initiative'])}/{BREAKDOWN}: {e['slug']} is after {a.get('epic')!r}, which is no epic listed"
                )
            out[e["slug"]].append({"epic": needed, "needs": a.get("needs", "")})
    return out


def unpinned_after(tree: dict, declared: dict) -> list[dict]:
    """Declared `after` lines whose waiting epic has tickets but none waiting on the named epic."""
    out = []
    for slug, edges in declared.items():
        mine = [t for t in tree["tickets"] if t["epic"] == slug]
        for a in edges:
            needed = a["epic"]
            pinned = any(b == needed or b.startswith(f"{needed}/") for t in mine for b in t["after"] + t["gated_by"])
            if mine and not pinned and tree["scope"] in (None, slug):
                out.append({"epic": slug, "after": needed, "needs": a["needs"]})
    return out


def cross_epic_after(tree: dict, declared: dict) -> dict:
    """`undeclared_after`: an entry's `after` into an epic its epic does not declare. `order_conflict`: an epic
    that waits, declared or through its tickets, on an epic later in the initiative's build order."""
    order = {slug: i for i, slug in enumerate(declared)}
    undeclared, conflicts = [], []

    def conflict(epic, needed):
        pair = {"epic": epic, "after": needed}
        if order[needed] > order[epic] and pair not in conflicts and tree["scope"] in (None, epic):
            conflicts.append(pair)

    for slug, edges in declared.items():
        for a in edges:
            conflict(slug, a["epic"])
    for slug, c in tree["containers"].items():
        for b in c["after"]:
            if slug in declared and b.partition("/")[0] in declared:
                conflict(slug, b.partition("/")[0])
    for t in tree["tickets"]:
        if t["epic"] not in declared:
            continue
        allowed = {a["epic"] for a in declared[t["epic"]]}
        for b in t["after"]:
            needed = b.partition("/")[0]
            if needed == t["epic"] or needed not in declared:
                continue
            conflict(t["epic"], needed)
            if needed not in allowed and tree["scope"] in (None, t["epic"]):
                undeclared.append(
                    {"epic": t["epic"], "after": needed, "ref": row_ref(t, tree), "names": ref(b, t["epic"], tree)}
                )
    return {"undeclared_after": undeclared, "order_conflict": conflicts}


def row_ref(t: dict, tree: dict) -> str | None:
    """What `find` resolves to this ticket in the folder the command ran on; never the title,
    which can repeat across epics."""
    if t["id"] is not None and t["epic"] in tree["epic_ids"]:
        return f"{tree['epic_ids'][t['epic']]}.{t['id']}"
    if t["id"] is not None and t["epic"] == tree["scope"]:
        return str(t["id"])
    return t["file"]


def public(t: dict, tree: dict, blocks: dict | None = None) -> dict:
    row = {
        k: t[k]
        for k in (
            "epic",
            "id",
            "file",
            "type",
            "tracker_id",
            "title",
            "status",
            "tracker_status",
            "state",
            "assignee",
            "hitl",
            "risk",
            "covers",
            "estimate",
            "refine",
            "refined",
            "blocked_at",
            "blocked_reason",
        )
    }
    row["ref"] = row_ref(t, tree)
    row["after"] = [ref(b, t["epic"], tree) for b in t["after"]]
    if t["gated_by"]:
        row["gated_by"] = t["gated_by"]
    if blocks is not None:
        row["blocks"] = [ref(b, t["epic"], tree) for b in blocks.get(t["key"], [])]
    if t["drift"]:
        row["drift"] = dict(t["drift"])
        if "after" in row["drift"]:
            row["drift"]["after"] = {k: [ref(b, t["epic"], tree) for b in v] for k, v in t["drift"]["after"].items()}
    if t.get("waiting_on"):
        row["waiting_on"] = [ref(b, t["epic"], tree) for b in t["waiting_on"]]
    for key in ("unknown", "plan_checkpoint", "done_checkpoint"):
        if t.get(key):
            row[key] = t[key]
    return row


# ---------------------------------------------------------------- store


def core_scripts() -> Path:
    """Use the core shipped alongside this script, independent of the tickets being read."""
    base = Path(__file__).resolve().parents[2]
    if base.name == "_bmad":  # _bmad/method/scripts/
        return base / "scripts"
    if base.name == "method" and base.parent.name == "skills":  # source checkout
        base = base.parent / "core-tools"
    return base / "bmad" / "scripts"  # adjacent skill installs


def load_helper(path: Path):
    if not path.is_file():
        raise TicketError(f"{path} is missing. Run bmad setup for this project.")
    spec = importlib.util.spec_from_file_location(f"bmad_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@cache
def core_config():
    return load_helper(core_scripts() / "config_utils.py")


def find_project_root(start: Path, *, include_workspace: bool = True) -> Path | None:
    return core_config().find_project_root(start, include_workspace=include_workspace)


def find_bmad_roots(start: Path, *, include_workspace: bool = True) -> tuple[Path, ...]:
    return core_config().find_bmad_roots(start, include_workspace=include_workspace)


def resolve_source(args) -> Path:
    """Resolve the ticket path before choosing the project that governs it."""
    given = args.src if args.func == cmd_move else args.dir
    args.body_path = None
    if args.func == cmd_body:
        # A concurrent move must not switch a reference to a file after locking.
        path = Path(args.ref)
        if path.suffix == ".md" and path.is_file() and (given is None or len(path.parts) > 1):
            args.body_path = path.resolve()

    explicit = args.project_root
    workspace = not getattr(args, "no_workspace", False)
    args.config_start = Path(explicit).resolve() if explicit else Path.cwd()
    root = args.config_start if explicit else find_project_root(args.config_start, include_workspace=workspace)
    if not root and (args.body_path or given):
        args.config_start = args.body_path or Path(given)
        root = find_project_root(args.config_start, include_workspace=workspace)
    if not root:
        raise TicketError("no project root found: no _bmad/ at or above the working directory; pass --project-root")
    args.project_root = root
    source = args.body_path or locate_dir(args, given)
    if (args.body_path or given) and not explicit:
        target = find_project_root(source, include_workspace=workspace)
        if target and target != root:
            shared = target in root.parents and source.is_relative_to(
                tickets_root(root, include_workspace=workspace).resolve()
            )
            if not shared:
                args.project_root = target
                args.config_start = source
    return source


def load_shared(args) -> set[Path]:
    """Use the same project for path resolution and the tracker connection."""
    global frontmatter, connection
    sibling = Path(__file__).with_name("frontmatter.py")
    frontmatter = load_helper(sibling if sibling.is_file() else core_scripts() / "frontmatter.py")
    if args.func == cmd_context:
        return set()
    stores = command_stores(args)
    connection = store_config(args.project_root, include_workspace=not args.no_workspace)
    return stores


def _merge_dicts(base: dict, over: dict) -> dict:
    """Tracker overrides replace lists, while central configuration appends them."""
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_dicts(out[key], value)
        else:
            out[key] = value
    return out


STORE_STARTERS = Path(__file__).with_name("stores")
connection = {"store": "repo"}  # One connection per invocation, including sibling epics and the backlog.


def store_layer(path: Path) -> dict:
    data = core_config().load_toml(path)
    if not isinstance(data.get("tickets", {}), dict):
        raise TicketError(f"{path.name}: expected a [tickets] table")
    if not isinstance(data.get("tickets", {}).get("status", {}), dict):
        raise TicketError(f"{path.name}: expected a [tickets.status] table")
    return data


def store_override(root: Path) -> dict:
    team_config = core_config().project_team_config_path(root)
    return store_layer(team_config.with_name("ticketing-store-config.toml"))


def store_settings(project_root: Path, starters: Path = STORE_STARTERS, *, include_workspace: bool = True) -> dict:
    """Resolve starter, workspace and project in one place for both CLIs."""
    roots = find_bmad_roots(project_root, include_workspace=include_workspace) or (project_root,)
    merged: dict = {}
    for root in roots:
        layer = store_override(root)
        inherited = merged.get("tickets", {}).get("store") or "repo"
        if layer.get("tickets", {}).get("store", inherited) != inherited:
            merged = {}  # A different connection has its own destination, mappings and verbs.
        merged = _merge_dicts(merged, layer)
    tickets = merged.setdefault("tickets", {})
    store = tickets.get("store")
    if not isinstance(store, str) or not store:
        tickets["store"] = store = "repo"
    starter = starters / f"{store}-ticketing.toml"
    if re.fullmatch(r"[a-z0-9][a-z0-9-]*", store):
        return _merge_dicts(store_layer(starter), merged)
    return merged


def store_config(project_root: Path | None, *, include_workspace: bool = True) -> dict:
    return store_settings(project_root, include_workspace=include_workspace)["tickets"] if project_root else {}


def project_config(start: Path, *, include_workspace: bool = True) -> tuple[Path, dict]:
    """Discover the config roots once, retaining the checkout that requested them."""
    config = core_config()
    try:
        roots = find_bmad_roots(start, include_workspace=include_workspace)
        if not roots:
            raise TicketError("no project root found: pass --project-root")
        return roots[-1], config.merge_layers(config.central_config_layers_for_roots(roots, start=start))
    except config.ConfigError as e:
        raise TicketError(str(e)) from e


def tickets_root(project_root: Path, config: dict | None = None, *, include_workspace: bool = True) -> Path:
    """`{output_folder}` for the project: the ticket tree lives beside the documents."""
    if config is None:
        project_root, config = project_config(project_root, include_workspace=include_workspace)
    core = config.get("core", {})
    output = str(core.get("output_folder", "") if isinstance(core, dict) else "")
    return core_config().resolve_output_folder(output, project_root)[0]


def top_level_containers(store_root: Path) -> list[Path]:
    """Top-level `program-*`, `initiative-*`, and `epic-*` folders under `{output_folder}` holding `<name>.md`."""
    if not store_root.is_dir():
        return []
    return [
        entry.resolve()
        for entry in sorted(store_root.iterdir(), key=lambda p: p.name)
        if entry.is_dir() and CONTAINER_DIR_RE.match(entry.name) and (entry / f"{entry.name}.md").is_file()
    ]


def resolve_active_initiative(store_root: Path, config: dict) -> tuple[Path, str | None]:
    """`{output_folder}/{active_initiative}` for the project, or the sole top-level container when unset."""
    core = config.get("core", {})
    name = core.get("active_initiative") if isinstance(core, dict) else None
    source = None
    if isinstance(name, str) and name.strip():
        selected = (store_root / name.strip()).resolve()
    else:
        containers = top_level_containers(store_root)
        if len(containers) != 1:
            found = f" (found: {', '.join(c.name for c in containers)})" if containers else ""
            raise TicketError(
                f"no active initiative{found}: set core.active_initiative in _bmad/custom/config.user.toml, or pass a folder"
            )
        selected, source = containers[0], "only-container"
    if not selected.is_relative_to(store_root.resolve()):
        raise TicketError("active initiative is outside the output folder")
    folder = container_of(selected)
    if not folder.is_dir():
        raise TicketError(f"active initiative folder not found: {folder}")
    return folder, source


def locate_dir(args, name: str | None, *, destination: bool = False) -> Path:
    """Resolve once before locking. Explicit paths work without the active initiative."""
    config_start = getattr(args, "config_start", args.project_root)
    if name is None:
        root, config = project_config(config_start, include_workspace=not args.no_workspace)
        store = tickets_root(root, config)
        folder, args.active_initiative_source = resolve_active_initiative(store, config)
        backlog = (store / "backlog").resolve()
        args.backlog = backlog if backlog.is_dir() and backlog != folder else None
        return folder

    # A short move destination belongs to the selected project, even from another checkout.
    start = args.project_root if destination and name == Path(name).name else Path.cwd()
    folder = (start / name).resolve()
    if folder.is_dir():
        return container_of(folder)
    if Path(name).is_absolute():
        raise TicketError(f"not a folder: {name}")
    # A short name can still resolve under the project or store if there is no active initiative.
    root = Path(args.project_root)
    bases = []
    with contextlib.suppress(TicketError):
        project, config = project_config(config_start, include_workspace=not args.no_workspace)
        store = tickets_root(project, config)
        bases.append(store)
        active, _ = resolve_active_initiative(store, config)
        bases.append(active)
        if (active / TICKETS).is_dir():
            bases.append(active / TICKETS)
    if root != start:
        bases.append(root)
    for base in bases:
        if (base / name).is_dir():
            return container_of((base / name).resolve())
    raise TicketError(f"not a folder: {name} (looked under {', '.join(map(str, [start, *bases]))})")


# ---------------------------------------------------------------- commands


def context_record(path: Path, project: Path, problems: list, *, standalone: bool) -> dict:
    """Point to evidence. Only open this record, never its links, siblings or receipts."""
    record = {"file": path}
    if path.suffix.lower() != ".md":
        return record
    try:
        text = read_text(path)
        if "journey" in markdown_sections(visible_body(text)):
            record["journey"] = f"{path}#Journey"
        fm = parse_frontmatter(text, str(path))
    except (TicketError, OSError, ValueError) as error:
        problems.append(f"Check {path}: {error}")
        return record

    # Older containers can be identified by their folder without a declared type.
    ticket = fm.get("type") in CONTAINER_TYPES + LEAF_TYPES
    if not standalone and "type" not in fm and not fm.get("template"):
        ticket = CONTAINER_DIR_RE.fullmatch(path.stem) is not None
    for key in ("sources", "companions", "context"):
        if key == "sources" and not ticket:
            continue
        links = fm.get(key)
        if links in (None, ""):
            continue
        if not isinstance(links, list):
            problems.append(f"{path}: {key} must be a list of strings")
            continue
        for i, link in enumerate(links, 1):
            if not isinstance(link, str) or not link.strip():
                problems.append(f"{path}: {key} item {i} must be a nonempty string")
                continue
            try:
                if "://" in link:
                    record.setdefault(key, []).append(link)
                    continue
                name, _, fragment = link.partition("#")
                local_companion = key == "companions" and not ticket and not name.startswith("{project-root}/")
                target = (path.parent if local_companion else project) / name.removeprefix("{project-root}/")
                if not target.is_file():
                    problems.append(f"{path}: missing {key} reference {link}")
                    if local_companion:
                        continue
                record.setdefault(key, []).append(f"{target}#{fragment}" if fragment else target)
            except (OSError, ValueError) as error:
                problems.append(f"{path}: check {key} reference {link}: {error}")
    return record


def cmd_context(args) -> dict:
    """Follow one direct line of work, nearest first. A one-off request bypasses saved focus."""
    start = Path(args.project_root).resolve() if args.project_root else Path.cwd()
    root, config = project_config(start, include_workspace=not args.no_workspace)
    core = config.get("core")
    if (
        not isinstance(core, dict)
        or not isinstance(core.get("output_folder"), str)
        or not core["output_folder"].strip()
    ):
        raise TicketError("Set core.output_folder before looking up saved work.")
    store = tickets_root(root, config).resolve()
    if store.exists() and not store.is_dir():
        raise TicketError(f"Not an output folder: {store}")
    with store_locks([store] if store.is_dir() else []):
        return read_context(root, store, args.path, core.get("active_initiative"))


def read_context(root: Path, store: Path, request: str | None, active: str | None) -> dict:
    """Read the selected records under the same store lock used for ticket moves."""
    problems, records = [], []
    out = dict(project_root=root, output_folder=store, scope="unselected", records=records, problems=problems)

    def present(path: Path) -> bool:
        if path.is_symlink() or (path.exists() and not path.is_file()):
            problems.append(f"Expected a regular file at {path}")
            return False
        return path.is_file()

    agreement = store / "working-agreement.toml"
    out["agreement"] = {"file": agreement, "status": "unasked"}
    if present(agreement):
        try:
            status = tomllib.loads(read_text(agreement)).get("status")
            out["agreement"]["status"] = status if status in ("accepted", "declined", "draft") else "unconfirmed"
        except (OSError, ValueError):
            problems.append(f"Cannot read agreement at {agreement}")
            out["agreement"]["status"] = "invalid"
    elif problems:
        out["agreement"]["status"] = "invalid"

    name = request if request is not None else active
    if name in (None, ""):
        return out
    try:
        target = core_config().active_work_path(store, name, allow_root=True)
        if target == store:
            return dict(out, scope="root", target=store)
        if not target.is_dir() and not (request is not None and target.is_file()):
            raise TicketError(f"Check the selected path: {target}")
    except (TicketError, OSError, ValueError) as error:
        problems.append(str(error))
        return dict(out, scope="stale")

    folder = target if target.is_dir() else target.parent
    if target != folder and (
        folder == store or folder.name in ("backlog", TICKETS) or target.name != f"{folder.name}.md"
    ):
        record = context_record(target, root, problems, standalone=True)
        if NAME_RE.fullmatch(target.name) or target.match("spec-*.md"):
            for kind in ("result", "plan"):
                path = target.with_name(f"{target.stem}-{kind}.md")
                if present(path):
                    record[kind] = path
        records.append(record)
    while folder != store:
        if folder.name not in ("backlog", TICKETS):
            path = folder / f"{folder.name}.md"
            record = {"folder": folder}
            if present(path):
                record.update(context_record(path, root, problems, standalone=False))
                if target in (folder, path) and folder.name.startswith("epic-"):
                    result = folder / f"{folder.name}-result.md"
                    if present(result):
                        record["result"] = result
            if (target != path or "journey" not in record) and present(folder / "journey.toml"):
                record["journey"] = folder / "journey.toml"
            legacy = folder / agreement.name
            if present(legacy):
                problems.append(f"Check the existing agreement at {legacy} and resolve any conflicting rules.")
            if len(record) > 1 or folder == target:
                records.append(record)
        folder = folder.parent
    return dict(out, scope="selected", target=target)


def with_backlog(args, out: dict, view) -> dict:
    """Add the backlog's view to a command that ran on the active initiative."""
    backlog = getattr(args, "backlog", None)
    if backlog is not None:
        try:
            out["backlog"] = view(backlog)
        except (TicketError, OSError, ValueError) as e:
            out["backlog"] = {"folder": backlog.name, "error": str(e)}
        if "ready_entries" in out["backlog"]:
            ref_to_file = {
                (row["ref"] if row["ref"] is not None else row["file"]): (row["file"] or row["ref"])
                for row in out["backlog"].get("tickets", [])
            }
            out["backlog"]["ready_entries"] = [ref_to_file.get(r, r) for r in out["backlog"]["ready_entries"]]
        for group in ("ready_to_refine", "ready_to_start", "in_progress", "blocked", "tickets"):
            for row in out["backlog"].get(group, []):
                # An id here could also name a ticket in the initiative; the file name cannot.
                row["ref"] = row["file"] or row["ref"]
    return out


def locate(args, folder: Path, text: str) -> tuple[dict, dict]:
    """The ticket a reference names and the tree holding it: the folder's, else, with no `<dir>`, the backlog's."""
    tree = load_tree(folder)
    try:
        return resolve_ticket(tree, text), tree
    except NoMatch as miss:
        backlog = getattr(args, "backlog", None)
        if backlog is None:
            raise
        number = text.strip()
        backlog_error = None
        try:
            other = load_tree(backlog)
        except (OSError, ValueError):  # a backlog that cannot be read holds no match
            raise miss from None
        except TicketError as e:  # an invalid leaf stops the strict load; the rest of the backlog can still match
            backlog_error = str(e)
            try:
                other = load_tree(backlog, strict=False)
            except (TicketError, OSError, ValueError):
                raise e from None
        other["fallback"] = True
        try:
            # A number that is a ticket's tracker id names that ticket, whatever local ids the backlog holds.
            t = by_tracker_id(other, number) if number.isdigit() else resolve_ticket(other, text)
            if t.get("invalid_leaf"):
                raise TicketError(t["invalid_leaf"]) from None
            return t, other
        except NoMatch:
            try:
                found = resolve_ticket(other, text)
            except NoMatch:
                if backlog_error:
                    raise TicketError(str(miss), backlog_error=backlog_error) from None
                raise miss from None
        except TicketError as e:  # an ambiguous lookup keeps its own message and the diagnostic
            if backlog_error:
                raise TicketError(str(e), backlog_error=backlog_error) from None
            raise
        detail = {"backlog_error": backlog_error} if backlog_error else {}
        if found.get("invalid_leaf"):
            raise TicketError(found["invalid_leaf"], **detail) from None
        if number.isdigit():
            # A bare number names an entry of some epic; the backlog's file that carries that id is only a guess.
            named = [ref_name(t, tree) for t in tree["tickets"] if t["id"] == _id(number)]
            if named:
                what = f"could name more than one ticket: {', '.join([*named, ref_name(found, other)])}"
            else:
                what = f"names no ticket in the initiative, and in the backlog it matches {ref_name(found, other)}"
            raise TicketError(
                f"{number!r} is a bare number and {what}; name the ticket's epic folder or its file name", **detail
            ) from None
        return found, other


def next_view(folder: Path) -> dict:
    header = read_header(folder, strict=False)
    if is_parent(folder, *header):
        out = status_view(folder, header=header, details=False)
        del out["counts"]
        out["ready"] = [
            r["slug"] for r in out["initiatives"] if not r["waiting_on"] and r.get("status") not in ("done", "dropped")
        ]
        return out
    tree = load_tree(folder, header=header)
    declared = declared_after(tree)
    return {
        "folder": folder.name,
        **{k: [public(t, tree) for t in v] for k, v in classify(tree).items()},
        "unpinned_after": unpinned_after(tree, declared),
        **cross_epic_after(tree, declared),
        **({"problems": tree["problems"]} if tree["problems"] else {}),
    }


def container_metadata(root: dict | None, tree: dict | None = None) -> dict:
    closed = ("done", "dropped")
    meta = {"container_type": root["type"] if root else None, "unrefined_epics": [], "ready_entries": []}
    if root:
        where = f"{root['slug']}/{root['slug']}.md"
        _, fm = root["document"]
        for field in ("sources", "companions"):
            _str_list(fm.get(field), where, field)
        if root["status"] in closed:
            return meta
    if tree is None:
        return meta

    if root and tree["scope"] is None:
        meta["unrefined_epics"] = [
            slug for slug, child in tree["containers"].items() if child["status"] not in closed and not child["refined"]
        ]
    elif root and root["type"] == "epic" and not root["refined"]:
        meta["unrefined_epics"].append(root["slug"])
    meta["ready_entries"] = [
        row_ref(t, tree) or t["key"]
        for t in classify(tree)["ready_to_start"]
        if tree["containers"].get(t["epic"], {}).get("status") not in closed
    ]
    return meta


def _parent_data(folder: Path, seen: set[Path], root: dict | None, breakdown: dict) -> tuple[dict, dict]:
    """Read immediate children and edges. Each view visits the descendants once for its own rollup."""
    listed = breakdown.get("initiative", [])
    where = f"{shown(folder)}/{BREAKDOWN}"
    ids = {}
    for c in listed:
        if c["id"] in ids.values():
            raise TicketError(f"{where}: two initiatives with id {c['id']}")
        if c["slug"] in ids:
            raise TicketError(f"{where}: two initiatives with slug {c['slug']}")
        ids[c["slug"]] = c["id"]
    by_id = {i: slug for slug, i in ids.items()}
    td = tickets_dir(folder)
    rows = []
    children = {}
    allow_sibling = not (root and root["type"] == "program") and folder.parent.name != TICKETS
    entries = {c["slug"]: c for c in listed}
    for d in initiative_folders(folder):
        entries.setdefault(d.name, {})

    for slug, entry in entries.items():
        after = []
        for a in entry.get("after", []):
            needed = by_id.get(_id(a.get("initiative")), a.get("initiative"))
            if needed not in ids:
                raise TicketError(f"{where}: {slug} is after {a.get('initiative')!r}, which is no initiative listed")
            after.append({"initiative": needed, "needs": str(a.get("needs", ""))})
        row = {"id": ids.get(slug), "slug": slug, "title": str(entry.get("title", "")), "after": after, "folder": None}
        path = td / slug
        if allow_sibling and not path.is_dir():
            path = folder.parent / slug
        child = _child_container_target(path)
        container = None
        if child is not None:
            if child.resolve() in seen:
                raise TicketError(f"{folder.name}: cycle in nested initiatives")
            container = load_container(child)
            row.update(folder=path.name, status=container["status"])
            if not entry:
                row["title"] = container["title"]
        children[slug] = (entry, child, container)
        rows.append(row)

    graph = {r["slug"]: [a["initiative"] for a in r["after"]] for r in rows}
    dependency_order(graph)
    order = {slug: i for i, slug in enumerate(graph)}
    done = {r["slug"] for r in rows if r.get("status") == "done"}
    conflicts = []
    for r in rows:
        r["waiting_on"] = [b for b in graph[r["slug"]] if b not in done]
        conflicts += [{"initiative": r["slug"], "after": b} for b in graph[r["slug"]] if order[b] > order[r["slug"]]]

    return {"folder": folder.name, "initiatives": rows, "order_conflict": conflicts}, children


def status_view(
    folder: Path,
    *,
    header: tuple | None = None,
    seen: set[Path] | None = None,
    details: bool = True,
) -> dict:
    root, breakdown = header or read_header(folder)
    if not is_parent(folder, root, breakdown):
        tree = load_tree(folder, header=(root, breakdown))
        if not details:
            return {"counts": counts(tree["tickets"])}
        return _ticket_status(folder, tree)

    seen = (seen or set()) | {folder.resolve()}
    view, children = _parent_data(folder, seen, root, breakdown)
    meta = container_metadata(root) if details else {}
    active = details and not (root and root["status"] in ("done", "dropped"))
    total = {"total": 0}
    for row in view["initiatives"]:
        slug = row["slug"]
        _, child, container = children[slug]
        if child is None:
            continue
        include = active and row["status"] not in ("done", "dropped")
        result = status_view(child, header=(container, load_breakdown(child)), seen=seen, details=include)
        row["counts"] = result["counts"]
        for key, value in row["counts"].items():
            total[key] = total.get(key, 0) + value
        if include:
            meta["unrefined_epics"].extend(f"{slug}/{e}" for e in result["unrefined_epics"])
            if not row["waiting_on"]:
                meta["ready_entries"].extend(f"{slug}/{entry}" for entry in result["ready_entries"])
    return {**view, "counts": total, **meta}


def cmd_next(args) -> dict:
    folder = Path(args.dir)
    store = connection["store"]
    if store != "repo" and not args.synced:
        raise StoreRefusal(f"store is {store}: sync ticket status from the tracker first, then rerun with --synced")
    return with_backlog(args, {"store": store, **next_view(folder)}, next_view)


def next_id(tree: dict, folder: str) -> int:
    """The id a new ticket in the folder takes: one past the highest number its entries, leaf files and plans
    use, or `next_id` at the top of its `tickets.toml` when that is higher."""
    # `6a` uses up 6: a lettered id is a split of that number. A plan whose ticket is gone keeps its id taken.
    ids = [t["id"] for t in tree["tickets"] if t["epic"] == folder] + tree.get("reserved_ids", {}).get(folder, [])
    used = [re.match(r"\d+", str(i)) for i in ids]
    # An entry moved to another folder took its id along; the counter it left keeps that id from coming back.
    floor = tree["floors"][folder]
    return max(max((int(m.group()) for m in used if m), default=0) + 1, floor)


def counts(tickets: list[dict]) -> dict:
    out = {"total": len(tickets)}
    for t in tickets:
        out[t["state"]] = out.get(t["state"], 0) + 1
    return out


def _ticket_status(folder: Path, tree: dict) -> dict:
    declared = declared_after(tree)
    tickets = in_scope(tree)
    blocks = {}
    for t in tree["tickets"]:
        for b in t["after"]:
            blocks.setdefault(b, []).append(t["key"])
    out = {
        "folder": folder.name,
        "tickets": [public(t, tree, blocks) for t in tickets],
        "counts": counts(tickets),
        "longest_remaining_chain": longest_remaining_chain(tree),
        "unpinned_after": unpinned_after(tree, declared),
        **cross_epic_after(tree, declared),
        **({"problems": tree["problems"]} if tree["problems"] else {}),
    }
    if tree["scope"] is None:
        # The declared epics in build order, folder or not, then any folder the breakdown does not list.
        out["epics"] = []
        for slug in [*declared, *sorted(s for s in tree["containers"] if s not in declared)]:
            row = {"slug": slug, "id": tree["epic_ids"].get(slug), "after": declared.get(slug, [])}
            c = tree["containers"].get(slug)
            if c is None:
                row["folder"] = None
            else:
                row.update(
                    folder=slug,
                    status=c["status"],
                    refined=c["refined"],
                    gated_by=c["after"],
                    blocks=[ref(b, None, tree) for b in blocks.get(slug, [])],
                    next_id=next_id(tree, slug),
                )
            out["epics"].append(row)
    else:
        out["next_id"] = next_id(tree, tree["scope"])
    out.update(container_metadata(tree["root"], tree))
    return out


def _dedup(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def markdown_sections(body: str) -> dict[str, list[str]]:
    """Index the first level-two heading of each name, skipping fenced examples."""
    sections = {}
    current = None
    fence = ""
    for line in body.splitlines():
        if fence:
            end = FENCE_CLOSE_RE.match(line)
            if end and end[1].startswith(fence):
                fence = ""
            continue
        start = FENCE_OPEN_RE.match(line)
        if start and (start[1][0] != "`" or "`" not in start[2]):
            fence = start[1]
            continue
        heading = re.match(r"^(#{1,2})[ \t]+(.*)", line)
        if heading:
            key = heading[2].strip().lower()
            current = [] if heading[1] == "##" and key not in sections else None
            if current is not None:
                sections[key] = current
        elif current is not None:
            current.append(line)
    return sections


def _section_declared_items(lines: list[str], *, allow_constraint: bool = False):
    """Yield (ID, declaration) pairs from table rows and top-level prose or list items."""
    for i, raw in enumerate(lines):
        line = raw.strip()
        if not line or line.startswith("#") or TABLE_SEP_RE.match(line):
            continue
        table = line.startswith("|")
        if table:
            if i + 1 < len(lines) and TABLE_SEP_RE.match(lines[i + 1].strip()):
                continue
            cells = [c.strip() for c in line.strip("|").split("|")]
            token = re.sub(r"[`*]", "", cells[0]).strip()
            line = " | ".join(cells)
        else:
            if raw.startswith(("\t", "  ")):  # wrapped continuation or sub-bullet
                continue
            line = re.sub(r"^(?:[-*+]|\d+[.)])[ \t]+", "", line)
            token = line.lstrip("`*")
        match = DECLARED_ID_RE.match(token)
        if not match and allow_constraint:
            match = LEGACY_CONSTRAINT_RE.match(token)
        if match and (table or DECL_SEP_RE.match(token[match.end() :]) or REQ_TEXT_RE.match(token)):
            yield match[0], line


def declared_spec_items(sections: dict) -> dict[str, str]:
    """The same declarations supply coverage and the lines we can quote to a tracker."""
    items = {}
    for section in SPEC_SECTIONS:
        for key, line in _section_declared_items(sections.get(section, [])):
            items.setdefault(key, line)
    return items


def _parked_ids(notes: str) -> set[str]:
    parked: set[str] = set()
    for m in PARKED_RE.finditer(notes):
        for tok in re.split(r"[\s,;()—–:]+", m.group(1)):
            clean_tok = re.sub(r"^[`*]+|[`*.:]+$", "", tok)
            if not clean_tok:
                continue
            if clean_tok.lower() in ("and", "&"):
                continue
            if DECLARED_ID_RE.match(clean_tok):
                parked.add(clean_tok)
            else:
                break
    return parked


def _container_invariants(sections: dict) -> list[str]:
    lines = [*sections.get("invariants", []), *sections.get("constraints", [])]
    return _dedup([item for item, _ in _section_declared_items(lines, allow_constraint=True)])


def _resolve_declared_id(cover_id: str, declared: set | dict) -> str | None:
    if cover_id in declared:
        return cover_id
    m = SUB_ID_RE.match(cover_id)
    if m and m.group(1) in declared:
        return m.group(1)
    return None


def _ancestor_invariants(folder: Path) -> set[str]:
    """Only needed when trace starts below the top of a tree."""
    ids = set()
    path = folder / f"{folder.name}.md"
    seen = set()
    while path.is_file() and path.resolve() not in seen:
        seen.add(path.resolve())
        path = parent_file(path)
        if path is None:
            break
        sections = markdown_sections(visible_body(read_text(path)))
        ids.update(_container_invariants(sections))
    return ids


class Coverage:
    """A container's declarations and the coverage credited to its immediate children."""

    def __init__(self, folder: Path, root: dict | None, inherited: set[str] | None = None):
        self.folder = folder
        self.root = root
        sections = markdown_sections(visible_body(root["document"][0])) if root else {}
        self.declared = declared_spec_items(sections)
        self.parked = _parked_ids("\n".join(sections.get("notes", [])))
        self.invariants = _container_invariants(sections)
        if root and inherited is None:
            inherited = _ancestor_invariants(folder)
        self.governing = set(self.invariants) | (inherited or set())

        okrs = "\n".join(sections.get("okrs", [])).strip()
        done_when = "\n".join(sections.get("done when", []))
        listed = [okr for okr in root["okrs"] if OKR_RE.fullmatch(okr)] if root else []
        self.okrs = _dedup([*OKR_RE.findall(okrs or done_when), *listed])
        self.requirements: dict[str, list[str]] = {}
        for item, line in self.declared.items():
            for okr in set(OKR_RE.findall(line)):
                self.requirements.setdefault(okr, []).append(item)
        # An epic can also claim an initiative's OKR in a requirement or its completion criteria.
        self.epic_claims = set(self.requirements) | set(OKR_RE.findall(done_when))

        self.covered: set[str] = set()
        self.dangling: list[dict] = []
        self.drift: list[dict] = []

    def record(self, ref: str, file: str, entry: list[str] | None, leaf: list[str] | None) -> set[str]:
        if entry is not None and leaf is not None and sorted(entry) != sorted(leaf):
            self.drift.append({"ref": ref, "file": file, "entry": entry, "leaf": leaf})
        credited, missing = set(), []
        for claim in leaf if leaf is not None else (entry or []):
            resolved = _resolve_declared_id(claim, self.declared)
            if resolved:
                credited.add(resolved)
            elif self.declared:
                missing.append(claim)
        if missing:
            self.dangling.append({"ref": ref, "missing": missing})
        self.covered.update(credited)
        return credited

    def report(self, okr_coverage: dict, mapped: set[str], clean: bool, *, stub: bool = False, **details) -> dict:
        unchecked = self.root is not None and not self.declared and not stub
        uncovered = [i for i in self.declared if i not in self.covered and i not in self.parked] if not stub else []
        unmapped = [o for o in self.okrs if o not in mapped and o not in self.parked] if not stub else []
        return {
            "folder": self.folder.name,
            "container_type": self.root["type"] if self.root else None,
            "declared_ids": list(self.declared),
            "unchecked_spec": unchecked,
            "parked_ids": sorted(self.parked),
            "uncovered_ids": uncovered,
            "dangling_covers": self.dangling,
            "covers_drift": self.drift,
            "declared_okrs": self.okrs,
            "unmapped_okrs": unmapped,
            "okr_coverage": okr_coverage,
            "declared_invariants": self.invariants,
            **details,
            "clean": clean and not (unchecked or uncovered or unmapped or self.dangling or self.drift),
        }


def _norm_ctx_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/").removeprefix("{project-root}/")
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned


def _context_exists(raw_path: str, folder: Path, project_root: Path | None) -> bool:
    path = raw_path.partition("#")[0].strip()
    if path.startswith("{project-root}/"):
        return project_root is not None and (project_root / path.removeprefix("{project-root}/").lstrip("/")).is_file()
    if Path(path).is_absolute():
        return Path(path).is_file()
    return any(base and (base / path).is_file() for base in (project_root, folder, tickets_dir(folder)))


def _plan_coverage(ticket: dict, ref: str) -> tuple[dict | None, list[str]]:
    name = ticket["plan"]
    text, fm = ticket["plan_document"]
    invariants = _str_list(fm.get("invariants"), name, "invariants")
    body = visible_body(text).strip()
    receipt = name.endswith("-result.md")
    if not body and ticket["status"] not in ("built", "done"):
        return None, invariants  # mark created a status stub

    headings = {} if receipt else markdown_sections(body)
    frozen = "frozen contract" in headings
    receipt = receipt or ("verification & ac proof" in headings and not frozen)
    # A result must cite the IDs in its evidence. Legacy plans can carry them in the frozen metadata.
    evidence = body if receipt or not body else COMMENT_RE.sub("", text)
    expected = _dedup([*ticket["covers"], *ticket["invariants"], *ticket["okrs"]])
    missing = [
        item
        for item in expected
        if not re.search(rf"(?<![0-9A-Za-z_.-]){re.escape(item)}(?![0-9A-Za-z_-]|\.[0-9A-Za-z])", evidence)
    ]
    result = {"ref": ref, "plan": name, "missing_ids": missing, "missing_context": []}
    if not body:
        result["empty_result"] = True
    # A new plan can already occupy the eventual result path.
    if not receipt or ticket["status"] in ("draft", "ready-for-dev"):
        paths = {_norm_ctx_path(p) for p in _str_list(fm.get("context"), name, "context")}
        result["missing_context"] = [p for p in ticket["context"] if _norm_ctx_path(p) not in paths]
        if body and ticket["status"] == "done" and not frozen and "context" not in fm:
            result["legacy_done"] = True
    return result, invariants


def _trace_stories(coverage: Coverage, tree: dict, project_root: Path | None) -> tuple[dict, bool, set[str]]:
    active = [t for t in in_scope(tree) if t["state"] != "dropped"]
    dangling_invariants, missing_context, unchecked_context, plan_coverage = [], [], [], []
    stories = []
    for t in active:
        ref = row_ref(t, tree) or t["key"]
        credited = coverage.record(ref, t["file"], t["entry_covers"], t["file_covers"])
        stories.append((ref, credited, t["okrs"]))
        links, missing = [], []
        for path in t["context"]:
            if "://" in path:
                links.append(path)
            elif not _context_exists(path, coverage.folder, project_root):
                missing.append(path)
        if links:
            unchecked_context.append({"ref": ref, "paths": links})
        if missing:
            missing_context.append({"ref": ref, "missing": missing})
        plan_invs = []
        if t.get("plan"):
            proof, plan_invs = _plan_coverage(t, ref)
            if proof:
                plan_coverage.append(proof)
        if coverage.root:
            claimed = _dedup([*t["invariants"], *plan_invs])
            missing = [inv for inv in claimed if inv not in coverage.governing]
            if missing:
                dangling_invariants.append({"ref": ref, "missing": missing})

    # An explicit OKR claim is useful to report. Only a covered requirement closes the loop.
    mapped = {okr for okr, reqs in coverage.requirements.items() if coverage.covered.intersection(reqs)}
    okr_coverage = {}
    for okr in coverage.okrs:
        reqs = coverage.requirements.get(okr, [])
        okr_coverage[okr] = {
            "requirements": reqs,
            "stories": [ref for ref, ids, _ in stories if ids.intersection(reqs)],
            "claimed_by_stories": [ref for ref, _, claims in stories if okr in claims],
        }
    problems = tree["folder_problems"][coverage.folder.name]
    clean = (
        not problems
        and not dangling_invariants
        and not missing_context
        and not unchecked_context
        and all(
            p.get("legacy_done") or not (p.get("empty_result") or p["missing_ids"] or p["missing_context"])
            for p in plan_coverage
        )
    )
    result = coverage.report(
        okr_coverage,
        mapped,
        clean,
        stub=bool(coverage.root and not coverage.root["refined"] and not active),
        dangling_invariants=dangling_invariants,
        missing_context=missing_context,
        unchecked_context=unchecked_context,
        plan_coverage=plan_coverage,
        **({"problems": problems} if problems else {}),
    )
    if coverage.root:
        result["refined"] = coverage.root["refined"]
    return result, bool(active), mapped


def _trace_branch(coverage: Coverage, project_root: Path | None, seen: set[Path]) -> tuple[dict, bool, set[str]]:
    """Return the public report, whether work has been broken down, and the OKRs it supports."""
    folder, root = coverage.folder, coverage.root
    breakdown = load_breakdown(folder)
    seen = seen | {folder.resolve()}
    if is_parent(folder, root, breakdown):
        kind = "initiatives"
        _, children = _parent_data(folder, seen, root, breakdown)
    else:
        tree = load_tree(folder, header=(root, breakdown))
        if tree["scope"] is not None:
            return _trace_stories(coverage, tree, project_root)
        kind = "epics"
        entries = {e["slug"]: e for e in tree["listed"]}
        for slug in tree["containers"]:
            entries.setdefault(slug, {})
        children = {
            slug: (entry, tree["folders"].get(slug), tree["containers"].get(slug)) for slug, entry in entries.items()
        }

    results = []
    claims = {okr: [] for okr in coverage.okrs}
    supported = {okr: [] for okr in coverage.okrs}
    pending = set()
    for slug, (entry, child, container) in children.items():
        if container and container["status"] == "dropped":
            continue
        entry_covers = [str(x) for x in entry.get("covers", [])] if entry else None
        coverage.record(slug, f"{slug}/{slug}.md", entry_covers, container["covers"] if container else None)
        claimed = set(map(str, entry.get("okrs", [])))
        ready, mapped = False, set()
        if container:
            child_coverage = Coverage(child, container, coverage.governing)
            claimed.update(child_coverage.okrs)
            if kind == "epics":
                claimed.update(child_coverage.epic_claims)
                report, ready, mapped = _trace_stories(child_coverage, {**tree, "scope": slug}, project_root)
                ready = ready and container["refined"]
            else:
                report, ready, mapped = _trace_branch(child_coverage, project_root, seen)
            results.append(report)
        for okr in claimed.intersection(claims):
            claims[okr].append(slug)
            if not ready:
                pending.add(okr)
            if okr in mapped:
                supported[okr].append(slug)

    # Check downstream coverage once every claimant has been broken down.
    mapped = pending | {okr for okr in coverage.okrs if supported[okr]}
    okr_coverage = claims
    if kind == "epics":
        okr_coverage = {okr: {"epics": claims[okr], "story_covered_epics": supported[okr]} for okr in coverage.okrs}
    result = coverage.report(okr_coverage, mapped, all(r["clean"] for r in results), **{kind: results})
    if kind == "epics" and (problems := tree["folder_problems"][folder.name]):
        result.update(problems=problems, clean=False)
    return result, bool(results), mapped


def trace_view(folder: Path, project_root: Path | None = None) -> dict:
    root = load_container(folder) if is_container(folder) else None
    result, _, _ = _trace_branch(Coverage(folder, root), project_root, set())
    return result


def cmd_trace(args) -> dict:
    return with_backlog(args, trace_view(Path(args.dir), args.project_root), lambda b: trace_view(b, args.project_root))


def cmd_status(args) -> dict:
    folder = Path(args.dir)
    return with_backlog(args, {"store": connection["store"], **status_view(folder)}, status_view)


PULLED = """{frontmatter}
# {heading}

## Description

{description}

## Requirements

Verify: {verify}

## References

- parent — {parent}
{references}{notes}"""


def title_slug(title: str) -> str:
    """A title as a file name: folded to ASCII and lowercase, each run of anything else one `-` (`Café` is
    `cafe`). A title with no ASCII letter or digit, one in Chinese or Cyrillic say, keeps its own letters, digits
    and marks instead, the characters Unicode's identifier rule (UAX #31) allows (`修复登录`). At most 60
    characters and 180 bytes, else `untitled`."""
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    if not slug:
        text = unicodedata.normalize("NFKC", title).lower()
        slug = "".join(c if c != "_" and f"a{c}".isidentifier() else "-" for c in text)
        slug = re.sub(r"-+", "-", unicodedata.normalize("NFKC", slug)).strip("-")
    slug = slug[:60]
    while len(slug.encode("utf-8")) > 180:  # room left for `<type>-`, `-<id>` and `-result.md` in 255 bytes
        slug = slug[:-1]
    return slug.rstrip("-") or "untitled"


def resolve_ticket(tree: dict, text: str) -> dict:
    """The one row a reference names; see `<ref>` above."""
    tickets = tree["tickets"]
    ref = text.strip()
    if not ref:
        raise TicketError("the ticket reference is empty")
    low = ref.lower()
    hits = []
    local = _id(ref)
    m = CROSS_RE.match(ref)
    if m:
        slug = {i: s for s, i in tree["epic_ids"].items()}.get(_id(m.group(1)))
        entry = _id(m.group(2))
        hits = [t for t in tickets if slug and t["epic"] == slug and t["id"] == entry]
    elif local is not None and tree["scope"]:
        hits = [t for t in tickets if t["epic"] == tree["scope"] and t["id"] == local]
    if not hits and isinstance(local, str):
        # An id with a letter names its ticket in any epic before the words of a title can match it.
        hits = [t for t in tickets if t["id"] == local]
    for pool in (in_scope(tree), tickets):
        if not hits:
            hits = [t for t in pool if t["file"] and low in (t["file"].lower(), t["file"][:-3].lower())]
    if not hits and low in tree["tracked"]:
        return tree["tracked"][low]
    if not hits and not ref.isdigit():
        hits = [t for t in in_scope(tree) if low in t["title"].lower()]
    if not hits:
        raise NoMatch(f"no ticket matches {ref!r}")
    if len(hits) > 1:
        names = ", ".join(ref_name(t, tree) for t in hits)
        raise TicketError(f"{ref!r} matches more than one ticket: {names}")
    return hits[0]


def leaf_stem(t: dict, tree: dict) -> str:
    """The leaf file's stem, or the one `pull` gives it: `<type>-<slug of the title>`, with `-<id>` added, as often as
    needed, while a file, an earlier entry, or another ticket's plan in the folder has that name."""
    if t["file"]:
        return t["file"][:-3]
    folder = tickets_dir(tree["folders"][t["epic"]])
    taken = {o["file"][:-3] for o in tree["tickets"] if o["epic"] == t["epic"] and o["file"]}

    def held(o: dict, name: str) -> bool:
        if name in taken:
            return True
        # A result or legacy plan left by a deleted entry keeps its name, so a new entry never reuses it.
        for suffix in ("-result.md", "-plan.md"):
            cand = folder / f"{name}{suffix}"
            if o.get("plan") == cand.name or not cand.exists():
                continue
            try:
                text = read_text(cand)
                frontmatter.split(text)
            except ValueError:
                # Empty, or frontmatter begun and not closed: a `mark` that has created the file and not finished
                # writing it, so a second `mark` meets that file and is refused rather than making two.
                if not "---\n".startswith(text[:4]):
                    return True
                continue
            except OSError:
                return True
            try:
                owner = parse_frontmatter(text, cand.name).get("ticket")
            except TicketError:
                return True
            # A file that names this ticket is its own, even before the tree joins it.
            if _id(owner) != o["id"]:
                return True
        return False

    for o in tree["tickets"]:
        if o["epic"] != t["epic"] or o["file"]:
            continue
        stem = f"{o['type']}-{title_slug(o['title'])}"
        while held(o, stem):
            stem = f"{stem}-{o['id']}"
        if o is t:
            return stem
        taken.add(stem)
    raise TicketError(f"{ref_name(t, tree)} is not in its folder's tickets")


def plan_path(t: dict, tree: dict) -> Path:
    """The joined result/plan file, else `<leaf stem>-result.md`."""
    folder = tickets_dir(tree["folders"][t["epic"]])
    if t.get("plan"):
        return folder / t["plan"]
    return folder / f"{leaf_stem(t, tree)}-result.md"


def cmd_find(args) -> dict:
    folder = Path(args.dir)
    t, tree = locate(args, folder, args.ref)
    home = tree["folders"][t["epic"]]
    row = public(t, tree)
    if tree.get("fallback") and t["file"]:
        row["ref"] = t["file"]  # as the backlog view names it: an id could name a ticket in the initiative
    # Once a leaf file exists it holds the text and the entry's copy is no longer kept up. Unlisted and stray
    # leaves have no entry.
    entry = {} if t["file"] else t
    container = home / f"{home.name}.md"  # an epic's file, or the initiative's for a leaf directly under one
    return {
        **row,
        "store": connection["store"],
        **({"problems": tree["problems"]} if tree["problems"] else {}),
        "folder": home.name,
        "description": entry.get("description", ""),
        "verify": entry.get("verify", ""),
        "references": entry.get("references", []),
        "notes": entry.get("notes", []),
        "okrs": t.get("okrs", []),
        "invariants": t.get("invariants", []),
        "context": t.get("context", []),
        "unknown": t.get("unknown", ""),
        "epic_file": str(container) if container.is_file() else None,
        "story_file": str(tickets_dir(home) / t["file"]) if t["file"] else None,
        "plan": str(plan_path(t, tree)),
    }


def parent_file(path: Path) -> Path | None:
    """The file of the container a ticket file sits under: a leaf's epic or initiative, an epic's initiative."""
    folder = path.parent
    if path.name == f"{folder.name}.md":  # a container's own file: its parent holds its folder in `tickets/`
        folder = folder.parent
    folder = container_of(folder)
    own = folder / f"{folder.name}.md"
    return own if own.is_file() and own != path else None


def tracker_spec(text: str) -> dict[str, str]:
    sections = markdown_sections(visible_body(text))
    return declared_spec_items(sections)


def tracker_text(text: str, fm: dict) -> tuple[str, list[str]]:
    lines = body_of(text).rstrip("\n").split("\n")
    heading = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    title = str(fm.get("title") or "") or (lines[heading][2:].strip() if heading is not None else "")
    description = next((i for i, line in enumerate(lines) if line.strip() == "## Description"), None)
    for i in sorted({heading, description} - {None}, reverse=True):
        del lines[i : i + (2 if i + 1 < len(lines) and not lines[i + 1].strip() else 1)]
    return title, lines


def tracker_body(path: Path, document: tuple[str, dict] | None = None, parent_spec: dict | None = None) -> dict:
    """The title and body Publish sends for a ticket file; see the `body` command's help."""
    if document is None:
        text = read_text(path)
        fm = parse_frontmatter(text, path.name)
    else:
        text, fm = document
    title, lines = tracker_text(text, fm)
    result = {"file": str(path), "title": title}
    covers = _str_list(fm.get("covers"), path.name, "covers")
    if covers:
        parent = parent_file(path)
        if parent is None:
            raise TicketError(f"{path.name}: covers {', '.join(covers)} but no parent file holds them")
        if parent_spec is None:
            parent_spec = tracker_spec(read_text(parent))
        # Never quote arbitrary text from an unrecognized template. Keep its IDs for the owner to verify.
        if not parent_spec:
            result["unchecked_covers"] = covers
        resolved = {c: _resolve_declared_id(c, parent_spec) for c in covers}
        missing = [c for c in covers if not resolved[c]]
        if parent_spec and missing:
            raise TicketError(
                f"{path.name}: covers {', '.join(missing)}, which {parent.name}'s Requirements or Capabilities does not hold",
                missing=missing,
            )
        added = [f"- covers — {parent_spec.get(resolved[c], c)}" for c in covers]
        refs = next((i for i, line in enumerate(lines) if line.strip() == "## References"), None)
        if refs is None:
            lines += ["", "## References", "", *added]
        else:
            end = next((i for i in range(refs + 1, len(lines)) if re.match(r"#{1,2} ", lines[i])), len(lines))
            last = max((i for i in range(refs + 1, end) if lines[i].strip()), default=None)
            if last is None:  # an empty References: the lines go under its heading
                lines[refs + 1 : refs + 1] = ["", *added]
            else:
                lines[last + 1 : last + 1] = added
    return {**result, "body": "\n".join(lines).strip("\n") + "\n"}


def cmd_body(args) -> dict:
    if args.body_path is not None:
        return tracker_body(args.body_path)
    t, tree = locate(args, Path(args.dir), args.ref)
    if not t["file"]:
        raise TicketError(f"{ref_name(t, tree)} has no leaf file yet; `tickets.py pull` writes it")
    parent = tree["containers"].get(t["epic"], tree["root"])
    spec = tracker_spec(parent["document"][0]) if parent and t["file_covers"] else None
    return tracker_body(tickets_dir(tree["folders"][t["epic"]]) / t["file"], t["document"], spec)


def ref_name(t: dict, tree: dict) -> str:
    return f"{t['file'] or t['id']} in {t['epic']}"


def cmd_pull(args) -> dict:
    folder = Path(args.dir)
    tree = load_tree(folder)
    n = _id(args.id)
    t = next((t for t in in_scope(tree) if t["epic"] == folder.name and t["id"] == n), None)
    if n is None or t is None:
        raise TicketError(f"{shown(folder)}/{BREAKDOWN} has no entry {args.id}")
    if t["file"]:
        raise TicketError(f"entry {args.id} is already pulled: {t['file']}")
    path = write_leaf(t, tree, args.project_root)
    return {"file": path.name, "refine": t["refine"]}


def parent_reference(folder: Path, root: Path | None) -> str:
    """The epic file as a leaf's `- parent —` reference names it."""
    epic_file = folder / f"{folder.name}.md"
    return (epic_file.relative_to(root) if root and epic_file.is_relative_to(root) else epic_file).as_posix()


def write_leaf(t: dict, tree: dict, root: Path | None) -> Path:
    """Write an entry's leaf file from the entry and name it on the row."""
    folder = tree["folders"][t["epic"]]
    path = tickets_dir(folder) / f"{leaf_stem(t, tree)}.md"
    if path.exists():
        raise TicketError(f"{path.name} exists already; change entry {t['id']}'s title")
    after = [ref(b, t["epic"], tree) for b in t["after"]]
    parent = parent_reference(folder, root)
    notes = ([f"Unknown: {t['unknown']}"] if t["unknown"] else []) + t["notes"]
    # Other empty fields are left out; `after` and `hitl` stay because `status` compares them with the entry.
    # No status: the build writes it when it starts.
    fields = {
        "id": t["id"],
        "type": t["type"],
        "title": frontmatter.Quoted(t["title"]),
        "parent": t["epic"],
        "covers": t["covers"] or None,
        "okrs": t.get("okrs") or None,
        "invariants": t.get("invariants") or None,
        "context": t.get("context") or None,
        "after": after,
        "refined": False if t["refine"] else None,
        "hitl": t["hitl"],
        "risk": t["risk"] or None,
        "estimate": frontmatter.Quoted(str(t["estimate"])) if t["estimate"] != "" else None,
    }
    text = PULLED.format(
        frontmatter=frontmatter.dump({k: v for k, v in fields.items() if v is not None}, flow_lists=True),
        heading=t["title"],
        parent=parent,
        description=t["description"],
        verify=t["verify"],
        references="".join(f"- {r}\n" for r in t["references"]),
        notes="\n## Notes\n\n" + "".join(f"- {n}\n" for n in notes) if notes else "",
    )
    write_atomic(path, encode_like(text, None), create=True)
    t["file"] = path.name
    return path


def quoted(value: str) -> str:
    """Text written as a double-quoted scalar, which `parse_frontmatter` reads back exactly."""
    value.encode("utf-8")  # an undecodable argument stops here, before it could be written as an escape
    return frontmatter.Quoted(value)


def edit_frontmatter(path: Path, values: dict, *, undo: dict | None = None) -> str:
    """Set frontmatter values in a file, keeping its other lines, its line endings and byte-order mark; an empty
    value removes the field. Returns the new text."""
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    before = parse_frontmatter(text, path.name)
    changed = {k: v for k, v in values.items() if v != "" and before.get(k) != v}
    removed = tuple(k for k, v in values.items() if v == "" and k in before)
    if not changed and not removed:
        return text
    try:
        block, body = frontmatter.split(text)
    except ValueError:
        raise TicketError("ticket has no frontmatter") from None
    head = text[: text.index("\n") + 1]
    closing = text[len(head) + len(block) : len(text) - len(body)]
    # An edit the other fields do not survive, such as removing an anchor another field names, is refused.
    try:
        # set_fields inserts new fields after a preceding edit. Append them after all existing fields.
        block = frontmatter.set_fields(block, {k: v for k, v in changed.items() if k in before}, removed)
        added = {k: v for k, v in changed.items() if k not in before}
        if added:
            block = frontmatter.set_fields(block, added)
        text = head + block + closing + body
        ok = parse_frontmatter(text, path.name) == {k: v for k, v in before.items() if k not in removed} | changed
    except (ValueError, TicketError):
        ok = False
    if not ok:
        raise TicketError(f"{path.name}: {', '.join(values)} cannot be edited in place; edit the frontmatter by hand")
    write_atomic(path, encode_like(text, raw))
    if undo is not None:
        undo.setdefault(path, raw)
    return text


def physical_store(path: Path) -> Path:
    """Derive the lock owner from the physical tree, independent of caller/config aliases."""
    folder = container_of(path.resolve())
    while folder.parent.name.lower() == TICKETS and CONTAINER_DIR_RE.match(folder.parent.parent.name.lower()):
        folder = folder.parent.parent
    name = folder.name.lower()
    return folder.parent if name == "backlog" or CONTAINER_DIR_RE.match(name) else folder


def store_lock(stack, identity, store):
    """Return a nonblocking acquisition function independent of the caller's profile."""
    if sys.platform != "win32":
        import fcntl

        fd = os.open(store, os.O_RDONLY | os.O_DIRECTORY)
        stack.callback(os.close, fd)
        return lambda: fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)

    import ctypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.CreateMutexW(None, False, rf"Global\BMadTickets-{identity[0]}-{identity[1]}"))
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    stack.callback(kernel.CloseHandle, handle)

    def acquire():
        result = kernel.WaitForSingleObject(handle, 0)
        if result == 0x102:  # WAIT_TIMEOUT
            raise BlockingIOError
        if result not in (0, 0x80):  # WAIT_OBJECT_0 and WAIT_ABANDONED both grant ownership
            raise ctypes.WinError(ctypes.get_last_error())
        stack.callback(kernel.ReleaseMutex, handle)

    return acquire


@contextlib.contextmanager
def store_locks(stores, timeout: float = 30):
    """Lock physical stores in a stable order and release in reverse order."""
    owners = {}
    for store in stores:
        info = store.stat()
        owners[info.st_dev, info.st_ino] = store
    deadline = time.monotonic() + timeout
    with contextlib.ExitStack() as stack:
        for identity, store in sorted(owners.items()):
            acquire = store_lock(stack, identity, store)
            while True:
                with contextlib.suppress(BlockingIOError):
                    acquire()
                    break
                if time.monotonic() >= deadline:
                    raise TicketError(
                        f"timed out waiting for ticket store: {store}; retry after its active command finishes"
                    )
                time.sleep(0.05)
        yield


def command_stores(args) -> set[Path]:
    """Freeze all paths before locking, including a move's destination in the selected project."""
    source = resolve_source(args)
    if args.body_path:
        return {physical_store(source.parent)}
    if args.func == cmd_move:
        dest = locate_dir(args, args.to, destination=True)
        args.src, args.to = str(source), str(dest)
        return {physical_store(source), physical_store(dest)}
    args.dir = str(source)
    stores = {physical_store(source)}
    if getattr(args, "backlog", None):
        stores.add(physical_store(args.backlog))
    return stores


def writable_metadata(path: Path) -> os.stat_result:
    # Require the same write access as an in-place edit without truncating the live file.
    with path.open("r+b") as current:
        return os.fstat(current.fileno())


def write_atomic(path: Path, data: bytes, *, create: bool = False, metadata: os.stat_result | None = None) -> None:
    """Publish complete bytes without widening access or breaking file symlinks."""
    if path.is_symlink():
        raise TicketError(f"refusing to replace symlinked ticket file: {path}")
    if not create and path.exists():
        metadata = writable_metadata(path)
    tmp = path.with_name(f".tk-{os.urandom(8).hex()}")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600 if metadata else 0o666)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            f.flush()
            if metadata:
                if os.name == "posix":
                    info = os.fstat(fd)
                    if (info.st_uid, info.st_gid) != (metadata.st_uid, metadata.st_gid):
                        os.fchown(fd, metadata.st_uid, metadata.st_gid)
                os.chmod(tmp, stat.S_IMODE(metadata.st_mode))
            os.fsync(fd)
        if create:
            os.link(tmp, path)  # Publish without replacing an occupied name.
        else:
            os.replace(tmp, path)
    finally:
        # Cleanup cannot undo a successful publication or replace the original exception.
        with contextlib.suppress(OSError):
            tmp.unlink(missing_ok=True)


def rollback(undo, cause, moved=None, **data):
    """Undo successful publications only. Retain a moved file until its source is restored.

    `data` rides along on the error the failed restore raises."""
    errors = []
    for path, raw in undo.items():
        try:
            if moved and path in moved:
                source, original, metadata = moved[path]
                write_atomic(source, original, create=True, metadata=metadata)
            if raw is None:
                path.unlink(missing_ok=True)
            else:
                write_atomic(path, raw)
        except (OSError, TicketError) as error:
            errors.append(f"{path}: {error}")
    if errors:
        raise TicketError(f"{cause}; rollback incomplete: {errors}", **data) from cause


def encode_like(text: str, old: bytes | None) -> bytes:
    """Text as the file held it: CRLF when most of its old lines ended so, a byte-order mark kept when it had one, LF
    for a new file on every platform. Encoded before the file is opened, so a failure leaves the file as it was."""
    data = text.replace("\r\n", "\n").encode("utf-8")
    crlf = old.count(b"\r\n") if old else 0
    if crlf and crlf > old.count(b"\n") - crlf:
        data = data.replace(b"\n", b"\r\n")
    if old and old.startswith(codecs.BOM_UTF8):
        data = codecs.BOM_UTF8 + data
    return data


def cmd_mark(args) -> dict:
    """Write status, assignee, baseline_revision, and blocked fields to the ticket's result/plan; never to its leaf file."""
    folder = Path(args.dir)
    store = connection["store"]
    if store != "repo" and (not args.receipt_only or args.assignee is not None or args.status in ("done", "dropped")):
        raise StoreRefusal(
            f"store is {store}: use the store's write verb for board changes, --receipt-only for build progress"
        )
    t, tree = locate(args, folder, args.ref)
    path = plan_path(t, tree)
    extra = {"blocked_at": "", "blocked_reason": ""}
    if args.blocked is not None:
        extra.update(blocked_at=quoted(date.today().isoformat()), blocked_reason=quoted(args.blocked))
    if store != "repo":
        extra["build_id"] = quoted(t.get("build_id") or uuid4().hex) if args.status == "built" else ""
    baseline = getattr(args, "baseline", None)
    created = not t.get("plan")
    if created:
        assignee = args.assignee
        if assignee is None and store == "repo":
            assignee = t["assignee"]
        fields = {
            "title": quoted(t["title"]),
            "ticket": t["id"] if t["id"] is not None else quoted(t["file"][:-3]),
            "status": args.status,
            "baseline_revision": quoted(baseline) if baseline else "",
            "assignee": quoted(assignee) if assignee else "",
            **extra,
        }
        text = frontmatter.dump({k: v for k, v in fields.items() if v != ""})
        data = text.encode("utf-8")  # before the file is opened, so a failure leaves no empty plan
        try:
            write_atomic(path, data, create=True)
        except FileExistsError:
            raise TicketError(f"{path.name} exists already and is not the plan for {ref_name(t, tree)}") from None
    else:
        values = {"status": args.status, **extra}
        if args.assignee is not None:
            values["assignee"] = quoted(args.assignee)
        if baseline:
            _, existing_fm = t["plan_document"]
            if not str(existing_fm.get("baseline_revision", "") or "").strip():
                values["baseline_revision"] = quoted(baseline)
        text = edit_frontmatter(path, values)
    fm = parse_frontmatter(text, path.name)
    out = {
        "plan": str(path),
        "created": created,
        **{k: fm.get(k, "") for k in PLAN_FIELDS},
    }
    if fm.get("baseline_revision"):
        out["baseline_revision"] = fm["baseline_revision"]
    return out


MIRROR_KEYS = ("ref", "tracker_id", "remote", "tracker_status", "assignee", "after")


def _mirror_values(item: dict, where: str) -> dict:
    """The frontmatter lines one mirrored ticket sets, each validated."""
    values = {}
    for key in ("tracker_id", "remote", "assignee"):
        if key in item:
            value = item[key]
            if key == "tracker_id" and isinstance(value, int) and not isinstance(value, bool):
                value = str(value)  # a tracker that numbers its items returns a number
            if not isinstance(value, str):
                raise TicketError(f"{where}: {key} must be a string")
            values[key] = quoted(value) if value else ""
    if "tracker_status" in item:
        values["tracker_status"] = _one_of(item["tracker_status"], STATES, where, "tracker_status")
    if "after" in item:
        if not isinstance(item["after"], list):
            raise TicketError(f"{where}: after must be a list")
        parts = []
        for b in item["after"]:
            if isinstance(b, bool) or not isinstance(b, (int, str)) or (isinstance(b, str) and ("," in b or not b)):
                raise TicketError(f"{where}: after takes ids and names without commas, not {b!r}")
            # A number stays bare, a sibling's id; a string is quoted, so a tracker id of digits stays one.
            parts.append(b if isinstance(b, int) else quoted(b))
        values["after"] = parts
    return values


def by_tracker_id(tree: dict, tracker_id: str) -> dict:
    """The one ticket that already carries a tracker id; nothing else about it is matched."""
    hit = tree["tracked"].get(tracker_id.lower())
    if not hit:
        raise NoMatch(f"no ticket carries tracker_id {tracker_id!r}")
    return hit


def container_named(tree: dict, name: str, by_ref: bool) -> dict | None:
    """The container whose tracker id, or with a `ref` whose folder, is `name`: its folder and its file's status."""
    low = name.lower()
    folders = tree["folders"].copy()
    if initiative := tree["initiative"]:
        folders[initiative.name] = initiative
    for folder in folders.values():
        if folder.name in tree["containers"]:
            _, fm = tree["containers"][folder.name]["document"]
        else:
            path = folder / f"{folder.name}.md"
            if not path.is_file():
                continue
            fm = parse_frontmatter(read_text(path), f"{folder.name}/{path.name}")
        tracker_id = str(fm.get("tracker_id", "") or "")
        if fm.get("type") in CONTAINER_TYPES and (
            (tracker_id and tracker_id.lower() == low) or (by_ref and folder.name.lower() == low)
        ):
            return {"folder": folder.name, "status": str(fm.get("status", "") or "")}
    return None


def published_tickets(tree: dict):
    """In-scope published files, with prerequisites resolved across the whole initiative."""
    containers = tree["containers"].copy()
    if root := tree["root"]:
        containers.setdefault(root["slug"], root)
    ids = {slug: c["tracker_id"] for slug, c in containers.items()}
    ids.update({t["key"]: t["tracker_id"] for t in tree["tickets"]})
    files = [
        (c, tree["folders"][slug] / f"{slug}.md")
        for slug, c in containers.items()
        if c["tracker_id"] and tree["scope"] in (None, slug)
    ]
    files.extend((t, tickets_dir(tree["folders"][t["epic"]]) / t["file"]) for t in in_scope(tree) if t["tracker_id"])
    parents = {tree["folders"][slug]: c for slug, c in containers.items()}

    @cache
    def parent_info(path):
        if path is None:
            return "", None
        if container := parents.get(path.parent):
            text, fm = container["document"]
        else:
            text = read_text(path)
            fm = parse_frontmatter(text, path.name)
        tracker_id = str(fm.get("tracker_id") or "") or parent_info(parent_file(path))[0]
        return tracker_id, tracker_spec(text)

    for row, path in files:
        parent_id, spec = parent_info(parent_file(path))
        after = [ids[k] for k in row.get("after", [])]
        if blockers := row.get("raw_after"):  # The initiative's siblings are outside the loaded epic graph.
            siblings = {
                d.name: str(_safe_frontmatter(d / f"{d.name}.md").get("tracker_id") or "")
                for d in path.parent.parent.glob("initiative-*")
                if d.name in blockers
            }
            after = [siblings.get(str(slug), "") for slug in blockers]
        try:
            fields = tracker_body(path, row["document"], spec)
            del fields["file"]
        except TicketError as error:
            tree["problems"].append(str(error))
            fields = {"title": tracker_text(*row["document"])[0], "body": None}
        fields.update(
            parent=parent_id,
            after=after,
            tracker_status=row.get("tracker_status") or row.get("state") or row["status"] or "backlog",
            assignee=row["assignee"],
        )
        yield row, fields


def cmd_reconcile(args) -> dict:
    """Compare a scoped listing without contacting the tracker or changing the tree."""
    folder = Path(args.dir)
    tree = load_tree(folder, header=read_header(folder))
    listing = args.input_data
    if not isinstance(listing, dict) or not isinstance(listing.get("items"), list):
        raise TicketError("reconcile expects a JSON object with an items array")
    complete = listing.get("complete", False)
    if not isinstance(complete, bool):
        raise TicketError("complete must be true or false")
    remote, duplicates = {}, set()
    for n, item in enumerate(listing["items"], 1):
        tid = item.get("tracker_id") if isinstance(item, dict) else None
        if isinstance(tid, bool) or not isinstance(tid, (str, int)) or not str(tid).strip():
            raise TicketError(f"item {n}: expected a tracker_id")
        key = str(tid).lower()
        if key in remote:
            duplicates.add(key)
        remote[key] = item

    missing, changed, unknown, unchecked, seen = [], {}, {}, {}, set()
    for row, expected in published_tickets(tree):
        tid = row["tracker_id"]
        key = tid.lower()
        if key in seen:
            raise TicketError(f"tracker_id {tid!r} is on more than one ticket")
        seen.add(key)
        if key in duplicates:
            continue
        if key not in remote and complete:
            missing.append(tid)
            continue
        item = remote.get(key, {})
        if claims := expected.pop("unchecked_covers", None):
            unchecked[tid] = claims
        for field, want in expected.items():
            got = item.get(field)
            if want is None or got is None or (field == "after" and "" in want):
                unknown.setdefault(tid, []).append(field)
                continue
            if field == "after":
                if not isinstance(got, list):
                    raise TicketError(f"{tid}: after must be a list of tracker IDs")
                got, want = {str(i).lower() for i in got}, {i.lower() for i in want}
            elif field == "parent":
                got, want = str(got).lower(), want.lower()
            elif field == "body" and isinstance(got, str):
                got, want = got.replace("\r\n", "\n").rstrip("\n"), want.rstrip("\n")
            if got != want:
                changed.setdefault(tid, []).append(field)
    report = {
        "missing": missing,
        "extra": [remote[k]["tracker_id"] for k in sorted(remote.keys() - seen - duplicates)],
        "duplicates": [remote[k]["tracker_id"] for k in sorted(duplicates)],
        "changed": changed,
        "unknown": unknown,
        "unchecked_covers": unchecked,
        "problems": tree["problems"],
    }
    return {"folder": folder.name, "complete": complete, "clean": complete and not any(report.values()), **report}


def cmd_mirror(args) -> dict:
    """Write tracker fields to leaf files, never the build's status."""
    folder = Path(args.dir)
    items = args.input_data
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise TicketError("mirror reads a JSON array of objects on stdin")
    folders, trees = [folder], [load_tree(folder)]
    backlog_error = None
    recovered = []
    if getattr(args, "backlog", None):
        try:
            trees.append(load_tree(args.backlog))
            folders.append(args.backlog)
        except (TicketError, OSError, ValueError) as e:  # a backlog that cannot be read holds no match
            backlog_error = str(e)
            try:  # an invalid leaf stops the strict load; the rest of the backlog still matches
                tree = load_tree(args.backlog, strict=False)
                trees.append(tree)
                recovered.append(args.backlog)
                extra = [p for p in tree["problems"] if p not in backlog_error]
                if extra:
                    backlog_error = "; ".join([backlog_error, *extra])
            except (TicketError, OSError, ValueError):
                pass
    work, unmatched, containers, seen = [], [], [], set()
    try:
        for n, item in enumerate(items, 1):
            name = item.get("ref", item.get("tracker_id"))
            where = f"item {n} ({name!r})"
            unknown = [k for k in item if k not in MIRROR_KEYS]
            if unknown:
                hint = "; status is the build's and is never mirrored" if "status" in unknown else ""
                raise TicketError(f"{where}: unknown key {unknown[0]!r}{hint}")
            if isinstance(name, bool) or not isinstance(name, (int, str)) or name == "":
                raise TicketError(f"item {n}: give a ref, or the tracker_id of a ticket that already carries it")
            values = _mirror_values(item, where)
            miss = container = None
            for tree in trees:
                try:
                    if "ref" in item and tree is not trees[0] and str(name).strip().isdigit():
                        raise NoMatch(f"a bare number does not name a backlog ticket: {name!r}")
                    # A tracker id alone never falls back to an entry id or a title that happens to match it.
                    t = resolve_ticket(tree, str(name)) if "ref" in item else by_tracker_id(tree, str(name))
                except NoMatch as e:
                    miss = miss or e
                    container = container or container_named(tree, str(name), "ref" in item)
                    continue
                break
            else:
                if container:
                    # A container's file is Sofia's to edit; the row shows what the tracker says against it.
                    containers.append({"ref": name, **container, "tracker_status": item.get("tracker_status", "")})
                else:
                    unmatched.append({"ref": name, "error": str(miss)})
                continue
            if t.get("invalid_leaf"):
                unmatched.append({"ref": name, "error": t["invalid_leaf"]})
                continue
            if id(t) in seen:
                raise TicketError(f"{where}: {ref_name(t, tree)} is named twice")
            seen.add(id(t))
            if "ref" not in item:
                values.pop("tracker_id")  # This is the lookup key, not a new binding.
            # The caller confirms review. Bind it to the local build without changing the receipt.
            if values.get("tracker_status") == "review" and t.get("build_id"):
                values["reviewed_build"] = quoted(t["build_id"])
            work.append((t, tree, values))
    except TicketError as e:
        if backlog_error is not None:
            raise TicketError(str(e), **e.data, backlog_error=backlog_error) from e
        raise
    undo, mirrored = {}, []
    try:
        for t, tree, values in work:
            pulled = not t["file"]
            if pulled:
                path = write_leaf(t, tree, args.project_root)
                undo[path] = None
            else:
                path = tickets_dir(tree["folders"][t["epic"]]) / t["file"]
            edit_frontmatter(path, values, undo=undo)
            ref_out = row_ref(t, tree) if tree is trees[0] else path.name
            mirrored.append({"ref": ref_out, "file": path.name, "pulled": pulled, "set": sorted(values)})
        if undo:
            for f in folders:
                load_tree(f)
            for f in recovered:
                load_tree(f, strict=False)
    except (TicketError, OSError, ValueError) as e:
        # The discovery procedure needs `unmatched` even when a known ticket's `after` named one of them.
        detail = {"unmatched": unmatched} if unmatched else {}
        if backlog_error is not None:
            detail["backlog_error"] = backlog_error
        rollback(undo, e, **detail)
        raise TicketError(f"nothing was mirrored: {e}", **detail) from e
    result = {
        "folder": folder.name,
        "store": connection["store"],
        "mirrored": mirrored,
        "containers": containers,
        "unmatched": unmatched,
    }
    if backlog_error is not None:
        result["backlog_error"] = backlog_error
    return result


TABLE_RE = re.compile(r"^[ \t]*\[\[(entry|epic)\]\][ \t]*(?:#.*)?$", re.M)
ID_LINE_RE = re.compile(r"^([ \t]*id[ \t]*=[ \t]*)(\S+)(.*)$", re.M)
AFTER_LINE_RE = re.compile(r"^([ \t]*after[ \t]*=[ \t]*)\[(.*?)\](.*)$", re.M)
NEXT_ID_LINE_RE = re.compile(r"^[ \t]*next_id[ \t]*=.*$", re.M)


def split_tables(text: str) -> tuple[str, list[str]]:
    """A breakdown's text as the lines before its first table and one string per `[[entry]]` or `[[epic]]`."""
    starts = [m.start() for m in TABLE_RE.finditer(text)]
    if not starts:
        return text, []
    return text[: starts[0]], [text[a:b] for a, b in zip(starts, [*starts[1:], len(text)], strict=True)]


def parse_table(block: str) -> tuple[str, dict]:
    data = tomllib.loads(block)
    kind = "entry" if "entry" in data else "epic"
    row = data[kind][0]
    row["id"] = _id(row.get("id"))
    return kind, row


def toml_value(value) -> str:
    """JSON literals for the strings, numbers, booleans and arrays allowed in an entry."""
    return json.dumps(value, ensure_ascii=False)


def fm_list(values: list) -> list:
    """A list as a leaf's frontmatter reads it back: numbers bare, strings quoted."""
    return [v if isinstance(v, int) else quoted(v) for v in values]


def set_after_line(block: str, current: list, new: list, where: str) -> str:
    m = AFTER_LINE_RE.search(block)
    try:
        if not m or tomllib.loads(f"after = [{m.group(2)}]")["after"] != current:
            raise ValueError
    except ValueError:
        raise TicketError(f"{where}: `after` must sit on one line to be rewritten") from None
    return block[: m.start()] + m.group(1) + toml_value(new) + m.group(3) + block[m.end() :]


NOTES_LINE_RE = re.compile(r"^[ \t]*notes[ \t]*=.*$", re.M)
NOTES_HEADING_RE = re.compile(r"^## Notes[ \t]*$", re.M)
HEADING_RE = re.compile(r"^#{1,2} ", re.M)


def cmd_note(args) -> dict:
    """Append a note to a ticket no build has started: its entry's `notes`, or its leaf file's `## Notes`."""
    folder = Path(args.dir)
    store = connection["store"]
    if store != "repo":
        raise StoreRefusal(f"store is {store}: add the note through the store, not this script")
    note = args.text.strip()
    if not note or "\n" in note or "\r" in note:
        raise TicketError("a note is one line of text")
    note.encode("utf-8")  # an undecodable argument stops here, before any file is opened
    t, tree = locate(args, folder, args.ref)
    if t["status"] or t.get("plan"):
        raise TicketError(f"{ref_name(t, tree)} has a plan or a status: its build has already read the ticket")
    home = tickets_dir(tree["folders"][t["epic"]])
    if t["file"]:
        path = home / t["file"]
        body = read_text(path)
        m = NOTES_HEADING_RE.search(body)
        if m:
            nxt = HEADING_RE.search(body, m.end())
            end = nxt.start() if nxt else len(body)
            section = body[:end].rstrip("\n")
            sep = "\n" if section[m.end() :].strip() else "\n\n"
            body = f"{section}{sep}- {note}\n" + (f"\n{body[end:]}" if nxt else "")
        else:
            body = body.rstrip("\n") + f"\n\n## Notes\n\n- {note}\n"
        write_atomic(path, encode_like(body, path.read_bytes()))
        return {"ticket": ref_name(t, tree), "file": str(path), "note": note}
    path = home / BREAKDOWN
    where = f"{shown(home)}/{BREAKDOWN}"
    head, tables = split_tables(read_text(path))
    parsed = [parse_table(b) for b in tables]
    i, row = next((i, row) for i, (kind, row) in enumerate(parsed) if kind == "entry" and row["id"] == t["id"])
    block, notes = tables[i], [*row.get("notes", []), note]
    m = NOTES_LINE_RE.search(block)
    if m:
        # The whole line is replaced, once it is shown to hold the whole list.
        try:
            whole = tomllib.loads(m.group(0).strip()).get("notes") == row.get("notes")
        except tomllib.TOMLDecodeError:
            whole = False
        if not whole:
            raise TicketError(f"{where}: entry {t['id']}'s `notes` must sit on one line to be added to")
        new = block[: m.start()] + f"notes = {toml_value(notes)}" + block[m.end() :]
    else:
        body = block.rstrip("\n")
        new = f"{body}\nnotes = {toml_value(notes)}\n{block[len(body) + 1 :]}"
    try:
        ok = parse_table(new)[1] == {**row, "notes": notes}
    except tomllib.TOMLDecodeError:
        ok = False
    if not ok:
        raise TicketError(f"{where}: entry {t['id']}'s `notes` must sit on one line to be added to")
    tables[i] = new
    write_atomic(path, encode_like(head + "".join(tables), path.read_bytes()))
    return {"ticket": ref_name(t, tree), "file": str(path), "note": note}


def entry_block(n: int, item, where: str) -> str:
    """An `[[entry]]` table for `tickets.toml` from a JSON object, its keys in the template's order."""
    if not isinstance(item, dict):
        raise TicketError(f"{where}: stdin must be one JSON object")
    unknown = sorted(set(item) - set(ENTRY_KEYS))
    if unknown:
        raise TicketError(f"{where}: unknown keys {', '.join(unknown)}; the id is assigned, never given")
    _one_of(item.get("type", ""), LEAF_TYPES, where, "type")
    if not item.get("type") or not isinstance(item.get("title"), str) or not item["title"].strip():
        raise TicketError(f"{where}: an entry needs a `type` and a `title`")
    _one_of(item.get("risk", ""), ("low", "medium", "high"), where, "risk")
    lines = ["[[entry]]", f"id = {n}"]
    for key in ENTRY_KEYS:
        if key not in item:
            continue
        v = item[key]
        if key in ENTRY_TEXT or key == "type":
            ok = isinstance(v, str)
        elif key in ENTRY_LISTS:
            ok = isinstance(v, list) and all(isinstance(x, str) for x in v)
        elif key == "after":
            ok = isinstance(v, list) and all(
                isinstance(x, str) or (isinstance(x, int) and not isinstance(x, bool)) for x in v
            )
        elif key in ENTRY_FLAGS:
            ok = isinstance(v, bool)
        else:  # estimate
            ok = isinstance(v, (int, float, str)) and not isinstance(v, bool)
        if not ok:
            raise TicketError(f"{where}: `{key}` has the wrong type")
        lines.append(f"{key} = {toml_value(v)}")
    block = "\n".join(lines) + "\n"
    try:
        same = tomllib.loads(block)["entry"][0] == {"id": n, **item}
    except tomllib.TOMLDecodeError:
        same = False
    if not same:
        raise TicketError(f"{where}: the values cannot be written to TOML as given")
    return block


def cmd_add(args) -> dict:
    """Append an entry to a folder's `tickets.toml` from a JSON object on stdin."""
    folder = Path(args.dir)
    tree = load_tree(folder)
    if tree["scope"] is None:
        raise TicketError(f"{folder.name} holds epics, not entries")
    where = f"{shown(folder)}/{BREAKDOWN}"
    item = args.input_data
    n = next_id(tree, folder.name)
    block = entry_block(n, item, where)
    path = tickets_dir(folder) / BREAKDOWN
    old = path.read_bytes() if path.is_file() else None
    text = read_text(path) if old is not None else ""
    # Encoded before the file is opened, so text that cannot be written leaves the file as it was.
    data = encode_like((text.rstrip("\n") + "\n\n" if text.strip() else "") + block, old)
    made = not path.parent.is_dir()  # an epic with no breakdown yet has no tickets/ folder
    path.parent.mkdir(exist_ok=True)
    write_atomic(path, data, create=old is None)
    try:
        load_tree(folder)
    except (TicketError, ValueError, OSError) as e:
        rollback({path: old}, e)
        if made:
            path.parent.rmdir()
        raise TicketError(f"nothing was added: {e}") from e
    epic_id = tree["epic_ids"].get(folder.name)
    return {
        "folder": folder.name,
        "id": n,
        "ref": f"{epic_id}.{n}" if epic_id is not None else str(n),
        "entry": tomllib.loads(block)["entry"][0],
    }


def cmd_move(args) -> dict:
    """Move an entry, with its leaf file and plan, to another folder, rewriting ids and every `after` that names it."""
    src, dest = Path(args.src), Path(args.to)
    root = args.project_root
    tree = load_tree(src)
    t = resolve_ticket(tree, args.ref)
    old = tree["folders"][t["epic"]]
    if old.resolve() == dest.resolve():
        raise TicketError(f"{ref_name(t, tree)} is already in {dest.name}")
    toml_old = tickets_dir(old) / BREAKDOWN
    head, tables = split_tables(read_text(toml_old)) if toml_old.is_file() else ("", [])
    parsed = [parse_table(b) for b in tables]
    moved = next((i for i, (kind, row) in enumerate(parsed) if kind == "entry" and row["id"] == t["id"]), None)
    if moved is None:
        raise TicketError(f"{ref_name(t, tree)} has no entry in {shown(old)}/{BREAKDOWN}; move moves entries")
    dest_tree = load_tree(dest)
    if dest_tree["scope"] is None:
        raise TicketError(f"{dest.name} holds epics, not entries")
    new_id = next_id(dest_tree, dest.name)
    floor = next_id(tree, old.name)
    same = tree["initiative"] is not None and dest.resolve().parent == tickets_dir(tree["initiative"]).resolve()
    old_epic_id = tree["epic_ids"].get(old.name) if same else None
    dest_epic_id = tree["epic_ids"].get(dest.name) if same else None
    slugs = {i: s for s, i in tree["epic_ids"].items()}
    mates = [o for o in tree["tickets"] if o["epic"] == old.name]

    def is_sibling(e, o) -> bool:
        if isinstance(e, int) and not isinstance(e, bool):
            return o["id"] == e
        return isinstance(e, str) and (
            (isinstance(o["id"], str) and o["id"] == e) or bool(o["file"] and e in (o["file"], o["file"][:-3]))
        )

    def names_moved(e, folder: Path) -> bool:
        if folder.resolve() == old.resolve() and is_sibling(e, t):
            return True
        if all(f.resolve() != folder.resolve() for f in tree["folders"].values()):
            return False  # another initiative numbers its epics its own way
        m = CROSS_RE.match(e) if isinstance(e, str) else None
        return bool(m and slugs.get(_id(m.group(1))) == old.name and _id(m.group(2)) == t["id"])

    def new_ref(folder: Path, where: str):
        if folder.resolve() == dest.resolve():
            return new_id
        if dest_epic_id is None:
            raise TicketError(
                f"{where}: names the moved entry, but {dest.name} has no id in the initiative's {BREAKDOWN} to name it by"
            )
        return f"{dest_epic_id}.{new_id}"

    def own_ref(e, where: str):
        mate = next((o for o in mates if o is not t and is_sibling(e, o)), None)
        if mate is not None:
            if old_epic_id is None or mate["id"] is None:
                raise TicketError(f"{where}: after {e!r} names a ticket in {old.name} that {dest.name} cannot name")
            return f"{old_epic_id}.{mate['id']}"
        m = CROSS_RE.match(e) if isinstance(e, str) else None
        if m and same and slugs.get(_id(m.group(1))) == dest.name:
            return _id(m.group(2))
        return e

    # Every change is computed first; files are written only when all of them are known.
    toml_writes: dict[Path, str] = {}
    fm_writes: list[tuple[Path, dict]] = []
    rewritten = []
    folders = list(tree["folders"].values())
    if all(f.resolve() != dest.resolve() for f in folders):
        folders.append(dest)
    for folder in folders:
        is_old = folder.resolve() == old.resolve()
        home, at = tickets_dir(folder), shown(folder)
        path = home / BREAKDOWN
        if path.is_file():
            f_head, f_tables = (head, list(tables)) if is_old else split_tables(read_text(path))
            changed = False
            for i, block in enumerate(f_tables):
                kind, row = parse_table(block)
                if kind != "entry" or (is_old and i == moved):
                    continue
                where = f"{at}/{BREAKDOWN} entry {row['id']}"
                after = _list(row.get("after"), where)
                new = [new_ref(folder, where) if names_moved(e, folder) else e for e in after]
                if new != after:
                    f_tables[i] = set_after_line(block, after, new, where)
                    rewritten.append({"where": where, "after": new})
                    changed = True
            if is_old:
                f_tables.pop(moved)
                if NEXT_ID_LINE_RE.search(f_head):
                    f_head = NEXT_ID_LINE_RE.sub(f"next_id = {floor}", f_head, count=1)
                else:
                    f_head = f_head.rstrip("\n") + ("\n\n" if f_head.strip() else "") + f"next_id = {floor}\n\n"
                changed = True
            if changed:
                toml_writes[path] = f_head + "".join(f_tables)
        own = folder / f"{folder.name}.md"  # an epic file's own `after` can name the entry too
        for path in sorted({*home.glob("*.md"), *([own] if own.is_file() else [])}):
            if is_old and path.parent == home and path.name == t["file"]:
                continue
            where = f"{at}/{path.name}" if path != own else f"{folder.name}/{own.name}"
            fm = parse_frontmatter(read_text(path), where)
            if fm.get("type") not in LEAF_TYPES and not (fm.get("type") in CONTAINER_TYPES and path == own):
                continue
            after = _list(fm.get("after"), where)
            new = [new_ref(folder, where) if names_moved(e, folder) else e for e in after]
            if new != after:
                fm_writes.append((path, {"after": fm_list(new)}))
                rewritten.append({"where": where, "after": new})
    block = tables[moved]
    old_home, dest_home = tickets_dir(old), tickets_dir(dest)
    where = f"{shown(dest)}/{BREAKDOWN} entry {new_id}"
    block = ID_LINE_RE.sub(lambda m: f"{m.group(1)}{new_id}{m.group(3)}", block, count=1)
    after = _list(parsed[moved][1].get("after"), where)
    new = [own_ref(e, where) for e in after]
    if new != after:
        block = set_after_line(block, after, new, where)
        rewritten.append({"where": where, "after": new})
    toml_dest = dest_home / BREAKDOWN
    if toml_dest in toml_writes:
        existing = toml_writes[toml_dest]
    else:
        existing = read_text(toml_dest) if toml_dest.is_file() else ""
    toml_writes[toml_dest] = (existing.rstrip("\n") + "\n\n" if existing.strip() else "") + block.strip("\n") + "\n"
    moves = []
    for name, values in (
        (t["file"], {"id": new_id, "parent": dest.name}),
        (t.get("plan"), {"ticket": new_id}),
    ):
        if not name:
            continue
        if (old_home / name).is_symlink():
            raise TicketError(f"refusing to move symlinked ticket file: {old_home / name}")
        if (dest_home / name).exists():
            raise TicketError(f"{shown(dest)}/{name} exists already")
        if name == t["file"]:
            fm = parse_frontmatter(read_text(old_home / name), f"{shown(old)}/{name}")
            after = _list(fm.get("after"), f"{shown(old)}/{name}")
            new = [own_ref(e, f"{shown(old)}/{name}") for e in after]
            if new != after:
                values["after"] = fm_list(new)
                rewritten.append({"where": f"{shown(dest)}/{name}", "after": new})
        moves.append((old_home / name, dest_home / name, values))

    undo, moved_files = {}, {}
    made = None if dest_home.is_dir() else dest_home
    try:
        if made is not None:
            made.mkdir()
        for path, text in toml_writes.items():
            original = path.read_bytes() if path.is_file() else None
            write_atomic(path, encode_like(text, original), create=original is None)
            undo[path] = original
        for path, values in fm_writes:
            edit_frontmatter(path, values, undo=undo)
        for source, target, values in moves:
            raw = source.read_bytes()
            original = raw
            if source.name == t["file"]:
                raw = re.sub(
                    rb"(?m)^- parent \xe2\x80\x94 [^\r\n]*",
                    lambda _: f"- parent — {parent_reference(dest, root)}".encode(),
                    raw,
                    count=1,
                )
            metadata = writable_metadata(source)
            write_atomic(target, raw, create=True, metadata=metadata)
            undo[target] = None
            edit_frontmatter(target, values)
            source.unlink()
            moved_files[target] = source, original, metadata
        for folder in (dest, old):
            load_tree(folder)
    except (TicketError, OSError, ValueError) as e:
        rollback(undo, e, moved_files)
        if made is not None and made.is_dir() and not any(made.iterdir()):
            made.rmdir()
        raise TicketError(f"nothing was moved: {e}") from e
    return {
        "from": old.name,
        "to": dest.name,
        "old_id": t["id"],
        "id": new_id,
        "ref": f"{dest_epic_id}.{new_id}" if dest_epic_id is not None else str(new_id),
        "file": t["file"],
        "plan": t.get("plan"),
        "next_id": {old.name: floor},
        "rewritten": rewritten,
    }


REF_HELP = """<ref> is `<epic id>.<entry id>`, an entry id inside an epic folder (one with a letter, from any
folder), a tracker id, a file name, or an unbroken phrase from the title that matches one ticket."""

DIR_HELP = """<dir> is a program folder, an initiative folder, an epic folder, or a backlog folder: a path,
or a folder's name under the store, the active container, or its `tickets/` folder. A `tickets/` folder
is read as the folder that holds it. Left out, it is the active container (`core.active_initiative`),
or the sole top-level container under the store when `core.active_initiative` is unset."""

BACKLOG_HELP = (
    "With no <dir>, a ticket the active container does not hold is looked for in the backlog folder, "
    "except by a bare number, which is ambiguous there unless it is the ticket's tracker id."
)

PARENT_HELP = """For a program or parent initiative, use status, next, or trace.
For this command, name one of its child initiatives."""

HELP = {
    "context": """Locate the selected work or one output-relative path, including a file or '.' for the root.
Return the working agreement path and status, direct records and saved Journey locations, nearest first. Read the linked
evidence before acting. Read a document's citations in place. Ticket sources resolve from the project root.
A file alone proves neither completion nor permission to write.
No board scan, tracker connection, selection change or setup. A missing selection never picks a neighbor.""",
    "next": f"""Tickets grouped by what can happen next, in build order.

{DIR_HELP} With no <dir>, `backlog` holds the same view of the backlog folder, each row's `ref`
its file name.

Output: `ready_to_refine` (needs full criteria first), `ready_to_start`, `in_progress`, and `blocked`; a
`blocked` row has `waiting_on`, its unmet prerequisites, `blocked_reason`, or `unknown`, a question to
settle before it starts. A prerequisite is met when it is done or in review; an epic's own gate
(`gated_by`) waits for that epic to be done. `unpinned_after`, `undeclared_after`, `order_conflict`, and
`problems` report a tree that needs fixing. Every row carries `ref`, which find resolves, `state`, and
`risk`; a row has `drift` when the leaf file's `after` or `hitl` differs from the entry's, and `plan_checkpoint` or
`done_checkpoint` when the entry sets it.

On a program or parent initiative: `initiatives`, as status gives them, `order_conflict`, and `ready`,
the initiatives waiting on none and not done or dropped.""",
    "status": f"""Every ticket in build order, plus template-agnostic container metadata.

{DIR_HELP} With no <dir>, `backlog` holds the same view of the backlog folder, each row's `ref`
its file name and `ready_entries` rewritten to file names.

Output: `tickets` (each with `status`, `tracker_status`, `state`, `blocks`, and `drift` when the leaf file's
`after` or `hitl` differs from the entry's, with both values), `counts` by state, `next_id` (the id a new
ticket in the folder takes: one past the highest number used, or `next_id` at the top of the folder's
`tickets.toml` when that is higher; on an initiative, in each `epics` row), `longest_remaining_chain`, and
on an initiative `epics`: one row per epic its `tickets.toml` lists, in build order, then any epic folder
it does not list, each with its declared `after`, and `refined`, false only when the epic file says
`refined: false`. A listed epic with no folder yet has `folder` null and no `status`, `refined`,
`gated_by`, `blocks`, or `next_id`.

Metadata on every `status` response: `container_type` (`"program"`, `"initiative"`, `"epic"`, or null on
`backlog/`), `unrefined_epics` and `ready_entries`. A ticket's `unknown` blocks pickup until resolved.

On a program or parent initiative: `initiatives`, one row per listed child initiative in build order then
any unlisted `tickets/initiative-*` folder, each with `id`, `slug`, `title`, `after` (as `[{{initiative,
needs}}]`), `folder` (null until found in `tickets/` or beside a legacy parent), and `waiting_on`, the
initiatives it is after whose file is not `status: done`; a row with a folder also has that file's `status`
and `counts`, its tickets by state. `order_conflict` lists an initiative after one later in build order.
`counts` includes all existing children. `unrefined_epics` (`<child>/<epic>`) and `ready_entries`
(`<child>/<ref>`) roll up open children. Children with `waiting_on` contribute no ready entries.""",
    "trace": f"""Trace requirements, covers drift, OKRs, context files, and result or plan coverage.

{DIR_HELP} With no <dir>, `backlog` holds the same trace view of the backlog folder.
A completed result without a body is flagged as `empty_result` in `plan_coverage`.
Unlinked results and invalid plan statuses appear in `problems` and prevent a clean trace.
A clean trace checks ID references. Inspect the result for test outcomes.
`unchecked_spec` means no declarations were recognized. Verify the actual contract and
`unchecked_context` links separately. Either makes the trace incomplete (`clean: false`).

Output: `declared_ids`, `parked_ids`, `uncovered_ids`, `dangling_covers`, `covers_drift`,
`declared_okrs`, `unmapped_okrs`, `okr_coverage`, `declared_invariants`, `missing_context`,
`plan_coverage`, child `epics` / `initiatives` rollups when applicable, and `clean`.""",
    "find": f"""The one ticket a reference names.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}
{REF_HELP}

Output: the ticket's row, `store`, any `problems` including unlinked results; its entry's
`description`, `verify`, `references`, and `notes`, all empty once
the entry is pulled, when `story_file` holds them; `okrs`, `invariants`, and `context` (from the entry,
overridden by the story file when pulled); `unknown`; its `folder`; and the absolute paths
`epic_file` (the file of the container it is under, null in a backlog folder), `story_file` (null until
the entry is pulled), and `plan` (where its plan is or goes; it may not exist yet).""",
    "body": f"""The title and body Publish sends to a tracker for a ticket, and Sync compares with.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}
{REF_HELP}
A path to a ticket file, a container's own file included, is read as it is; with <dir>, a bare file name
names a ticket in it.

The preview removes frontmatter, the title and the Description heading. References quote each
covered declaration from Requirements or Capabilities. An absent ID there is an error (`missing`).
With no recognized declarations, References cite IDs alone. Verify `unchecked_covers` against
the original source before publishing. The file is unchanged.

Output: `file` (absolute path), `title`, `body` and, when needed, `unchecked_covers`.""",
    "pull": f"""Write an entry's leaf file from its entry.

<dir> is the epic folder and <id> the entry's id. The file is `<type>-<slug of the title>.md` in the
epic's `tickets/` folder: `after` and `hitl` always, other fields only when the entry sets them, no status.
{PARENT_HELP}""",
    "mark": f"""Record progress in the local result or legacy plan. Tracker stores require --receipt-only
and keep assignment, done and dropped on the tracker. This command never updates a tracker.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}
{REF_HELP}

A ticket with no plan gets one holding only frontmatter. `--blocked` sets `blocked_at` (today) and
`blocked_reason`; without it both are cleared. On a tracker store, a new build waits for a verified review via `mirror`.""",
    "reconcile": f"""Compare published tickets and containers with a scoped tracker listing. Read only.

{DIR_HELP}
{PARENT_HELP}

--tracker FILE (default: stdin) takes a JSON object with `complete` (true only after all pages and
missing IDs were checked) and `items`. Each item has a `tracker_id`, full `title` and `body`, `parent`
(tracker ID), `after` (blocking tracker IDs), `assignee` and `tracker_status` ({", ".join(STATES)}).
Use "" or [] for known empty values. Omit unreadable fields. Include just the ID for an inaccessible
ticket. Use the same scope as the folder, including closed items. Check backlog separately.

`changed` and `unknown` list fields by ID. Verify `unchecked_covers` against their original sources.
`missing`, `extra` and `duplicates` list IDs. Exit 0 means the
comparison ran. Only `clean: true` means the complete listing matched without problems.""",
    "mirror": f"""Write what a tracker returned into leaf files. Tracker stores only.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}

Send a JSON array on stdin. Identify each ticket by `ref` or its existing `tracker_id`. Supply only
changed fields: `tracker_id`, `remote`, `tracker_status` ({", ".join(STATES)}), `assignee`, or `after`.
An empty string removes a field. The build's `status` stays local.
Send `review` only for a verified review of the current work. Use `in-progress` when work resumes.
If two states share a column, use the team's evidence to distinguish them.

`after` replaces the full list. Use numbers for sibling IDs and strings for tracker IDs or other
references. Omit it if the same tickets are prerequisites.

A bare entry is pulled first. Published containers are reported in `containers` with their local and
tracker statuses. Unknown tickets appear in `unmatched`. Neither is edited. If a change makes the
tree unreadable, the batch rolls back and the error still lists `unmatched`.""",
    "note": f"""Add a one-line note to a ticket no build has started. Repo store only.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}
{REF_HELP}

The note goes last in the entry's `notes` in `tickets.toml`, or, once the entry is pulled, last under the
leaf file's `## Notes`, which is added when missing. A ticket with a status is refused: its build has
already read the ticket.

Output: `ticket`, `file` (the file written), and `note`.""",
    "add": f"""Append an entry to a folder's `tickets.toml`.

<dir> is an epic folder, a backlog folder, or an initiative folder with no epics: a path, or a folder's
name as for the other commands. Stdin is one JSON object with the entry's keys, as the skill's
`assets/tickets-template.toml` describes them: `type` ({", ".join(LEAF_TYPES)}) and `title` are required;
`description`, `verify`, `unknown`, and `risk` (low, medium, high) are strings.
{", ".join(ENTRY_LISTS)} take lists of strings. `after` a list whose numbers are sibling ids and whose strings are any
other prerequisite form; `hitl`, `refine`, `plan_checkpoint`, and `done_checkpoint` booleans; `estimate`
a number or a string. Any other key, `id` included, is refused.

The entry takes the folder's next id (as status reports `next_id`) and goes last, its keys in the
template's order. An `after` naming nothing, or one that makes a cycle, writes nothing.

Output: `folder`, `id`, `ref` (as find on the initiative resolves it), and `entry`, the table written.""",
    "move": f"""Move an entry to another folder, with its leaf file and plan.

<ref> names an entry in <from>. A short <to> folder name uses the source project or --project-root.
Use an explicit path to move to a different project.
{PARENT_HELP}
{REF_HELP}

The entry takes <to>'s `next_id` as its id and goes last in <to>'s `tickets.toml`; reorder it by hand when
build order needs it. <from> keeps `next_id` atop its `tickets.toml` so the old id never returns. The leaf
file and plan move with it, the file's `id` and `parent` and the plan's `ticket` set. Every `after` naming
the entry is rewritten (a former sibling now says `<epic id>.<id>`) and its own `after` follows; `covers`
is untouched. When any of it fails, nothing is written.

Output: `from`, `to`, `old_id`, `id`, `ref` (as find on the initiative resolves it), `file`, `plan`,
`next_id` (what <from> now keeps), and `rewritten`, one `where` and `after` per line rewritten.""",
}


def main() -> int:
    raw = argparse.RawDescriptionHelpFormatter
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=raw)
    parser.add_argument(
        "--project-root",
        help="project holding _bmad/; defaults to the invoking project for its output folder, else the ticket's project",
    )
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="resolve only the current repository's own _bmad/ without inheriting an outer workspace root",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    def command(name, handler, summary):
        p = sub.add_parser(name, help=summary, description=HELP[name], formatter_class=raw)
        p.set_defaults(func=handler)
        if name == "context":
            p.add_argument("path", nargs="?", help="output-relative file or folder for this lookup only")
        elif name in ("pull", "add"):
            p.add_argument("dir")
        elif name != "move":
            p.add_argument("dir", nargs="?", help="default: the active initiative")
        return p

    command("context", cmd_context, "locate one item and its applicable guidance")
    p = command("next", cmd_next, "tickets whose prerequisites are done or in review, by state")
    p.add_argument("--synced", action="store_true", help="tracker status was mirrored just now")
    command("status", cmd_status, "every ticket resolved")
    command("trace", cmd_trace, "requirement, OKR, context, and result coverage")
    command("find", cmd_find, "the one ticket a reference names").add_argument("ref")
    p = command("body", cmd_body, "the title and body published to a tracker")
    p.add_argument("ref", help="a ticket reference, or a path to a ticket file")
    command("pull", cmd_pull, "write an entry's leaf file").add_argument("id")

    p = command("mark", cmd_mark, "record local build progress (tracker stores require --receipt-only)")
    p.add_argument("ref")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--receipt-only", action="store_true", help="record build progress locally on a tracker store")
    p.add_argument("--assignee")
    p.add_argument("--baseline", metavar="SHA", help="set baseline_revision when not already recorded")
    p.add_argument(
        "--blocked", metavar="REASON", help="set blocked_at to today and blocked_reason, else both are cleared"
    )

    p = command("reconcile", cmd_reconcile, "compare published tickets with a tracker listing without writing")
    p.add_argument("--tracker", default="-", metavar="FILE", help="JSON listing (default: - for stdin)")
    command("mirror", cmd_mirror, "write what a tracker returned into leaf files (tracker stores only)")
    p = command("note", cmd_note, "add a note to a ticket no build has started (repo store only)")
    p.add_argument("ref")
    p.add_argument("text")
    command("add", cmd_add, "append an entry to a folder's tickets.toml")
    p = command("move", cmd_move, "move an entry, its leaf file, and its result or plan to another folder")
    p.add_argument("src", metavar="from", help="the folder holding the entry")
    p.add_argument("ref")
    p.add_argument("to", help="the folder it goes to")

    args = parser.parse_args()
    try:
        stores = load_shared(args)
        if args.func == cmd_mirror and connection["store"] == "repo":
            raise StoreRefusal("store is repo: there is no tracker to mirror")
        if args.func == cmd_reconcile and args.tracker != "-":
            args.input_data = json.loads(read_text(Path(args.tracker)))
        elif args.func in (cmd_add, cmd_mirror, cmd_reconcile):
            try:
                args.input_data = json.load(sys.stdin)
            except json.JSONDecodeError as e:
                raise TicketError(f"stdin is not JSON: {e}") from e
        with store_locks(stores):
            result = args.func(args)
        inferred = getattr(args, "active_initiative_source", None)
        if inferred is not None and isinstance(result, dict):
            result["active_initiative_source"] = inferred
        print(json.dumps(result, ensure_ascii=False, default=str))
        return 0
    except StoreRefusal as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        return 2
    except (TicketError, OSError, ValueError) as e:
        print(json.dumps({"error": str(e), **getattr(e, "data", {})}, ensure_ascii=False), file=sys.stderr)
        return 1


if __name__ == "__main__":
    if sys.platform == "win32":
        # Piped output on Windows defaults to a legacy code page, not UTF-8.
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
