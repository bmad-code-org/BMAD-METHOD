#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""tickets — read a ticket tree and answer what is next.

The tree's layout, the plan file, who writes each `status`, and how it becomes a board `state` are in
the repo's `tools/ticket-tree-rules.md`; the keys of an entry, an epic, and an initiative table, and the forms `after`
takes, are in the skill's `assets/tickets-template.toml`. Each command's `--help` says what it reads
and returns.

An initiative, program, or epic folder keeps its own file (`<type>-<slug>.md`) at the top and its
breakdown in its `tickets/` folder: the `tickets.toml`, child container folders (`initiative-*` in a
program, `epic-*` in an initiative), and the leaf files and plans. A backlog folder has no file of its
own and holds its leaf files and plans directly. A tree with a `tickets.toml`, a container folder
(`program-*`, `initiative-*`, `epic-*`), or a leaf file beside the container's own file is in the
earlier layout and is refused; `bmad migrate` moves it. A program (`type: program`) or parent
initiative (`[[initiative]]` in `tickets.toml`) holds child initiatives (`tickets/initiative-*`, or
legacy sibling `../initiative-*` folders); `status` and `next` report them (with `status` rolling up
counts and container metadata), and the other commands want one of the children.

What this script decides itself: a leaf file joins its entry through the `id` in its frontmatter (`6`
and `"6"` are one id); a plan joins through `ticket`, an entry id or a backlog file's stem, and is
never a row. A leaf file's `after` and `hitl` replace the entry's, absent reading as empty; a
difference is `drift` on the row. A prerequisite is met when it is done or in review, a dropped one
still blocks, and an epic file's own `after` waits for that epic to be done. A plan whose `ticket`
names nothing is skipped and one whose `status` is unknown blocks its ticket; both are listed under
`problems`. A moved entry takes the destination's next id and goes last there; the folder it left keeps
that id from coming back, and every `after` naming it is rewritten.

The project root is `--project-root`, else the nearest folder holding `_bmad/` (walking up from the working
directory or, in a linked git worktree, walking up from the main repository root via `commondir`);
frontmatter is read through the vendored sibling `frontmatter.py` (falling back to `_bmad/scripts/frontmatter.py`
of that project, or of the one holding a folder given); `output_folder` and `active_initiative` come from the merged BMad config. A relative
`<dir>` that is not under the working directory is looked up under `{output_folder}`, then the
active initiative and its `tickets/` folder, then the project root. A `tickets/` folder given as
`<dir>` is read as the folder that holds it.

Output is one JSON object on stdout. Exit 0 on success, 1 on a malformed tree, 2 when the store
forbids the operation.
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
from pathlib import Path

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
PLAN_FIELDS = ("status", "assignee", "blocked_at", "blocked_reason")
COMMENT_RE = re.compile(r"<!--.*?-->", re.S)  # a template's example sits in one
FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
FENCE_CLOSE_RE = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})[ \t]*$")
SPEC_SECTIONS = ("Requirements", "Capabilities", "Capabilities Matrix")
DECLARED_ID_RE = re.compile(
    r"^(?=[A-Z0-9.-]*[0-9])(?:[A-Z][A-Z0-9]{0,5}(?:-[A-Z0-9]+)+|R[0-9]+[A-Za-z]?|(?!E2E\b)E[0-9]+[A-Za-z]?)(?:\.[0-9]+)?(?![0-9A-Za-z_-]|\.[0-9A-Za-z])"
)
LEGACY_CONSTRAINT_RE = re.compile(r"^C[0-9]+[A-Za-z]?(?![0-9A-Za-z_-]|\.[0-9A-Za-z])")
DECL_SEP_RE = re.compile(r"^[`*]*[ \t]*(?:[:(—–]|--(?![A-Za-z0-9])|-[ \t])")
# Only explicit requirement IDs can introduce prose without a separator. TLS-1.3 and SHA-256 also match DECLARED_ID_RE.
REQ_TEXT_RE = re.compile(r"^(?:E[0-9]+-)?REQ-[0-9]+(?:\.[0-9]+)?[`*]*[\s：（]")
SUB_ID_RE = re.compile(r"^(.+)\.[0-9]+$")
OKR_RE = re.compile(r"\b(OKR-\d+)\b")
PARKED_RE = re.compile(r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*[ \t]*)?(?:Parked|Dropped)(?:\*\*)?:[ \t]*(.+)$", re.M | re.I)
TABLE_SEP_RE = re.compile(r"^\|[\s:\-|]+\|?$")
UNKNOWN_RE = re.compile(r"^[ \t]*(?:[-*][ \t]+)?Unknown:[ \t]*(\S.*)$", re.M)
OPEN_QUESTION_RE = re.compile(
    r"^[ \t]*(?:[-*+][ \t]+)?(?:\*\*[ \t]*)?(?:Open[ \t]+question|Unknown)(?:[ \t]*\*\*)?:(?:[ \t]*\*\*)?[ \t]*(\S.*)$",
    re.M | re.I,
)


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


def _list(value, where: str) -> list:
    if value in (None, ""):
        return []
    if not isinstance(value, list):
        raise TicketError(f"{where}: after must be a list")
    return value


def _str_list(value, where: str, field: str) -> list[str]:
    if value in (None, ""):
        return []
    if not isinstance(value, list) or not all(isinstance(x, str) for x in value):
        raise TicketError(f"{where}: {field} must be a list of strings")
    return value


def _override_str_list(fm: dict, key: str, fallback: list[str], where: str) -> list[str]:
    if key not in fm or fm[key] in (None, ""):
        return fallback
    return _str_list(fm[key], where, key)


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
            for key in ("covers", "after", "references", "notes", "okrs", "invariants", "context"):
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
    fm = parse_frontmatter(read_text(path), where)
    kind = fm.get("type")
    if kind not in CONTAINER_TYPES:
        raise TicketError(f"{where}: type {kind!r} is not one of {', '.join(CONTAINER_TYPES)}")
    status = _one_of(fm.get("status", ""), CONTAINER_STATUSES, where, "status")
    return {
        "slug": folder.name,
        "type": kind,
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
    body = COMMENT_RE.sub("", body_of(text))
    return "; ".join(m.group(1).strip() for m in UNKNOWN_RE.finditer(body))


def load_folder(folder: Path, problems: list[str], reserved: dict[str, list] | None = None) -> list[dict]:
    """One row per ticket in a folder, in build order: every breakdown entry, joined to its
    leaf file when one exists, then leaf files the breakdown does not list. Plans then set
    the status fields of the rows they join; the ids of plans that join nothing go in `reserved`
    under the folder's name, so `next_id` never gives one out again."""
    where, at = folder.name, shown(folder)
    rows = {}
    for e in load_breakdown(folder).get("entry", []):
        n, kind = e["id"], e.get("type")
        if kind not in LEAF_TYPES:
            raise TicketError(f"{at}/{BREAKDOWN}: entry {n} type {kind!r} is not one of {', '.join(LEAF_TYPES)}")
        if n in rows:
            raise TicketError(f"{at}/{BREAKDOWN}: two entries with id {n}")
        rows[n] = {
            "epic": where,
            "id": n,
            "file": None,
            "type": kind,
            "tracker_id": "",
            "title": str(e.get("title", "")),
            "status": "",
            "tracker_status": "",
            "state": "planned",
            "assignee": "",
            "refined": False,
            "refine": kind == "bug" or _flag(e.get("refine", False)),
            "description": str(e.get("description", "")),
            "verify": str(e.get("verify", "")),
            "unknown": str(e.get("unknown", "")),
            "references": [str(v) for v in e.get("references", [])],
            "notes": [str(v) for v in e.get("notes", [])],
            "risk": str(e.get("risk", "")),
            "hitl": _flag(e.get("hitl", False)),
            "plan_checkpoint": _flag(e.get("plan_checkpoint", False)),
            "done_checkpoint": _flag(e.get("done_checkpoint", False)),
            "covers": [str(c) for c in e.get("covers", [])],
            "entry_covers": [str(c) for c in e.get("covers", [])],
            "file_covers": None,
            "okrs": [str(v) for v in e.get("okrs", [])],
            "invariants": [str(v) for v in e.get("invariants", [])],
            "context": [str(v) for v in e.get("context", [])],
            "estimate": e.get("estimate", ""),
            "blocked_at": "",
            "blocked_reason": "",
            "raw_after": _list(e.get("after"), f"{at}/{BREAKDOWN} entry {n}"),
            "entry_after": None,
        }
    unlisted, stray, plans = {}, [], []
    seen = {}
    for path in sorted(tickets_dir(folder).glob("*.md")):
        text = read_text(path)
        fm = parse_frontmatter(text, f"{at}/{path.name}")
        if not fm and text.startswith("---") and NAME_RE.match(path.name):
            raise TicketError(f"{at}/{path.name}: frontmatter does not close")
        if fm.get("type") not in LEAF_TYPES:
            if "ticket" in fm:
                plans.append((path.name, fm))
            continue
        status = _one_of(fm.get("status", ""), STATUSES, f"{at}/{path.name}", "status")
        tracker_status = _one_of(fm.get("tracker_status", ""), STATES, f"{at}/{path.name}", "tracker_status")
        n = _id(fm.get("id"))
        if n is not None:
            if n in seen:
                raise TicketError(f"{seen[n]} and {path.name} share the id {n}")
            seen[n] = path.name
        row = rows.get(n) if n is not None else None
        if row is None:
            row = {
                "epic": where,
                "id": n,
                "raw_after": [],
                "entry_after": None,
                "covers": [],
                "entry_covers": None,
                "file_covers": None,
                "okrs": [],
                "invariants": [],
                "context": [],
                "title": "",
            }
            row["refine"] = True
            if n is None:
                stray.append(row)
            else:
                unlisted[n] = row
        else:
            row["entry_after"] = row["raw_after"]
            row["entry_hitl"] = row["hitl"]
        row.update(
            {
                "file": path.name,
                "type": fm.get("type"),
                "tracker_id": str(fm.get("tracker_id", "") or ""),
                "title": str(fm.get("title", "") or row["title"]),
                "status": status,
                "tracker_status": tracker_status,
                "state": tracker_status or STATE_OF[status],
                "assignee": str(fm.get("assignee", "") or ""),
                "refined": _flag(fm.get("refined", False)),
                "refine": row["refine"] or fm.get("type") == "bug",
                "hitl": _flag(fm.get("hitl", False)),
                "file_covers": [str(c) for c in fm["covers"]] if isinstance(fm.get("covers"), list) else None,
                "covers": [str(c) for c in fm["covers"]] if isinstance(fm.get("covers"), list) else row["covers"],
                "okrs": _override_str_list(fm, "okrs", row.get("okrs", []), f"{at}/{path.name}"),
                "invariants": _override_str_list(fm, "invariants", row.get("invariants", []), f"{at}/{path.name}"),
                "context": _override_str_list(fm, "context", row.get("context", []), f"{at}/{path.name}"),
                "estimate": fm.get("estimate", row.get("estimate", "")),
                "risk": fm["risk"] if isinstance(fm.get("risk"), str) else row.get("risk", ""),
                "blocked_at": fm.get("blocked_at", ""),
                "blocked_reason": str(fm.get("blocked_reason", "") or ""),
                "unknown": file_unknown(text),
            }
        )
        row["raw_after"] = _list(fm.get("after", []), f"{at}/{path.name}")
    out = list(rows.values()) + [unlisted[n] for n in sorted(unlisted, key=lambda n: (isinstance(n, str), n))] + stray
    orphans = join_plans(out, plans, at, problems)
    if reserved is not None:
        reserved[where] = orphans
    return out


def join_plans(rows: list[dict], plans: list[tuple[str, dict]], where: str, problems: list[str]) -> list:
    """Set each plan's status fields on the one row its `ticket` names; a bad plan is a problem, not an error.
    Returns the ids of plans that name no row: a plan left behind when its entry was deleted still holds
    that id, and a new entry given it would read the old plan's status as its own."""
    orphans = []
    for name, fm in plans:
        ticket = fm["ticket"]
        row = None
        if _id(ticket) is not None:
            ticket = _id(ticket)
            row = next((r for r in rows if r["id"] == ticket), None)
        if row is None and isinstance(ticket, str) and ticket:
            row = next((r for r in rows if r["file"] == f"{ticket}.md"), None)
        if row is None:
            problems.append(
                f"{where}/{name}: ticket {ticket!r} names no entry or leaf file in {where}; skipped. "
                "Set ticket to the local entry ID or file stem."
            )
            if _id(ticket) is not None:
                orphans.append(ticket)
            continue
        if "plan" in row:
            raise TicketError(f"{where}/{row['plan']} and {name} are both plans for ticket {ticket!r}")
        fields = {k: str(fm.get(k, "") or "") for k in PLAN_FIELDS}
        if "assignee" not in fm:
            # A tracker's assignee is mirrored into the leaf file; the builds' plans carry no assignee.
            fields["assignee"] = row.get("assignee", "")
        try:
            _one_of(fields["status"], STATUSES, f"{where}/{name}", "status")
        except TicketError as e:
            problems.append(f"{e}; the ticket reads as blocked until the plan is fixed")
            fields.update(status="blocked", blocked_reason=f"{name} has an unknown status {fields['status']!r}")
        row.update({"plan": name, "state": row["tracker_status"] or STATE_OF[fields["status"]], **fields})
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


def load_tree(folder: Path, *, validate_root: bool = False) -> dict:
    """The folder asked about plus every epic its tickets can name."""
    if validate_root and is_container(folder):
        root = load_container(folder)
    else:
        rtype = _root_type(folder)
        root = load_container(folder) if rtype == "program" else None
    breakdown = load_breakdown(folder)
    if root and root["type"] == "program" and ("epic" in breakdown or "entry" in breakdown):
        raise TicketError(f"{shown(folder)}/{BREAKDOWN}: a program holds initiatives, not epics or entries")
    children = breakdown.get("initiative")
    is_prog = bool(root and root["type"] == "program")
    if is_prog or children is not None:
        slugs = [c["slug"] for c in (children or [])]
        slugs += [d.name for d in initiative_folders(folder) if d.name not in slugs]
        if not is_prog:
            raise TicketError(
                f"{folder.name}: a parent initiative holds initiatives; name one of them: {', '.join(slugs)}"
            )
        if slugs:
            raise TicketError(f"{folder.name}: a program holds initiatives; name one of them: {', '.join(slugs)}")
        raise TicketError(f"{folder.name}: a program holds initiatives")
    epics = epic_folders(folder)
    holder = folder.parent.parent if folder.parent.name == TICKETS else None
    if epics or "epic" in breakdown:
        scope, initiative, folders = None, folder, None
    elif holder is not None and folder in epic_folders(holder):
        scope, initiative, folders = folder.name, holder, epic_folders(holder)
        epics = folders
    else:
        scope, initiative, folders = folder.name, None, [folder]
    listed = load_breakdown(initiative).get("epic", []) if initiative else []
    order = [e.get("slug") for e in listed]
    epics.sort(key=lambda d: (order.index(d.name) if d.name in order else len(order), d.name))
    if folders is None:
        folders = [*epics, folder]
    epic_ids = {}
    for e in listed:
        if e["id"] in epic_ids.values():
            raise TicketError(f"{shown(initiative)}/{BREAKDOWN}: two epics with id {e['id']}")
        if e["slug"] in epic_ids:
            raise TicketError(f"{shown(initiative)}/{BREAKDOWN}: two epics with slug {e['slug']}")
        epic_ids[e["slug"]] = e["id"]
    problems: list[str] = []
    reserved: dict[str, list] = {}
    tickets = [t for f in folders for t in load_folder(f, problems, reserved)]
    for t in tickets:
        t["key"] = f"{t['epic']}/{t['id']}" if t["id"] is not None else f"{t['epic']}/{t['file']}"
    tree = {
        "root": root,
        "scope": scope,
        "initiative": initiative,
        "folders": {f.name: f for f in folders},
        "epic_ids": epic_ids,
        "containers": {f.name: load_container(f) for f in epics},
        "tickets": tickets,
        "problems": problems,
        "reserved_ids": reserved,
    }
    _resolve(tree)
    _check_cycles(tickets, tree["containers"])
    return tree


def _resolve(tree: dict) -> None:
    tickets, containers = tree["tickets"], tree["containers"]
    by_key = {t["key"]: t for t in tickets}
    slugs = {i: slug for slug, i in tree["epic_ids"].items()}
    ids = {c["tracker_id"]: slug for slug, c in containers.items() if c["tracker_id"]}
    ids.update({t["tracker_id"]: t["key"] for t in tickets if t["tracker_id"]})
    owners: dict[str, list[str]] = {}
    carriers = [(s, c["tracker_id"]) for s, c in containers.items()] + [(t["key"], t["tracker_id"]) for t in tickets]
    for key, tid in carriers:
        if tid:
            owners.setdefault(tid.lower(), []).append(key)
    for tid, keys in owners.items():
        if len(keys) > 1:
            raise TicketError(f"tracker_id {tid!r} is on more than one ticket: {', '.join(keys)}")

    def sibling(t, ref, where):
        """A bare number is always a sibling's id and a quoted one never is; an id with a letter is one when a
        sibling has it."""
        mates = [o for o in tickets if o["epic"] == t["epic"]]
        if isinstance(ref, int) and not isinstance(ref, bool):
            hit = next((o for o in mates if o["id"] == ref), None)
            if hit is None:
                raise TicketError(f"{where}: after {ref!r} names no entry in {t['epic']}")
            return hit["key"]
        for o in mates:
            if isinstance(o["id"], str) and o["id"] == ref:
                return o["key"]
        for o in mates:
            if o["file"] and ref in (o["file"], o["file"][:-3]):
                return o["key"]
        return None

    def resolve(t, refs, where):
        keys = []
        for ref in refs:
            text = str(ref)
            key = sibling(t, ref, where) if "id" in t else None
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
                key = ids.get(text)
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

    at = {name: shown(f) for name, f in tree["folders"].items()}
    for t in tickets:
        where = f"{at[t['epic']]}/{t['file']}" if t["file"] else f"{at[t['epic']]}/{BREAKDOWN} entry {t['id']}"
        t["after"] = resolve(t, t.pop("raw_after"), where)
        planned = t.pop("entry_after")
        t["gated_by"] = []
        entry_hitl = t.pop("entry_hitl", None)
        t["drift"] = {}
        if planned is not None:
            entry_after = resolve(t, planned, where)
            if sorted(entry_after) != sorted(t["after"]):
                t["drift"]["after"] = {"file": t["after"], "entry": entry_after}
            if entry_hitl != t["hitl"]:
                t["drift"]["hitl"] = {"file": t["hitl"], "entry": entry_hitl}
    for slug, c in containers.items():
        gates = resolve({"epic": slug}, c.pop("raw_after"), f"{slug}.md")
        c["after"] = gates
        for t in tickets:
            if t["epic"] == slug:
                t["gated_by"] = gates


def _check_cycles(tickets: list[dict], containers: dict) -> None:
    sys.setrecursionlimit(max(1000, 3 * len(tickets) + 100))
    graph = {t["key"]: t["after"] + t["gated_by"] for t in tickets}
    members = {}
    for t in tickets:
        members.setdefault(t["epic"], []).append(t["key"])
    for slug, c in containers.items():
        members.setdefault(slug, []).extend(c["after"])
    state = {}

    def visit(node, path):
        if state.get(node) == "done":
            return
        if state.get(node) == "active":
            raise TicketError("cycle through " + " -> ".join(path + [node]))
        state[node] = "active"
        for b in graph.get(node, members.get(node, [])):
            visit(b, path + [node])
        state[node] = "done"

    for node in graph:
        visit(node, [])


# ---------------------------------------------------------------- views


def done_keys(tree: dict) -> set:
    done = {t["key"] for t in tree["tickets"] if t["state"] == "done"}
    return done | {slug for slug, c in tree["containers"].items() if c["status"] == "done"}


def in_scope(tree: dict) -> list[dict]:
    return [t for t in tree["tickets"] if tree["scope"] in (None, t["epic"])]


def classify(tree: dict) -> dict:
    done = done_keys(tree)
    # A ticket in review meets an `after`; an epic gate still waits for the epic to be done.
    met = done | {t["key"] for t in tree["tickets"] if t["state"] == "review"}
    groups = {"ready_to_refine": [], "ready_to_start": [], "in_progress": [], "blocked": []}
    for t in in_scope(tree):
        s = t["state"]
        if s in ("done", "dropped"):
            continue
        unmet = [b for b in t["after"] if b not in met] + [b for b in t["gated_by"] if b not in done]
        if t["status"] == "blocked" or t["blocked_at"]:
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
    memo = {}

    def chain(k):
        if k in memo:
            return memo[k]
        best = []
        for b in remaining[k]["after"] + remaining[k]["gated_by"]:
            if b in remaining:
                c = chain(b)
                if len(c) > len(best):
                    best = c
        memo[k] = best + [k]
        return memo[k]

    longest = []
    for t in in_scope(tree):
        if t["key"] in remaining:
            c = chain(t["key"])
            if len(c) > len(longest):
                longest = c
    return [ref(k, None, tree) for k in longest]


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
    listed = load_breakdown(tree["initiative"]).get("epic", [])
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
    order = list(declared)
    undeclared, conflicts = [], []

    def conflict(epic, needed):
        pair = {"epic": epic, "after": needed}
        if order.index(needed) > order.index(epic) and pair not in conflicts and tree["scope"] in (None, epic):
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


def is_path(value: str) -> bool:
    """Whether an argument names an existing file or folder; a note or reason too long for a path does not."""
    try:
        return Path(value).exists()
    except (OSError, ValueError):
        return False


def load_shared(args) -> None:
    """Load the frontmatter module: prefer the vendored sibling beside this script, else the project's
    `_bmad/scripts/frontmatter.py` (after verifying a project root exists)."""
    global frontmatter
    include_workspace = not getattr(args, "no_workspace", False)
    if args.project_root:
        root = Path(args.project_root).resolve()
    else:
        given = [Path(v).resolve() for v in vars(args).values() if isinstance(v, str) and is_path(v)]
        root = next(
            filter(None, (find_project_root(p, include_workspace=include_workspace) for p in [*given, Path.cwd()])),
            None,
        )
    if root is None:
        raise TicketError("no project root found: no _bmad/ at or above the working directory; pass --project-root")
    sibling = Path(__file__).with_name("frontmatter.py")
    if sibling.is_file():
        path = sibling
    else:
        roots = find_bmad_roots(root, include_workspace=include_workspace) or (root,)
        path = next(
            (
                r / "_bmad" / "scripts" / "frontmatter.py"
                for r in reversed(roots)
                if (r / "_bmad" / "scripts" / "frontmatter.py").is_file()
            ),
            None,
        )
    if path is None:
        raise TicketError(
            f"{root / '_bmad' / 'scripts' / 'frontmatter.py'} is missing. Run bmad setup for this project."
        )
    spec = importlib.util.spec_from_file_location("bmad_frontmatter", path)
    frontmatter = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(frontmatter)


def _safe_exists(path: Path) -> bool:
    try:
        return path.exists()
    except OSError:
        return False


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError:
        return False


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError:
        return False


def _safe_is_symlink(path: Path) -> bool:
    try:
        return path.is_symlink()
    except OSError:
        return False


def _safe_resolve(path: Path) -> Path | None:
    try:
        return path.resolve()
    except OSError:
        return None


def _first_nonempty_line(path: Path) -> str | None:
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    return next((line.strip() for line in text.splitlines() if line.strip()), "")


def _find_worktree_roots(start: Path) -> tuple[Path, Path] | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            return None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if not _safe_is_file(commondir_file):
            continue
        raw_common = _first_nonempty_line(commondir_file)
        if not raw_common:
            continue
        common_candidate = Path(raw_common)
        if not common_candidate.is_absolute():
            common_candidate = gitdir / common_candidate
        common = _safe_resolve(common_candidate)
        if common is None or not _safe_is_dir(common):
            continue
        return candidate, common.parent
    return None


def _find_worktree_main_root(start: Path) -> Path | None:
    roots = _find_worktree_roots(start)
    return roots[1] if roots is not None else None


def _extract_project_relative(raw: str) -> str | None:
    cleaned = raw.strip()
    if not cleaned or "\n" in cleaned or "\r" in cleaned or "\x00" in cleaned or cleaned.startswith("~"):
        return None
    if cleaned.startswith("{project-root}"):
        rest = cleaned[len("{project-root}") :]
        if not rest:
            return None
        if rest[0] == "/" or (os.sep != "/" and rest[0] == os.sep):
            rel = rest[1:]
            if not rel or "{project-root}" in rel or Path(rel).is_absolute():
                return None
            return rel
        return None
    if "{project-root}" in cleaned or Path(cleaned).is_absolute():
        return None
    return cleaned


def _resolve_worktree_path_fallback(raw: str, project_root: Path) -> Path | None:
    rel = _extract_project_relative(raw)
    if not rel:
        return None
    resolved_root = _safe_resolve(project_root)
    if resolved_root is None:
        return None
    try:
        primary = Path(os.path.realpath(resolved_root / rel))
    except OSError:
        primary = Path(os.path.normpath(str(resolved_root / rel)))
    if primary.is_relative_to(resolved_root) or _safe_exists(primary):
        return None
    roots = _find_worktree_roots(resolved_root)
    if roots is None:
        return None
    worktree_root, main_root = roots
    try:
        rel_sub = resolved_root.relative_to(worktree_root)
    except ValueError:
        return None
    counterpart = main_root / rel_sub if rel_sub.parts else main_root
    if counterpart == resolved_root:
        return None
    fallback = Path(os.path.normpath(str(counterpart / rel)))
    return fallback if _safe_exists(fallback) else None


def _logical_git_config_lines(text: str) -> list[str]:
    """Join backslash-continued git-config lines while keeping `#`/`;` comments unjoined."""
    logical: list[str] = []
    pending: list[str] = []
    in_quotes = False
    for raw_line in text.splitlines():
        line = raw_line[:-1] if raw_line.endswith("\r") else raw_line
        in_comment = False
        escaped_eol = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if in_quotes:
                if ch == "\\":
                    if i + 1 < n:
                        i += 2
                        continue
                    escaped_eol = True
                    break
                if ch == '"':
                    in_quotes = False
                i += 1
                continue
            if ch in ("#", ";"):
                in_comment = True
                break
            if ch == '"':
                in_quotes = True
                i += 1
                continue
            if ch == "\\":
                if i + 1 < n:
                    i += 2
                    continue
                escaped_eol = True
                break
            i += 1
        if escaped_eol and not in_comment:
            pending.append(line[:-1])
            continue
        pending.append(line)
        logical.append("".join(pending))
        pending.clear()
        in_quotes = False
    if pending:
        logical.append("".join(pending))
    return logical


def _strip_git_config_inline_comment_and_unquote(raw: str) -> str:
    """Decode a git-config value, preserving quoted spaces and escapes in/outside quotes."""
    out: list[str] = []
    escapes = {"n": "\n", "t": "\t", "b": "\b"}
    in_quotes = False
    seen_content = False
    last_significant = 0
    i = 0
    n = len(raw)
    while i < n:
        ch = raw[i]
        if in_quotes:
            if ch == "\\" and i + 1 < n:
                nxt = raw[i + 1]
                out.append(escapes.get(nxt, nxt))
                i += 2
            elif ch == '"':
                in_quotes = False
                i += 1
            else:
                out.append(ch)
                i += 1
            seen_content = True
            last_significant = len(out)
            continue
        if ch in ("#", ";"):
            break
        if ch == '"':
            in_quotes = True
            seen_content = True
            i += 1
            continue
        if ch == "\\" and i + 1 < n:
            nxt = raw[i + 1]
            out.append(escapes.get(nxt, nxt))
            seen_content = True
            last_significant = len(out)
            i += 2
            continue
        if ch in (" ", "\t"):
            if seen_content:
                out.append(ch)
            i += 1
            continue
        out.append(ch)
        seen_content = True
        last_significant = len(out)
        i += 1
    return "".join(out[:last_significant])


def _read_raw_git_config_bmad_workspace(config_path: Path, section: str = "bmad", key: str = "workspace") -> str | None:
    if not _safe_is_file(config_path):
        return None
    try:
        text = config_path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return None
    in_bmad = False
    found: str | None = None
    for raw_line in _logical_git_config_lines(text):
        stripped = raw_line.strip()
        if not stripped or stripped[0] in ("#", ";"):
            continue
        if stripped.startswith("["):
            end = stripped.find("]")
            if end == -1:
                in_bmad = False
                continue
            in_bmad = stripped[1:end].strip().lower() == section
            remainder = stripped[end + 1 :].strip()
            if not remainder or remainder[0] in ("#", ";"):
                continue
            stripped = remainder
        if not in_bmad:
            continue
        if "=" in stripped:
            key_part, val_part = stripped.split("=", 1)
            if key_part.strip().lower() != key:
                continue
            found = _strip_git_config_inline_comment_and_unquote(val_part)
            continue
        bare_key = stripped.split("#", 1)[0].split(";", 1)[0].strip().lower()
        if bare_key == key:
            found = ""
    return found


def _find_git_common_dir(start: Path) -> tuple[Path, Path] | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_is_dir(git_entry):
            resolved_git = _safe_resolve(git_entry)
            return (candidate, resolved_git) if resolved_git is not None else None
        if not _safe_is_file(git_entry):
            continue
        first_line = _first_nonempty_line(git_entry)
        if not first_line or not first_line.startswith("gitdir:"):
            continue
        raw_gitdir = first_line[len("gitdir:") :].strip()
        if not raw_gitdir:
            continue
        gitdir_candidate = Path(raw_gitdir)
        if not gitdir_candidate.is_absolute():
            gitdir_candidate = candidate / gitdir_candidate
        gitdir = _safe_resolve(gitdir_candidate)
        if gitdir is None:
            continue
        commondir_file = gitdir / "commondir"
        if _safe_is_file(commondir_file):
            raw_common = _first_nonempty_line(commondir_file)
            if not raw_common:
                continue
            common_candidate = Path(raw_common)
            if not common_candidate.is_absolute():
                common_candidate = gitdir / common_candidate
            common = _safe_resolve(common_candidate)
            if common is not None and _safe_is_dir(common):
                return candidate, common
            continue
        if _read_raw_git_config_bmad_workspace(gitdir / "config") is not None:
            return candidate, gitdir
    return None


def _find_linked_workspace_root(start: Path) -> Path | None:
    git_info = _find_git_common_dir(start)
    if git_info is None:
        return None
    _repo_root, common_git_dir = git_info
    raw = _read_raw_git_config_bmad_workspace(common_git_dir / "config")
    if not raw or "\x00" in raw or "\n" in raw or "\r" in raw:
        return None
    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = common_git_dir.parent / candidate
    resolved = _safe_resolve(candidate)
    if resolved is None or not _safe_is_dir(resolved):
        return None
    if resolved.name == "_bmad":
        ws_root = resolved.parent
        bmad_dir = resolved
    else:
        ws_root = resolved
        bmad_dir = ws_root / "_bmad"
    if not _safe_is_dir(bmad_dir):
        return None
    return _safe_resolve(ws_root) or ws_root


def _find_git_repo_root(start: Path) -> Path | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    for candidate in (current, *current.parents):
        git_entry = candidate / ".git"
        if _safe_exists(git_entry) or _safe_is_symlink(git_entry):
            return candidate
    return None


def find_project_root(start: Path, *, include_workspace: bool = True) -> Path | None:
    current = _safe_resolve(start)
    if current is None:
        return None
    if _safe_is_file(current):
        current = current.parent
    roots = _find_worktree_roots(current)
    stop_at = (roots[0] if roots is not None else _find_git_repo_root(current)) if not include_workspace else None
    for p in (current, *current.parents):
        if _safe_is_dir(p / "_bmad"):
            return p
        if stop_at is not None and p == stop_at:
            break
    if roots is not None:
        wt_root, main_root = roots
        try:
            rel_sub = current.relative_to(wt_root)
        except ValueError:
            rel_sub = Path()
        search_start = (main_root / rel_sub) if rel_sub.parts else main_root
        for p in (search_start, *search_start.parents):
            if _safe_is_dir(p / "_bmad"):
                return p
            if not include_workspace and p == main_root:
                break
    return _find_linked_workspace_root(current) if include_workspace else None


def _holds_checkout(main_root: Path) -> bool:
    """True when `main_root` is a repository's own working tree, not the folder holding a bare repository."""
    git_dir = main_root / ".git"
    bare = _read_raw_git_config_bmad_workspace(git_dir / "config", "core", "bare")
    return _safe_is_dir(git_dir) and (bare is None or bare.lower() not in ("", "true", "yes", "on", "1"))


def _worktree_counterpart_root(resolved_root: Path) -> Path | None:
    roots = _find_worktree_roots(resolved_root)
    if roots is None:
        return None
    worktree_root, main_root = roots
    try:
        rel_sub = resolved_root.relative_to(worktree_root)
    except ValueError:
        return None
    counterpart = main_root / rel_sub if rel_sub.parts else main_root
    return None if counterpart == resolved_root else counterpart


def _load_optional_toml(path: Path) -> dict:
    if not _safe_is_file(path):
        return {}
    try:
        parsed = tomllib.loads(path.read_text(encoding="utf-8-sig"))
        return parsed if isinstance(parsed, dict) else {}
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return {}


def _merge_dicts(base: dict, over: dict) -> dict:
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge_dicts(out[key], value)
        else:
            out[key] = value
    return out


def _is_standalone(project_root: Path) -> bool:
    bmad_dir = project_root / "_bmad"
    local_user = bmad_dir / "custom" / "config.user.toml"
    if _safe_exists(local_user) or _safe_is_symlink(local_user):
        user_data = _load_optional_toml(local_user)
    else:
        counterpart = _worktree_counterpart_root(project_root)
        user_data = _load_optional_toml(counterpart / "_bmad" / "custom" / "config.user.toml") if counterpart else {}
    merged = _merge_dicts(
        _load_optional_toml(bmad_dir / "config.toml"), _load_optional_toml(bmad_dir / "custom" / "config.toml")
    )
    merged = _merge_dicts(merged, user_data)
    core = merged.get("core")
    return isinstance(core, dict) and core.get("standalone") is True


def find_bmad_roots(start: Path, *, include_workspace: bool = True) -> tuple[Path, ...]:
    inner = find_project_root(start, include_workspace=include_workspace)
    if inner is None:
        return ()
    if not include_workspace:
        return (inner,)
    outer: Path | None = None
    linked = _find_linked_workspace_root(inner) or _find_linked_workspace_root(start)
    if linked is not None and linked != inner:
        outer = linked
    if outer is None:
        roots = _find_worktree_roots(inner)
        nested = roots is not None and _holds_checkout(roots[1]) and roots[0].is_relative_to(roots[1])
        for parent in inner.parents:
            # A worktree nested in its main checkout: that checkout is the same repository, not a workspace around it.
            if nested and parent.is_relative_to(roots[1]) and not parent.is_relative_to(roots[0]):
                continue
            if _safe_is_dir(parent / "_bmad"):
                outer = parent
                break
    if outer is None:
        counterpart = _worktree_counterpart_root(inner)
        if counterpart is not None:
            for parent in counterpart.parents:
                if _safe_is_dir(parent / "_bmad"):
                    outer = parent
                    break
    if outer is None or outer == inner or _is_standalone(inner):
        return (inner,)
    return (outer, inner)


def project_root_for(args, start: Path) -> Path | None:
    include_workspace = not getattr(args, "no_workspace", False)
    return (
        Path(args.project_root).resolve()
        if args.project_root
        else find_project_root(start, include_workspace=include_workspace)
    )


STORE_STARTERS = Path(__file__).with_name("stores")


def store_settings(project_root: Path, starters: Path = STORE_STARTERS, *, include_workspace: bool = True) -> dict:
    """Resolve starter, workspace and project in one place for both CLIs."""
    roots = find_bmad_roots(project_root, include_workspace=include_workspace) or (project_root,)
    merged: dict = {}
    for root in roots:
        cfg = root / "_bmad" / "custom" / "ticketing-store-config.toml"
        if not cfg.is_file():
            continue
        merged = _merge_dicts(merged, tomllib.loads(read_text(cfg)))
    tickets = merged.setdefault("tickets", {})
    if not isinstance(tickets, dict):
        raise TicketError("ticketing-store-config.toml: expected a [tickets] table")
    store = tickets.get("store")
    if not isinstance(store, str) or not store:
        tickets["store"] = store = "repo"
    starter = starters / f"{store}-ticketing.toml"
    if re.fullmatch(r"[a-z0-9][a-z0-9-]*", store) and starter.is_file():
        return _merge_dicts(tomllib.loads(read_text(starter)), merged)
    return merged


def store_config(project_root: Path | None, *, include_workspace: bool = True) -> dict:
    return store_settings(project_root, include_workspace=include_workspace)["tickets"] if project_root else {}


def store_name(project_root: Path | None, *, include_workspace: bool = True) -> str:
    return store_config(project_root, include_workspace=include_workspace).get("store", "repo")


def central_config(project_root: Path, *, include_workspace: bool = True) -> dict:
    """The BMad config with its stacked workspace/repo layers merged by `config_utils.py`."""
    roots = find_bmad_roots(project_root, include_workspace=include_workspace) or (project_root,)
    path = next(
        (
            r / "_bmad" / "scripts" / "config_utils.py"
            for r in reversed(roots)
            if (r / "_bmad" / "scripts" / "config_utils.py").is_file()
        ),
        None,
    )
    if path is None:
        raise TicketError(
            f"cannot read the BMad config: {project_root / '_bmad' / 'scripts' / 'config_utils.py'} is missing"
        )
    spec = importlib.util.spec_from_file_location("bmad_config_utils", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        if hasattr(module, "central_config_layers_for_roots"):
            return module.merge_layers(module.central_config_layers_for_roots(roots, require_project=True))
        return module.load_central_config(project_root)
    except module.ConfigError as e:
        raise TicketError(str(e)) from e


def tickets_root(project_root: Path, config: dict | None = None, *, include_workspace: bool = True) -> Path:
    """`{output_folder}` for the project: the ticket tree lives beside the documents."""
    config = central_config(project_root, include_workspace=include_workspace) if config is None else config
    core = config.get("core", {})
    output = str(core.get("output_folder", "") if isinstance(core, dict) else "")
    fallback = _resolve_worktree_path_fallback(output, project_root)
    if fallback is not None:
        return fallback
    if output and Path(output).is_absolute():
        return Path(output)
    output = output.replace("{project-root}", str(project_root))
    return project_root / output


def top_level_containers(store_root: Path) -> list[Path]:
    """Top-level `program-*`, `initiative-*`, and `epic-*` folders under `{output_folder}` holding `<name>.md`."""
    if not store_root.is_dir():
        return []
    return [
        entry.resolve()
        for entry in sorted(store_root.iterdir(), key=lambda p: p.name)
        if entry.is_dir() and CONTAINER_DIR_RE.match(entry.name) and (entry / f"{entry.name}.md").is_file()
    ]


def resolve_active_initiative(project_root: Path, *, include_workspace: bool = True) -> tuple[Path, str | None]:
    """`{output_folder}/{active_initiative}` for the project, or the sole top-level container when unset."""
    config = central_config(project_root, include_workspace=include_workspace)
    core = config.get("core", {})
    name = core.get("active_initiative") if isinstance(core, dict) else None
    store_root = tickets_root(project_root, config, include_workspace=include_workspace)
    if not isinstance(name, str) or not name.strip():
        containers = top_level_containers(store_root)
        if len(containers) == 1:
            return container_of(containers[0]), "only-container"
        found = f" (found: {', '.join(c.name for c in containers)})" if containers else ""
        raise TicketError(
            f"no active initiative{found}: set core.active_initiative in _bmad/custom/config.user.toml, or pass a folder"
        )
    folder = container_of((store_root / name.strip()).resolve())
    if not folder.is_dir():
        raise TicketError(f"active initiative folder not found: {folder}")
    return folder, None


def active_initiative(project_root: Path, *, include_workspace: bool = True) -> Path:
    """`{output_folder}/{active_initiative}` for the project."""
    return resolve_active_initiative(project_root, include_workspace=include_workspace)[0]


# ---------------------------------------------------------------- commands


def _folder(args) -> Path:
    include_workspace = not getattr(args, "no_workspace", False)
    if args.dir is None:
        root = project_root_for(args, Path.cwd())
        if root is None:
            raise TicketError("no project root found: no _bmad/ at or above the working directory; pass --project-root")
        # The store is then read from this project even when output_folder lies outside it.
        args.project_root = str(root)
        folder, source = resolve_active_initiative(root, include_workspace=include_workspace)
        if source is not None:
            args.active_initiative_source = source
        backlog = (tickets_root(root, include_workspace=include_workspace) / "backlog").resolve()
        args.backlog = backlog if backlog.is_dir() and backlog != folder else None
        return folder
    return locate_dir(args, args.dir)


def locate_dir(args, name: str) -> Path:
    """A `<dir>` argument as a folder: as given, else under the store, the active initiative and its `tickets/`
    folder, or the project root."""
    include_workspace = not getattr(args, "no_workspace", False)
    folder = Path(name).resolve()
    root = None if folder.is_dir() or Path(name).is_absolute() else project_root_for(args, Path.cwd())
    bases = []
    if root is not None:
        try:
            bases = [tickets_root(root, include_workspace=include_workspace), root]
        except TicketError:  # no BMad config to name the store: the project root alone
            bases = [root]
        else:
            try:
                active = active_initiative(root, include_workspace=include_workspace)
            except TicketError:  # none set: the store and the project root
                pass
            else:
                bases[1:1] = [active, *([active / TICKETS] if (active / TICKETS).is_dir() else [])]
        for base in bases:
            if (base / name).is_dir():
                return container_of((base / name).resolve())
    if not folder.is_dir():
        looked = [] if Path(name).is_absolute() else [Path.cwd(), *bases]
        where = f" (looked under {', '.join(str(p) for p in looked)})" if looked else ""
        raise TicketError(f"not a folder: {name}{where}")
    return container_of(folder)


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
        try:
            other = load_tree(backlog)
            other["fallback"] = True
            try:
                # A number that is a ticket's tracker id names that ticket, whatever local ids the backlog holds.
                return by_tracker_id(other, number) if number.isdigit() else resolve_ticket(other, text), other
            except NoMatch:
                found = resolve_ticket(other, text)
        except (NoMatch, OSError, ValueError):  # not there, or a backlog that cannot be read
            raise miss from None
        if number.isdigit():
            # A bare number names an entry of some epic; the backlog's file that carries that id is only a guess.
            named = [ref_name(t, tree) for t in tree["tickets"] if t["id"] == _id(number)]
            if named:
                what = f"could name more than one ticket: {', '.join([*named, ref_name(found, other)])}"
            else:
                what = f"names no ticket in the initiative, and in the backlog it matches {ref_name(found, other)}"
            raise TicketError(
                f"{number!r} is a bare number and {what}; name the ticket's epic folder or its file name"
            ) from None
        return found, other


def next_view(folder: Path) -> dict:
    tree = load_tree(folder)
    declared = declared_after(tree)
    return {
        "folder": folder.name,
        **{k: [public(t, tree) for t in v] for k, v in classify(tree).items()},
        "unpinned_after": unpinned_after(tree, declared),
        **cross_epic_after(tree, declared),
        **({"problems": tree["problems"]} if tree["problems"] else {}),
    }


def _root_type(folder: Path) -> str | None:
    if not is_container(folder):
        return None
    if folder.name.startswith("program-"):
        return load_container(folder)["type"]
    fm = _safe_frontmatter(folder / f"{folder.name}.md")
    rtype = fm.get("type") if fm else None
    if rtype == "program":
        return load_container(folder)["type"]
    return rtype


def is_parent(folder: Path) -> bool:
    rtype = _root_type(folder)
    breakdown = load_breakdown(folder)
    if rtype == "program":
        load_container(folder)
        if "epic" in breakdown or "entry" in breakdown:
            raise TicketError(f"{shown(folder)}/{BREAKDOWN}: a program holds initiatives, not epics or entries")
        return True
    return "initiative" in breakdown


def _safe_frontmatter(path: Path) -> dict | None:
    try:
        text = read_text(path)
        frontmatter.split(text)
    except (OSError, UnicodeDecodeError, ValueError):
        return None
    try:
        return parse_frontmatter(text, path.name)
    except TicketError:
        return None


def _primary_doc(run_dir: Path) -> tuple[Path, dict] | None:
    docs: list[tuple[Path, dict]] = []
    try:
        entries = sorted(run_dir.iterdir(), key=lambda p: p.name)
    except OSError:
        return None
    for p in entries:
        if p.is_file() and p.suffix == ".md":
            fm = _safe_frontmatter(p)
            if fm is not None and fm.get("type") not in CONTAINER_TYPES:
                docs.append((p, fm))
    if not docs:
        return None
    preferred = run_dir / f"{run_dir.name}.md"
    for p, fm in docs:
        if p == preferred:
            return p, fm
    for p, fm in docs:
        if str(fm.get("template", "") or "").strip():
            return p, fm
    return docs[0]


def _is_container_dir(d: Path) -> bool:
    if CONTAINER_DIR_RE.match(d.name):
        return True
    own = d / f"{d.name}.md"
    if own.is_file():
        fm = _safe_frontmatter(own)
        if fm is not None and fm.get("type") in CONTAINER_TYPES:
            return True
    return False


def _prefix_template(name: str) -> str:
    if "{" in name or "}" in name:
        return ""
    prefix, sep, _ = name.partition("-")
    if not sep or not prefix or prefix in CONTAINER_TYPES or not re.match(r"^[A-Za-z0-9_]+$", prefix):
        return ""
    return prefix


def _expand_ref_candidates(raw: str, folder: Path, project_root: Path | None) -> list[Path]:
    clean = raw.split("#", 1)[0].strip()
    if not clean or "://" in clean:
        return []
    if "{project-root}" in clean:
        if project_root is None:
            return []
        clean = clean.replace("{project-root}", str(project_root))
    out: list[Path] = []
    for base in (folder, *([project_root] if project_root is not None else [])):
        try:
            resolved = (base / clean).resolve()
        except OSError:
            continue
        if resolved not in out:
            out.append(resolved)
    return out


def _unadopted_runs(folder: Path, project_root: Path | None, adopted_refs: list[str]) -> list[dict]:
    adopted_cands = [cand for raw in adopted_refs for cand in _expand_ref_candidates(raw, folder, project_root)]
    runs = []
    for d in sorted(folder.iterdir(), key=lambda p: p.name):
        if not d.is_dir() or d.name in (TICKETS, "backlog") or d.name.startswith((".", "_")) or _is_container_dir(d):
            continue
        primary = _primary_doc(d)
        if primary is None:
            continue
        d_res = d.resolve()
        if any(cand == d_res or cand.is_relative_to(d_res) for cand in adopted_cands):
            continue
        doc_path, doc_fm = primary
        template = str(doc_fm.get("template", "") or "").strip() or _prefix_template(d.name)
        status = str(doc_fm.get("status", "") or "").strip()
        if not status:
            design = d / "DESIGN.md"
            if design.is_file() and design != doc_path:
                design_fm = _safe_frontmatter(design)
                if design_fm is not None:
                    status = str(design_fm.get("status", "") or "").strip()
        runs.append({"path": doc_path.relative_to(folder).as_posix(), "template": template, "status": status})
    return runs


def _companion_template(raw: str, folder: Path, project_root: Path | None) -> str:
    clean = raw.split("#", 1)[0].strip()
    if not clean or "://" in clean:
        return ""
    cands = _expand_ref_candidates(raw, folder, project_root)
    resolved = next((c for c in cands if c.exists()), None)
    if resolved is None:
        return ""
    folder_res = folder.resolve()
    root_res = project_root.resolve() if project_root is not None else None
    if resolved.is_dir():
        primary = _primary_doc(resolved)
        if primary is not None:
            t = str(primary[1].get("template", "") or "").strip()
            if t:
                return t
        return _prefix_template(resolved.name)
    if resolved.is_file() and resolved.suffix == ".md":
        fm = _safe_frontmatter(resolved)
        if fm is not None:
            t = str(fm.get("template", "") or "").strip()
            if t:
                return t
    parent = resolved.parent
    is_run_parent = (
        parent != folder_res
        and (root_res is None or parent != root_res)
        and parent.name not in (TICKETS, "backlog")
        and not parent.name.startswith((".", "_"))
        and not _is_container_dir(parent)
    )
    if is_run_parent:
        primary = _primary_doc(parent)
        if primary is not None:
            t = str(primary[1].get("template", "") or "").strip()
            if t:
                return t
        return _prefix_template(parent.name)
    return ""


def file_open_questions(path: Path) -> int:
    if not path.is_file():
        return 0
    text = read_text(path).replace("\r\n", "\n")
    body = COMMENT_RE.sub("", body_of(text))
    return sum(1 for _ in OPEN_QUESTION_RE.finditer(body))


def container_metadata(
    folder: Path,
    project_root: Path | None = None,
    *,
    root: dict | None = None,
    tree: dict | None = None,
    epics_out: list[dict] | None = None,
) -> dict:
    ctype = root["type"] if root else None
    closed = bool(root and root["status"] in ("done", "dropped"))
    if ctype is None:
        has_spec = False
        unadopted_runs: list[dict] = []
        companions: list[dict] = []
        container_oq = 0
    else:
        own = folder / f"{folder.name}.md"
        where = f"{folder.name}/{own.name}"
        raw_text = read_text(own).replace("\r\n", "\n")
        fm = parse_frontmatter(raw_text, where)
        body = COMMENT_RE.sub("", body_of(raw_text))
        has_spec = bool(
            root["refined"] and any(line.strip() for sec in SPEC_SECTIONS for line in section_lines(body, sec))
        )
        sources = _str_list(fm.get("sources"), where, "sources")
        raw_companions = _str_list(fm.get("companions"), where, "companions")
        unadopted_runs = _unadopted_runs(folder, project_root, [*sources, *raw_companions])
        companions = [
            {"path": raw, "template": _companion_template(raw, folder, project_root)} for raw in raw_companions
        ]
        container_oq = sum(1 for _ in OPEN_QUESTION_RE.finditer(body))

    if tree is None or closed:
        return {
            "container_type": ctype,
            "has_spec": has_spec,
            "unadopted_runs": unadopted_runs,
            "companions": companions,
            "unrefined_epics": [],
            "ready_entries": [],
            "open_questions_count": 0 if closed else container_oq,
        }

    ready_entries = [
        row_ref(t, tree) or t["key"]
        for t in classify(tree)["ready_to_start"]
        if tree["containers"].get(t["epic"], {}).get("status") not in ("done", "dropped")
    ]
    if ctype == "epic":
        unrefined_epics = [folder.name] if not root["refined"] and root["status"] not in ("done", "dropped") else []
    elif ctype == "initiative" and tree["scope"] is None:
        unrefined_epics = [
            e["slug"]
            for e in (epics_out or [])
            if e.get("folder") is not None and not e["refined"] and e.get("status") not in ("done", "dropped")
        ]
    else:
        unrefined_epics = []

    if tree["scope"] is None:
        child_epic_oq = sum(
            file_open_questions(tree["folders"][slug] / f"{slug}.md")
            for slug, c in tree["containers"].items()
            if c["status"] not in ("done", "dropped")
        )
        open_tickets = [
            t
            for t in in_scope(tree)
            if t["state"] not in ("done", "dropped")
            and tree["containers"].get(t["epic"], {}).get("status") not in ("done", "dropped")
        ]
    else:
        child_epic_oq = 0
        open_tickets = [t for t in in_scope(tree) if t["state"] not in ("done", "dropped")]

    return {
        "container_type": ctype,
        "has_spec": has_spec,
        "unadopted_runs": unadopted_runs,
        "companions": companions,
        "unrefined_epics": unrefined_epics,
        "ready_entries": ready_entries,
        "open_questions_count": container_oq + child_epic_oq + sum(1 for t in open_tickets if t.get("unknown")),
    }


def _parent_data(
    folder: Path, seen: set[Path] | None = None, *, skip_dropped_children: bool = False
) -> tuple[dict, dict, dict[str, Path], dict | None]:
    seen = set() if seen is None else seen
    resolved = folder.resolve()
    if resolved in seen:
        raise TicketError(f"{folder.name}: cycle in nested initiatives")
    seen = seen | {resolved}

    root = load_container(folder) if is_container(folder) else None
    breakdown = load_breakdown(folder)
    if root and root["type"] == "program" and ("epic" in breakdown or "entry" in breakdown):
        raise TicketError(f"{shown(folder)}/{BREAKDOWN}: a program holds initiatives, not epics or entries")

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
    child_paths: dict[str, Path] = {}

    def load_child_row(row: dict, child: Path, child_c: dict | None = None, folder_name: str | None = None) -> None:
        if child.resolve() in seen:
            raise TicketError(f"{folder.name}: cycle in nested initiatives")
        child_c = load_container(child) if child_c is None else child_c
        if skip_dropped_children and child_c["status"] == "dropped":
            child_counts = {"total": 0}
        elif is_parent(child):
            _, child_counts, _, _ = _parent_data(child, seen, skip_dropped_children=skip_dropped_children)
        else:
            child_counts = counts(load_tree(child)["tickets"])
        row.update(folder=folder_name or child.name, status=child_c["status"], counts=child_counts)
        child_paths[row["slug"]] = child

    allow_sibling = not (root and root["type"] == "program") and folder.parent.name != TICKETS
    for c in listed:
        after = []
        for a in c.get("after", []):
            needed = by_id.get(_id(a.get("initiative")), a.get("initiative"))
            if needed not in ids:
                raise TicketError(
                    f"{where}: {c['slug']} is after {a.get('initiative')!r}, which is no initiative listed"
                )
            after.append({"initiative": needed, "needs": str(a.get("needs", ""))})
        row = {"id": c["id"], "slug": c["slug"], "title": str(c.get("title", "")), "after": after, "folder": None}
        nested = td / c["slug"]
        child = nested if nested.is_dir() or not allow_sibling else folder.parent / c["slug"]
        target = _child_container_target(child)
        if target is not None:
            load_child_row(row, target, folder_name=child.name)
        rows.append(row)

    for d in initiative_folders(folder):
        if d.name in ids:
            continue
        target = _child_container_target(d)
        if target is None:
            continue
        if target.resolve() in seen:
            raise TicketError(f"{folder.name}: cycle in nested initiatives")
        child_c = load_container(target)
        row = {
            "id": None,
            "slug": d.name,
            "title": child_c["title"],
            "after": [],
            "folder": None,
        }
        load_child_row(row, target, child_c, folder_name=d.name)
        rows.append(row)

    graph = {r["slug"]: [a["initiative"] for a in r["after"]] for r in rows}
    state = {}

    def visit(node, path):
        if state.get(node) == "active":
            raise TicketError("cycle through " + " -> ".join(path + [node]))
        if state.get(node) is None:
            state[node] = "active"
            for b in graph[node]:
                visit(b, path + [node])
            state[node] = "done"

    for node in graph:
        visit(node, [])
    order = list(graph)
    done = {r["slug"] for r in rows if r.get("status") == "done"}
    conflicts = []
    for r in rows:
        r["waiting_on"] = [b for b in graph[r["slug"]] if b not in done]
        conflicts += [
            {"initiative": r["slug"], "after": b} for b in graph[r["slug"]] if order.index(b) > order.index(r["slug"])
        ]

    agg_counts = {"total": 0}
    for r in rows:
        for k, v in r.get("counts", {}).items():
            agg_counts[k] = agg_counts.get(k, 0) + v

    return {"folder": folder.name, "initiatives": rows, "order_conflict": conflicts}, agg_counts, child_paths, root


def parent_view(folder: Path) -> dict:
    """A program or parent initiative's children in build order: each with its declared `after` and, once its
    folder exists, its file's status and its ticket counts; `waiting_on` names the prerequisites not yet done."""
    return _parent_data(folder)[0]


def parent_status_view(folder: Path, project_root: Path | None = None, seen: set[Path] | None = None) -> dict:
    seen = set() if seen is None else seen
    view, agg_counts, child_paths, root = _parent_data(folder, seen)
    branch_seen = seen | {folder.resolve()}
    meta = container_metadata(folder, project_root, root=root)
    closed = bool(root and root["status"] in ("done", "dropped"))
    unrefined_epics: list[str] = []
    ready_entries: list[str] = []
    open_questions_count = meta["open_questions_count"]

    if not closed:
        for r in view["initiatives"]:
            child = child_paths.get(r["slug"])
            if child is None or r.get("status") in ("done", "dropped"):
                continue
            child_status = (
                parent_status_view(child, project_root, branch_seen)
                if is_parent(child)
                else status_view(child, project_root)
            )
            unrefined_epics.extend(f"{r['slug']}/{e}" for e in child_status["unrefined_epics"])
            open_questions_count += child_status["open_questions_count"]
            if not r["waiting_on"]:
                ready_entries.extend(f"{r['slug']}/{entry}" for entry in child_status["ready_entries"])

    meta.update(
        unrefined_epics=unrefined_epics,
        ready_entries=ready_entries,
        open_questions_count=open_questions_count,
    )
    return {**view, "counts": agg_counts, **meta}


def cmd_next(args) -> dict:
    folder = _folder(args)
    store = store_name(project_root_for(args, folder), include_workspace=not getattr(args, "no_workspace", False))
    if store != "repo" and not args.synced:
        raise StoreRefusal(f"store is {store}: sync ticket status from the tracker first, then rerun with --synced")
    if is_parent(folder):
        out = parent_view(folder)
        out["ready"] = [
            r["slug"] for r in out["initiatives"] if not r["waiting_on"] and r.get("status") not in ("done", "dropped")
        ]
        return with_backlog(args, {"store": store, **out}, next_view)
    return with_backlog(args, {"store": store, **next_view(folder)}, next_view)


def next_id(tree: dict, folder: str) -> int:
    """The id a new ticket in the folder takes: one past the highest number its entries, leaf files and plans
    use, or `next_id` at the top of its `tickets.toml` when that is higher."""
    # `6a` uses up 6: a lettered id is a split of that number. A plan whose ticket is gone keeps its id taken.
    ids = [t["id"] for t in tree["tickets"] if t["epic"] == folder] + tree.get("reserved_ids", {}).get(folder, [])
    used = [re.match(r"\d+", str(i)) for i in ids]
    # An entry moved to another folder took its id along; the counter it left keeps that id from coming back.
    floor = load_breakdown(tree["folders"][folder]).get("next_id", 0)
    return max(max((int(m.group()) for m in used if m), default=0) + 1, floor)


def counts(tickets: list[dict]) -> dict:
    out = {"total": len(tickets)}
    for t in tickets:
        out[t["state"]] = out.get(t["state"], 0) + 1
    return out


def status_view(folder: Path, project_root: Path | None = None) -> dict:
    tree = load_tree(folder, validate_root=True)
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
    out.update(container_metadata(folder, project_root, root=tree["root"], tree=tree, epics_out=out.get("epics")))
    return out


def _dedup(items: list[str]) -> list[str]:
    return list(dict.fromkeys(items))


def _strip_fenced_lines(lines: list[str]) -> list[str]:
    """Return lines outside fenced code blocks."""
    out: list[str] = []
    fence_char: str | None = None
    fence_len = 0
    for line in lines:
        if fence_char is not None:
            cm = FENCE_CLOSE_RE.match(line)
            if cm and cm.group(1)[0] == fence_char and len(cm.group(1)) >= fence_len:
                fence_char = None
                fence_len = 0
            continue
        om = FENCE_OPEN_RE.match(line)
        if om:
            tok = om.group(1)
            if tok[0] != "`" or "`" not in om.group(2):
                fence_char = tok[0]
                fence_len = len(tok)
                continue
        out.append(line)
    return out


def _match_declared_id(token: str, *, allow_constraint: bool = False) -> str | None:
    m = DECLARED_ID_RE.match(token)
    if m:
        return m.group(0)
    if allow_constraint:
        cm = LEGACY_CONSTRAINT_RE.match(token)
        if cm:
            return cm.group(0)
    return None


def _section_declared_items(lines: list[str], *, allow_constraint: bool = False) -> list[tuple[str, str]]:
    out: list[tuple[str, str]] = []
    clean_lines = _strip_fenced_lines(lines)
    for i, raw_line in enumerate(clean_lines):
        s = raw_line.strip()
        if not s or s.startswith("#") or TABLE_SEP_RE.match(s):
            continue
        if s.startswith("|"):
            if i + 1 < len(clean_lines) and TABLE_SEP_RE.match(clean_lines[i + 1].strip()):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            first_clean = re.sub(r"[`*]", "", cells[0]).strip() if cells else ""
            first_tok = first_clean.split()[0] if first_clean else ""
            item_id = _match_declared_id(first_tok, allow_constraint=allow_constraint)
            if item_id:
                out.append((item_id, " | ".join(cells)))
            continue
        # Skip indented wrapped continuations and sub-bullets so tokens like SHA-256 are never declared.
        if raw_line.startswith("\t") or (len(raw_line) - len(raw_line.lstrip(" "))) >= 2:
            continue
        cleaned = re.sub(r"^(?:[-*+]|\d+[.)])[ \t]+", "", s)
        no_wrap = re.sub(r"^[`*]+", "", cleaned)
        item_id = _match_declared_id(no_wrap, allow_constraint=allow_constraint)
        if item_id and (DECL_SEP_RE.match(no_wrap[len(item_id) :]) or REQ_TEXT_RE.match(no_wrap)):
            out.append((item_id, cleaned))
    return out


def declared_spec_items(text: str) -> list[tuple[str, str]]:
    """Extract (id, clean_line) items from Requirements, Capabilities, or Capabilities Matrix sections."""
    body = COMMENT_RE.sub("", body_of(text.replace("\r\n", "\n")))
    out: list[tuple[str, str]] = []
    for sec in SPEC_SECTIONS:
        out.extend(_section_declared_items(section_lines(body, sec)))
    return out


def _parked_ids(text: str) -> set[str]:
    body = COMMENT_RE.sub("", body_of(text.replace("\r\n", "\n")))
    notes = "\n".join(section_lines(body, "Notes"))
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


def _container_okrs(text: str, fm: dict | None = None) -> list[str]:
    body = COMMENT_RE.sub("", body_of(text.replace("\r\n", "\n")))
    okrs_lines = "\n".join(section_lines(body, "OKRs"))
    source = okrs_lines if okrs_lines.strip() else "\n".join(section_lines(body, "Done when"))
    found = OKR_RE.findall(source)
    fm_okrs = (
        [str(x) for x in fm["okrs"] if OKR_RE.fullmatch(str(x))] if fm and isinstance(fm.get("okrs"), list) else []
    )
    return _dedup([*found, *fm_okrs])


def _container_invariants(text: str) -> list[str]:
    body = COMMENT_RE.sub("", body_of(text.replace("\r\n", "\n")))
    sec_lines = [*section_lines(body, "Invariants"), *section_lines(body, "Constraints")]
    return _dedup([item_id for item_id, _ in _section_declared_items(sec_lines, allow_constraint=True)])


def _container_spec_meta(
    text: str, fm: dict | None = None
) -> tuple[list[tuple[str, str]], list[str], set[str], set[str], list[str], list[str]]:
    if not text:
        fm_okrs = (
            [str(x) for x in fm["okrs"] if OKR_RE.fullmatch(str(x))] if fm and isinstance(fm.get("okrs"), list) else []
        )
        return [], [], set(), set(), _dedup(fm_okrs), []
    declared_items = declared_spec_items(text)
    declared_ids = _dedup([item_id for item_id, _ in declared_items])
    return (
        declared_items,
        declared_ids,
        set(declared_ids),
        _parked_ids(text),
        _container_okrs(text, fm),
        _container_invariants(text),
    )


def _resolve_declared_id(cover_id: str, declared: set[str]) -> str | None:
    if cover_id in declared:
        return cover_id
    m = SUB_ID_RE.match(cover_id)
    if m and m.group(1) in declared:
        return m.group(1)
    return None


def _resolved_covered_ids(child_covers: list[str], declared: set[str]) -> set[str]:
    return {res for c in child_covers if (res := _resolve_declared_id(c, declared)) is not None}


def _id_resolves(cover_id: str, declared: set[str]) -> bool:
    return _resolve_declared_id(cover_id, declared) is not None


def _governing_invariants(
    folder: Path, declared_invariants: list[str], inherited_invariants: set[str] | None = None
) -> set[str]:
    invs = set(declared_invariants) | (inherited_invariants or set())
    cur = folder / f"{folder.name}.md"
    seen: set[Path] = set()
    while cur.is_file():
        rcur = cur.resolve()
        if rcur in seen:
            break
        seen.add(rcur)
        pf = parent_file(cur)
        if pf is None:
            break
        invs.update(_container_invariants(read_text(pf).replace("\r\n", "\n")))
        cur = pf
    return invs


def _check_child_covers(
    ref: str,
    drift_file: str,
    entry_covers: list[str] | None,
    file_covers: list[str] | None,
    declared_set: set[str],
    covers_drift: list[dict],
    dangling_covers: list[dict],
) -> list[str]:
    eff_covers = file_covers if file_covers is not None else (entry_covers or [])
    if entry_covers is not None and file_covers is not None and sorted(entry_covers) != sorted(file_covers):
        covers_drift.append({"ref": ref, "file": drift_file, "entry": entry_covers, "leaf": file_covers})
    if declared_set and eff_covers:
        missing = [x for x in eff_covers if not _id_resolves(x, declared_set)]
        if missing:
            dangling_covers.append({"ref": ref, "missing": missing})
    return eff_covers


def _norm_ctx_path(raw: str) -> str:
    cleaned = raw.strip().replace("\\", "/")
    if cleaned.startswith("{project-root}/"):
        cleaned = cleaned[len("{project-root}/") :]
    while cleaned.startswith("./"):
        cleaned = cleaned[2:]
    return cleaned.lstrip("/")


def _context_exists(raw_path: str, folder: Path, project_root: Path | None) -> bool:
    if raw_path.startswith(("http://", "https://")):
        return True
    clean = raw_path.split("#", 1)[0].strip()
    if not clean:
        return False
    if clean.startswith("{project-root}"):
        clean = clean.removeprefix("{project-root}").lstrip("/")
        return bool(clean and project_root is not None and (project_root / clean).is_file())
    clean = clean.lstrip("/")
    if not clean:
        return False
    candidates = [folder / clean, tickets_dir(folder) / clean]
    if project_root is not None:
        candidates.insert(0, project_root / clean)
    return any(cand.is_file() for cand in candidates)


def _trace_scope_entries(
    folder: Path,
    own_text: str,
    own_fm: dict,
    root: dict | None,
    tree: dict,
    project_root: Path | None,
    *,
    inherited_invariants: set[str] | None = None,
) -> dict:
    declared_items, declared_ids, declared_set, parked, declared_okrs, declared_invariants = _container_spec_meta(
        own_text, own_fm
    )
    governing_invariants = (
        _governing_invariants(folder, declared_invariants, inherited_invariants) if root is not None else set()
    )

    active = [t for t in in_scope(tree) if t["state"] != "dropped"]
    is_unrefined_stub = bool(root and not root["refined"] and not active)

    if is_unrefined_stub:
        uncovered_ids: list[str] = []
    else:
        all_child_covers = [c for t in active for c in t["covers"]]
        covered_set = _resolved_covered_ids(all_child_covers, declared_set)
        uncovered_ids = [d for d in declared_ids if d not in parked and d not in covered_set]

    dangling_covers: list[dict] = []
    dangling_invariants: list[dict] = []
    covers_drift: list[dict] = []
    missing_context: list[dict] = []
    plan_coverage: list[dict] = []

    for t in active:
        tref = row_ref(t, tree) or t["key"]
        if declared_set:
            missing = [c for c in t["covers"] if not _id_resolves(c, declared_set)]
            if missing:
                dangling_covers.append({"ref": tref, "missing": missing})
        if t.get("entry_covers") is not None and t.get("file_covers") is not None:
            if sorted(t["entry_covers"]) != sorted(t["file_covers"]):
                covers_drift.append(
                    {"ref": tref, "file": t["file"], "entry": t["entry_covers"], "leaf": t["file_covers"]}
                )
        ctx_list = t.get("context", [])
        if ctx_list:
            miss_ctx = [p for p in ctx_list if not _context_exists(p, folder, project_root)]
            if miss_ctx:
                missing_context.append({"ref": tref, "missing": miss_ctx})
        plan_invs: list[str] = []
        if t.get("plan"):
            plan_file = tickets_dir(tree["folders"][t["epic"]]) / t["plan"]
            ptext = read_text(plan_file).replace("\r\n", "\n")
            pvisible = COMMENT_RE.sub("", ptext)
            pfm = parse_frontmatter(ptext, plan_file.name)
            plan_invs = _str_list(pfm.get("invariants"), plan_file.name, "invariants")
            pbody_visible = COMMENT_RE.sub("", body_of(ptext))
            # Skip frontmatter-only plans (such as those created by `tickets.py mark`) until a plan body is written.
            if pbody_visible.strip():
                expected_ids = _dedup([*t.get("covers", []), *t.get("invariants", []), *t.get("okrs", [])])
                missing_ids = [
                    item
                    for item in expected_ids
                    if not re.search(rf"(?<![0-9A-Za-z_.-]){re.escape(item)}(?![0-9A-Za-z_-]|\.[0-9A-Za-z])", pvisible)
                ]
                pbody_unfenced = "\n".join(_strip_fenced_lines(pbody_visible.splitlines()))
                is_compact_receipt = plan_file.name.endswith("-result.md") or (
                    bool(re.search(r"^[ \t]*##[ \t]+Verification & AC Proof\b", pbody_unfenced, re.M))
                    and not re.search(r"^[ \t]*##[ \t]+Frozen Contract\b", pbody_unfenced, re.M)
                )
                if is_compact_receipt:
                    missing_plan_ctx = []
                else:
                    plan_ctx = _str_list(pfm.get("context"), plan_file.name, "context")
                    plan_ctx_norm = {_norm_ctx_path(p) for p in plan_ctx}
                    missing_plan_ctx = [p for p in ctx_list if _norm_ctx_path(p) not in plan_ctx_norm]
                is_legacy_done = (
                    not is_compact_receipt
                    and t["state"] == "done"
                    and "context" not in pfm
                    and not re.search(r"^[ \t]*##[ \t]+Frozen Contract\b", pbody_unfenced, re.M)
                )
                entry_rec = {
                    "ref": tref,
                    "plan": plan_file.name,
                    "missing_ids": missing_ids,
                    "missing_context": missing_plan_ctx,
                }
                if is_legacy_done:
                    entry_rec["legacy_done"] = True
                plan_coverage.append(entry_rec)
        if root is not None:
            claimed_invs = _dedup([*(t.get("invariants") or []), *plan_invs])
            missing_invs = [inv for inv in claimed_invs if inv not in governing_invariants]
            if missing_invs:
                dangling_invariants.append({"ref": tref, "missing": missing_invs})

    okr_coverage: dict[str, dict] = {}
    unmapped_okrs: list[str] = []
    for okr in declared_okrs:
        req_ids = [req_id for req_id, line in declared_items if re.search(rf"\b{re.escape(okr)}\b", line)]
        covering_stories = [
            row_ref(t, tree) or t["key"]
            for t in active
            if req_ids and any(r in _resolved_covered_ids(t["covers"], declared_set) for r in req_ids)
        ]
        claimed_by_stories = [row_ref(t, tree) or t["key"] for t in active if okr in t.get("okrs", [])]
        okr_coverage[okr] = {
            "requirements": req_ids,
            "stories": covering_stories,
            "claimed_by_stories": claimed_by_stories,
        }
        if not is_unrefined_stub and okr not in parked and not covering_stories:
            unmapped_okrs.append(okr)

    clean = (
        not uncovered_ids
        and not dangling_covers
        and not dangling_invariants
        and not covers_drift
        and not unmapped_okrs
        and not missing_context
        and all(
            item.get("legacy_done") or (not item["missing_ids"] and not item["missing_context"])
            for item in plan_coverage
        )
    )
    out = {
        "folder": folder.name,
        "container_type": root["type"] if root else None,
        "declared_ids": declared_ids,
        "parked_ids": sorted(parked),
        "uncovered_ids": uncovered_ids,
        "dangling_covers": dangling_covers,
        "dangling_invariants": dangling_invariants,
        "covers_drift": covers_drift,
        "declared_okrs": declared_okrs,
        "unmapped_okrs": unmapped_okrs,
        "okr_coverage": okr_coverage,
        "declared_invariants": declared_invariants,
        "missing_context": missing_context,
        "plan_coverage": plan_coverage,
        "clean": clean,
    }
    if root is not None:
        out["refined"] = root["refined"]
    return out


def _container_has_okr_story_coverage(container_folder: Path, okr: str, active_tickets: list[dict]) -> bool:
    own = container_folder / f"{container_folder.name}.md"
    if not own.is_file():
        return False
    text = read_text(own).replace("\r\n", "\n")
    items = declared_spec_items(text)
    declared = {item_id for item_id, _ in items}
    req_ids = [req_id for req_id, line in items if re.search(rf"\b{re.escape(okr)}\b", line)]
    if not req_ids:
        return False
    return any(r in _resolved_covered_ids(t["covers"], declared) for t in active_tickets for r in req_ids)


def trace_view(folder: Path, project_root: Path | None = None, *, inherited_invariants: set[str] | None = None) -> dict:
    tree = load_tree(folder, validate_root=True)
    root = tree["root"]
    own = folder / f"{folder.name}.md"
    own_text = read_text(own).replace("\r\n", "\n") if own.is_file() else ""
    own_fm = parse_frontmatter(own_text, f"{folder.name}/{own.name}") if own_text else {}

    if tree["scope"] is not None:
        return _trace_scope_entries(
            folder, own_text, own_fm, root, tree, project_root, inherited_invariants=inherited_invariants
        )

    # Initiative holding [[epic]]s.
    _, declared_ids, declared_set, parked, declared_okrs, declared_invariants = _container_spec_meta(own_text, own_fm)
    governing_invariants = (
        _governing_invariants(folder, declared_invariants, inherited_invariants)
        if root is not None
        else set(inherited_invariants or set())
    )

    listed = load_breakdown(folder).get("epic", [])
    listed_by_slug = {e["slug"]: e for e in listed}
    ordered_slugs = [e["slug"] for e in listed] + [s for s in sorted(tree["containers"]) if s not in listed_by_slug]

    active_child_covers: list[str] = []
    dangling_covers: list[dict] = []
    covers_drift: list[dict] = []
    epics_out: list[dict] = []
    epic_claims: dict[str, list[dict]] = {okr: [] for okr in declared_okrs}

    for slug in ordered_slugs:
        entry = listed_by_slug.get(slug)
        c = tree["containers"].get(slug)
        if c is not None and c["status"] == "dropped":
            continue
        entry_covers = [str(x) for x in entry.get("covers", [])] if entry else None
        file_covers = c["covers"] if c is not None else None
        active_child_covers.extend(
            _check_child_covers(
                slug, f"{slug}/{slug}.md", entry_covers, file_covers, declared_set, covers_drift, dangling_covers
            )
        )

        epic_dir = tree["folders"].get(slug)
        epic_okrs_claimed = set(str(x) for x in entry.get("okrs", [])) if entry else set()
        if epic_dir is not None and c is not None:
            epic_okrs_claimed.update(c.get("okrs", []))
            epic_raw = read_text(epic_dir / f"{slug}.md").replace("\r\n", "\n")
            epic_body = COMMENT_RE.sub("", body_of(epic_raw))
            epic_okrs_claimed.update(
                OKR_RE.findall(
                    "\n".join(
                        [
                            *section_lines(epic_body, "OKRs"),
                            *section_lines(epic_body, "Done when"),
                            *(line for _, line in declared_spec_items(epic_raw)),
                        ]
                    )
                )
            )
            epic_fm = parse_frontmatter(epic_raw, f"{slug}/{slug}.md")
            epic_tree = {**tree, "root": c, "scope": slug}
            epics_out.append(
                _trace_scope_entries(
                    epic_dir,
                    epic_raw,
                    epic_fm,
                    c,
                    epic_tree,
                    project_root,
                    inherited_invariants=governing_invariants,
                )
            )

        epic_tickets = [t for t in tree["tickets"] if t["epic"] == slug and t["state"] != "dropped"]
        has_stories = bool(epic_tickets)
        for okr in declared_okrs:
            if okr in epic_okrs_claimed:
                epic_claims[okr].append(
                    {
                        "slug": slug,
                        "refined": bool(c["refined"]) if c is not None else False,
                        "has_stories": has_stories,
                        "story_covered": (
                            _container_has_okr_story_coverage(epic_dir, okr, epic_tickets)
                            if epic_dir is not None and c is not None
                            else False
                        ),
                    }
                )

    covered_set = _resolved_covered_ids(active_child_covers, declared_set)
    uncovered_ids = [d for d in declared_ids if d not in parked and d not in covered_set]
    unmapped_okrs: list[str] = []
    okr_coverage: dict[str, dict] = {}
    for okr in declared_okrs:
        claims = epic_claims[okr]
        claiming_slugs = [item["slug"] for item in claims]
        story_covered_epics = [item["slug"] for item in claims if item["story_covered"]]
        okr_coverage[okr] = {"epics": claiming_slugs, "story_covered_epics": story_covered_epics}
        if okr not in parked:
            if not claims:
                unmapped_okrs.append(okr)
            else:
                all_ready_to_check = all(item["refined"] and item["has_stories"] for item in claims)
                if all_ready_to_check and not story_covered_epics:
                    unmapped_okrs.append(okr)

    clean = (
        not uncovered_ids
        and not dangling_covers
        and not covers_drift
        and not unmapped_okrs
        and all(e["clean"] for e in epics_out)
    )
    return {
        "folder": folder.name,
        "container_type": root["type"] if root else None,
        "declared_ids": declared_ids,
        "parked_ids": sorted(parked),
        "uncovered_ids": uncovered_ids,
        "dangling_covers": dangling_covers,
        "covers_drift": covers_drift,
        "declared_okrs": declared_okrs,
        "unmapped_okrs": unmapped_okrs,
        "okr_coverage": okr_coverage,
        "declared_invariants": declared_invariants,
        "epics": epics_out,
        "clean": clean,
    }


def parent_trace_view(
    folder: Path,
    project_root: Path | None = None,
    seen: set[Path] | None = None,
    *,
    inherited_invariants: set[str] | None = None,
) -> dict:
    seen = set() if seen is None else seen
    view, _, child_paths, root = _parent_data(folder, seen, skip_dropped_children=True)
    branch_seen = seen | {folder.resolve()}
    own = folder / f"{folder.name}.md"
    own_text = read_text(own).replace("\r\n", "\n") if own.is_file() else ""
    own_fm = parse_frontmatter(own_text, f"{folder.name}/{own.name}") if own_text else {}

    _, declared_ids, declared_set, parked, declared_okrs, declared_invariants = _container_spec_meta(own_text, own_fm)
    governing_invariants = (
        _governing_invariants(folder, declared_invariants, inherited_invariants)
        if root is not None
        else set(inherited_invariants or set())
    )

    listed = load_breakdown(folder).get("initiative", [])
    listed_by_slug = {e["slug"]: e for e in listed}

    active_child_covers: list[str] = []
    dangling_covers: list[dict] = []
    covers_drift: list[dict] = []
    initiatives_out: list[dict] = []
    okr_claims: dict[str, list[str]] = {okr: [] for okr in declared_okrs}
    okr_claim_details: dict[str, list[tuple[bool, bool]]] = {okr: [] for okr in declared_okrs}

    for r in view["initiatives"]:
        if r.get("status") == "dropped":
            continue
        slug = r["slug"]
        entry = listed_by_slug.get(slug)
        child = child_paths.get(slug)
        entry_covers = [str(x) for x in entry.get("covers", [])] if entry else None
        child_fm = None
        if child is not None and (child / f"{child.name}.md").is_file():
            child_raw = read_text(child / f"{child.name}.md").replace("\r\n", "\n")
            child_fm = parse_frontmatter(child_raw, f"{child.name}/{child.name}.md")
        file_covers = (
            _str_list(child_fm.get("covers"), f"{slug}.md", "covers")
            if child_fm is not None and "covers" in child_fm
            else None
        )
        active_child_covers.extend(
            _check_child_covers(
                slug, f"{slug}/{slug}.md", entry_covers, file_covers, declared_set, covers_drift, dangling_covers
            )
        )
        child_okrs = set(str(x) for x in entry.get("okrs", [])) if entry else set()
        if child_fm is not None:
            child_okrs.update(_str_list(child_fm.get("okrs"), f"{slug}.md", "okrs"))
        child_trace = None
        if child is not None:
            child_trace = (
                parent_trace_view(child, project_root, branch_seen, inherited_invariants=governing_invariants)
                if is_parent(child)
                else trace_view(child, project_root, inherited_invariants=governing_invariants)
            )
            initiatives_out.append(child_trace)
            child_okrs.update(child_trace.get("declared_okrs", []))
        if child_trace is None:
            has_children = False
        elif "initiatives" in child_trace:
            has_children = bool(child_trace["initiatives"])
        elif "epics" in child_trace:
            has_children = bool(child_trace["epics"])
        else:
            active_stories = r.get("counts", {}).get("total", 0) - r.get("counts", {}).get("dropped", 0)
            has_children = active_stories > 0
        child_active_tickets: list[dict] | None = None
        for okr in declared_okrs:
            if okr in child_okrs:
                okr_claims[okr].append(slug)
                downstream_ok = False
                if has_children and child_trace is not None:
                    cov_entry = child_trace.get("okr_coverage", {}).get(okr)
                    if "initiatives" in child_trace:
                        downstream_ok = okr not in child_trace.get("unmapped_okrs", []) and bool(cov_entry)
                    elif "epics" in child_trace:
                        downstream_ok = okr not in child_trace.get("unmapped_okrs", []) and bool(
                            cov_entry and cov_entry.get("epics")
                        )
                    else:
                        if cov_entry is not None:
                            downstream_ok = bool(cov_entry.get("stories"))
                        elif child is not None:
                            if child_active_tickets is None:
                                child_active_tickets = [
                                    t for t in in_scope(load_tree(child)) if t["state"] != "dropped"
                                ]
                            downstream_ok = _container_has_okr_story_coverage(child, okr, child_active_tickets)
                okr_claim_details[okr].append((has_children, downstream_ok))

    covered_set = _resolved_covered_ids(active_child_covers, declared_set)
    uncovered_ids = [d for d in declared_ids if d not in parked and d not in covered_set]
    unmapped_okrs: list[str] = []
    for okr in declared_okrs:
        if okr in parked:
            continue
        details = okr_claim_details[okr]
        if not details:
            unmapped_okrs.append(okr)
        elif all(has_ch for has_ch, _ in details) and not any(ds for _, ds in details):
            unmapped_okrs.append(okr)
    clean = (
        not uncovered_ids
        and not dangling_covers
        and not covers_drift
        and not unmapped_okrs
        and all(c["clean"] for c in initiatives_out)
    )
    return {
        "folder": folder.name,
        "container_type": root["type"] if root else None,
        "declared_ids": declared_ids,
        "parked_ids": sorted(parked),
        "uncovered_ids": uncovered_ids,
        "dangling_covers": dangling_covers,
        "covers_drift": covers_drift,
        "declared_okrs": declared_okrs,
        "unmapped_okrs": unmapped_okrs,
        "okr_coverage": okr_claims,
        "declared_invariants": declared_invariants,
        "initiatives": initiatives_out,
        "clean": clean,
    }


def cmd_trace(args) -> dict:
    folder = _folder(args)
    root = project_root_for(args, folder)
    view = parent_trace_view if is_parent(folder) else trace_view
    return with_backlog(args, view(folder, root), lambda b: trace_view(b, root))


def cmd_status(args) -> dict:
    folder = _folder(args)
    root = project_root_for(args, folder)
    store = store_name(root, include_workspace=not getattr(args, "no_workspace", False))
    view = parent_status_view if is_parent(folder) else status_view
    return with_backlog(args, {"store": store, **view(folder, root)}, lambda b: status_view(b, root))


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
    m = CROSS_RE.match(ref)
    if m:
        slug = {i: s for s, i in tree["epic_ids"].items()}.get(_id(m.group(1)))
        hits = [t for t in tickets if slug and t["epic"] == slug and t["id"] == _id(m.group(2))]
    elif _id(ref) is not None and tree["scope"]:
        hits = [t for t in tickets if t["epic"] == tree["scope"] and t["id"] == _id(ref)]
    if not hits and isinstance(_id(ref), str):
        # An id with a letter names its ticket in any epic before the words of a title can match it.
        hits = [t for t in tickets if t["id"] == _id(ref)]
    for pool in (in_scope(tree), tickets):
        if not hits:
            hits = [t for t in pool if t["file"] and low in (t["file"].lower(), t["file"][:-3].lower())]
    if not hits:
        hits = [t for t in tickets if t["tracker_id"] and low == t["tracker_id"].lower()]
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
    folder = _folder(args)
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
        "store": store_name(project_root_for(args, folder), include_workspace=not args.no_workspace),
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


def section_lines(text: str, name: str) -> list[str]:
    """The lines under a `## <name>` heading, up to the next heading (case-insensitive heading match)."""
    out, inside = [], False
    target = name.strip().lower()
    fence_char: str | None = None
    fence_len = 0
    for line in text.split("\n"):
        if fence_char is not None:
            cm = FENCE_CLOSE_RE.match(line)
            if cm and cm.group(1)[0] == fence_char and len(cm.group(1)) >= fence_len:
                fence_char = None
                fence_len = 0
            continue
        om = FENCE_OPEN_RE.match(line)
        if om:
            tok = om.group(1)
            if tok[0] != "`" or "`" not in om.group(2):
                fence_char = tok[0]
                fence_len = len(tok)
                continue
        if line.startswith("#"):
            if inside and re.match(r"^#{1,2}[ \t]+", line.strip()):
                break
            hm = re.match(r"^##[ \t]+(.+?)[ \t]*$", line.strip())
            if hm and hm.group(1).strip().lower() == target:
                inside = True
                continue
        if inside:
            out.append(line)
    return out


def tracker_body(path: Path) -> dict:
    """The title and body Publish sends for a ticket file; see the `body` command's help."""
    text = read_text(path).replace("\r\n", "\n")
    fm = parse_frontmatter(text, path.name)
    lines = body_of(text).split("\n")
    heading = next((i for i, line in enumerate(lines) if line.startswith("# ")), None)
    title = str(fm.get("title") or "") or (lines[heading][2:].strip() if heading is not None else "")
    description = next((i for i, line in enumerate(lines) if line.strip() == "## Description"), None)
    for i in sorted({heading, description} - {None}, reverse=True):
        del lines[i : i + (2 if i + 1 < len(lines) and not lines[i + 1].strip() else 1)]
    covers = fm.get("covers", "")
    if covers == "":
        covers = []
    if not isinstance(covers, list):
        raise TicketError(f"{path.name}: covers must be a list")
    added = []
    if covers:
        parent = parent_file(path)
        if parent is None:
            raise TicketError(f"{path.name}: covers {', '.join(map(str, covers))} but no parent file holds them")
        parent_text = read_text(parent).replace("\r\n", "\n")
        spec_by_id: dict[str, str] = {}
        for item_id, line in declared_spec_items(parent_text):
            spec_by_id.setdefault(item_id, line)
        spec_ids = set(spec_by_id)
        parent_body = COMMENT_RE.sub("", body_of(parent_text))
        legacy_items: list[str] = []
        for raw_line in _strip_fenced_lines(section_lines(parent_body, "Requirements")):
            cleaned = re.sub(r"^(?:[-*+]|\d+[.)])[ \t]+", "", raw_line.strip())
            if not cleaned:
                continue
            no_wrap = re.sub(r"^[`*]+", "", cleaned)
            if DECLARED_ID_RE.match(no_wrap):
                continue
            legacy_items.append(cleaned)
        missing = []
        for c in map(str, covers):
            resolved_id = _resolve_declared_id(c, spec_ids)
            hit = spec_by_id[resolved_id] if resolved_id is not None else None
            if hit is None:
                hit = next(
                    (x for x in legacy_items if re.match(rf"{re.escape(c)}(?![0-9A-Za-z_-]|\.[0-9A-Za-z])", x)),
                    None,
                )
            if hit is None:
                missing.append(c)
            else:
                added.append(f"- covers — {hit}")
        if missing:
            raise TicketError(
                f"{path.name}: covers {', '.join(missing)}, which {parent.name}'s Requirements or Capabilities does not hold",
                missing=missing,
            )
    if added:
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
    return {"file": str(path), "title": title, "body": "\n".join(lines).strip("\n") + "\n"}


def cmd_body(args) -> dict:
    if args.body_path is not None:
        return tracker_body(args.body_path)
    t, tree = locate(args, _folder(args), args.ref)
    if not t["file"]:
        raise TicketError(f"{ref_name(t, tree)} has no leaf file yet; `tickets.py pull` writes it")
    return tracker_body(tickets_dir(tree["folders"][t["epic"]]) / t["file"])


def ref_name(t: dict, tree: dict) -> str:
    return f"{t['file'] or t['id']} in {t['epic']}"


def cmd_pull(args) -> dict:
    folder = _folder(args)
    tree = load_tree(folder)
    n = _id(args.id)
    t = next((t for t in in_scope(tree) if t["epic"] == folder.name and t["id"] == n), None)
    if n is None or t is None:
        raise TicketError(f"{shown(folder)}/{BREAKDOWN} has no entry {args.id}")
    if t["file"]:
        raise TicketError(f"entry {args.id} is already pulled: {t['file']}")
    path = write_leaf(t, tree, project_root_for(args, folder))
    return {"file": path.name, "refine": t["refine"]}


def parent_reference(folder: Path, root: Path | None) -> str:
    """The epic file as a leaf's `- parent —` reference names it."""
    epic_file = folder / f"{folder.name}.md"
    try:
        return Path(os.path.relpath(epic_file, root)).as_posix() if root else epic_file.as_posix()
    except ValueError:  # another drive on Windows
        return epic_file.as_posix()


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


def edit_frontmatter(path: Path, values: dict) -> str:
    """Set frontmatter values in a file, keeping its other lines, its line endings and byte-order mark; an empty
    value removes the field. Returns the new text."""
    raw = path.read_bytes()
    text = raw.decode("utf-8-sig").replace("\r\n", "\n")
    before = parse_frontmatter(text, path.name)
    try:
        block, body = frontmatter.split(text)
    except ValueError:
        raise TicketError("ticket has no frontmatter") from None
    head = text[: text.index("\n") + 1]
    closing = text[len(head) + len(block) : len(text) - len(body)]
    changed = {k: v for k, v in values.items() if v != ""}
    # An edit the other fields do not survive, such as removing an anchor another field names, is refused.
    try:
        block = frontmatter.set_fields(block, {}, tuple(k for k in values if k not in changed))
        for key, value in changed.items():  # one at a time, so a new field goes last
            block = frontmatter.set_fields(block, {key: value})
        text = head + block + closing + body
        ok = parse_frontmatter(text, path.name) == {k: v for k, v in before.items() if k not in values} | changed
    except (ValueError, TicketError):
        ok = False
    if not ok:
        raise TicketError(f"{path.name}: {', '.join(values)} cannot be edited in place; edit the frontmatter by hand")
    write_atomic(path, encode_like(text, raw))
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
    """Freeze path arguments before locking; command reads still happen under the lock."""
    if args.func == cmd_move:
        args.src, args.to = str(locate_dir(args, args.src)), str(locate_dir(args, args.to))
        folders = [Path(args.src), Path(args.to)]
    else:
        if args.func == cmd_body:
            # Freeze the path vs. reference decision even if a concurrent move changes file existence.
            path = Path(args.ref)
            if path.suffix == ".md" and path.is_file() and (args.dir is None or len(path.parts) > 1):
                args.body_path = path.resolve()
                return {physical_store(args.body_path.parent)}
            args.body_path = None
        folder = _folder(args)
        args.dir = str(folder)
        folders = [folder]
        if getattr(args, "backlog", None):
            folders.append(args.backlog)
    return {physical_store(p) for p in folders}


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


def rollback(undo, cause, moved=None):
    """Undo successful publications only. Retain a moved file until its source is restored."""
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
        raise TicketError(f"{cause}; rollback incomplete: {errors}") from cause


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
    folder = _folder(args)
    store = store_name(project_root_for(args, folder), include_workspace=not getattr(args, "no_workspace", False))
    if store != "repo" and (not args.receipt_only or args.assignee is not None or args.status in ("done", "dropped")):
        raise StoreRefusal(
            f"store is {store}: use the store's write verb for board changes, --receipt-only for build progress"
        )
    t, tree = locate(args, folder, args.ref)
    path = plan_path(t, tree)
    blocked = {"blocked_at": "", "blocked_reason": ""}
    if args.blocked is not None:
        blocked = {"blocked_at": quoted(date.today().isoformat()), "blocked_reason": quoted(args.blocked)}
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
            **blocked,
        }
        text = frontmatter.dump({k: v for k, v in fields.items() if v != ""})
        data = text.encode("utf-8")  # before the file is opened, so a failure leaves no empty plan
        try:
            write_atomic(path, data, create=True)
        except FileExistsError:
            raise TicketError(f"{path.name} exists already and is not the plan for {ref_name(t, tree)}") from None
    else:
        values = {"status": args.status, **blocked}
        if args.assignee is not None:
            values["assignee"] = quoted(args.assignee)
        if baseline:
            existing_fm = parse_frontmatter(read_text(path), path.name)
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


def _mirror_values(item: dict, where: str) -> dict[str, str]:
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
    hits = [t for t in tree["tickets"] if t["tracker_id"] and t["tracker_id"].lower() == tracker_id.lower()]
    if not hits:
        raise NoMatch(f"no ticket carries tracker_id {tracker_id!r}")
    if len(hits) > 1:
        raise TicketError(f"tracker_id {tracker_id!r} is on more than one ticket")
    return hits[0]


def container_named(tree: dict, name: str, by_ref: bool) -> dict | None:
    """The container whose tracker id, or with a `ref` whose folder, is `name`: its folder and its file's status."""
    low = name.lower()
    for folder in [*tree["folders"].values(), *([tree["initiative"]] if tree["initiative"] else [])]:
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


def mirror_store(args, folder: Path) -> tuple[Path | None, dict]:
    root = project_root_for(args, folder)
    config = store_config(root, include_workspace=not args.no_workspace)
    if config.get("store", "repo") == "repo":
        raise StoreRefusal("store is repo: there is no tracker to mirror")
    return root, config


def readback_state(row: dict, state: str, config: dict) -> str:
    """A shared Started column cannot distinguish active work from a finished build."""
    statuses = config.get("status", {})
    if state == "in-progress" and row.get("status") in ("built", "in-review"):
        if statuses.get("review") and statuses["review"] == statuses.get("in-progress"):
            return "review"
    return state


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
    for row, path in files:
        parent, parent_id = parent_file(path), ""
        while parent and not parent_id:
            parent_id = load_container(parent.parent)["tracker_id"]
            parent = parent_file(parent)
        fields = tracker_body(path)
        del fields["file"]
        fields.update(
            parent=parent_id,
            after=[ids[k] for k in row.get("after", [])],
            tracker_status=row.get("state") or row["status"] or "backlog",
            assignee=row["assignee"],
        )
        yield row, fields


def cmd_reconcile(args) -> dict:
    """Compare a scoped listing without contacting the tracker or changing the tree."""
    folder = _folder(args)
    tree = load_tree(folder, validate_root=True)
    config = store_config(project_root_for(args, folder), include_workspace=not args.no_workspace)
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

    missing, changed, unknown, seen = [], {}, {}, set()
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
        for field, want in expected.items():
            got = item.get(field)
            if got is None or (field == "after" and "" in want):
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
            elif field == "tracker_status":
                got = readback_state(row, got, config)
            if got != want:
                changed.setdefault(tid, []).append(field)
    report = {
        "missing": missing,
        "extra": [remote[k]["tracker_id"] for k in sorted(remote.keys() - seen - duplicates)],
        "duplicates": [remote[k]["tracker_id"] for k in sorted(duplicates)],
        "changed": changed,
        "unknown": unknown,
        "problems": tree["problems"],
    }
    return {"folder": folder.name, "complete": complete, "clean": complete and not any(report.values()), **report}


def cmd_mirror(args) -> dict:
    """Write tracker fields to leaf files, never the build's status."""
    folder = _folder(args)
    root, config = mirror_store(args, folder)
    items = args.input_data
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise TicketError("mirror reads a JSON array of objects on stdin")
    folders, trees = [folder], [load_tree(folder)]
    if getattr(args, "backlog", None):
        try:
            trees.append(load_tree(args.backlog))
            folders.append(args.backlog)
        except (TicketError, OSError, ValueError):  # a backlog that cannot be read holds no match
            pass
    work, unmatched, containers, seen = [], [], [], set()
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
        hit = miss = container = None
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
            hit = (t, tree)
            break
        if hit is None:
            if container:
                # A container's file is Sofia's to edit; the row shows what the tracker says against it.
                containers.append({"ref": name, **container, "tracker_status": item.get("tracker_status", "")})
            else:
                unmatched.append({"ref": name, "error": str(miss)})
            continue
        if id(hit[0]) in seen:
            raise TicketError(f"{where}: {ref_name(*hit)} is named twice")
        seen.add(id(hit[0]))
        if "ref" not in item:
            values.pop("tracker_id")  # This is the lookup key, not a new binding.
        if "tracker_status" in values:
            values["tracker_status"] = readback_state(hit[0], values["tracker_status"], config)
        work.append((*hit, values))
    undo, mirrored = {}, []
    try:
        for t, tree, values in work:
            pulled = not t["file"]
            if pulled:
                path = write_leaf(t, tree, root)
                undo[path] = None
            else:
                path = tickets_dir(tree["folders"][t["epic"]]) / t["file"]
                original = path.read_bytes()
            edit_frontmatter(path, values)
            if not pulled:
                undo[path] = original
            ref_out = row_ref(t, tree) if tree is trees[0] else path.name
            mirrored.append({"ref": ref_out, "file": path.name, "pulled": pulled, "set": sorted(values)})
        for f in folders:
            load_tree(f)
    except (TicketError, OSError, ValueError) as e:
        rollback(undo, e)
        # The discovery procedure needs `unmatched` even when a known ticket's `after` named one of them.
        raise TicketError(f"nothing was mirrored: {e}", **({"unmatched": unmatched} if unmatched else {})) from e
    return {
        "folder": folder.name,
        "store": config["store"],
        "mirrored": mirrored,
        "containers": containers,
        "unmatched": unmatched,
    }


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


def list_text(values: list) -> str:
    """A list as `tickets.toml` reads it back: numbers bare, strings quoted."""
    return "[" + ", ".join(str(v) if isinstance(v, int) else json.dumps(v, ensure_ascii=False) for v in values) + "]"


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
    return block[: m.start()] + m.group(1) + list_text(new) + m.group(3) + block[m.end() :]


NOTES_LINE_RE = re.compile(r"^[ \t]*notes[ \t]*=.*$", re.M)
NOTES_HEADING_RE = re.compile(r"^## Notes[ \t]*$", re.M)
HEADING_RE = re.compile(r"^#{1,2} ", re.M)


def cmd_note(args) -> dict:
    """Append a note to a ticket no build has started: its entry's `notes`, or its leaf file's `## Notes`."""
    folder = _folder(args)
    store = store_name(project_root_for(args, folder), include_workspace=not getattr(args, "no_workspace", False))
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
        new = block[: m.start()] + f"notes = {list_text(notes)}" + block[m.end() :]
    else:
        body = block.rstrip("\n")
        new = f"{body}\nnotes = {list_text(notes)}\n{block[len(body) + 1 :]}"
    try:
        ok = parse_table(new)[1] == {**row, "notes": notes}
    except tomllib.TOMLDecodeError:
        ok = False
    if not ok:
        raise TicketError(f"{where}: entry {t['id']}'s `notes` must sit on one line to be added to")
    tables[i] = new
    write_atomic(path, encode_like(head + "".join(tables), path.read_bytes()))
    return {"ticket": ref_name(t, tree), "file": str(path), "note": note}


ENTRY_TEXT = ("title", "description", "verify", "unknown")
ENTRY_LISTS = ("covers", "okrs", "invariants", "context", "references", "notes")
ENTRY_FLAGS = ("hitl", "refine", "plan_checkpoint", "done_checkpoint")
ENTRY_KEYS = ("type", "title", "description", "verify", "covers", "okrs", "invariants", "context", "after", "hitl",
              "risk", "estimate", "unknown", "references", "notes", "refine", "plan_checkpoint", "done_checkpoint")  # fmt: skip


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
        if key in ENTRY_TEXT or key in ("type", "risk"):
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
        if isinstance(v, list):
            text = list_text(v)
        elif isinstance(v, bool):
            text = "true" if v else "false"
        else:
            text = json.dumps(v, ensure_ascii=False)
        lines.append(f"{key} = {text}")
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
    folder = locate_dir(args, args.dir)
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
    src, dest = locate_dir(args, args.src), locate_dir(args, args.to)
    root = project_root_for(args, src)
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
            original = path.read_bytes()
            edit_frontmatter(path, values)
            undo[path] = original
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

PARENT_HELP = """A program (`type: program`) or parent initiative (`[[initiative]]` in `tickets.toml`) works
only with status and next; the other commands want one of its child initiatives."""

HELP = {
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
`backlog/`), `has_spec`, `unadopted_runs` (`[{{path, template, status}}]`), `companions`
(`[{{path, template}}]`), `unrefined_epics`, `ready_entries`, and `open_questions_count`. `template` comes
from frontmatter `template:` (checking a companion's sibling primary doc before prefix fallback).

On a program or parent initiative: `initiatives`, one row per listed child initiative in build order then
any unlisted `tickets/initiative-*` folder, each with `id`, `slug`, `title`, `after` (as `[{{initiative,
needs}}]`), `folder` (null until found in `tickets/` or beside a legacy parent), and `waiting_on`, the
initiatives it is after whose file is not `status: done`; a row with a folder also has that file's `status`
and `counts`, its tickets by state. `order_conflict` lists an initiative after one later in build order.
`counts` aggregates all existing children, `has_spec`/`unadopted_runs`/`companions` stay container-local,
and `unrefined_epics` (`<child>/<epic>`), `ready_entries` (`<child>/<ref>`), and `open_questions_count`
roll up across open children (`waiting_on`-blocked children excluded from `ready_entries`).""",
    "trace": f"""Trace requirement coverage, covers drift, OKRs, context files, and plan alignment.

{DIR_HELP} With no <dir>, `backlog` holds the same trace view of the backlog folder.

Output: `declared_ids`, `parked_ids`, `uncovered_ids`, `dangling_covers`, `covers_drift`,
`declared_okrs`, `unmapped_okrs`, `okr_coverage`, `declared_invariants`, `missing_context`,
`plan_coverage`, child `epics` / `initiatives` rollups when applicable, and `clean`.""",
    "find": f"""The one ticket a reference names.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}
{REF_HELP}

Output: the ticket's row, `store` and any `problems` including unlinked results; its entry's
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

The body is the file without its frontmatter, its first `# ` line, or its `## Description` heading. Each
`covers` id adds `- covers — <the line>` to the end of References, the line being the one in the parent's
Requirements that starts with that id, its list marker dropped. A covered id the parent's Requirements
lacks is an error naming it under `missing`. The file is not changed.

Output: `file` (absolute path), `title` (the frontmatter's, else the `# ` line's), and `body`.""",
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
`blocked_reason`; without it both are cleared.""",
    "reconcile": f"""Compare published tickets and containers with a scoped tracker listing. Read only.

{DIR_HELP}
{PARENT_HELP}

--tracker FILE (default: stdin) takes a JSON object with `complete` (true only after all pages and
missing IDs were checked) and `items`. Each item has a `tracker_id`, full `title` and `body`, `parent`
(tracker ID), `after` (blocking tracker IDs), `assignee` and `tracker_status` ({", ".join(STATES)}).
Use "" or [] for known empty values. Omit unreadable fields. Include just the ID for an inaccessible
ticket. Use the same scope as the folder, including closed items. Check backlog separately.

`changed` and `unknown` list fields by ID. `missing`, `extra` and `duplicates` list IDs. Exit 0 means the
comparison ran. Only `clean: true` means the complete listing matched without problems.""",
    "mirror": f"""Write what a tracker returned into leaf files. Tracker stores only.

{DIR_HELP}
{PARENT_HELP}
{BACKLOG_HELP}

Stdin is a JSON array, one object per ticket: `ref` (or `tracker_id` alone, which matches only a ticket
that already carries that id) and any of `tracker_id`, `remote`, `tracker_status` ({", ".join(STATES)}),
`assignee`, and `after` (a list: a number is a sibling's id, a string any other prerequisite form, a
tracker id included). Only the keys given are written, an empty string removes the line, and `status` is
never written. An entry with no leaf file is pulled first. A published container, named by its folder or
its tracker id, is listed under `containers` with its file's `status` and the `tracker_status` given, and
nothing is written to it. A ticket the tree does not hold is listed under `unmatched` and the rest are
written; values that would leave the tree unreadable write nothing, and the error then still lists
`unmatched`.""",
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
`description`, `verify`, `unknown`, and `risk` (low, medium, high) are strings; `covers`, `references`,
and `notes` lists of strings; `after` a list whose numbers are sibling ids and whose strings are any
other prerequisite form; `hitl`, `refine`, `plan_checkpoint`, and `done_checkpoint` booleans; `estimate`
a number or a string. Any other key, `id` included, is refused.

The entry takes the folder's next id (as status reports `next_id`) and goes last, its keys in the
template's order. An `after` naming nothing, or one that makes a cycle, writes nothing.

Output: `folder`, `id`, `ref` (as find on the initiative resolves it), and `entry`, the table written.""",
    "move": f"""Move an entry to another folder, with its leaf file and plan.

<from> and <to> are folders as <dir> is for the other commands; <ref> names an entry in <from>.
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
        help="project holding _bmad/; default: walk up from the ticket folder, or the working directory with no folder",
    )
    parser.add_argument(
        "--no-workspace",
        action="store_true",
        help="resolve only the current repository's own _bmad/ without inheriting an outer workspace root",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser(
        "next",
        help="tickets whose prerequisites are done or in review, by state",
        description=HELP["next"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("--synced", action="store_true", help="tracker status was mirrored just now")
    p.set_defaults(func=cmd_next)
    p = sub.add_parser("status", help="every ticket resolved", description=HELP["status"], formatter_class=raw)
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser(
        "trace",
        help="requirement, OKR, context, and plan traceability report",
        description=HELP["trace"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.set_defaults(func=cmd_trace)
    p = sub.add_parser("find", help="the one ticket a reference names", description=HELP["find"], formatter_class=raw)
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("ref")
    p.set_defaults(func=cmd_find)
    p = sub.add_parser(
        "body", help="the title and body published to a tracker", description=HELP["body"], formatter_class=raw
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("ref", help="a ticket reference, or a path to a ticket file")
    p.set_defaults(func=cmd_body)
    p = sub.add_parser("pull", help="write an entry's leaf file", description=HELP["pull"], formatter_class=raw)
    p.add_argument("dir")
    p.add_argument("id")
    p.set_defaults(func=cmd_pull)
    p = sub.add_parser(
        "mark",
        help="record local build progress (tracker stores require --receipt-only)",
        description=HELP["mark"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("ref")
    p.add_argument("status", choices=STATUSES)
    p.add_argument("--receipt-only", action="store_true", help="record build progress locally on a tracker store")
    p.add_argument("--assignee")
    p.add_argument("--baseline", metavar="SHA", help="set baseline_revision when not already recorded")
    p.add_argument(
        "--blocked", metavar="REASON", help="set blocked_at to today and blocked_reason; else both are cleared"
    )
    p.set_defaults(func=cmd_mark)
    p = sub.add_parser(
        "reconcile",
        help="compare published tickets with a tracker listing without writing",
        description=HELP["reconcile"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("--tracker", default="-", metavar="FILE", help="JSON listing (default: - for stdin)")
    p.set_defaults(func=cmd_reconcile)
    p = sub.add_parser(
        "mirror",
        help="write what a tracker returned into leaf files (tracker stores only)",
        description=HELP["mirror"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.set_defaults(func=cmd_mirror)
    p = sub.add_parser(
        "note",
        help="add a note to a ticket no build has started (repo store only)",
        description=HELP["note"],
        formatter_class=raw,
    )
    p.add_argument("dir", nargs="?", help="default: the active initiative")
    p.add_argument("ref")
    p.add_argument("text")
    p.set_defaults(func=cmd_note)
    p = sub.add_parser(
        "add", help="append an entry to a folder's tickets.toml", description=HELP["add"], formatter_class=raw
    )
    p.add_argument("dir")
    p.set_defaults(func=cmd_add)
    p = sub.add_parser(
        "move",
        help="move an entry, its leaf file, and its plan to another folder",
        description=HELP["move"],
        formatter_class=raw,
    )
    p.add_argument("src", metavar="from", help="the folder holding the entry")
    p.add_argument("ref")
    p.add_argument("to", help="the folder it goes to")
    p.set_defaults(func=cmd_move)
    args = parser.parse_args()
    try:
        load_shared(args)
        stores = command_stores(args)
        if args.func == cmd_mirror:
            mirror_store(args, Path(args.dir))  # Refuse repo stores without waiting for stdin.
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
