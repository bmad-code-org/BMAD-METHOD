import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unicodedata
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[3] / "skills/method/bmod-method/scripts/tickets.py"
CONFIG_UTILS = SCRIPT.parents[3] / "core-tools" / "bmad" / "scripts" / "config_utils.py"
FRONTMATTER = CONFIG_UTILS.with_name("frontmatter.py")


def ticket(
    status,
    ticket_id=None,
    after="[]",
    hitl="false",
    tracker_id='""',
    assignee='""',
    blocked_at=None,
    blocked_reason=None,
    kind="story",
    refined="false",
    tracker_status=None,
):
    lines = ["---"]
    if ticket_id is not None:
        lines.append(f"id: {ticket_id}")
    lines += [
        f"tracker_id: {tracker_id}",
        'remote: ""',
        f"type: {kind}",
        'title: "x"',
        "parent: epic-cart",
        "covers: [R1]",
        f"after: {after}",
        f"assignee: {assignee}",
    ]
    if status:
        lines.append(f"status: {status}")
    if tracker_status:
        lines.append(f"tracker_status: {tracker_status}")
    lines += [
        f"refined: {refined}",
        f"hitl: {hitl}",
        "risk: low",
    ]
    if blocked_at:
        lines.append(f'blocked_at: "{blocked_at}"')
    if blocked_reason:
        lines.append(f'blocked_reason: "{blocked_reason}"')
    lines += ["---", "", "# x", ""]
    return "\n".join(lines)


def plan(ticket_id, status=None, assignee=None, blocked_at=None, blocked_reason=None):
    """A plan as the build's template writes it: quoted values, trailing comments, block lists."""
    lines = [
        "---",
        "title: 'x'",
        "type: 'feature' # feature | bugfix | refactor | chore",
        f"ticket: '{ticket_id}' # the entry id from the ticket tree, or the story file's stem when the entry has no id; empty outside it",
    ]
    if status:
        lines.append(f"status: '{status}' # draft | ready-for-dev | in-progress | in-review | built | done")
    for key, value in (("assignee", assignee), ("blocked_at", blocked_at), ("blocked_reason", blocked_reason)):
        if value:
            lines.append(f"{key}: '{value}'")
    lines += ["lenses_ran: []", "extra_notes:", "  - summary: a", "    evidence: b", "---", "", "# x", ""]
    return "\n".join(lines)


def run(*args, cwd=None, stdin=None):
    # tickets.py writes UTF-8; text=True alone would decode with the locale's code page on Windows.
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args], encoding="utf-8", capture_output=True, check=False, cwd=cwd, input=stdin
    )


def tk(folder):
    """A folder's tickets folder, made when missing; a backlog, with no file of its own, is its own."""
    if not (folder / f"{folder.name}.md").is_file():
        return folder
    (folder / "tickets").mkdir(exist_ok=True)
    return folder / "tickets"


class TreeCase(unittest.TestCase):
    """A temp project with `_bmad/custom/` and the epic `out/initiative-checkout/tickets/epic-cart`."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "_bmad" / "custom").mkdir(parents=True)
        (self.root / "_bmad" / "scripts").mkdir()
        shutil.copy(FRONTMATTER, self.root / "_bmad" / "scripts" / "frontmatter.py")
        self.initiative = self.root / "out" / "initiative-checkout"
        self.initiative.mkdir(parents=True)
        (self.initiative / "initiative-checkout.md").write_text("---\ntype: initiative\n---\n# Checkout\n")
        self.epic = self.add_epic("epic-cart")
        self.write_store("repo")

    def tearDown(self):
        self.tmp.cleanup()

    def write_store(self, name="repo", root=None):
        line = f'root = "{root}"\n' if root is not None else ""
        (self.root / "_bmad" / "custom" / "ticketing-store-config.toml").write_text(
            f'[tickets]\nstore = "{name}"\n{line}'
        )

    def add_epic(self, slug, status="", after="[]"):
        folder = self.initiative / "tickets" / slug
        folder.mkdir(parents=True)
        line = f"status: {status}\n" if status else ""
        (folder / f"{slug}.md").write_text(f"---\ntype: epic\n{line}after: {after}\n---\n# {slug}\n")
        return folder

    def add_backlog(self):
        backlog = self.root / "out" / "backlog"
        backlog.mkdir()
        return backlog

    def status_rows(self, folder):
        return json.loads(run("status", str(folder)).stdout)["tickets"]

    def add(self, name, text, folder=None):
        (tk(folder or self.epic) / name).write_text(text, encoding="utf-8")

    def seed(self, s1="", s2="", s3=""):
        self.add("story-scaffold.md", ticket(s1, 1, hitl="true"))
        self.add("story-ui-shell.md", ticket(s2, 2))
        self.add("story-tracer.md", ticket(s3, 3, after="[1, 2]"))
        self.add("story-codes.md", ticket("", 4, after="[story-tracer]"))
        self.add("spike-tax.md", ticket("", 5, after="[3]", kind="spike"))

    def pricing(self):
        pricing = self.add_epic("epic-pricing")
        (tk(pricing) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pricing contract"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Pricing rules"\nafter = [1]\n'
        )
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n[[epic]]\nid = 2\nslug = "epic-cart"\n'
        )
        return pricing

    SHOP = (
        '[[initiative]]\nid = 1\nslug = "initiative-checkout"\ntitle = "Checkout"\n\n'
        '[[initiative]]\nid = 2\nslug = "initiative-payments"\ntitle = "Payments"\n'
        'after = [{ initiative = 1, needs = "the cart total" }]\n\n'
        '[[initiative]]\nid = 3\nslug = "initiative-refunds"\ntitle = "Refunds"\n'
        'after = [{ initiative = "initiative-payments" }, { initiative = 1 }]\n'
    )

    def shop(self, text=None):
        """The parent initiative `out/initiative-shop`; of its children only initiative-checkout has a folder."""
        parent = self.root / "out" / "initiative-shop"
        parent.mkdir(exist_ok=True)
        (parent / "initiative-shop.md").write_text("---\ntype: initiative\n---\n# Shop\n")
        (tk(parent) / "tickets.toml").write_text(text or self.SHOP)
        return parent


class ReconcileTests(TreeCase):
    def setUp(self):
        super().setUp()
        (self.root / "_bmad/custom/ticketing-store-config.toml").write_text(
            '[tickets]\nstore = "custom"\n[tickets.status]\nin-progress = "Working"\nreview = "Working"\n'
        )
        (self.epic / "epic-cart.md").write_text(
            "---\ntype: epic\ntracker_id: A-1\n---\n# Cart\n\n## Requirements\n\n- R1: Show prices.\n"
        )
        self.add("story-items.md", ticket("", 1, tracker_id="A-2", tracker_status="review"))
        self.add("story-items-result.md", plan(1, "built"))
        self.add("story-tax.md", ticket("", 2, tracker_id="A-3", after="[1]", assignee="pat"))
        self.add("story-later.md", ticket("", 3))
        common = dict(tracker_status="backlog", parent="", after=[], assignee="")
        story = dict(common, title="x", body="## References\r\n\r\n- covers — R1: Show prices.", parent="A-1")
        self.items = [
            dict(common, tracker_id="A-1", title="Cart", body="## Requirements\n\n- R1: Show prices."),
            dict(story, tracker_id="a-2", tracker_status="review"),
            dict(story, tracker_id="A-3", after=["A-2"], assignee="pat"),
        ]

    def compare(self, items, complete=True):
        result = run("reconcile", str(self.initiative), stdin=json.dumps(dict(complete=complete, items=items)))
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_full_bodies_published_ancestors_and_shared_review_from_file(self):
        listing = self.root / "tracker.json"
        listing.write_text(json.dumps(dict(complete=True, items=self.items)))
        result = run("reconcile", str(self.epic), "--tracker", str(listing))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(json.loads(result.stdout)["clean"], result.stdout)

    def test_reconcile_compares_tracker_status_during_a_local_rebuild(self):
        self.add("story-items-result.md", plan(1, "in-progress"))
        self.assertTrue(self.compare(self.items)["clean"])
        self.items[1]["tracker_status"] = "in-progress"
        self.assertEqual(self.compare(self.items)["changed"], {"A-2": ["tracker_status"]})

    def test_scoped_reconcile_accepts_a_plain_markdown_parent(self):
        (self.initiative / "initiative-checkout.md").write_text("# Checkout\n\n## Requirements\n- R1: Price items.\n")
        epic = self.epic / "epic-cart.md"
        epic.write_text(epic.read_text().replace("type: epic", "type: epic\ncovers: [R1]"))
        self.items[0]["body"] = json.loads(run("body", str(epic)).stdout)["body"]
        self.assertIn("Price items.", self.items[0]["body"])
        report = run("reconcile", str(self.epic), stdin=json.dumps(dict(complete=True, items=self.items)))
        self.assertEqual(report.returncode, 0, report.stderr)
        self.assertTrue(json.loads(report.stdout)["clean"], report.stdout)

    def test_bad_coverage_does_not_lose_the_container_heading(self):
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\n---\n# Checkout\n\n## Requirements\n- R2: Ship the order.\n"
        )
        epic = self.epic / "epic-cart.md"
        epic.write_text(epic.read_text().replace("type: epic", "type: epic\ncovers: [R1]"))
        report = self.compare(self.items)
        self.assertEqual(report["unknown"]["A-1"], ["body"])
        self.assertNotIn("A-1", report["changed"])

    def test_child_initiative_blockers_need_a_published_sibling(self):
        parent = self.root / "out/program-shop"
        parent.mkdir()
        (parent / "program-shop.md").write_text("---\ntype: program\n---\n")
        self.initiative = self.initiative.rename(tk(parent) / self.initiative.name)
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\ntracker_id: A-0\ntitle: Checkout\nafter: [initiative-accounts]\n---\n# Checkout\n"
        )
        self.items[0]["parent"] = "A-0"
        initiative = dict(self.items[0], tracker_id="A-0", parent="", title="Checkout", body="")
        items = [initiative, *self.items]
        report = self.compare(items)
        self.assertFalse(report["clean"], report)
        self.assertIn("after", report["unknown"]["A-0"])
        sibling = tk(parent) / "initiative-accounts"
        sibling.mkdir()
        (sibling / "initiative-accounts.md").write_text("---\ntype: initiative\ntracker_id: A-9\n---\n")
        self.assertEqual(self.compare(items)["changed"], {"A-0": ["after"]})
        initiative["after"] = ["A-9"]
        self.assertTrue(self.compare(items)["clean"])

    def test_malformed_status_map_returns_json_without_writing(self):
        (self.root / "_bmad/custom/ticketing-store-config.toml").write_text(
            '[tickets]\nstore = "linear"\nstatus = "Started"\n'
        )
        leaf = tk(self.epic) / "story-items.md"
        before = leaf.read_bytes()
        progress = [{"tracker_id": "A-2", "tracker_status": "in-progress"}]
        for command, data in (("mirror", progress), ("reconcile", {"items": self.items})):
            result = run(command, str(self.epic), stdin=json.dumps(data))
            self.assertEqual(result.returncode, 1)
            self.assertIn("tickets.status", json.loads(result.stderr)["error"])
            self.assertEqual(leaf.read_bytes(), before)

    def test_drift_including_partial_body_is_reported_without_writing(self):
        def snapshot():
            return {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}

        before = snapshot()
        self.items[0]["title"] = "New cart"
        self.items[2].update(body="## References", parent="", after=[], assignee="", tracker_status="done")
        report = self.compare(self.items)
        self.assertFalse(report["clean"])
        self.assertEqual(report["changed"]["A-1"], ["title"])
        self.assertCountEqual(report["changed"]["A-3"], ["body", "parent", "after", "assignee", "tracker_status"])
        self.assertEqual(snapshot(), before)

    def test_incomplete_or_inaccessible_is_not_missing_and_duplicates_are_ambiguous(self):
        partial = self.compare([self.items[0], dict(self.items[1], body=None)], complete=False)
        self.assertFalse(partial["clean"])
        self.assertEqual(partial["missing"], [])
        self.assertEqual(partial["unknown"]["A-2"], ["body"])
        self.assertIn("A-3", partial["unknown"])
        report = self.compare(
            [self.items[0], self.items[0], {"tracker_id": "A-2"}, dict(self.items[2], tracker_id="B")]
        )
        self.assertEqual(report["duplicates"], ["A-1"])
        self.assertEqual(report["missing"], ["A-3"])
        self.assertEqual(report["extra"], ["B"])
        self.assertIn("A-2", report["unknown"])
        self.assertFalse(self.compare(self.items, complete=False)["clean"])

    def test_rejects_a_listing_without_ids(self):
        result = run("reconcile", str(self.epic), stdin='{"items":[{"title":"Cart"}]}')
        self.assertEqual(result.returncode, 1)
        self.assertIn("tracker_id", result.stderr)

    def test_custom_contract_keeps_claims_visible_across_trace_publish_and_sync(self):
        epic = self.epic / "epic-cart.md"
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\n---\n# Checkout\n\n## Capabilities\n\n- CAP-1: Cart.\n"
        )
        (tk(self.initiative) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-cart"\ncovers = ["CAP-1"]\n')
        self.add("story-items-result.md", plan(1, "built") + "R1 verified.\n")
        self.assertTrue(json.loads(run("trace", str(self.initiative)).stdout)["clean"])
        custom = epic.read_text().replace("## Requirements", "## Release promises")
        epic.write_text(custom)
        trace = json.loads(run("trace", str(self.epic)).stdout)
        self.assertFalse(trace["clean"])
        self.assertTrue(trace["unchecked_spec"])
        self.assertEqual(trace["dangling_covers"], [])
        self.assertFalse(json.loads(run("trace", str(self.initiative)).stdout)["clean"])

        body = json.loads(run("body", str(self.epic), "1").stdout)
        self.assertEqual(body["unchecked_covers"], ["R1"])
        self.assertEqual(body["body"], "## References\n\n- covers — R1\n")
        self.items[0]["body"] = "## Release promises\n\n- R1: Show prices."
        for item in self.items[1:]:
            item["body"] = body["body"]
        self.items[2]["assignee"] = "sam"
        report = self.compare(self.items)
        self.assertEqual(report["changed"], {"A-3": ["assignee"]})
        self.assertEqual(report["unchecked_covers"], {"A-2": ["R1"], "A-3": ["R1"]})
        self.items[2]["assignee"] = "pat"
        self.assertFalse(self.compare(self.items)["clean"])
        self.assertEqual(epic.read_text(), custom)

    def test_reconcile_reports_a_missing_requirement_without_losing_other_drift(self):
        (self.epic / "epic-cart.md").write_text(
            "---\ntype: epic\ntracker_id: A-1\n---\n# Cart\n\n## Requirements\n\n- R2: Show prices.\n"
        )
        self.items[1]["title"] = "Changed"
        report = self.compare(self.items)
        self.assertIn("title", report["changed"]["A-2"])
        self.assertIn("body", report["unknown"]["A-2"])
        self.assertIn("R1", str(report["problems"]))
        self.assertFalse(report["clean"])


class TicketsTests(TreeCase):
    def next(self, *extra):
        r = run("next", str(self.epic), *extra)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def files(self, rows):
        return [r["file"] for r in rows]

    def test_unstarted_tickets_with_no_prerequisites_are_ready_to_refine(self):
        self.seed()
        out = self.next()
        self.assertEqual(self.files(out["ready_to_refine"]), ["story-scaffold.md", "story-ui-shell.md"])
        self.assertEqual(out["ready_to_start"], [])
        self.assertEqual(self.files(out["blocked"]), ["story-tracer.md", "story-codes.md", "spike-tax.md"])
        self.assertTrue(out["ready_to_refine"][0]["hitl"])

    def test_unrefined_ticket_is_never_ready_to_start(self):
        self.seed(s1="done", s2="draft")
        out = self.next()
        self.assertEqual(out["ready_to_start"], [])
        self.assertIn("story-ui-shell.md", self.files(out["ready_to_refine"]))

    def test_refined_is_ready_to_start_and_ready_set_moves_when_prerequisites_done(self):
        self.seed(s1="done")
        self.add("story-ui-shell.md", ticket("ready-for-dev", 2, refined="true"))
        out = self.next()
        self.assertEqual(self.files(out["ready_to_start"]), ["story-ui-shell.md"])
        self.assertIn("story-tracer.md", self.files(out["blocked"]))
        self.seed(s1="done", s2="done")
        out = self.next()
        self.assertEqual(self.files(out["ready_to_refine"]), ["story-tracer.md"])

    def test_prerequisites_resolve_by_id_stem_and_tracker_id(self):
        self.seed(s1="done", s2="done", s3="done")
        self.add("story-by-id.md", ticket("", 6, after="[CART-4]"))
        self.add("story-codes.md", ticket("done", 4, after="[story-tracer]", tracker_id='"CART-4"'))
        out = self.next()
        self.assertIn("story-by-id.md", self.files(out["ready_to_refine"]))
        self.assertIn("spike-tax.md", self.files(out["ready_to_refine"]))

    def test_in_progress_review_blocked_build_and_blocked_at(self):
        self.seed(s1="in-progress", s2="in-review")
        self.add("story-ui-shell.md", ticket("", 2, blocked_at="2026-09-05"))
        self.add("story-codes.md", ticket("blocked", 4))
        out = self.next()
        self.assertEqual(self.files(out["in_progress"]), ["story-scaffold.md"])
        self.assertEqual(
            self.files(out["blocked"]), ["story-ui-shell.md", "story-tracer.md", "story-codes.md", "spike-tax.md"]
        )
        self.assertEqual([r["state"] for r in out["blocked"]], ["backlog", "backlog", "in-progress", "backlog"])

    def test_tracker_status_wins_over_the_build_status_for_state(self):
        self.write_store("linear")
        self.seed(s1="in-progress", s2="ready-for-dev")
        self.add("story-scaffold.md", ticket("in-progress", 1, tracker_status="done"))
        self.add("story-ui-shell.md", ticket("", 2, tracker_status="in-progress"))
        out = self.next("--synced")
        self.assertEqual(self.files(out["in_progress"]), ["story-ui-shell.md"])
        self.assertEqual(out["in_progress"][0]["status"], "")
        self.assertEqual(self.files(out["blocked"]), ["story-tracer.md", "story-codes.md", "spike-tax.md"])
        self.add("story-ui-shell.md", ticket("", 2, tracker_status="done"))
        self.assertEqual(self.files(self.next("--synced")["ready_to_refine"]), ["story-tracer.md"])
        self.add("story-ui-shell.md", ticket("", 2, tracker_status="todo"))
        self.assertIn("tracker_status", run("next", str(self.epic), "--synced").stderr)

    def test_status_counts_order_and_chain(self):
        self.seed(s1="done")
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual([t["id"] for t in out["tickets"]], [1, 2, 3, 4, 5])
        self.assertEqual(out["counts"], {"total": 5, "done": 1, "backlog": 4})
        self.assertEqual(out["longest_remaining_chain"], ["epic-cart/2", "epic-cart/3", "epic-cart/4"])
        self.assertEqual(out["tickets"][2]["blocks"], [4, 5])

    BREAKDOWN = """
[[entry]]
id = 1
type = "story"
title = "Scaffold"
covers = ["R1"]

[[entry]]
id = 2
type = "story"
title = "UI shell"
after = [1]
covers = ["R1"]

[[entry]]
id = 3
type = "spike"
title = "Tax engine?"
after = [1]
covers = ["R4"]
hitl = true

[[entry]]
id = 4
type = "story"
title = "Codes"
after = [2, 3]
covers = ["R2", "R3"]
"""

    def breakdown_epic(self, text=None):
        (tk(self.epic) / "tickets.toml").write_text(text or self.BREAKDOWN, encoding="utf-8")

    def test_text_outside_ascii_is_read_and_written_as_utf8(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Café ✓ menu"'))
        r = subprocess.run([sys.executable, str(SCRIPT), "next", str(self.epic)], capture_output=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout.decode("utf-8"))
        self.assertEqual(out["ready_to_start"][0]["title"], "Café ✓ menu")
        r = subprocess.run([sys.executable, str(SCRIPT), "pull", str(self.epic), "1"], capture_output=True, check=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("# Café ✓ menu", (tk(self.epic) / "story-cafe-menu.md").read_text(encoding="utf-8"))

    def test_titles_that_slug_alike_get_their_own_file_and_plan(self):
        self.breakdown_epic(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Café menu"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Cafe menu"\n'
        )
        plans = [Path(json.loads(run("find", str(self.epic), n).stdout)["plan"]).name for n in ("1", "2")]
        self.assertEqual(plans, ["story-cafe-menu-result.md", "story-cafe-menu-2-result.md"])
        self.assertEqual(json.loads(run("pull", str(self.epic), "2").stdout)["file"], "story-cafe-menu-2.md")
        self.assertEqual(json.loads(run("pull", str(self.epic), "1").stdout)["file"], "story-cafe-menu.md")
        plans = [Path(json.loads(run("find", str(self.epic), n).stdout)["plan"]).name for n in ("1", "2")]
        self.assertEqual(plans, ["story-cafe-menu-result.md", "story-cafe-menu-2-result.md"])

    def test_a_title_in_another_script_names_its_file_in_that_script(self):
        (tk(self.epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "修复登录"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "修复登录"\n\n'
            '[[entry]]\nid = 3\ntype = "bug"\ntitle = "Исправить вход"\n',
            encoding="utf-8",
        )
        files = [json.loads(run("pull", str(self.epic), n).stdout)["file"] for n in ("1", "2", "3")]
        self.assertEqual(files, ["story-修复登录.md", "story-修复登录-2.md", "bug-исправить-вход.md"])
        self.assertEqual(json.loads(run("find", str(self.epic), "story-修复登录").stdout)["id"], 1)

    def test_a_long_title_in_four_byte_letters_still_names_a_leaf_and_its_plan(self):
        title = "\U00020000" * 60
        (tk(self.epic) / "tickets.toml").write_text(
            f'[[entry]]\nid = 1\ntype = "story"\ntitle = "{title}"\n\n'
            f'[[entry]]\nid = 123456\ntype = "story"\ntitle = "{title}"\n',
            encoding="utf-8",
        )
        for n in ("1", "123456"):
            r = run("pull", str(self.epic), n)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertLessEqual(
                len(Path(json.loads(run("find", str(self.epic), n).stdout)["plan"]).name.encode()), 255
            )
            self.assertEqual(run("mark", str(self.epic), n, "in-progress").returncode, 0)

    def test_a_leaf_file_with_a_byte_order_mark_is_read(self):
        (tk(self.epic) / "story-scaffold.md").write_bytes(b"\xef\xbb\xbf" + ticket("done", 1).encode("utf-8"))
        rows = self.status_rows(self.epic)
        self.assertEqual([(r["file"], r["state"]) for r in rows], [("story-scaffold.md", "done")])

    def test_mark_keeps_a_plans_crlf_line_endings_and_byte_order_mark(self):
        self.breakdown_epic()
        path = tk(self.epic) / "story-scaffold-plan.md"
        text = plan(1, "in-progress").replace("\n", "\r\n")
        path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
        self.mark(str(self.epic), "1", "done")
        data = path.read_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
        self.assertIn(b"\r\nstatus: done\r\n", data)
        self.assertEqual(self.status_rows(self.epic)[0]["status"], "done")

    def test_planned_entries_surface_when_unblocked(self):
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("done", 1))
        out = self.next()
        self.assertEqual(
            [(e["id"], e["type"], e["title"]) for e in out["ready_to_start"]],
            [(2, "story", "UI shell"), (3, "spike", "Tax engine?")],
        )
        self.assertEqual(out["ready_to_start"][1]["covers"], ["R4"])
        self.assertEqual(out["ready_to_start"][1]["after"], [1])
        self.assertTrue(out["ready_to_start"][1]["hitl"])
        self.assertEqual([e["id"] for e in out["blocked"]], [4])
        self.add("story-ui-shell.md", ticket("", 2, after="[1]"))
        out = self.next()
        self.assertEqual(self.files(out["ready_to_start"]), ["story-ui-shell.md", None])
        status = json.loads(run("status", str(self.epic)).stdout)
        self.assertEqual(status["counts"], {"total": 4, "done": 1, "backlog": 1, "planned": 2})
        self.assertEqual(status["tickets"][0]["blocks"], [2, 3])

    def test_table_order_is_build_order_not_id(self):
        self.breakdown_epic(
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Second first"\n\n'
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "First second"\n\n'
            '[[entry]]\nid = 3\ntype = "story"\ntitle = "Third"\nafter = [1, 2]\n'
        )
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], [2, 1])
        self.add("story-first-second.md", ticket("draft", 1))
        rows = self.status_rows(self.epic)
        self.assertEqual([r["id"] for r in rows], [2, 1, 3])

    def test_entry_waiting_on_unwritten_entry_stays_blocked(self):
        self.breakdown_epic()
        out = self.next()
        self.assertEqual([e["id"] for e in out["ready_to_start"]], [1])
        self.assertEqual([e["id"] for e in out["blocked"]], [2, 3, 4])

    def test_a_prerequisite_in_review_is_met_and_one_in_progress_is_not(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "in-review"))
        out = self.next()
        self.assertEqual([e["id"] for e in out["ready_to_start"]], [2, 3])
        self.assertEqual([e["id"] for e in out["in_progress"]], [1])
        self.add("story-scaffold-plan.md", plan(1, "in-progress"))
        out = self.next()
        self.assertEqual(out["ready_to_start"], [])
        self.assertEqual([e["id"] for e in out["blocked"]], [2, 3, 4])

    def test_an_epic_gate_waits_for_the_epic_to_be_done_even_with_its_tickets_in_review(self):
        pricing = self.pricing()
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Cart"\nafter = ["1.2"]\n')
        self.add("story-pricing-contract-plan.md", plan(1, "in-review"), pricing)
        self.add("story-pricing-rules-plan.md", plan(2, "in-review"), pricing)
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], [1])
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\nafter: [epic-pricing]\n---\n# epic-cart\n")
        out = self.next()
        self.assertEqual(out["ready_to_start"], [])
        self.assertEqual(out["blocked"][0]["gated_by"], ["epic-pricing"])
        (pricing / "epic-pricing.md").write_text("---\ntype: epic\nstatus: done\n---\n# epic-pricing\n")
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], [1])

    def test_every_row_carries_a_ref_that_find_resolves_to_the_same_row(self):
        self.pricing()
        self.breakdown_epic()
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", kind="bug"), backlog)
        cases = (
            (self.initiative, ["1.1", "1.2", "2.1", "2.2", "2.3", "2.4"]),
            (self.epic, ["2.1", "2.2", "2.3", "2.4"]),
            (backlog, ["bug-x.md"]),
        )
        for folder, refs in cases:
            rows = self.status_rows(folder)
            self.assertEqual([r["ref"] for r in rows], refs, folder.name)
            for row in rows:
                r = run("find", str(folder), row["ref"])
                self.assertEqual(r.returncode, 0, r.stderr)
                found = json.loads(r.stdout)
                self.assertEqual(
                    [found[k] for k in ("epic", "id", "file", "ref")], [row[k] for k in ("epic", "id", "file", "ref")]
                )
            for group in ("ready_to_start", "blocked"):
                for row in json.loads(run("next", str(folder)).stdout)[group]:
                    self.assertIn(row["ref"], refs)

    def test_a_ref_is_the_bare_id_in_an_epic_the_initiative_does_not_number(self):
        self.breakdown_epic()
        self.assertEqual([r["ref"] for r in self.next()["ready_to_start"]], ["1"])
        self.assertEqual(json.loads(run("find", str(self.epic), "1").stdout)["title"], "Scaffold")

    def test_file_prerequisites_win_over_the_entry_and_status_flags_the_drift(self):
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("draft", 1))
        self.add("story-ui-shell.md", ticket("draft", 2, after="[]"))
        self.assertIn("story-ui-shell.md", self.files(self.next()["ready_to_start"]))
        rows = self.status_rows(self.epic)
        self.assertTrue(rows[1]["drift"])
        self.assertNotIn("drift", rows[0])

    def test_a_leaf_file_without_after_or_hitl_reads_them_as_empty_and_flags_the_drift(self):
        self.breakdown_epic()
        self.add("story-ui-shell.md", '---\nid: 2\ntype: story\ntitle: "UI shell"\n---\n# UI shell\n')
        self.add("spike-tax-engine.md", '---\nid: 3\ntype: spike\ntitle: "Tax engine?"\nafter: [1]\n---\n# Tax\n')
        rows = {r["id"]: r for r in self.status_rows(self.epic)}
        self.assertEqual((rows[2]["after"], rows[2]["drift"]), ([], {"after": {"file": [], "entry": [1]}}))
        self.assertEqual((rows[3]["hitl"], rows[3]["drift"]), (False, {"hitl": {"file": False, "entry": True}}))
        self.assertNotIn("drift", rows[1])

    def test_a_blocked_row_names_the_prerequisites_it_waits_on(self):
        self.pricing()
        self.breakdown_epic(self.BREAKDOWN.replace("after = [2, 3]", 'after = [2, 3, "1.2"]'))
        self.add("story-scaffold-plan.md", plan(1, "in-progress"))
        self.add("spike-tax-engine-plan.md", plan(3, "in-review"))
        self.add("story-ui-shell-plan.md", plan(2, "blocked", blocked_reason="legal"))
        out = self.next()
        blocked = {e["id"]: e for e in out["blocked"]}
        self.assertEqual(blocked[4]["waiting_on"], [2, "1.2"])
        self.assertEqual(blocked[2]["waiting_on"], [1])
        # 3 is in review with 1 still open: a ticket already under way is not waiting.
        self.assertEqual([e["id"] for e in out["in_progress"]], [1, 3])
        self.assertFalse(any("waiting_on" in e for e in out["in_progress"]))
        self.add("story-scaffold-plan.md", plan(1, "done"))
        self.assertNotIn("waiting_on", {e["id"]: e for e in self.next()["blocked"]}[2])

    def test_status_gives_the_id_a_new_ticket_takes(self):
        self.pricing()
        self.breakdown_epic()
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["next_id"], 5)
        self.breakdown_epic(self.BREAKDOWN + '\n[[entry]]\nid = "6a"\ntype = "story"\ntitle = "Lettered"\n')
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["next_id"], 7)
        self.add("story-unlisted.md", ticket("", 9))
        out = json.loads(run("status", str(self.epic)).stdout)
        self.assertEqual(out["next_id"], 10)
        out = json.loads(run("status", str(self.initiative)).stdout)
        self.assertNotIn("next_id", out)
        self.assertEqual({e["slug"]: e["next_id"] for e in out["epics"]}, {"epic-pricing": 3, "epic-cart": 10})
        backlog = self.add_backlog()
        self.assertEqual(json.loads(run("status", str(backlog)).stdout)["next_id"], 1)
        self.add("bug-x.md", ticket("draft", 7, kind="bug"), backlog)
        self.assertEqual(json.loads(run("status", str(backlog)).stdout)["next_id"], 8)

    def test_a_folders_own_next_id_keeps_a_moved_entrys_id_from_coming_back(self):
        self.breakdown_epic("next_id = 9\n" + self.BREAKDOWN)
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["next_id"], 9)
        self.breakdown_epic("next_id = 3\n" + self.BREAKDOWN)
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["next_id"], 5)
        self.breakdown_epic('next_id = "9"\n' + self.BREAKDOWN)
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("`next_id` must be a whole number", r.stderr)

    def test_next_and_find_carry_the_drift_too(self):
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("draft", 1))
        self.add("story-ui-shell.md", ticket("draft", 2, after="[]"))
        drift = {"after": {"file": [], "entry": [1]}}
        ready = {r["id"]: r for r in self.next()["ready_to_start"]}
        self.assertEqual(ready[2]["drift"], drift)
        self.assertNotIn("drift", ready[1])
        self.assertEqual(json.loads(run("find", str(self.epic), "2").stdout)["drift"], drift)

    def test_an_unknown_holds_a_ticket_until_it_is_settled(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold"\nunknown = "Which host?"'))
        out = self.next()
        self.assertEqual(out["ready_to_start"], [])
        row = {e["id"]: e for e in out["blocked"]}[1]
        self.assertEqual(row["unknown"], "Which host?")
        self.assertNotIn("waiting_on", row)
        # Pulled, the file's Notes hold it.
        self.assertEqual(run("pull", str(self.epic), "1").returncode, 0)
        self.assertEqual({e["id"]: e for e in self.next()["blocked"]}[1]["unknown"], "Which host?")
        leaf = tk(self.epic) / "story-scaffold.md"
        text = leaf.read_text(encoding="utf-8")
        leaf.write_text(text.replace("- Unknown: Which host?", "- Decision: the EU host."), encoding="utf-8")
        out = self.next()
        self.assertEqual([e["id"] for e in out["ready_to_start"]], [1])
        self.assertNotIn("unknown", out["ready_to_start"][0])

    def test_an_unknown_does_not_keep_a_ticket_from_refining(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold"\nrefine = true\nunknown = "Which host?"')
        )
        self.assertEqual([e["id"] for e in self.next()["ready_to_refine"]], [1])
        # Refined, and the only `Unknown:` left is a template's example in a comment.
        self.add("story-scaffold.md", ticket("", 1, refined="true") + "<!-- Example:\n- Unknown: not this one\n-->\n")
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], [1])

    def test_rows_carry_the_checkpoints_an_entry_sets(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace(
                'title = "Scaffold"', 'title = "Scaffold"\nplan_checkpoint = true\ndone_checkpoint = true'
            )
        )
        first, second = self.next()["ready_to_start"][0], self.status_rows(self.epic)[1]
        self.assertEqual((first["plan_checkpoint"], first["done_checkpoint"]), (True, True))
        self.assertNotIn("plan_checkpoint", second)
        self.assertTrue(json.loads(run("find", str(self.epic), "1").stdout)["done_checkpoint"])

    def test_every_row_carries_the_tickets_risk_and_the_leaf_files_wins(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold"\nrisk = "medium"'))
        rows = {r["id"]: r for r in self.status_rows(self.epic)}
        self.assertEqual((rows[1]["risk"], rows[2]["risk"]), ("medium", ""))
        self.assertEqual(self.next()["ready_to_start"][0]["risk"], "medium")
        self.add("story-scaffold.md", ticket("", 1).replace("risk: low", "risk: high"))
        self.assertEqual(json.loads(run("find", str(self.epic), "1").stdout)["risk"], "high")

    def test_a_plan_without_an_assignee_keeps_the_leafs_and_one_with_it_wins(self):
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, assignee='"ann"'))
        self.add("story-scaffold-plan.md", plan(1, "in-progress"))
        self.assertEqual(self.status_rows(self.epic)[0]["assignee"], "ann")
        self.add("story-scaffold-plan.md", plan(1, "in-progress", assignee="bob"))
        self.assertEqual(self.status_rows(self.epic)[0]["assignee"], "bob")

    def mirror(self, items, folder=None):
        return run("mirror", str(folder or self.epic), stdin=json.dumps(items))

    def test_mirror_refuses_the_repo_store(self):
        self.breakdown_epic()
        r = self.mirror([{"ref": "1", "tracker_status": "done"}])
        self.assertEqual(r.returncode, 2)
        self.assertIn("no tracker", r.stderr)
        self.assertEqual(list(tk(self.epic).glob("story-*.md")), [])

    def test_mirror_pulls_a_leaf_and_writes_only_the_keys_given(self):
        self.write_store("jira")
        self.breakdown_epic()
        r = self.mirror(
            [
                {
                    "ref": 2,
                    "tracker_id": "42",
                    "remote": "https://x.test/42",
                    "tracker_status": "in-progress",
                    "assignee": "ann",
                    "after": [1, "41"],
                },
                {"ref": "scaffold", "tracker_id": "41", "tracker_status": "done"},
            ]
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(
            [(m["ref"], m["file"], m["pulled"]) for m in out["mirrored"]],
            [("2", "story-ui-shell.md", True), ("1", "story-scaffold.md", True)],
        )
        self.assertEqual(out["unmatched"], [])
        text = (tk(self.epic) / "story-ui-shell.md").read_text(encoding="utf-8")
        for line in (
            'tracker_id: "42"',
            'remote: "https://x.test/42"',
            "tracker_status: in-progress",
            'assignee: "ann"',
            'after: [1, "41"]',
        ):
            self.assertIn(f"\n{line}\n", text)
        self.assertNotIn("\nstatus:", text)
        rows = {t["id"]: t for t in self.status_rows(self.epic)}
        self.assertEqual((rows[2]["state"], rows[2]["assignee"], rows[2]["after"]), ("in-progress", "ann", [1]))
        self.assertEqual(rows[1]["state"], "done")
        self.assertNotIn("drift", rows[2])
        self.assertEqual([e["id"] for e in self.next("--synced")["ready_to_start"]], [3])

    def test_mirror_finds_a_ticket_by_its_tracker_id_and_an_empty_value_removes_the_line(self):
        self.write_store("github")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id='"41"', assignee='"ann"', tracker_status="backlog"))
        r = self.mirror([{"tracker_id": "41", "tracker_status": "review", "assignee": ""}])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse(json.loads(r.stdout)["mirrored"][0]["pulled"])
        text = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8")
        self.assertIn("\ntracker_status: review\n", text)
        self.assertNotIn("assignee", text)
        self.assertIn('\ntracker_id: "41"\n', text)

    def test_mirror_leaves_unchanged_tracker_fields_and_their_comments_alone(self):
        self.write_store("github")
        original = ticket("", 1, tracker_id='"41"', assignee="ann  # on call", tracker_status="review")
        self.add("story-scaffold.md", original)
        path = tk(self.epic) / "story-scaffold.md"
        before = path.stat()
        item = {"tracker_id": "41", "assignee": "ann", "tracker_status": "review"}
        self.assertEqual(self.mirror([item]).returncode, 0)
        self.assertEqual(path.read_text(encoding="utf-8"), original)
        self.assertEqual(path.stat().st_ino, before.st_ino)
        self.assertEqual(self.mirror([{**item, "tracker_status": "done"}]).returncode, 0)
        self.assertEqual(
            path.read_text(encoding="utf-8"), original.replace("tracker_status: review", "tracker_status: done")
        )

    def test_a_tracker_id_alone_matches_only_the_ticket_that_carries_it(self):
        self.write_store("github")
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Codes"', 'title = "Port SHOP-12 codes"'))
        self.add("story-scaffold.md", ticket("", 1, tracker_id='"3"'))
        r = self.mirror([{"tracker_id": 3, "tracker_status": "done"}, {"tracker_id": "SHOP-12", "assignee": "ann"}])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual([m["file"] for m in out["mirrored"]], ["story-scaffold.md"])
        self.assertEqual([u["ref"] for u in out["unmatched"]], ["SHOP-12"])
        self.assertEqual([p.name for p in tk(self.epic).glob("s*.md")], ["story-scaffold.md"])
        self.assertEqual(self.status_rows(self.epic)[0]["state"], "done")
        self.add("story-ui-shell.md", ticket("", 2, tracker_id='"3"'))
        r = self.mirror([{"tracker_id": "3", "tracker_status": "backlog"}])
        self.assertEqual(r.returncode, 1)
        self.assertIn("more than one", json.loads(r.stderr)["error"])

    def test_mirror_lists_a_ticket_the_tree_does_not_hold_and_writes_the_rest(self):
        self.write_store("linear")
        self.breakdown_epic()
        r = self.mirror([{"ref": "SHOP-99", "tracker_status": "done"}, {"ref": 1, "tracker_status": "done"}])
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual([u["ref"] for u in out["unmatched"]], ["SHOP-99"])
        self.assertEqual(self.status_rows(self.epic)[0]["state"], "done")

    def test_a_failed_mirror_still_lists_the_unmatched_tickets(self):
        self.write_store("linear")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id='"SHOP-1"'))
        before = (tk(self.epic) / "story-scaffold.md").read_bytes()
        # A known ticket now waits on a tracker item the tree does not hold yet.
        r = self.mirror(
            [{"tracker_id": "SHOP-1", "after": ["SHOP-2"]}, {"tracker_id": "SHOP-2", "tracker_status": "backlog"}]
        )
        self.assertEqual(r.returncode, 1)
        err = json.loads(r.stderr)
        self.assertIn("nothing was mirrored", err["error"])
        self.assertEqual([u["ref"] for u in err["unmatched"]], ["SHOP-2"])
        self.assertEqual((tk(self.epic) / "story-scaffold.md").read_bytes(), before)

    def test_a_tracker_id_on_two_tickets_is_refused_and_a_mirror_that_makes_one_rolls_back(self):
        self.write_store("linear")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id='"SHOP-1"'))
        before = (tk(self.epic) / "story-scaffold.md").read_bytes()
        # The same id again, in another case, would make `after = ["SHOP-1"]` point at whichever was read last.
        r = self.mirror([{"ref": 2, "tracker_id": "shop-1"}])
        self.assertEqual(r.returncode, 1)
        self.assertIn("more than one ticket", json.loads(r.stderr)["error"])
        self.assertEqual((tk(self.epic) / "story-scaffold.md").read_bytes(), before)
        self.assertFalse((tk(self.epic) / "story-ui-shell.md").exists())
        self.add("story-ui-shell.md", ticket("", 2, after="[1]", tracker_id='"SHOP-1"'))
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("tracker_id 'shop-1' is on more than one ticket", json.loads(r.stderr)["error"])

    def test_mirror_writes_nothing_when_a_value_is_refused_or_breaks_the_tree(self):
        self.write_store("jira")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1))
        before = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8")
        for items, message in (
            ([{"ref": 1, "tracker_status": "done"}, {"ref": 2, "status": "done"}], "never mirrored"),
            ([{"ref": 1, "tracker_status": "closed"}], "tracker_status"),
            ([{"ref": 1, "tracker_status": "done"}, {"ref": 2, "after": ["NOPE-7"]}], "nothing was mirrored"),
            ([{"ref": 1, "tracker_status": "done"}, {"ref": "1", "assignee": "ann"}], "named twice"),
            ({"ref": 1}, "JSON array"),
        ):
            r = self.mirror(items)
            self.assertEqual(r.returncode, 1, items)
            self.assertIn(message, json.loads(r.stderr)["error"])
            self.assertEqual((tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8"), before)
            self.assertFalse((tk(self.epic) / "story-ui-shell.md").exists())
        r = run("mirror", str(self.epic), stdin="not json")
        self.assertEqual(r.returncode, 1)

    def test_mirror_keeps_a_leafs_crlf_line_endings(self):
        self.write_store("jira")
        self.breakdown_epic()
        (tk(self.epic) / "story-scaffold.md").write_bytes(ticket("", 1).replace("\n", "\r\n").encode("utf-8"))
        self.assertEqual(self.mirror([{"ref": 1, "tracker_status": "done"}]).returncode, 0)
        raw = (tk(self.epic) / "story-scaffold.md").read_bytes()
        self.assertIn(b"\r\ntracker_status: done\r\n", raw)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))

    def test_a_pulled_leaf_matches_its_entry_until_the_entry_changes(self):
        self.breakdown_epic()
        for n in ("2", "3"):
            self.assertEqual(run("pull", str(self.epic), n).returncode, 0)
        self.assertFalse(any("drift" in r for r in self.status_rows(self.epic)))
        self.breakdown_epic(self.BREAKDOWN.replace("hitl = true", "hitl = false"))
        rows = {r["id"]: r for r in self.status_rows(self.epic)}
        self.assertTrue(rows[3]["drift"])
        self.assertTrue(rows[3]["hitl"])

    def test_pull_writes_the_leaf_and_only_a_refine_entry_waits_for_refinement(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace(
                'title = "Scaffold"', 'title = "Scaffold: the cart!"\nverify = "It runs."\nrefine = true'
            )
        )
        r = run("pull", str(self.epic), "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"file": "story-scaffold-the-cart.md", "refine": True})
        text = (tk(self.epic) / "story-scaffold-the-cart.md").read_text(encoding="utf-8")
        self.assertIn("## Requirements\n\nVerify: It runs.", text)
        self.assertIn("covers: [R1]", text)
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["story-scaffold-the-cart.md"])
        self.assertEqual(run("pull", str(self.epic), "1").returncode, 1)
        run("mark", str(self.epic), "1", "done")
        run("pull", str(self.epic), "2")
        out = self.next()
        self.assertEqual(self.files(out["ready_to_start"]), ["story-ui-shell.md", None])
        self.assertEqual(out["ready_to_start"][0]["after"], [1])

    def test_a_bug_waits_for_refinement_without_refine_set(self):
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "bug"\ntitle = "Missing criteria"\n')
        out = self.next()
        self.assertEqual([t["id"] for t in out["ready_to_refine"]], [1])
        self.assertEqual(out["ready_to_start"], [])
        r = run("pull", str(self.epic), "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout), {"file": "bug-missing-criteria.md", "refine": True})
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["bug-missing-criteria.md"])

    def test_a_leaf_file_that_says_bug_waits_for_refinement(self):
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Was a story"\n')
        self.add("bug-was-a-story.md", ticket("ready-for-dev", 1, kind="bug"))
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["bug-was-a-story.md"])

    def test_a_refined_bug_is_ready_to_start(self):
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "bug"\ntitle = "Refined bug"\n')
        self.add("bug-refined-bug.md", ticket("ready-for-dev", 1, kind="bug", refined="true"))
        out = self.next()
        self.assertEqual(self.files(out["ready_to_start"]), ["bug-refined-bug.md"])
        self.assertEqual(out["ready_to_refine"], [])

    def test_pull_leaves_out_empty_fields_but_always_writes_after_and_hitl(self):
        self.breakdown_epic()
        run("pull", str(self.epic), "1")
        head = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8").split("---")[1]
        self.assertEqual(
            head, '\nid: 1\ntype: story\ntitle: "Scaffold"\nparent: epic-cart\ncovers: [R1]\nafter: []\nhitl: false\n'
        )
        self.assertEqual(self.next()["ready_to_start"][0]["state"], "backlog")
        run("pull", str(self.epic), "3")
        head = (tk(self.epic) / "spike-tax-engine.md").read_text(encoding="utf-8").split("---")[1]
        self.assertIn("\nafter: [1]\n", head)
        self.assertIn("\nhitl: true\n", head)
        self.assertNotIn("refined", head)

    def test_pull_ends_after_the_references(self):
        self.breakdown_epic()
        run("pull", str(self.epic), "1")
        text = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8")
        self.assertTrue(
            text.endswith("## References\n\n- parent — out/initiative-checkout/tickets/epic-cart/epic-cart.md\n"), text
        )

    def add_entry(self, folder, item):
        return run("add", str(folder), stdin=json.dumps(item))

    def test_add_appends_an_entry_with_the_next_id_and_find_resolves_it(self):
        self.pricing()
        self.breakdown_epic()
        before = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        n = json.loads(run("status", str(self.epic)).stdout)["next_id"]
        item = {"type": "story", "title": "Remove an item", "description": "A shopper removes an item.",
                "covers": ["R1"], "after": [1, "epic-pricing"], "hitl": False, "risk": "low"}  # fmt: skip
        r = self.add_entry(self.epic, item)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual((out["folder"], out["id"], out["ref"]), ("epic-cart", n, f"2.{n}"))
        self.assertEqual(out["entry"], {"id": n, **item})
        text = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        self.assertTrue(text.startswith(before.rstrip("\n") + "\n\n[[entry]]\nid = "), text)
        self.assertEqual(tomllib.loads(text)["entry"][-1], {"id": n, **item})
        hit = json.loads(run("find", str(self.initiative), out["ref"]).stdout)
        self.assertEqual(hit["title"], "Remove an item")

    def test_add_creates_a_backlog_breakdown(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 3, kind="bug"), backlog)
        r = self.add_entry(backlog, {"type": "bug", "title": "Totals round wrong"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["id"], 4)
        self.assertEqual(
            (backlog / "tickets.toml").read_text(encoding="utf-8"),
            '[[entry]]\nid = 4\ntype = "bug"\ntitle = "Totals round wrong"\n',
        )

    def test_add_writes_the_first_entry_of_an_epic_with_no_tickets_folder(self):
        fresh = self.add_epic("epic-fresh")
        self.assertFalse((fresh / "tickets").exists())
        r = self.add_entry(fresh, {"type": "story", "title": "First"})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["id"], 1)
        self.assertEqual(tomllib.loads((fresh / "tickets" / "tickets.toml").read_text())["entry"][0]["title"], "First")
        r = self.add_entry(self.add_epic("epic-other"), {"type": "story", "title": "x", "after": [9]})
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.initiative / "tickets" / "epic-other" / "tickets").exists())

    def test_add_refuses_bad_input_and_writes_nothing(self):
        self.breakdown_epic()
        path = tk(self.epic) / "tickets.toml"
        before = path.read_bytes()
        for item in (
            {"type": "story"},
            {"type": "epic", "title": "x"},
            {"type": "story", "title": "x", "id": 9},
            {"type": "story", "title": "x", "hitl": "yes"},
            {"type": "story", "title": "x", "risk": "huge"},
            {"type": "story", "title": "x", "after": [99]},
            [{"type": "story", "title": "x"}],
        ):
            r = self.add_entry(self.epic, item)
            self.assertEqual(r.returncode, 1, item)
            self.assertIn("error", json.loads(r.stderr))
            self.assertEqual(path.read_bytes(), before, item)
        r = run("add", str(self.epic), stdin='{"type": "story", "title": "\\ud800"}')  # a lone surrogate
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertEqual(path.read_bytes(), before)
        self.assertEqual(self.add_entry(self.initiative, {"type": "story", "title": "x"}).returncode, 1)

    EPIC_REQUIREMENTS = (
        "---\ntype: epic\ncovers: [R2]\nafter: []\n---\n# Cart\n\n## Description\n\nThe cart.\n\n"
        "## Requirements\n\n- R10 (parent R3): Totals show tax.\n- R1 (parent R2): A shopper can add an item.\n\n"
        "## References\n\n- parent — out/initiative-checkout/initiative-checkout.md, section Requirements\n"
    )
    LEAF = (
        '---\nid: 1\ntype: story\ntitle: "Add an item"\nparent: epic-cart\ncovers: [R1, R10]\nafter: []\n'
        "tracker_id: SHOP-4\nhitl: false\n---\n\n# Add an item\n\n## Description\n\nA shopper adds an item.\n\n"
        "## Requirements\n\nVerify: the cart shows it.\n\n## References\n\n- parent — epic-cart.md, section Requirements\n\n"
        "## Notes\n\n- Decision: one item at a time.\n"
    )

    def body(self, *args):
        r = run("body", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_body_is_the_file_without_frontmatter_title_or_description_heading_plus_covers_lines(self):
        (self.epic / "epic-cart.md").write_text(self.EPIC_REQUIREMENTS, encoding="utf-8")
        self.add("story-add-an-item.md", self.LEAF)
        out = self.body(str(self.epic), "1")
        self.assertEqual(out["title"], "Add an item")
        self.assertEqual(out["file"], str(tk(self.epic).resolve() / "story-add-an-item.md"))
        self.assertEqual(
            out["body"],
            "A shopper adds an item.\n\n## Requirements\n\nVerify: the cart shows it.\n\n## References\n\n"
            "- parent — epic-cart.md, section Requirements\n"
            "- covers — R1 (parent R2): A shopper can add an item.\n"
            "- covers — R10 (parent R3): Totals show tax.\n\n"
            "## Notes\n\n- Decision: one item at a time.\n",
        )
        self.assertEqual((tk(self.epic) / "story-add-an-item.md").read_text(encoding="utf-8"), self.LEAF)
        self.assertEqual(self.body(str(tk(self.epic) / "story-add-an-item.md")), out)
        (self.root / "story-add-an-item.md").write_text('---\ntitle: "other"\n---\n\nNot this one.\n')
        r = run("body", str(self.epic), "story-add-an-item.md", cwd=self.root)
        self.assertEqual(json.loads(r.stdout), out, r.stderr)

    def test_body_by_path_can_use_a_plain_parent_document(self):
        parent = self.epic / "epic-cart.md"
        parent.write_text("# Cart\n## Requirements\n- R1: Add an item.\n- R10: Show tax.\n", encoding="utf-8")
        self.add("story-add-an-item.md", self.LEAF)
        out = self.body(str(tk(self.epic) / "story-add-an-item.md"))
        self.assertIn("- covers — R10: Show tax.", out["body"])

    def test_localized_prose_keeps_spec_sections_and_tracker_coverage(self):
        self.add("story-add-an-item.md", self.LEAF.replace("A shopper adds an item.", "Adicione um item."))
        for heading in ("Requirements", "Capabilities", "Capabilities Matrix"):
            with self.subTest(heading=heading):
                parent = self.EPIC_REQUIREMENTS.replace("## Requirements", f"## {heading}").replace(
                    "Totals show tax.", "Totais com imposto."
                )
                (self.epic / "epic-cart.md").write_text(parent, encoding="utf-8")

                body = self.body(str(self.epic), "1")["body"]
                self.assertIn("Adicione um item.", body)
                self.assertIn("Totais com imposto.", body)
                self.assertNotIn("## Description", body)

    def test_body_of_an_epic_reads_its_covers_from_the_initiative(self):
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\n---\n# Checkout\n\n## Requirements\n\nR2 (prd FR-1): Shoppers buy online.\n"
        )
        (self.epic / "epic-cart.md").write_text(self.EPIC_REQUIREMENTS, encoding="utf-8")
        out = self.body(str(self.epic / "epic-cart.md"))
        self.assertEqual(out["title"], "Cart")
        self.assertTrue(out["body"].startswith("The cart.\n\n## Requirements\n"), out["body"])
        self.assertTrue(
            out["body"].endswith("section Requirements\n- covers — R2 (prd FR-1): Shoppers buy online.\n"), out["body"]
        )

    def test_body_refuses_a_covered_id_the_parent_lacks_and_an_entry_not_yet_pulled(self):
        (self.epic / "epic-cart.md").write_text(self.EPIC_REQUIREMENTS.replace("- R10", "- R11"), encoding="utf-8")
        self.add("story-add-an-item.md", self.LEAF)
        r = run("body", str(self.epic), "1")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(json.loads(r.stderr)["missing"], ["R10"])
        self.breakdown_epic()
        r = run("body", str(self.epic), "2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("tickets.py pull", json.loads(r.stderr)["error"])

    def test_find_by_cross_ref_id_file_tracker_id_and_title(self):
        pricing = self.pricing()
        self.breakdown_epic()
        self.add("story-contract.md", ticket("done", 1, tracker_id='"PRICE-1"'), pricing)
        run("pull", str(self.epic), "1")

        def find(folder, ref):
            r = run("find", str(folder), ref)
            self.assertEqual(r.returncode, 0, r.stderr)
            return json.loads(r.stdout)

        hit = find(self.initiative, "2.1")
        self.assertEqual((hit["folder"], hit["id"], hit["file"]), ("epic-cart", 1, "story-scaffold.md"))
        self.assertEqual(hit["story_file"], str((tk(self.epic) / "story-scaffold.md").resolve()))
        self.assertNotIn("path", hit)
        self.assertEqual(find(self.epic, "3")["title"], "Tax engine?")
        self.assertIsNone(find(self.epic, "3")["story_file"])
        self.assertEqual(find(self.epic, "1.1")["file"], "story-contract.md")
        self.assertEqual(find(self.epic, "price-1")["file"], "story-contract.md")
        self.assertEqual(find(self.initiative, "story-scaffold")["folder"], "epic-cart")
        self.assertEqual(find(self.initiative, "ui shell")["id"], 2)
        self.assertEqual(find(self.epic, "codes")["id"], 4)
        r = run("find", str(self.initiative), "in")
        self.assertEqual(r.returncode, 1)
        self.assertIn("more than one", r.stderr)
        r = run("find", str(self.initiative), "9.1")
        self.assertEqual(r.returncode, 1)
        self.assertIn("no ticket matches", r.stderr)

    def test_pull_refuses_a_file_name_already_taken(self):
        self.breakdown_epic()
        self.add("story-ui-shell.md", "notes, not a ticket\n")
        r = run("pull", str(self.epic), "2")
        self.assertEqual(r.returncode, 1)
        self.assertIn("exists already", r.stderr)

    def test_pull_writes_references_and_notes(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace(
                'title = "Scaffold"',
                'title = "Scaffold"\nunknown = "Which host?"\nreferences = ["SPINE.md#ad-8"]\nnotes = ["Reuse the mailer."]',
            )
        )
        self.assertEqual(run("pull", str(self.epic), "1").returncode, 0)
        text = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8")
        parent = (self.epic / "epic-cart.md").resolve().relative_to(self.root.resolve()).as_posix()
        self.assertIn(f"## References\n\n- parent — {parent}\n- SPINE.md#ad-8\n", text)
        self.assertIn("## Notes\n\n- Unknown: Which host?\n- Reuse the mailer.\n", text)

    def test_a_quoted_title_survives_the_pull(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', "title = 'Say \"hi\"'"))
        self.assertEqual(run("pull", str(self.epic), "1").returncode, 0)
        self.assertEqual(self.next()["ready_to_start"][0]["title"], 'Say "hi"')

    def test_references_must_be_a_list(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold"\nreferences = "SPINE.md"'))
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("`references` must be a list", r.stderr)

    def test_dropped_prerequisite_still_blocks(self):
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("dropped", 1))
        self.add("story-ui-shell.md", ticket("", 2, after="[1]"))
        out = self.next()
        self.assertEqual(self.files(out["blocked"])[0], "story-ui-shell.md")
        self.assertEqual(out["ready_to_refine"], [])
        self.assertEqual(out["ready_to_start"], [])

    def test_malformed_breakdown_errors(self):
        for text, message in (
            (self.BREAKDOWN.replace("id = 3", "id = 2"), "two entries with id 2"),
            (self.BREAKDOWN.replace("after = [2, 3]", "after = [2, 9]"), "names no entry in epic-cart"),
            (self.BREAKDOWN.replace('type = "spike"', 'type = "task"'), "is not one of"),
            (self.BREAKDOWN.replace("id = 4", 'id = "3"'), "two entries with id 3"),
            (self.BREAKDOWN.replace("id = 4", 'id = "4-b"'), "needs an `id`"),
            (self.BREAKDOWN.replace("id = 4", 'id = "true"'), "needs an `id`"),
            (self.BREAKDOWN.replace("id = 4\n", ""), "needs an `id`"),
            ("[[entry]\nid = ", "tickets.toml"),
            ('[entry]\nid = 1\ntype = "story"\n', "[[entry]]"),
            (self.BREAKDOWN.replace('covers = ["R4"]', "covers = 1"), "must be a list"),
            # TOML reads a bare 1.10 as the number 1.1; the entry would wait on 1.1 with no error.
            (self.BREAKDOWN.replace("after = [2, 3]", "after = [2, 1.10]"), 'in quotes, like "1.10"'),
            (self.BREAKDOWN.replace("after = [2, 3]", "after = [2, true]"), 'in quotes, like "1.10"'),
        ):
            self.breakdown_epic(text)
            r = run("next", str(self.epic))
            self.assertEqual(r.returncode, 1, text)
            self.assertIn(message, json.loads(r.stderr)["error"])

    def test_a_leaf_with_an_unknown_type_errors(self):
        # A leaf-named file whose `type` is not story | spike | bug is an error,
        # not a silent skip (it would vanish from status/next).
        self.breakdown_epic()
        self.add("story-stray.md", ticket("", 1, kind="bugfix"))
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn(
            "story-stray.md: type 'bugfix' is not one of story, spike, bug",
            json.loads(r.stderr)["error"],
        )

    def test_a_leaf_with_a_false_valued_type_errors(self):
        # A false-valued type (false/0) must not be silently skipped either.
        self.breakdown_epic()
        self.add("story-stray.md", ticket("", 1, kind="false"))
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("story-stray.md", json.loads(r.stderr)["error"])

    def test_a_leaf_with_an_empty_type_errors(self):
        # An explicit empty type is invalid, not "absent" -- it must not be skipped.
        self.breakdown_epic()
        self.add("story-stray.md", ticket("", 1, kind='""'))
        r = run("status", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("story-stray.md", json.loads(r.stderr)["error"])

    def test_a_plan_with_a_plan_type_is_not_an_unknown_leaf(self):
        # A file with `ticket:` is a plan, whatever its type (feature, bugfix...).
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1))
        self.add("story-scaffold-plan.md", "---\nticket: 1\ntype: feature\nstatus: in-progress\n---\n")
        self.assertEqual(run("status", str(self.epic)).returncode, 0)

    def test_ticket_waits_on_an_entry_in_another_epic(self):
        pricing = self.pricing()
        self.breakdown_epic(
            self.BREAKDOWN.replace('title = "UI shell"\nafter = [1]', 'title = "UI shell"\nafter = [1, "1.1"]')
        )
        self.add("story-scaffold.md", ticket("done", 1))
        out = self.next()
        self.assertEqual([e["id"] for e in out["ready_to_start"]], [3])
        self.assertEqual(out["blocked"][0]["after"], [1, "1.1"])
        self.add("story-contract.md", ticket("done", 1), pricing)
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], [2, 3])

    def test_whole_epic_prerequisite_and_epic_gate(self):
        pricing = self.pricing()
        self.add("story-scaffold.md", ticket("draft", 1, after="[epic-pricing]"))
        self.assertEqual(self.files(self.next()["blocked"]), ["story-scaffold.md"])
        (pricing / "epic-pricing.md").write_text("---\ntype: epic\nstatus: done\n---\n")
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["story-scaffold.md"])
        gated = self.add_epic("epic-tax", after="[epic-cart]")
        self.add("story-rates.md", ticket("draft", 1), gated)
        out = json.loads(run("next", str(gated)).stdout)
        self.assertEqual(out["blocked"][0]["after"], [])
        self.assertEqual(out["blocked"][0]["gated_by"], ["epic-cart"])

    def test_gate_deadlock_with_a_ticketless_epic_is_a_cycle(self):
        self.add_epic("epic-tax", after="[epic-cart]")
        self.add("story-scaffold.md", ticket("draft", 1, after="[epic-tax]"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cycle", r.stderr)

    def test_tracker_ids_resolve_across_epics_and_duplicates_collapse(self):
        pricing = self.pricing()
        self.add("story-contract.md", ticket("done", 1, tracker_id='"PRICE-1"'), pricing)
        self.add("story-scaffold.md", ticket("draft", 1, after="[PRICE-1, price-1, 1.1, 1.01]"))
        out = self.next()
        self.assertEqual(out["ready_to_refine"][0]["after"], ["1.1"])

    def test_malformed_files_name_their_folder(self):
        pricing = self.pricing()
        self.seed()
        cases = (
            (ticket("todo", 1), "epic-pricing/tickets/story-contract.md"),
            (ticket("draft", 1).replace("after: []", "after: [1"), "story-contract.md: frontmatter is not valid YAML"),
            (ticket("draft", 1).replace("---\n\n# x", "\n# x"), "does not close"),
        )
        for text, message in cases:
            self.add("story-contract.md", text, pricing)
            self.assertIn(message, json.loads(run("next", str(self.epic)).stderr)["error"])
        self.add("story-contract.md", ticket("draft", 1), pricing)
        (pricing / "epic-pricing.md").write_text("---\ntype: epic\nstatus: Finished\n---\n")
        self.assertIn("epic-pricing/epic-pricing.md", json.loads(run("next", str(self.epic)).stderr)["error"])

    def test_cross_epic_unknown_target_and_cycle_error(self):
        pricing = self.pricing()
        for ref, message in (("9.1", "names no epic id"), ("1.9", "names no entry"), ("epic-missing", "names no epic")):
            self.add("story-scaffold.md", ticket("draft", 1, after=f"[{ref}]"))
            r = run("next", str(self.epic))
            self.assertEqual(r.returncode, 1)
            self.assertIn(message, json.loads(r.stderr)["error"])
        self.add("story-scaffold.md", ticket("draft", 1, after="[1.2]"))
        self.add("story-contract.md", ticket("draft", 1, after="[2.1]"), pricing)
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cycle", r.stderr)

    def test_initiative_view_spans_epics_in_file_order_and_reports_unpinned_after(self):
        self.pricing()
        self.breakdown_epic()
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n'
            '[[epic]]\nid = 2\nslug = "epic-cart"\nafter = [{ epic = 1, needs = "the pricing contract" }]\n'
        )
        out = json.loads(run("next", str(self.initiative)).stdout)
        self.assertEqual([(e["epic"], e["id"]) for e in out["ready_to_start"]], [("epic-pricing", 1), ("epic-cart", 1)])
        self.assertEqual(
            out["unpinned_after"], [{"epic": "epic-cart", "after": "epic-pricing", "needs": "the pricing contract"}]
        )
        self.breakdown_epic(
            self.BREAKDOWN.replace('title = "UI shell"\nafter = [1]', 'title = "UI shell"\nafter = [1, "1.1"]')
        )
        status = json.loads(run("status", str(self.initiative)).stdout)
        self.assertEqual(status["unpinned_after"], [])
        self.assertEqual(status["counts"], {"total": 6, "planned": 6})
        self.assertEqual([(e["slug"], e["id"]) for e in status["epics"]], [("epic-pricing", 1), ("epic-cart", 2)])
        self.assertEqual(status["tickets"][0]["blocks"], [2, "2.2"])
        self.assertEqual(status["longest_remaining_chain"][1:], ["2.2", "2.4"])
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n[[epic]]\nid = 2\nslug = "epic-cart"\nafter = [{ epic = "epic-x" }]\n'
        )
        r = run("status", str(self.initiative))
        self.assertEqual(r.returncode, 1)
        self.assertIn("no epic listed", r.stderr)
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 2\nslug = "epic-cart"\n\n[[epic]]\nid = 2\nslug = "epic-pricing"\n'
        )
        self.assertIn("two epics with id 2", run("status", str(self.initiative)).stderr)

    def test_status_shows_the_declared_epic_graph_before_and_after_inception(self):
        self.pricing()
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n'
            '[[epic]]\nid = 2\nslug = "epic-cart"\nafter = [{ epic = 1, needs = "the pricing contract" }]\n'
        )
        for _ in range(2):
            status = json.loads(run("status", str(self.initiative)).stdout)
            self.assertEqual(
                [(e["slug"], e["after"], e["gated_by"]) for e in status["epics"]],
                [
                    ("epic-pricing", [], []),
                    ("epic-cart", [{"epic": "epic-pricing", "needs": "the pricing contract"}], []),
                ],
            )
            self.breakdown_epic()

    def test_an_undeclared_or_backward_cross_epic_after_is_reported(self):
        self.pricing()
        self.breakdown_epic()
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n[[epic]]\nid = 2\nslug = "epic-cart"\n'
        )
        (tk(tk(self.initiative) / "epic-pricing") / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pricing contract"\nafter = ["2.1"]\n'
        )
        for command, folder in (("status", self.initiative), ("next", self.initiative), ("status", self.epic)):
            out = json.loads(run(command, str(folder)).stdout)
            if folder == self.epic:
                self.assertEqual((out["undeclared_after"], out["order_conflict"]), ([], []))
                continue
            self.assertEqual(
                out["undeclared_after"], [{"epic": "epic-pricing", "after": "epic-cart", "ref": "1.1", "names": "2.1"}]
            )
            self.assertEqual(out["order_conflict"], [{"epic": "epic-pricing", "after": "epic-cart"}])
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\nafter = [{ epic = 2, needs = "the cart" }]\n\n'
            '[[epic]]\nid = 2\nslug = "epic-cart"\n'
        )
        out = json.loads(run("status", str(self.initiative)).stdout)
        self.assertEqual(out["undeclared_after"], [])
        self.assertEqual(out["order_conflict"], [{"epic": "epic-pricing", "after": "epic-cart"}])

    def test_after_naming_a_backlog_file_says_to_move_it_into_the_epic(self):
        self.add("story-thing.md", ticket("", kind="story"), self.add_backlog())
        self.add("story-scaffold.md", ticket("draft", 1, after="[story-thing]"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("move a backlog ticket into the epic as an entry", json.loads(r.stderr)["error"])
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("draft", 1, after="[story-ui-shell]"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("use the entry's id", json.loads(r.stderr)["error"])

    def test_an_epic_gate_counts_once_and_its_order_before_inception(self):
        self.pricing()
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-cart"\n\n[[epic]]\nid = 2\nslug = "epic-pricing"\n'
        )
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\nafter: [epic-pricing]\n---\n# epic-cart\n")
        out = json.loads(run("status", str(self.initiative)).stdout)
        self.assertEqual(
            (out["undeclared_after"], out["order_conflict"]), ([], [{"epic": "epic-cart", "after": "epic-pricing"}])
        )
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Scaffold"\nafter = ["epic-pricing"]\n')
        out = json.loads(run("status", str(self.initiative)).stdout)
        self.assertEqual(
            out["undeclared_after"],
            [{"epic": "epic-cart", "after": "epic-pricing", "ref": "1.1", "names": "epic-pricing"}],
        )
        self.assertEqual(out["order_conflict"], [{"epic": "epic-cart", "after": "epic-pricing"}])

    def test_epics_need_an_id_a_slug_and_a_valid_after(self):
        self.pricing()
        toml = tk(self.initiative) / "tickets.toml"
        good = toml.read_text(encoding="utf-8")
        for bad, message in (
            (good.replace("id = 2\n", ""), "needs an `id`"),
            (good.replace('slug = "epic-cart"', 'slug = "epic-pricing"'), "two epics with slug"),
            (good.replace('slug = "epic-cart"\n', ""), "needs a `slug`"),
            (good + "after = [{ epic = true }]\n", "epic = <id or slug>"),
        ):
            toml.write_text(bad, encoding="utf-8")
            r = run("status", str(self.initiative))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(message, r.stderr)

    def test_find_prefers_the_folder_asked_about_for_a_file_name(self):
        pricing = self.pricing()
        self.add("story-scaffold.md", ticket("", 1), pricing)
        self.breakdown_epic()
        run("pull", str(self.epic), "1")
        r = run("find", str(pricing), "story-scaffold")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["folder"], "epic-pricing")
        r = run("find", str(self.initiative), "story-scaffold")
        self.assertEqual(r.returncode, 1)
        self.assertIn("more than one", r.stderr)

    def test_a_numeric_tracker_id_is_never_a_sibling_id(self):
        self.seed(s1="done")
        self.add("story-ui-shell.md", ticket("done", 2, tracker_id='"47"'))
        self.add("story-tracer.md", ticket("", 3, after='["47"]'))
        self.assertIn("story-tracer.md", self.files(self.next()["ready_to_refine"]))

    def test_a_quoted_number_is_a_tracker_id_and_a_bare_one_a_sibling(self):
        self.add("story-scaffold.md", ticket("done", 1, tracker_id="101"))
        self.add("story-ui-shell.md", ticket("draft", 2, after='["101"]'))
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["story-ui-shell.md"])
        self.add("story-ui-shell.md", ticket("draft", 2, after="[101]"))
        self.assertIn("names no entry", run("next", str(self.epic)).stderr)

    def test_an_id_takes_letters_and_digits_wherever_a_number_goes(self):
        pricing = self.add_epic("epic-pricing")
        (tk(pricing) / "tickets.toml").write_text(
            '[[entry]]\nid = "6a"\ntype = "story"\ntitle = "Pricing contract"\n\n'
            '[[entry]]\nid = 7\ntype = "story"\ntitle = "Pricing rules"\nafter = ["6a"]\n'
        )
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = "1b"\nslug = "epic-pricing"\n\n'
            '[[epic]]\nid = 2\nslug = "epic-cart"\nafter = [{ epic = "1b", needs = "prices" }]\n'
        )
        self.breakdown_epic('[[entry]]\nid = "2a"\ntype = "story"\ntitle = "Totals for 6a"\nafter = ["1b.6a"]\n')
        status = json.loads(run("status", str(self.initiative)).stdout)
        rows = {r["ref"]: r for r in status["tickets"]}
        self.assertEqual(list(rows), ["1b.6a", "1b.7", "2.2a"])
        self.assertEqual((rows["1b.7"]["after"], rows["2.2a"]["after"]), (["6a"], ["1b.6a"]))
        self.assertEqual(status["unpinned_after"] + status["undeclared_after"], [])

        self.assertEqual(run("pull", str(pricing), "7").returncode, 0)
        self.assertIn("id: 7\n", (tk(pricing) / "story-pricing-rules.md").read_text(encoding="utf-8"))
        self.assertIn("after: [6a]\n", (tk(pricing) / "story-pricing-rules.md").read_text(encoding="utf-8"))
        self.assertEqual(run("pull", str(pricing), "6a").returncode, 0)
        self.assertIn("id: 6a\n", (tk(pricing) / "story-pricing-contract.md").read_text(encoding="utf-8"))
        self.assertNotIn("drift", json.dumps(self.status_rows(pricing)))

        self.assertEqual([e["id"] for e in self.next()["blocked"]], ["2a"])
        self.add("story-pricing-contract-plan.md", plan("6a", "done"), pricing)
        self.assertEqual([e["id"] for e in self.next()["ready_to_start"]], ["2a"])
        # A bare lettered id names its ticket from any folder, before the title that contains it.
        for folder, ref in ((self.initiative, "1b.6a"), (pricing, "6a"), (self.initiative, "6a"), (self.epic, "6a")):
            found = json.loads(run("find", str(folder), ref).stdout)
            self.assertEqual((found["id"], found["state"]), ("6a", "done"))
        self.assertEqual(run("mark", str(self.epic), "2a", "in-review").returncode, 0)
        self.assertIn("ticket: 2a\n", (tk(self.epic) / "story-totals-for-6a-result.md").read_text(encoding="utf-8"))
        self.assertEqual(self.status_rows(self.epic)[0]["state"], "review")

    def test_two_files_sharing_an_id_error(self):
        self.add("story-a.md", ticket("done", 1))
        self.add("story-b.md", ticket("draft", 1))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("share the id 1", json.loads(r.stderr)["error"])

    def test_malformed_input_returns_json_error(self):
        (tk(self.epic) / "story-bad.md").write_bytes(ticket("draft", 1).encode().replace(b"# x", b"\xff"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("error", json.loads(r.stderr))
        (tk(self.epic) / "story-bad.md").unlink()
        self.seed()
        (self.root / "_bmad" / "custom" / "ticketing-store-config.toml").write_text("[tickets\nstore = ")
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("error", json.loads(r.stderr))

    def test_leaf_without_id_sorts_last_and_container_file_is_ignored(self):
        self.seed()
        self.add("bug-stray.md", ticket("", kind="bug"))
        out = json.loads(run("status", str(self.epic)).stdout)
        self.assertEqual(out["tickets"][-1]["file"], "bug-stray.md")
        self.assertIsNone(out["tickets"][-1]["id"])
        self.assertEqual(out["counts"]["total"], 6)

    def mark(self, *args):
        r = run("mark", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_mark_writes_a_plan_beside_the_leaf_and_never_the_leaf(self):
        self.seed()
        leaf = (tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8")
        out = self.mark(str(self.epic), "1", "in-progress", "--assignee", "ann")
        plan_file = tk(self.epic) / "story-scaffold-result.md"
        self.assertEqual(
            out,
            {
                "plan": str(plan_file.resolve()),
                "created": True,
                "status": "in-progress",
                "assignee": "ann",
                "blocked_at": "",
                "blocked_reason": "",
            },
        )
        self.assertEqual((tk(self.epic) / "story-scaffold.md").read_text(encoding="utf-8"), leaf)
        self.assertEqual(
            plan_file.read_text(encoding="utf-8"),
            '---\ntitle: "x"\nticket: 1\nstatus: in-progress\nassignee: "ann"\n---\n',
        )
        self.assertEqual(self.files(self.next()["in_progress"]), ["story-scaffold.md"])

    def test_mark_clears_the_leafs_blocking_fields_and_takes_a_literal_assignee(self):
        path = tk(self.epic) / "story-scaffold.md"
        path.write_text(ticket("", 1, blocked_at="2026-09-05", blocked_reason="legal"))
        out = self.mark(str(self.epic), "1", "draft", "--assignee", "\\1")
        self.assertEqual(out["assignee"], "\\1")
        text = (tk(self.epic) / "story-scaffold-result.md").read_text(encoding="utf-8")
        self.assertNotIn("blocked_at", text)
        self.assertIn('assignee: "\\\\1"\n', text)
        self.assertIn("blocked_reason", path.read_text(encoding="utf-8"))
        self.assertEqual(self.files(self.next()["ready_to_refine"]), ["story-scaffold.md"])

    def test_mark_on_a_pulled_leaf_keeps_the_leafs_assignee_in_the_new_plan(self):
        self.breakdown_epic()
        run("pull", str(self.epic), "1")
        self.add(
            "story-scaffold.md",
            (tk(self.epic) / "story-scaffold.md").read_text().replace("---\n\n", 'assignee: "bob"\n---\n\n', 1),
        )
        self.mark(str(self.epic), "1", "ready-for-dev")
        text = (tk(self.epic) / "story-scaffold-result.md").read_text(encoding="utf-8")
        self.assertEqual(text, '---\ntitle: "Scaffold"\nticket: 1\nstatus: ready-for-dev\nassignee: "bob"\n---\n')
        self.assertEqual(
            [(e["file"], e["assignee"]) for e in self.next()["ready_to_start"]], [("story-scaffold.md", "bob")]
        )

    def test_find_on_an_entry_with_nothing_yet(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace(
                'title = "UI shell"',
                'title = "UI shell"\ndescription = "The page frame."\nverify = "It renders."\n'
                'unknown = "Which grid?"\nreferences = ["SPINE.md#ad-8"]\nnotes = ["Reuse the header."]',
            )
        )
        r = run("find", str(self.epic), "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        hit = json.loads(r.stdout)
        epic = self.epic.resolve()
        self.assertEqual((hit["id"], hit["title"], hit["state"], hit["after"]), (2, "UI shell", "planned", [1]))
        self.assertEqual(
            {k: hit[k] for k in ("folder", "description", "verify", "references", "notes", "unknown")},
            {
                "folder": "epic-cart",
                "description": "The page frame.",
                "verify": "It renders.",
                "references": ["SPINE.md#ad-8"],
                "notes": ["Reuse the header."],
                "unknown": "Which grid?",
            },
        )
        self.assertIsNone(hit["story_file"])
        self.assertEqual(hit["plan"], str(tk(epic) / "story-ui-shell-result.md"))
        self.assertFalse(Path(hit["plan"]).exists())
        self.assertEqual(hit["epic_file"], str(epic / "epic-cart.md"))

    def test_find_names_a_joined_plan_whatever_its_name(self):
        self.breakdown_epic()
        self.add("custom-name.md", plan(2, "in-progress"))
        hit = json.loads(run("find", str(self.epic), "2").stdout)
        self.assertEqual(hit["plan"], str(tk(self.epic).resolve() / "custom-name.md"))
        self.assertEqual(hit["status"], "in-progress")

    def test_find_on_a_refined_entry_names_its_story_file_and_the_plan_after_it(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold, renamed"'))
        self.add("story-scaffold.md", ticket("", 1))
        hit = json.loads(run("find", str(self.epic), "1").stdout)
        self.assertEqual(hit["story_file"], str(tk(self.epic).resolve() / "story-scaffold.md"))
        self.assertEqual(hit["plan"], str(tk(self.epic).resolve() / "story-scaffold-result.md"))

    def test_find_on_a_pulled_entry_leaves_the_text_to_the_file(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace(
                'title = "Scaffold"',
                'title = "Scaffold"\ndescription = "The service."\nverify = "It runs."\n'
                'unknown = "Which host?"\nreferences = ["SPINE.md#ad-8"]\nnotes = ["Reuse the mailer."]',
            )
        )
        self.assertEqual(run("pull", str(self.epic), "1").returncode, 0)
        leaf = tk(self.epic) / "story-scaffold.md"
        leaf.write_text(leaf.read_text(encoding="utf-8").replace("Which host?", "Which region?"), encoding="utf-8")
        hit = json.loads(run("find", str(self.epic), "1").stdout)
        self.assertEqual([hit[k] for k in ("description", "verify", "references", "notes")], ["", "", [], []])
        self.assertEqual(hit["unknown"], "Which region?")
        self.assertEqual(hit["story_file"], str(tk(self.epic).resolve() / "story-scaffold.md"))

    def test_note_adds_to_an_entry_and_to_a_pulled_leaf_file(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace('title = "UI shell"', 'title = "UI shell"\nnotes = ["Reuse the grid."]')
        )
        r = run("note", str(self.epic), "3", "Story 2 added RECOVERY_ERRORS; update it.")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(r.stdout)["file"], str(tk(self.epic).resolve() / "tickets.toml"))
        self.assertEqual(
            json.loads(run("find", str(self.epic), "3").stdout)["notes"], ["Story 2 added RECOVERY_ERRORS; update it."]
        )
        run("note", str(self.epic), "2", 'A "quoted" note.')
        self.assertEqual(
            json.loads(run("find", str(self.epic), "2").stdout)["notes"], ["Reuse the grid.", 'A "quoted" note.']
        )
        self.assertEqual(json.loads(run("find", str(self.epic), "4").stdout)["notes"], [])
        long_note = "x" * 300  # too long for a file name, so it is not mistaken for one
        self.assertEqual(run("note", str(self.epic), "4", long_note).returncode, 0)

        run("pull", str(self.epic), "1")
        leaf = tk(self.epic) / "story-scaffold.md"
        run("note", str(self.epic), "1", "First.")
        self.assertTrue(leaf.read_text(encoding="utf-8").endswith("\n\n## Notes\n\n- First.\n"))
        run("note", str(self.epic), "1", "Second.")
        self.assertTrue(leaf.read_text(encoding="utf-8").endswith("\n\n## Notes\n\n- First.\n- Second.\n"))
        leaf.write_text(leaf.read_text(encoding="utf-8") + "\n## Later\n\nText.\n", encoding="utf-8")
        run("note", str(self.epic), "1", "Third.")
        self.assertIn("- Second.\n- Third.\n\n## Later\n", leaf.read_text(encoding="utf-8"))

    def test_note_refuses_a_started_ticket_a_tracker_store_and_more_than_one_line(self):
        self.breakdown_epic()
        self.add("story-ui-shell-plan.md", plan(2, "draft"))
        before = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        r = run("note", str(self.epic), "2", "Too late.")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("already read the ticket", r.stderr)
        r = run("note", str(self.epic), "3", "two\nlines")
        self.assertIn("one line", r.stderr)
        self.write_store("jira")
        self.assertEqual(run("note", str(self.epic), "3", "Nope.").returncode, 2)
        self.assertEqual((tk(self.epic) / "tickets.toml").read_text(encoding="utf-8"), before)

    def test_note_adds_after_a_note_holding_brackets(self):
        self.breakdown_epic(
            self.BREAKDOWN.replace('title = "Codes"', 'title = "Codes"\nnotes = ["See [docs](x.md) and errors[code]."]')
        )
        run("note", str(self.epic), "4", "Two.")
        run("note", str(self.epic), "4", "Three [x].")
        self.assertEqual(
            json.loads(run("find", str(self.epic), "4").stdout)["notes"],
            ["See [docs](x.md) and errors[code].", "Two.", "Three [x]."],
        )

    @unittest.skipIf(sys.platform == "win32", "Windows passes arguments as Unicode, so none is undecodable")
    def test_note_with_an_undecodable_value_leaves_the_files_unchanged(self):
        self.breakdown_epic()
        run("pull", str(self.epic), "1")
        for ref, name in (("1", "story-scaffold.md"), ("2", "tickets.toml")):
            path = tk(self.epic) / name
            before = path.read_bytes()
            r = subprocess.run(
                [sys.executable, str(SCRIPT), "note", str(self.epic), ref, b"bad \xff"],
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(r.returncode, 0, r.stdout)
            self.assertEqual(path.read_bytes(), before)

    def test_note_refuses_notes_spread_over_lines(self):
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Codes"', 'title = "Codes"\nnotes = [\n  "One.",\n]'))
        before = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        r = run("note", str(self.epic), "4", "Two.")
        self.assertIn("must sit on one line", r.stderr)
        self.assertEqual((tk(self.epic) / "tickets.toml").read_text(encoding="utf-8"), before)

    def test_find_names_the_initiative_file_for_a_leaf_directly_under_it(self):
        solo = self.root / "out" / "initiative-solo"
        solo.mkdir()
        (solo / "initiative-solo.md").write_text("---\ntype: initiative\n---\n# Solo\n")
        (tk(solo) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Only"\n')
        hit = json.loads(run("find", str(solo), "1").stdout)
        self.assertEqual(hit["epic_file"], str(solo.resolve() / "initiative-solo.md"))
        self.assertIsNone(hit["story_file"])

    def test_find_and_mark_in_a_backlog(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", kind="bug"), backlog)
        r = run("find", str(backlog), "bug-x")
        self.assertEqual(r.returncode, 0, r.stderr)
        hit = json.loads(r.stdout)
        self.assertIsNone(hit["epic_file"])
        self.assertEqual(
            [hit[k] for k in ("description", "verify", "references", "notes", "unknown")], ["", "", [], [], ""]
        )
        self.assertEqual(hit["plan"], str(backlog.resolve() / "bug-x-result.md"))
        self.mark(str(backlog), "bug-x", "in-review")
        self.assertIn('\nticket: "bug-x"\n', (backlog / "bug-x-result.md").read_text(encoding="utf-8"))
        rows = self.status_rows(backlog)
        self.assertEqual([(t["file"], t["state"]) for t in rows], [("bug-x.md", "review")])

    def test_mark_done_on_a_plan_only_entry_clears_blocking_and_keeps_the_plan(self):
        self.breakdown_epic()
        path = tk(self.epic) / "story-ui-shell-plan.md"
        self.add(path.name, plan(2, "blocked", assignee="ann", blocked_at="2026-09-05", blocked_reason="legal"))
        before = path.read_text(encoding="utf-8")
        out = self.mark(str(self.epic), "2", "done")
        self.assertEqual((out["created"], out["status"], out["assignee"]), (False, "done", "ann"))
        text = path.read_text(encoding="utf-8")
        self.assertIn("\nstatus: done\n", text)
        self.assertNotIn("blocked_", text)
        expected = [
            line for line in before.splitlines() if not line.startswith(("status:", "blocked_at:", "blocked_reason:"))
        ]
        self.assertEqual([line for line in text.splitlines() if not line.startswith("status:")], expected)
        rows = self.status_rows(self.epic)
        self.assertEqual(rows[1]["state"], "done")
        out = self.next()
        self.assertNotIn(2, [e["id"] for group in ("ready_to_start", "in_progress", "blocked") for e in out[group]])

    def test_mark_on_a_build_plan_keeps_its_body_and_other_frontmatter(self):
        self.breakdown_epic()
        path = tk(self.epic) / "story-scaffold-plan.md"
        text = plan(1, "in-progress").replace("# x\n", "# x\n\nbody: stays\n") + "## Code Review\n"
        self.add(path.name, text)
        self.mark(str(self.epic), "1", "in-review", "--assignee", "ann")
        after = path.read_text(encoding="utf-8")
        self.assertEqual(
            after,
            text.replace(
                "status: 'in-progress' # draft | ready-for-dev | in-progress | in-review | built | done",
                "status: in-review",
            ).replace("\n---\n\n# x", '\nassignee: "ann"\n---\n\n# x'),
        )

    def test_a_blocked_reason_with_colons_and_quotes_reads_back_exactly(self):
        self.breakdown_epic()
        for reason in ('waiting on legal: "terms"', "it's 'odd' \\ and: # not a comment   # still not", "Café ✓ next"):
            out = self.mark(str(self.epic), "2", "blocked", "--blocked", reason)
            self.assertEqual(out["blocked_reason"], reason)
            row = self.next()["blocked"][0]
            self.assertEqual((row["id"], row["status"], row["blocked_reason"]), (2, "blocked", reason))

    def test_mark_with_no_plan_creates_one_that_next_reads(self):
        self.breakdown_epic()
        self.mark(str(self.epic), "2", "ready-for-dev", "--assignee", "ann")
        self.assertEqual(
            (tk(self.epic) / "story-ui-shell-result.md").read_text(encoding="utf-8"),
            '---\ntitle: "UI shell"\nticket: 2\nstatus: ready-for-dev\nassignee: "ann"\n---\n',
        )
        self.assertEqual(
            [(e["id"], e["state"], e["status"], e["assignee"]) for e in self.next()["blocked"]][0],
            (2, "backlog", "ready-for-dev", "ann"),
        )

    def test_a_plan_left_by_a_deleted_entry_is_not_given_to_a_new_one_of_the_same_title(self):
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n')
        self.mark(str(self.epic), "1", "in-progress")
        old = (tk(self.epic) / "story-login-result.md").read_text(encoding="utf-8")
        self.breakdown_epic('[[entry]]\nid = 2\ntype = "story"\ntitle = "Login"\n')

        r = run("find", str(self.epic), "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(Path(json.loads(r.stdout)["plan"]).name, "story-login-2-result.md")
        self.assertEqual(Path(self.mark(str(self.epic), "2", "in-progress")["plan"]).name, "story-login-2-result.md")
        self.assertEqual((tk(self.epic) / "story-login-result.md").read_text(encoding="utf-8"), old)
        r = run("pull", str(self.epic), "2")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((tk(self.epic) / "story-login-2.md").is_file())

    def test_the_fallback_plan_name_is_skipped_too_when_another_ticket_holds_it(self):
        self.breakdown_epic(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n\n[[entry]]\nid = 2\ntype = "story"\ntitle = "Login 3"\n'
        )
        self.mark(str(self.epic), "1", "in-progress")
        self.mark(str(self.epic), "2", "in-progress")
        self.breakdown_epic('[[entry]]\nid = 3\ntype = "story"\ntitle = "Login"\n')

        self.assertEqual(Path(self.mark(str(self.epic), "3", "in-progress")["plan"]).name, "story-login-3-3-result.md")
        self.assertIn("ticket: 2", (tk(self.epic) / "story-login-3-result.md").read_text(encoding="utf-8"))

    def test_a_plan_written_for_this_ticket_after_the_tree_was_read_keeps_its_name(self):
        # Two marks on one ticket: the second read the tree before the first wrote the result.
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n')
        tickets = load_tickets()
        tree = tickets.load_tree(self.epic)
        entry = next(t for t in tree["tickets"] if t["id"] == 1)
        self.mark(str(self.epic), "1", "in-progress")
        self.assertEqual(tickets.plan_path(entry, tree).name, "story-login-result.md")

    def test_a_plan_another_mark_has_created_but_not_written_keeps_its_name(self):
        # The first `mark` has created the result and not yet written it when the second one looks.
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n')
        tickets = load_tickets()
        tree = tickets.load_tree(self.epic)
        entry = next(t for t in tree["tickets"] if t["id"] == 1)
        # Empty, or written only partway: no closing fence yet.
        for partial in (b"", b'---\ntitle: "Login"\nticket: 1\n'):
            with self.subTest(partial=partial):
                (tk(self.epic) / "story-login-result.md").write_bytes(partial)
                self.assertEqual(tickets.plan_path(entry, tree).name, "story-login-result.md")
                r = run("mark", str(self.epic), "1", "in-progress")
                self.assertEqual(r.returncode, 1, r.stdout)
                self.assertEqual(sorted(p.name for p in tk(self.epic).glob("*-result.md")), ["story-login-result.md"])

    def test_a_ticket_keeps_the_name_of_its_own_plan(self):
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n')
        self.mark(str(self.epic), "1", "in-progress")
        self.assertEqual(Path(self.mark(str(self.epic), "1", "in-review")["plan"]).name, "story-login-result.md")
        r = run("pull", str(self.epic), "1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertTrue((tk(self.epic) / "story-login.md").is_file())

    def test_mark_blocked_writes_the_design_notes_plan(self):
        self.breakdown_epic()
        self.mark(str(self.epic), "UI shell", "blocked", "--blocked", 'waiting on legal: "terms"')
        today = date.today().isoformat()
        self.assertEqual(
            (tk(self.epic) / "story-ui-shell-result.md").read_text(encoding="utf-8"),
            f'---\ntitle: "UI shell"\nticket: 2\nstatus: blocked\nblocked_at: "{today}"\n'
            'blocked_reason: "waiting on legal: \\"terms\\""\n---\n',
        )

    def test_mark_refuses_an_empty_ref_and_never_matches_digits_against_titles(self):
        self.pricing()
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Phase 2"'))
        r = run("mark", str(self.initiative), "2", "done")
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("no ticket matches", r.stderr)
        for ref in ("", " "):
            r = run("mark", str(self.epic), ref, "done")
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn("empty", r.stderr)
        self.assertEqual(
            sorted(p.name for pat in ("*-plan.md", "*-result.md") for p in self.initiative.rglob(pat)),
            [],
        )

    @unittest.skipIf(sys.platform == "win32", "Windows passes arguments as Unicode, so none is undecodable")
    def test_mark_with_an_undecodable_value_leaves_the_plan_unchanged(self):
        self.breakdown_epic()
        path = tk(self.epic) / "story-scaffold-plan.md"
        self.add(path.name, plan(1, "in-progress"))
        before = path.read_bytes()
        r = subprocess.run(
            [sys.executable, str(SCRIPT), "mark", str(self.epic), "1", "blocked", "--blocked", b"\xff"],
            capture_output=True,
            check=False,
        )
        self.assertNotEqual(r.returncode, 0, r.stdout)
        self.assertEqual(path.read_bytes(), before)

    def test_mark_leaves_a_plan_name_taken_by_another_file_and_takes_the_next(self):
        self.breakdown_epic()
        for text in (plan(3), "# notes, not a plan\n"):
            with self.subTest(text=text):
                (tk(self.epic) / "story-ui-shell-2-result.md").unlink(missing_ok=True)
                self.add("story-ui-shell-result.md", text)
                r = run("mark", str(self.epic), "2", "done")
                self.assertEqual(r.returncode, 0, r.stderr)
                self.assertEqual(Path(json.loads(r.stdout)["plan"]).name, "story-ui-shell-2-result.md")
                self.assertEqual((tk(self.epic) / "story-ui-shell-result.md").read_text(encoding="utf-8"), text)

    def test_project_root_flag_finds_the_store_for_tickets_outside_the_project(self):
        self.write_store("jira")
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        folder = Path(outside.name) / "epic-cart"
        folder.mkdir()
        (folder / "story-scaffold.md").write_text(ticket("", 1))
        r = run("next", str(folder), cwd=outside.name)
        self.assertEqual((r.returncode, json.loads(r.stderr)["error"].split(";")[1]), (1, " pass --project-root"))
        r = run("--project-root", str(self.root), "next", str(folder))
        self.assertEqual(r.returncode, 2)
        r = run("--project-root", str(self.root), "mark", str(folder), "1", "done")
        self.assertEqual(r.returncode, 2)

    def test_mark_refuses_on_tracker_store(self):
        self.write_store("jira")
        self.seed()
        r = run("mark", str(self.epic), "1", "done")
        self.assertEqual(r.returncode, 2)
        self.assertIn("write verb", r.stderr)

    def test_tracker_receipt_uses_local_identity_and_keeps_assignment_on_the_tracker(self):
        self.write_store("linear")
        original = ticket("", 2, tracker_id="OPS-8", tracker_status="in-progress", assignee="ana")
        self.add("story-shell.md", original)
        args = ("--receipt-only", str(self.epic), "OPS-8")
        start = self.mark(*args, "in-progress", "--baseline", "abc")
        receipt = Path(start["plan"])
        self.assertIn("\nticket: 2\n", receipt.read_text(encoding="utf-8"))
        self.assertNotIn("assignee:", receipt.read_text(encoding="utf-8"))
        blocked = self.mark(*args, "blocked", "--blocked", "no test data")
        self.assertEqual(blocked["blocked_reason"], "no test data")
        built = self.mark(*args, "built", "--baseline", "def")
        self.assertEqual((built["baseline_revision"], built["blocked_reason"]), ("abc", ""))
        self.assertEqual((tk(self.epic) / "story-shell.md").read_text(), original)
        self.assertEqual(self.mirror([{"tracker_id": "OPS-8", "assignee": "jo"}]).returncode, 0)
        self.assertIn("\ntracker_id: OPS-8\n", (tk(self.epic) / "story-shell.md").read_text(encoding="utf-8"))
        row = json.loads(run("find", str(self.epic), "2").stdout)
        self.assertEqual(
            (row["store"], row["status"], row["state"], row["assignee"]), ("linear", "built", "in-progress", "jo")
        )
        for change in [("done",), ("dropped",), ("built", "--assignee", "ana")]:
            self.assertEqual(run("mark", *args, *change).returncode, 2)
        self.assertEqual(self.status_rows(self.epic)[0]["status"], "built")

    def test_find_reports_a_result_naming_the_tracker_id_and_mark_preserves_it(self):
        self.write_store("linear")
        self.add("story-shell.md", ticket("", 2, tracker_id="OPS-8"))
        self.add("story-shell-result.md", plan("OPS-8", "built"))
        row = json.loads(run("find", str(self.epic), "OPS-8").stdout)
        self.assertIn("story-shell-result.md", row["problems"][0])
        self.assertIn("OPS-8", row["problems"][0])
        self.assertEqual(row["status"], "")
        result = run("mark", "--receipt-only", str(self.epic), "2", "in-progress")
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(Path(row["plan"]).read_text(encoding="utf-8"), plan("OPS-8", "built"))

    def test_store_switch_keeps_assignment_and_readiness_with_the_active_store(self):
        self.breakdown_epic()
        self.mark(str(self.epic), "1", "in-progress", "--assignee", "ann")
        self.write_store("linear")
        for assignee in ("jo", ""):
            item = dict(ref="1", tracker_id="OPS-8", assignee=assignee, tracker_status="in-progress")
            result = self.mirror([item])
            self.assertEqual(result.returncode, 0, result.stderr)
            row = json.loads(run("find", str(self.epic), "1").stdout)
            self.assertEqual(row["assignee"], assignee)
            report = run("reconcile", str(self.epic), stdin=json.dumps({"items": [item]}))
            self.assertEqual(json.loads(report.stdout)["changed"], {})
        self.write_store("repo")
        self.mark(str(self.epic), "1", "done")
        row = self.status_rows(self.epic)[0]
        self.assertEqual((row["state"], row["assignee"], row["tracker_id"]), ("done", "ann", "OPS-8"))
        self.assertEqual([r["id"] for r in self.next()["ready_to_start"]], [2, 3])

    def test_local_build_without_tracker_state_cannot_meet_a_prerequisite(self):
        self.write_store("linear")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("built", 1))
        self.assertEqual(self.next("--synced")["ready_to_start"], [])
        (tk(self.epic) / "story-scaffold.md").unlink()
        for state in ("in-progress", "built"):
            self.mark("--receipt-only", str(self.epic), "1", state)
        self.assertEqual(self.next("--synced")["ready_to_start"], [])

    def test_local_blocker_holds_a_ticket_already_in_tracker_review(self):
        self.write_store("linear")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id="OPS-8", tracker_status="review"))
        self.assertEqual([r["id"] for r in self.next("--synced")["ready_to_start"]], [2, 3])
        self.mark("--receipt-only", str(self.epic), "1", "blocked", "--blocked", "integration failed")
        self.assertEqual(self.next("--synced")["ready_to_start"], [])

    def test_local_blocker_holds_an_epic_gated_by_a_completed_ticket(self):
        self.write_store("linear")
        pricing = self.pricing()
        self.add("story-price.md", ticket("", 1, tracker_id="OPS-8", tracker_status="done"), pricing)
        self.breakdown_epic()
        (self.epic / "epic-cart.md").write_text('---\ntype: epic\nafter: ["1.1"]\n---\n')
        self.assertEqual([r["id"] for r in self.next("--synced")["ready_to_start"]], [1])
        self.mark("--receipt-only", str(pricing), "1", "blocked", "--blocked", "integration failed")
        self.assertEqual(self.next("--synced")["ready_to_start"], [])
        board = run("next", str(self.initiative), "--synced")
        held = {row["ref"]: row["blocked_reason"] for row in json.loads(board.stdout)["blocked"]}
        self.assertEqual(held["1.1"], "integration failed")

    def test_review_applies_only_to_the_current_local_build(self):
        self.write_store("linear")
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id="OPS-8", tracker_status="review"))
        args = ("--receipt-only", str(self.epic), "1")
        review = dict(tracker_id="OPS-8", tracker_status="review")
        for _ in range(2):
            for state in ("draft", "ready-for-dev", "in-progress", "in-review"):
                self.mark(*args, state)
                self.assertEqual(self.next("--synced")["ready_to_start"], [], state)
            self.mark(*args, "built")
            # The old tracker review predates this build. The start might never have synced.
            self.assertEqual(self.next("--synced")["ready_to_start"], [])
            result = self.mirror([review])
            self.assertEqual(result.returncode, 0, result.stderr)
            self.mark(*args, "built")  # Repeating completion without a new start is idempotent.
            self.assertEqual([r["id"] for r in self.next("--synced")["ready_to_start"]], [2, 3])

    def test_shared_column_uses_the_teams_verified_state_even_after_reopening(self):
        (self.root / "_bmad/custom/ticketing-store-config.toml").write_text(
            '[tickets]\nstore = "custom"\n[tickets.status]\nin-progress = "Working"\nreview = "Working"\n'
        )
        self.breakdown_epic()
        self.add("story-scaffold.md", ticket("", 1, tracker_id="OPS-8", tracker_status="in-progress"))
        proof = Path(self.mark("--receipt-only", str(self.epic), "1", "built")["plan"])
        before = proof.read_bytes()
        review = dict(tracker_id="OPS-8", tracker_status="review")
        active = dict(review, tracker_status="in-progress")
        self.assertEqual(self.next("--synced")["ready_to_start"], [])
        for change in (review, {"tracker_id": "OPS-8", "assignee": "sam"}):
            self.assertEqual(self.mirror([change]).returncode, 0)
            self.assertEqual([r["id"] for r in self.next("--synced")["ready_to_start"]], [2, 3])
        report = run("reconcile", str(self.epic), stdin=json.dumps({"items": [active]}))
        self.assertEqual(json.loads(report.stdout)["changed"]["OPS-8"], ["tracker_status"])
        for state, ready in (("in-progress", []), ("review", [2, 3]), ("done", [2, 3]), ("in-progress", [])):
            self.assertEqual(self.mirror([dict(review, tracker_status=state)]).returncode, 0)
            self.assertEqual([r["id"] for r in self.next("--synced")["ready_to_start"]], ready)
        self.assertEqual(proof.read_bytes(), before)

    def test_next_on_tracker_store_needs_synced_flag(self):
        self.write_store("linear")
        self.seed()
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 2)
        self.assertIn("sync", r.stderr)
        self.assertEqual(self.next("--synced")["store"], "linear")

    def test_cycle_unknown_prerequisite_and_bad_status_are_errors(self):
        self.seed()
        self.add("story-scaffold.md", ticket("draft", 1, after="[3]"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("cycle", r.stderr)
        self.add("story-scaffold.md", ticket("draft", 1, after="[9]"))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("names no entry in epic-cart", r.stderr)
        self.add("story-scaffold.md", ticket("draft", 1, after='["9"]'))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("matches no ticket", r.stderr)
        self.add("story-scaffold.md", ticket("backlog", 1))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("status 'backlog'", r.stderr)
        self.add("story-scaffold.md", ticket("", 1))
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\nstatus: backlog\n---\n")
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1)
        self.assertIn("in-progress, done, dropped", r.stderr)

    def test_entries_with_no_files_start_without_a_pull(self):
        self.breakdown_epic()
        self.add("old-spec.md", "---\ntype: 'feature'\nstatus: 'done'\nsteps:\n  - a\n---\n")
        out = self.next()
        self.assertNotIn("to_pull", out)
        self.assertEqual([(e["id"], e["state"], e["file"]) for e in out["ready_to_start"]], [(1, "planned", None)])
        self.breakdown_epic(self.BREAKDOWN.replace('title = "Scaffold"', 'title = "Scaffold"\nrefine = true'))
        out = self.next()
        self.assertEqual([e["id"] for e in out["ready_to_refine"]], [1])
        self.assertEqual(out["ready_to_start"], [])

    def test_a_plan_sets_the_state_with_or_without_a_story_file(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "done"))
        self.add("story-ui-shell-plan.md", plan(2, "in-review", assignee="ann"))
        for _ in range(2):
            out = self.next()
            self.assertEqual([(e["id"], e["state"], e["assignee"]) for e in out["in_progress"]], [(2, "review", "ann")])
            self.assertEqual([e["id"] for e in out["ready_to_start"]], [3])
            rows = self.status_rows(self.epic)
            self.assertEqual([r["state"] for r in rows], ["done", "review", "planned", "planned"])
            self.add("story-ui-shell.md", ticket("draft", 2, after="[1]", refined="true", assignee='"bob"'))
        self.assertEqual(out["in_progress"][0]["file"], "story-ui-shell.md")
        self.assertEqual(out["in_progress"][0]["status"], "in-review")
        self.write_store("linear")
        self.add("story-ui-shell.md", ticket("draft", 2, after="[1]", tracker_status="done"))
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["tickets"][1]["state"], "done")

    def test_a_built_plan_reads_as_review_and_mark_accepts_built(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "built"))
        out = self.next()
        self.assertEqual([(e["id"], e["status"], e["state"]) for e in out["in_progress"]], [(1, "built", "review")])
        self.assertEqual([e["id"] for e in out["ready_to_start"]], [2, 3])
        self.assertEqual(self.mark(str(self.epic), "2", "built")["status"], "built")
        self.assertEqual(self.status_rows(self.epic)[1]["state"], "review")

    def test_a_plan_with_blocked_at_blocks_its_entry(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "in-progress", blocked_at="2026-09-05", blocked_reason="legal"))
        out = self.next()
        self.assertEqual([(e["id"], e["blocked_reason"]) for e in out["blocked"]][0], (1, "legal"))
        self.assertEqual(out["in_progress"], [])

    def test_a_leaf_with_blocked_at_and_no_plan_is_blocked_with_its_reason(self):
        self.add(
            "story-scaffold.md",
            ticket("in-progress", 1, blocked_at="2026-09-05", blocked_reason="legal"),
        )
        out = self.next()
        self.assertEqual([(e["file"], e["blocked_reason"]) for e in out["blocked"]], [("story-scaffold.md", "legal")])
        self.assertEqual(out["in_progress"], [])

    def test_a_plan_leaving_out_a_field_blanks_the_leafs_value(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "done"))
        self.add(
            "story-ui-shell.md",
            ticket("in-review", 2, after="[1]", blocked_at="2026-09-05", blocked_reason="legal"),
        )
        self.add("story-ui-shell-plan.md", plan(2))
        self.assertNotIn(2, [e["id"] for e in self.next()["blocked"]])
        row = self.status_rows(self.epic)[1]
        self.assertEqual((row["status"], row["state"], row["blocked_reason"]), ("", "backlog", ""))

    def test_a_quoted_numeric_ticket_joins_its_entry_and_a_doubled_quote_reads_as_one(self):
        self.breakdown_epic()
        self.add("story-ui-shell-plan.md", plan(2, "blocked", blocked_reason="can''t"))
        blocked = self.next()["blocked"]
        self.assertEqual([(e["id"], e["status"], e["blocked_reason"]) for e in blocked][0], (2, "blocked", "can't"))

    def test_a_backlog_plan_joins_its_leaf_by_stem_and_a_leaf_without_a_plan_keeps_its_status(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", kind="bug"), backlog)
        self.add("bug-x-plan.md", plan("bug-x", "in-progress"), backlog)
        self.add("bug-y.md", ticket("in-review", kind="bug"), backlog)
        rows = self.status_rows(backlog)
        self.assertEqual([(r["file"], r["state"]) for r in rows], [("bug-x.md", "in-progress"), ("bug-y.md", "review")])

    def test_two_plans_for_one_ticket_error(self):
        self.breakdown_epic()
        self.add("story-a-plan.md", plan(1))
        self.add("story-b-plan.md", plan(1))
        r = run("next", str(self.epic))
        self.assertEqual(r.returncode, 1, r.stdout)
        for name in ("story-a-plan.md", "story-b-plan.md"):
            self.assertIn(name, json.loads(r.stderr)["error"])

    def test_an_orphan_plan_is_a_problem_and_the_rest_of_the_tree_still_reads(self):
        self.breakdown_epic()
        for ref in (9, "story-nothing"):
            self.add("story-a-plan.md", plan(ref))
            for command in ("next", "status", "trace"):
                r = run(command, str(self.epic))
                self.assertEqual(r.returncode, 0, r.stderr)
                out = json.loads(r.stdout)
                self.assertEqual(len(out["problems"]), 1)
                self.assertIn("story-a-plan.md", out["problems"][0])
            self.assertEqual(self.files(self.next()["ready_to_start"]), [None])

    def test_unlinked_checkpoint_fails_only_its_own_epic_trace(self):
        other = self.add_epic("epic-pricing")
        for folder in (self.epic, other):
            (folder / f"{folder.name}.md").write_text("---\ntype: epic\n---\n## Requirements\n- R1: Show prices.\n")
            self.add("story-price.md", ticket("", 1), folder)
        self.add("story-price-result.md", plan("epic-cart/1", "ready-for-dev"))
        self.assertFalse(json.loads(run("trace", str(self.epic)).stdout)["clean"])
        self.assertTrue(json.loads(run("trace", str(other)).stdout)["clean"])

    def test_an_orphan_plans_id_is_never_given_out_again(self):
        # Entry 12 was deleted by hand; its plan stayed. A new entry 12 would read `done` from the old plan.
        self.breakdown_epic()
        self.add("story-old-thing-plan.md", plan(12, "done"))
        out = json.loads(run("status", str(self.epic)).stdout)
        self.assertEqual(out["next_id"], 13)
        self.assertEqual(len(out["problems"]), 1)
        self.add("story-split-plan.md", plan("20a", "done"))
        self.assertEqual(json.loads(run("status", str(self.epic)).stdout)["next_id"], 21)

    def test_a_loose_plan_at_the_initiative_root_is_not_a_problem(self):
        self.breakdown_epic()
        (self.initiative / "plan-loose-tooling-fix.md").write_text(plan("", "in-progress"), encoding="utf-8")
        for command in ("next", "status"):
            r = run(command, str(self.initiative))
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertNotIn("problems", json.loads(r.stdout))

    def test_a_plan_with_an_unknown_status_blocks_its_ticket_until_mark_fixes_it(self):
        self.breakdown_epic()
        self.add("story-scaffold-plan.md", plan(1, "already-satisfied"))
        out = self.next()
        self.assertEqual(out["ready_to_start"], [])
        blocked = {t["id"]: t for t in out["blocked"]}
        self.assertIn("already-satisfied", blocked[1]["blocked_reason"])
        self.assertIn("status 'already-satisfied'", out["problems"][0])
        self.assertEqual(run("mark", str(self.epic), "1", "done").returncode, 0)
        out = self.next()
        self.assertNotIn("problems", out)
        self.assertEqual([t["id"] for t in out["ready_to_start"]], [2, 3])

    def test_status_lists_a_declared_epic_before_its_folder_exists(self):
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-base"\n\n'
            '[[epic]]\nid = 2\nslug = "epic-cart"\nafter = [{ epic = 1, needs = "the scaffold" }]\n'
        )
        r = run("status", str(self.initiative))
        self.assertEqual(r.returncode, 0, r.stderr)
        base, cart = json.loads(r.stdout)["epics"]
        self.assertEqual((base["slug"], base["id"], base["folder"], base["after"]), ("epic-base", 1, None, []))
        self.assertFalse({"status", "gated_by", "blocks", "next_id"} & base.keys())
        self.assertEqual((cart["folder"], cart["status"], cart["gated_by"], cart["next_id"]), ("epic-cart", "", [], 1))
        self.assertEqual(cart["after"], [{"epic": "epic-base", "needs": "the scaffold"}])
        self.add_epic("epic-extra")
        rows = json.loads(run("status", str(self.initiative)).stdout)["epics"]
        self.assertEqual(
            [(e["slug"], e["folder"]) for e in rows],
            [("epic-base", None), ("epic-cart", "epic-cart"), ("epic-extra", "epic-extra")],
        )

    def test_an_after_naming_a_listed_epic_with_no_folder_says_so(self):
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-base"\n\n[[epic]]\nid = 2\nslug = "epic-cart"\n'
        )
        self.breakdown_epic('[[entry]]\nid = 1\ntype = "story"\ntitle = "Scaffold"\nafter = ["epic-base"]\n')
        r = run("status", str(self.initiative))
        self.assertEqual(r.returncode, 1)
        self.assertIn("has no folder yet; create tickets/epic-base/epic-base.md", json.loads(r.stderr)["error"])
        self.add_epic("epic-base")
        self.assertEqual(run("status", str(self.initiative)).returncode, 0)

    def test_mirror_lists_a_published_container_apart_from_unmatched_and_writes_nothing_to_it(self):
        self.write_store("jira")
        self.breakdown_epic()
        epic_file = self.epic / "epic-cart.md"
        epic_file.write_text('---\ntype: epic\ntracker_id: "CART-E"\nstatus: in-progress\n---\n# epic-cart\n')
        (self.initiative / "initiative-checkout.md").write_text(
            '---\ntype: initiative\ntracker_id: "INIT-1"\n---\n# Checkout\n'
        )
        before = epic_file.read_text(encoding="utf-8")
        r = self.mirror(
            [
                {"ref": "epic-cart", "tracker_status": "done"},
                {"tracker_id": "INIT-1", "tracker_status": "in-progress"},
                {"ref": 1, "tracker_status": "done"},
                {"tracker_id": "NOPE-1", "tracker_status": "done"},
            ]
        )
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(
            out["containers"],
            [
                {"ref": "epic-cart", "folder": "epic-cart", "status": "in-progress", "tracker_status": "done"},
                {"ref": "INIT-1", "folder": "initiative-checkout", "status": "", "tracker_status": "in-progress"},
            ],
        )
        self.assertEqual([m["ref"] for m in out["mirrored"]], ["1"])
        self.assertEqual([u["ref"] for u in out["unmatched"]], ["NOPE-1"])
        self.assertEqual(epic_file.read_text(encoding="utf-8"), before)
        r = self.mirror([{"tracker_id": "cart-e", "tracker_status": "done"}])
        self.assertEqual([c["folder"] for c in json.loads(r.stdout)["containers"]], ["epic-cart"])

    def test_note_add_move_and_pull_keep_each_files_line_endings_and_byte_order_mark(self):
        bom = b"\xef\xbb\xbf"
        pricing = self.pricing()
        cart_text = '[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\nnotes = ["first"]\n\n'
        cart_text += '[[entry]]\nid = 2\ntype = "story"\ntitle = "Logout"\n'
        (tk(self.epic) / "tickets.toml").write_bytes(bom + cart_text.replace("\n", "\r\n").encode())
        (tk(pricing) / "tickets.toml").write_bytes((tk(pricing) / "tickets.toml").read_bytes().replace(b"\r\n", b"\n"))

        self.assertEqual(run("note", str(self.epic), "1", "second").returncode, 0)
        r = run("add", str(self.epic), stdin=json.dumps({"type": "story", "title": "Profile"}))
        self.assertEqual(r.returncode, 0, r.stderr)
        r = run("move", str(self.epic), "2", str(pricing))
        self.assertEqual(r.returncode, 0, r.stderr)
        moved = json.loads(r.stdout)["id"]
        self.assertEqual(run("pull", str(pricing), str(moved)).returncode, 0)

        cart = (tk(self.epic) / "tickets.toml").read_bytes()
        self.assertTrue(cart.startswith(bom))
        self.assertNotIn(b"\n", cart.replace(b"\r\n", b""))
        self.assertIn(b"second", cart)
        dest = (tk(pricing) / "tickets.toml").read_bytes()
        self.assertFalse(dest.startswith(bom))
        self.assertNotIn(b"\r", dest)
        self.assertNotIn(b"\r", (tk(pricing) / "story-logout.md").read_bytes())

        # A note on a pulled story file keeps that file's CRLF and byte-order mark.
        leaf = tk(pricing) / "story-logout.md"
        leaf.write_bytes(bom + leaf.read_bytes().replace(b"\n", b"\r\n"))
        self.assertEqual(run("note", str(pricing), str(moved), "leaf note").returncode, 0)
        raw = leaf.read_bytes()
        self.assertTrue(raw.startswith(bom))
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertIn(b"- leaf note\r\n", raw)

    def test_a_write_follows_most_of_the_files_lines_and_gives_a_new_file_lf(self):
        encode_like = load_tickets().encode_like
        self.assertEqual(encode_like("a\nb\n", b"x\r\ny\r\nz\n"), b"a\r\nb\r\n")
        self.assertEqual(encode_like("a\nb\n", b"x\ny\nz\r\n"), b"a\nb\n")  # one stray CRLF does not convert the file
        self.assertEqual(encode_like("a\r\nb\n", None), b"a\nb\n")  # CRLF inside new text, such as a description
        self.assertEqual(encode_like("a\n", b"\xef\xbb\xbfx\n"), b"\xef\xbb\xbfa\n")

    def test_move_takes_the_entry_its_file_and_plan_along_and_rewrites_every_after(self):
        pricing = self.pricing()
        self.breakdown_epic()
        (tk(pricing) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pricing contract"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Pricing rules"\nafter = [1, "2.2"] # waits on the shell\n'
        )
        self.assertEqual(run("pull", str(self.epic), "2").returncode, 0)
        self.mark(str(self.epic), "2", "in-progress")
        r = run("move", str(self.epic), "2", str(pricing))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(
            [out[k] for k in ("from", "to", "old_id", "id", "ref", "file", "plan", "next_id")],
            [
                "epic-cart",
                "epic-pricing",
                2,
                3,
                "1.3",
                "story-ui-shell.md",
                "story-ui-shell-result.md",
                {"epic-cart": 5},
            ],
        )
        self.assertEqual(
            {r["where"]: r["after"] for r in out["rewritten"]},
            {
                "epic-cart/tickets/tickets.toml entry 4": ["1.3", 3],
                "epic-pricing/tickets/tickets.toml entry 2": [1, 3],
                "epic-pricing/tickets/tickets.toml entry 3": ["2.1"],
                "epic-pricing/tickets/story-ui-shell.md": ["2.1"],
            },
        )
        cart = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        self.assertTrue(cart.startswith("next_id = 5\n\n[[entry]]\nid = 1\n"), cart)
        self.assertNotIn("UI shell", cart)
        self.assertIn('after = ["1.3", 3]\n', cart)
        text = (tk(pricing) / "tickets.toml").read_text(encoding="utf-8")
        self.assertIn("after = [1, 3] # waits on the shell\n", text)
        self.assertTrue(
            text.endswith('[[entry]]\nid = 3\ntype = "story"\ntitle = "UI shell"\nafter = ["2.1"]\ncovers = ["R1"]\n'),
            text,
        )
        self.assertEqual(sorted(p.name for p in tk(self.epic).glob("story-*")), [])
        moved = (tk(pricing) / "story-ui-shell.md").read_text(encoding="utf-8")
        head = moved.split("---")[1]
        for line in ("id: 3", "parent: epic-pricing", 'after: ["2.1"]'):
            self.assertIn(f"\n{line}\n", head)
        self.assertIn("\n- parent — out/initiative-checkout/tickets/epic-pricing/epic-pricing.md\n", moved)
        self.assertNotIn("epic-cart", moved)
        self.assertIn("\nticket: 3\n", (tk(pricing) / "story-ui-shell-result.md").read_text(encoding="utf-8"))
        status = json.loads(run("status", str(self.initiative)).stdout)
        self.assertNotIn("problems", status)
        self.assertEqual({e["slug"]: e["next_id"] for e in status["epics"]}, {"epic-pricing": 4, "epic-cart": 5})
        hit = json.loads(run("find", str(self.initiative), "1.3").stdout)
        self.assertEqual((hit["title"], hit["state"], hit["after"]), ("UI shell", "in-progress", ["2.1"]))

    def test_move_to_another_initiative_leaves_its_own_cross_refs_alone(self):
        pricing = self.pricing()
        (tk(pricing) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pricing contract"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Pricing rules"\n'
        )
        payments = self.root / "out" / "initiative-payments"
        payments.mkdir()
        (payments / "initiative-payments.md").write_text("---\ntype: initiative\n---\n# Payments\n")
        ledger = payments / "tickets" / "epic-ledger"
        settle = payments / "tickets" / "epic-settle"
        for folder in (ledger, settle):
            folder.mkdir(parents=True)
            (folder / f"{folder.name}.md").write_text(f"---\ntype: epic\nafter: []\n---\n# {folder.name}\n")
        (tk(payments) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-ledger"\n\n[[epic]]\nid = 2\nslug = "epic-settle"\n'
        )
        (tk(ledger) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Accounts"\n\n[[entry]]\nid = 2\ntype = "story"\ntitle = "Postings"\n'
        )
        (tk(settle) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Payouts"\nafter = ["1.2"]\n'
        )
        r = run("move", str(pricing), "2", str(settle))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('title = "Payouts"\nafter = ["1.2"]\n', (tk(settle) / "tickets.toml").read_text(encoding="utf-8"))

    def test_move_creates_the_destinations_breakdown_and_leaves_what_status_then_reports(self):
        self.pricing()
        self.breakdown_epic("next_id = 6\n" + self.BREAKDOWN)
        tax = self.add_epic("epic-tax")
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-pricing"\n\n[[epic]]\nid = 2\nslug = "epic-cart"\n\n[[epic]]\nid = 3\nslug = "epic-tax"\n'
        )
        r = run("move", str(self.initiative), "2.3", str(tax))
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(
            [out[k] for k in ("id", "ref", "file", "plan", "next_id")], [1, "3.1", None, None, {"epic-cart": 6}]
        )
        self.assertEqual(
            (tk(tax) / "tickets.toml").read_text(encoding="utf-8"),
            '[[entry]]\nid = 1\ntype = "spike"\ntitle = "Tax engine?"\nafter = ["2.1"]\ncovers = ["R4"]\nhitl = true\n',
        )
        cart = (tk(self.epic) / "tickets.toml").read_text(encoding="utf-8")
        self.assertTrue(cart.startswith("next_id = 6\n\n[[entry]]"), cart)
        self.assertNotIn("Tax engine", cart)
        self.assertIn('after = [2, "3.1"]\n', cart)
        status = json.loads(run("status", str(self.initiative)).stdout)
        self.assertEqual(
            {e["slug"]: e["next_id"] for e in status["epics"]}, {"epic-pricing": 3, "epic-cart": 6, "epic-tax": 2}
        )
        self.assertEqual(
            status["undeclared_after"],
            [
                {"epic": "epic-cart", "after": "epic-tax", "ref": "2.4", "names": "3.1"},
                {"epic": "epic-tax", "after": "epic-cart", "ref": "3.1", "names": "2.1"},
            ],
        )

    def test_a_tickets_folder_given_as_the_dir_is_read_as_its_container(self):
        self.pricing()
        self.breakdown_epic()
        for folder in (self.epic, self.initiative):
            expected = json.loads(run("status", str(folder)).stdout)
            self.assertEqual(json.loads(run("status", str(folder / "tickets")).stdout), expected)
        self.assertEqual(json.loads(run("next", str(self.epic / "tickets")).stdout)["folder"], "epic-cart")
        self.assertEqual(json.loads(run("find", str(self.epic / "tickets"), "2").stdout)["title"], "UI shell")

    def test_the_earlier_layout_is_refused_and_bmad_migrate_named(self):
        old = self.root / "out" / "initiative-old"
        (old / "epic-a").mkdir(parents=True)
        (old / "initiative-old.md").write_text("---\ntype: initiative\n---\n# Old\n")
        (old / "epic-a" / "epic-a.md").write_text("---\ntype: epic\n---\n# A\n")
        (old / "epic-a" / "story-a.md").write_text(ticket("", 1))
        self.assertEqual(json.loads(run("status", str(old)).stderr)["error"].split(" uses")[0], "initiative-old")
        (old / "tickets").mkdir()
        (old / "epic-a").rename(old / "tickets" / "epic-a")
        (self.initiative / "tickets.toml").write_text("")
        for folder, name in ((old, "epic-a"), (self.epic, "initiative-checkout")):
            r = run("status", str(folder))
            self.assertEqual(r.returncode, 1, r.stdout)
            error = json.loads(r.stderr)["error"]
            self.assertTrue(error.startswith(f"{name} uses the earlier layout"), error)
            self.assertIn("`bmad migrate` moves it", error)

    def test_epic_rows_carry_refined_false_only_when_the_epic_file_says_so(self):
        self.pricing()
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\nrefined: false\n---\n# epic-cart\n")
        (self.add_epic("epic-tax") / "epic-tax.md").write_text("---\ntype: epic\nrefined: true\n---\n# epic-tax\n")
        epics = json.loads(run("status", str(self.initiative)).stdout)["epics"]
        self.assertEqual(
            [(e["slug"], e["refined"]) for e in epics],
            [("epic-pricing", True), ("epic-cart", False), ("epic-tax", True)],
        )

    def test_a_breakdown_holds_one_kind_of_table(self):
        (tk(self.initiative) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-cart"\n\n[[entry]]\nid = 1\ntype = "story"\ntitle = "Stray"\n'
        )
        r = run("status", str(self.initiative))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(
            json.loads(r.stderr)["error"],
            "initiative-checkout/tickets/tickets.toml: a breakdown holds one kind of table, not [[epic]] and [[entry]]",
        )

    def test_a_parent_initiative_lists_its_initiatives_with_what_each_waits_on(self):
        self.seed(s1="done")
        parent = self.shop()
        out = json.loads(run("status", str(parent)).stdout)
        self.assertEqual((out["folder"], out["store"], out["order_conflict"]), ("initiative-shop", "repo", []))
        checkout, payments, refunds = out["initiatives"]
        self.assertEqual(
            checkout,
            {
                "id": 1,
                "slug": "initiative-checkout",
                "title": "Checkout",
                "after": [],
                "folder": "initiative-checkout",
                "status": "",
                "counts": {"total": 5, "done": 1, "backlog": 4},
                "waiting_on": [],
            },
        )
        self.assertEqual(
            payments,
            {
                "id": 2,
                "slug": "initiative-payments",
                "title": "Payments",
                "after": [{"initiative": "initiative-checkout", "needs": "the cart total"}],
                "folder": None,
                "waiting_on": ["initiative-checkout"],
            },
        )
        self.assertEqual(refunds["waiting_on"], ["initiative-payments", "initiative-checkout"])
        nxt = json.loads(run("next", str(parent)).stdout)
        self.assertEqual((nxt["initiatives"], nxt["ready"]), (out["initiatives"], ["initiative-checkout"]))
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\nstatus: done\n---\n# Checkout\n"
        )
        nxt = json.loads(run("next", str(parent)).stdout)
        self.assertEqual(nxt["ready"], ["initiative-payments"])
        self.assertEqual([r["waiting_on"] for r in nxt["initiatives"]], [[], [], ["initiative-payments"]])

    def test_a_parent_reports_an_order_conflict_and_refuses_a_cycle(self):
        text = (
            '[[initiative]]\nid = 1\nslug = "initiative-checkout"\nafter = [{ initiative = 2 }]\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-payments"\n'
        )
        parent = self.shop(text)
        out = json.loads(run("next", str(parent)).stdout)
        self.assertEqual(out["order_conflict"], [{"initiative": "initiative-checkout", "after": "initiative-payments"}])
        self.assertEqual(out["ready"], ["initiative-payments"])
        self.shop(text + "after = [{ initiative = 1 }]\n")
        for command in ("status", "next"):
            r = run(command, str(parent))
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertEqual(
                json.loads(r.stderr)["error"],
                "cycle through initiative-checkout -> initiative-payments -> initiative-checkout",
            )

    def test_find_pull_mark_and_move_on_a_parent_ask_for_one_of_its_initiatives(self):
        self.breakdown_epic()
        parent = self.shop()
        for args in (
            ("find", str(parent), "1"),
            ("pull", str(parent), "1"),
            ("mark", str(parent), "1", "done"),
            ("move", str(parent), "1", str(self.epic)),
            ("move", str(self.epic), "1", str(parent)),
        ):
            r = run(*args)
            self.assertEqual(r.returncode, 1, args)
            self.assertEqual(
                json.loads(r.stderr)["error"],
                "initiative-shop: a parent initiative holds initiatives; name one of them: "
                "initiative-checkout, initiative-payments, initiative-refunds",
            )

    def test_move_refuses_and_writes_nothing_when_it_cannot_finish(self):
        pricing = self.pricing()
        self.breakdown_epic()
        tax = self.add_epic("epic-tax")
        self.add("story-stray.md", ticket("", 9))
        self.assertEqual(run("pull", str(self.epic), "3").returncode, 0)
        self.add("spike-tax-engine.md", "# taken\n", pricing)
        before = {p: p.read_bytes() for p in self.initiative.rglob("*") if p.is_file()}
        for args, message in (
            ((str(self.epic), "2", str(self.epic)), "already in epic-cart"),
            ((str(self.epic), "2", str(self.initiative)), "holds epics"),
            ((str(self.epic), "9", str(pricing)), "has no entry"),
            ((str(self.epic), "2", str(tax)), "has no id in the initiative's tickets.toml"),
            ((str(self.epic), "3", str(pricing)), "spike-tax-engine.md exists already"),
            ((str(self.epic), "2", "epic-nowhere"), "not a folder"),
        ):
            r = run("move", *args)
            self.assertEqual(r.returncode, 1, r.stdout)
            self.assertIn(message, json.loads(r.stderr)["error"])
        self.assertEqual({p: p.read_bytes() for p in self.initiative.rglob("*") if p.is_file()}, before)


class ActiveInitiativeTests(TreeCase):
    """With no folder, next, status, and find run on `{tickets.root}/{active_initiative}`."""

    def setUp(self):
        super().setUp()
        shutil.copy(CONFIG_UTILS, self.root / "_bmad" / "scripts" / "config_utils.py")
        self.configure("initiative-checkout")
        self.seed()

    def configure(self, initiative, layer="config.toml"):
        line = f'active_initiative = "{initiative}"\n' if initiative is not None else ""
        path = self.root / "_bmad" / ("custom" if layer != "config.toml" else "") / layer
        path.write_text(f'[core]\noutput_folder = "{{project-root}}/out"\n{line}')

    def elsewhere(self):
        other = tempfile.TemporaryDirectory()
        self.addCleanup(other.cleanup)
        return other.name

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def fails(self, r, message):
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(message, json.loads(r.stderr)["error"])

    def test_active_initiative_cannot_follow_a_link_out_of_the_output_folder(self):
        self.configure("initiative-link")
        try:
            external = Path(self.elsewhere())
            (external / "initiative-link.md").write_text("# Linked")
            (self.root / "out/initiative-link").symlink_to(external, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        self.fails(run("next", cwd=self.root), "outside the output folder")
        self.configure(None)
        shutil.rmtree(self.initiative)
        self.fails(run("next", cwd=self.root), "outside the output folder")

    def test_next_with_no_folder_runs_on_the_active_initiative(self):
        expected = self.ok(run("next", str(self.initiative)))
        self.assertEqual(self.ok(run("next", cwd=self.epic)), expected)
        self.assertEqual(expected["folder"], "initiative-checkout")

    def test_with_no_folder_next_and_status_also_report_the_backlog(self):
        self.assertNotIn("backlog", self.ok(run("next", cwd=self.root)))
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("ready-for-dev", kind="bug", refined="true"), backlog)
        out = self.ok(run("next", cwd=self.root))
        self.assertEqual(out["folder"], "initiative-checkout")
        self.assertEqual(
            (out["backlog"]["folder"], out["backlog"]["ready_to_start"][0]["ref"]), ("backlog", "bug-x.md")
        )
        self.assertEqual(self.ok(run("find", "backlog", "bug-x.md", cwd=self.root))["file"], "bug-x.md")
        out = self.ok(run("status", cwd=self.root))
        self.assertEqual((out["counts"]["total"], out["backlog"]["counts"]), (5, {"total": 1, "backlog": 1}))
        self.assertNotIn("backlog", self.ok(run("next", str(self.initiative))))
        self.add("bug-y.md", ticket("nonsense", kind="bug"), backlog)
        out = self.ok(run("next", cwd=self.root))
        self.assertIn("status", out["backlog"]["error"])
        self.assertEqual(len(out["ready_to_refine"]), 2)

    def test_with_no_folder_a_ticket_the_initiative_lacks_is_found_in_the_backlog(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 7, kind="bug", tracker_id='"SHOP-7"'), backlog)
        hit = self.ok(run("find", "bug-x.md", cwd=self.root))
        self.assertEqual((hit["folder"], hit["plan"]), ("backlog", str(backlog.resolve() / "bug-x-result.md")))
        self.assertEqual(self.ok(run("find", "SHOP-7", cwd=self.root))["ref"], "bug-x.md")
        self.fails(run("find", "bug-nope", cwd=self.root), "no ticket matches")
        self.fails(run("find", str(self.initiative), "bug-x.md"), "no ticket matches")
        self.ok(run("mark", "bug-x.md", "done", cwd=self.root))
        self.assertTrue((backlog / "bug-x-result.md").is_file())
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"tracker_id": "SHOP-7", "tracker_status": "done"}]))
        self.assertEqual([m["ref"] for m in self.ok(r)["mirrored"]], ["bug-x.md"])
        self.assertIn("\ntracker_status: done\n", (backlog / "bug-x.md").read_text(encoding="utf-8"))

    def test_with_no_folder_a_bare_number_does_not_fall_back_to_a_backlog_ticket(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 1, kind="bug"), backlog)
        self.fails(run("find", "1", cwd=self.root), "bare number")
        self.fails(run("mark", "1", "done", cwd=self.root), "bare number")
        self.assertIn("bug-x.md in backlog", json.loads(run("find", "1", cwd=self.root).stderr)["error"])
        self.assertEqual(self.ok(run("find", "bug-x.md", cwd=self.root))["folder"], "backlog")
        self.assertEqual(self.ok(run("find", "epic-cart", "1", cwd=self.root))["file"], "story-scaffold.md")
        self.fails(run("find", "9", cwd=self.root), "no ticket matches")

    def test_mirror_does_not_take_a_bare_number_ref_from_the_backlog(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 9, kind="bug"), backlog)
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "9", "tracker_status": "done"}]))
        self.assertEqual(self.ok(r)["mirrored"], [])
        self.assertNotIn("tracker_status", (backlog / "bug-x.md").read_text(encoding="utf-8"))
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "bug-x", "tracker_status": "done"}]))
        self.assertEqual([m["ref"] for m in self.ok(r)["mirrored"]], ["bug-x.md"])

    def test_with_no_folder_a_numeric_tracker_id_still_finds_its_backlog_ticket(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 7, kind="bug", tracker_id='"1234"'), backlog)
        self.assertEqual(self.ok(run("find", "1234", cwd=self.root))["ref"], "bug-x.md")
        self.fails(run("find", "7", cwd=self.root), "names no ticket in the initiative")
        self.add("bug-y.md", ticket("draft", 1234, kind="bug", tracker_id='"7"'), backlog)
        self.assertEqual(self.ok(run("find", "7", cwd=self.root))["ref"], "bug-y.md")

    def test_a_backlog_that_cannot_be_read_is_reported_and_the_initiative_still_answers(self):
        backlog = self.add_backlog()
        (backlog / "bug-x.md").write_bytes(b"---\ntype: bug\ntitle: \xff\n---\n")
        out = self.ok(run("status", cwd=self.root))
        self.assertEqual((out["counts"]["total"], out["backlog"]["folder"]), (5, "backlog"))
        self.assertIn("error", out["backlog"])
        self.fails(run("find", "bug-x.md", cwd=self.root), "no ticket matches")
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "story-scaffold", "tracker_status": "done"}]))
        self.assertEqual([m["file"] for m in self.ok(r)["mirrored"]], ["story-scaffold.md"])

    def test_a_mirror_backlog_with_an_invalid_leaf_still_matches_its_valid_tickets(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 9, kind="bug"), backlog)
        self.add("bug-y.md", ticket("draft", 10, kind="bugfix"), backlog)
        self.write_store("jira")
        r = run(
            "mirror",
            cwd=self.root,
            stdin=json.dumps(
                [
                    {"ref": "story-scaffold", "tracker_status": "done"},
                    {"ref": "bug-x", "tracker_status": "done"},
                ]
            ),
        )
        out = self.ok(r)
        self.assertEqual([m["file"] for m in out["mirrored"]], ["story-scaffold.md", "bug-x.md"])
        self.assertIn("bug-y.md", out["backlog_error"])
        self.assertEqual(out["unmatched"], [])
        self.assertIn("\ntracker_status: done\n", (backlog / "bug-x.md").read_text(encoding="utf-8"))

    def test_mirror_does_not_pull_an_entry_whose_leaf_has_an_invalid_type(self):
        backlog = self.add_backlog()
        (backlog / "tickets.toml").write_text('[[entry]]\nid = 9\ntype = "bug"\ntitle = "Replacement"\n')
        self.add("bug-original.md", ticket("draft", 9, kind="bugfix"), backlog)
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "Replacement", "tracker_status": "done"}]))
        out = json.loads(r.stdout)
        self.assertEqual(out["mirrored"], [])
        self.assertEqual([u["ref"] for u in out["unmatched"]], ["Replacement"])
        self.assertFalse((backlog / "bug-replacement.md").exists())

    def test_a_mirror_write_that_breaks_the_recovered_backlog_is_rolled_back(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 9, kind="bug"), backlog)
        self.add("bug-y.md", ticket("draft", 10, kind="bugfix"), backlog)
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "bug-x", "after": ["NOPE-7"]}]))
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertNotIn("NOPE-7", (backlog / "bug-x.md").read_text(encoding="utf-8"))

    def test_find_and_mark_recover_a_readable_backlog_ticket_when_one_leaf_is_invalid(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 9, kind="bug"), backlog)
        self.add("bug-y.md", ticket("draft", 10, kind="bugfix"), backlog)
        self.assertEqual(self.ok(run("find", "bug-x.md", cwd=self.root))["file"], "bug-x.md")
        self.ok(run("mark", "bug-x.md", "done", cwd=self.root))

    def test_a_recovered_bare_number_lookup_keeps_the_backlog_error(self):
        backlog = self.add_backlog()
        (backlog / "bug-bad.md").write_text("---\nid: 9\ntype: bugfix\ntitle: bad\n---\n")
        (backlog / "bug-nine.md").write_text("---\nid: 9\ntype: bug\ntitle: nine\n---\n")
        self.write_store("jira")
        r = run("find", "9", cwd=self.root)
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stderr)
        self.assertIn("bare number", out["error"])
        self.assertIn("bug-bad.md", out["backlog_error"])

    def test_an_ambiguous_backlog_lookup_keeps_the_backlog_error(self):
        backlog = self.add_backlog()
        self.add("bug-bad.md", ticket("draft", 9, kind="bugfix"), backlog)
        self.add("bug-one.md", ticket("draft", 10, kind="bug"), backlog)
        self.add("bug-two.md", ticket("draft", 11, kind="bug"), backlog)
        (backlog / "bug-one.md").write_text("---\nid: 10\ntype: bug\ntitle: shared\n---\n")
        (backlog / "bug-two.md").write_text("---\nid: 11\ntype: bug\ntitle: shared\n---\n")
        self.write_store("jira")
        r = run("find", "shared", cwd=self.root)
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stderr)
        self.assertIn("more than one", out["error"])
        self.assertIn("bug-bad.md", out["backlog_error"])

    def test_find_names_the_invalid_leaf_when_a_reference_matches_nothing(self):
        backlog = self.add_backlog()
        (backlog / "story-x.md").write_text('---\nid: 9\ntype: bugfix\ntitle: "x"\n---\n', encoding="utf-8")
        self.write_store("jira")
        r = run("find", "story-x", cwd=self.root)
        self.assertEqual(r.returncode, 1, r.stdout)
        out = json.loads(r.stderr)
        self.assertIn("story-x.md", out["backlog_error"])

    def test_a_strict_backlog_error_is_kept_when_recovery_also_fails(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", 9, kind="bug"), backlog)
        (backlog / "story-broken.md").write_text("---\ntype: story\ntitle: x\n", encoding="utf-8")
        self.write_store("jira")
        r = run("find", "bug-x.md", cwd=self.root)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("story-broken.md", json.loads(r.stderr)["error"])

    def test_a_valid_backlog_leaf_keeps_its_id_when_an_invalid_leaf_shares_it(self):
        backlog = self.add_backlog()
        (backlog / "tickets.toml").write_text('[[entry]]\nid = 9\ntype = "bug"\ntitle = "Replacement"\n')
        self.add("bug-a.md", ticket("draft", 9, kind="bug"), backlog)
        self.add("bug-b.md", ticket("draft", 9, kind="bugfix"), backlog)
        self.write_store("jira")
        r = run("mirror", cwd=self.root, stdin=json.dumps([{"ref": "bug-a", "tracker_status": "done"}]))
        out = self.ok(r)
        self.assertEqual([m["file"] for m in out["mirrored"]], ["bug-a.md"])
        self.assertIn("share the id 9", out["backlog_error"])

    def test_an_epic_is_found_by_its_folder_name_under_the_active_initiative(self):
        out = self.ok(run("--project-root", str(self.root), "status", "epic-cart", cwd=self.elsewhere()))
        self.assertEqual((out["folder"], out["counts"]["total"]), ("epic-cart", 5))
        other = self.root / "out" / "initiative-other"
        other.mkdir()
        (other / "initiative-other.md").write_text("---\ntype: initiative\n---\n# Other\n")
        self.configure(None)
        self.fails(run("--project-root", str(self.root), "status", "epic-cart", cwd=self.elsewhere()), "not a folder")

    def test_a_folder_not_found_names_where_it_looked(self):
        r = run("--project-root", str(self.root), "status", "epic-nope", cwd=self.elsewhere())
        self.assertEqual(r.returncode, 1)
        error = json.loads(r.stderr)["error"]
        self.assertTrue(error.startswith("not a folder: epic-nope (looked under "), error)
        for base in (self.root / "out", self.initiative, self.root):
            self.assertIn(str(base.resolve()), error)

    def test_the_backlog_as_active_initiative_is_reported_once(self):
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("draft", kind="bug"), backlog)
        self.configure("backlog")
        out = self.ok(run("status", cwd=self.root))
        self.assertEqual(out["folder"], "backlog")
        self.assertNotIn("backlog", out)

    def test_project_root_flag_names_the_project_from_anywhere(self):
        self.write_store(root="out")
        out = self.ok(run("--project-root", str(self.root), "status", cwd=self.elsewhere()))
        self.assertEqual(out["folder"], "initiative-checkout")
        self.assertEqual(out["counts"]["total"], 5)

    def test_a_relative_folder_is_found_under_the_store_from_anywhere(self):
        out = self.ok(run("--project-root", str(self.root), "status", "initiative-checkout", cwd=self.elsewhere()))
        self.assertEqual(out["folder"], "initiative-checkout")
        out = self.ok(
            run(
                "--project-root",
                str(self.root),
                "next",
                "out/initiative-checkout/tickets/epic-cart",
                cwd=self.elsewhere(),
            )
        )
        self.assertEqual(out["folder"], "epic-cart")
        self.fails(
            run("--project-root", str(self.root), "status", "initiative-gone", cwd=self.elsewhere()), "not a folder"
        )

    def test_root_substitutes_project_root_and_output_folder(self):
        for root in ("{project-root}/out", "{output_folder}"):
            self.write_store(root=root)
            self.assertEqual(self.ok(run("status", cwd=self.root))["folder"], "initiative-checkout", root)

    def test_find_by_ref_only(self):
        self.pricing()
        expected = self.ok(run("find", str(self.initiative), "1.2"))
        self.assertEqual(self.ok(run("find", "1.2", cwd=self.root)), expected)
        self.assertEqual(expected["title"], "Pricing rules")

    def test_a_given_folder_never_reads_the_config(self):
        (self.root / "_bmad" / "config.toml").write_text("not toml [")
        self.assertEqual(self.ok(run("next", str(self.epic), cwd=self.root))["folder"], "epic-cart")
        (self.root / "_bmad/custom/ticketing-store-config.toml").unlink()
        self.assertEqual(self.ok(run("next", str(self.epic), cwd=self.root))["store"], "repo")
        self.fails(run("next", cwd=self.root), "config.toml")

    def test_unset_active_initiative_uses_sole_top_level_container(self):
        # Non-container siblings, archive/, backlog/, and container-named folders lacking `<name>.md` are ignored.
        (self.root / "out" / "archive" / "initiative-old").mkdir(parents=True)
        (self.root / "out" / "archive" / "initiative-old" / "initiative-old.md").write_text(
            "---\ntype: initiative\n---\n"
        )
        (self.root / "out" / "brief-seed").mkdir()
        (self.root / "out" / "brief-seed" / "brief-seed.md").write_text("---\ntype: brief\n---\n")
        (self.root / "out" / "initiative-empty").mkdir()
        backlog = self.add_backlog()
        self.add("bug-x.md", ticket("ready-for-dev", kind="bug", refined="true"), backlog)

        configured = self.ok(run("next", cwd=self.root))
        self.assertNotIn("active_initiative_source", configured)

        for value in (None, ""):
            self.configure(value)
            out = self.ok(run("next", cwd=self.root))
            self.assertEqual(out["folder"], "initiative-checkout")
            self.assertEqual(out["active_initiative_source"], "only-container")
            self.assertEqual(out["backlog"]["folder"], "backlog")
            found = self.ok(run("find", "story-scaffold", cwd=self.root))
            self.assertEqual(found["active_initiative_source"], "only-container")
            explicit = self.ok(run("status", str(self.initiative), cwd=self.root))
            self.assertNotIn("active_initiative_source", explicit)

        # Standalone top-level epic-* and program-* also qualify when sole.
        shutil.rmtree(self.initiative)
        lone_epic = self.root / "out" / "epic-solo"
        (lone_epic / "tickets").mkdir(parents=True)
        (lone_epic / "epic-solo.md").write_text("---\ntype: epic\n---\n# Solo\n")
        (lone_epic / "tickets" / "tickets.toml").write_text("next_id = 1\n")
        self.configure(None)
        out = self.ok(run("status", cwd=self.root))
        self.assertEqual(out["folder"], "epic-solo")
        self.assertEqual(out["active_initiative_source"], "only-container")

    def test_unset_active_initiative_fails_with_zero_or_multiple_containers(self):
        # Multiple containers: error names core.active_initiative and lists the found containers.
        other = self.root / "out" / "epic-payments"
        other.mkdir()
        (other / "epic-payments.md").write_text("---\ntype: epic\n---\n# Payments\n")
        for value in (None, ""):
            self.configure(value)
            r = run("next", cwd=self.root)
            self.assertEqual(r.returncode, 1, r.stdout)
            error = json.loads(r.stderr)["error"]
            self.assertIn("core.active_initiative", error)
            self.assertIn("epic-payments", error)
            self.assertIn("initiative-checkout", error)

        # Explicit active_initiative still wins when multiple containers exist.
        self.configure("initiative-checkout")
        out = self.ok(run("next", cwd=self.root))
        self.assertEqual(out["folder"], "initiative-checkout")
        self.assertNotIn("active_initiative_source", out)

        # Zero containers (even with backlog/): error names core.active_initiative without a found list.
        shutil.rmtree(self.initiative)
        shutil.rmtree(other)
        self.add_backlog()
        for value in (None, ""):
            self.configure(value)
            r = run("next", cwd=self.root)
            self.assertEqual(r.returncode, 1, r.stdout)
            error = json.loads(r.stderr)["error"]
            self.assertIn("core.active_initiative", error)
            self.assertNotIn("(found:", error)

    def test_no_project_root_found(self):
        self.fails(run("status", cwd=self.elsewhere()), "no project root")

    def test_missing_initiative_folder_names_the_resolved_path(self):
        self.configure("initiative-gone")
        self.fails(run("next", cwd=self.root), str((self.root / "out" / "initiative-gone").resolve()))

    def test_external_output_folder_keeps_the_invoking_projects_tracker(self):
        outside = Path(self.elsewhere())
        external = outside / self.initiative.name
        shutil.copytree(self.initiative, external)
        (self.root / "_bmad/config.toml").write_text(
            f'[core]\noutput_folder = "{outside.as_posix()}"\nactive_initiative = "{external.name}"\n'
        )
        self.write_store("linear")
        self.assertEqual(self.ok(run("status", self.epic.name, cwd=self.root))["store"], "linear")
        self.assertEqual(run("next", str(external), cwd=self.root).returncode, 2)
        self.assertEqual(run("mark", self.epic.name, "1", "done", cwd=self.root).returncode, 2)
        self.assertEqual(list(external.rglob("*-result.md")), [])

    def test_shared_output_inside_a_workspace_respects_the_invoking_project(self):
        # The workspace is local, the app on a tracker. Both paths must use the app's connection.
        app = self.root / "app"
        (app / "_bmad/custom").mkdir(parents=True)
        (app / "_bmad/config.toml").write_text(
            '[core]\noutput_folder = "../out"\nactive_initiative = "initiative-checkout"\n'
        )
        (app / "_bmad/custom/ticketing-store-config.toml").write_text('[tickets]\nstore = "linear"\n')
        for folder in (str(self.epic), self.epic.name):
            result = run("mark", folder, "1", "done", cwd=app)
            self.assertEqual(result.returncode, 2, result.stderr)
        self.assertFalse(list(self.epic.rglob("*-result.md")))
        self.assertEqual(self.ok(run("status", str(self.epic), cwd=app))["store"], "linear")
        self.assertEqual(
            self.ok(run("--project-root", str(self.root), "status", str(self.epic), cwd=app))["store"], "repo"
        )

    def test_an_explicit_project_inside_the_output_keeps_its_own_store(self):
        app = self.root / "out" / "storefront"
        (app / "_bmad/custom").mkdir(parents=True)
        (app / "_bmad/custom/ticketing-store-config.toml").write_text('[tickets]\nstore = "linear"\n')
        target = app / "out" / self.epic.name
        shutil.copytree(self.epic, target)
        for folder in (str(target), f"storefront/out/{self.epic.name}"):
            result = run("mark", folder, "1", "done", cwd=self.root)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertFalse(list(target.rglob("*-result.md")))
            self.assertEqual(self.ok(run("status", folder, cwd=self.root))["store"], "linear")

    def test_move_resolves_a_short_destination_in_the_source_project(self):
        other = Path(self.elsewhere())
        shutil.copytree(self.root, other, dirs_exist_ok=True)
        source = self.add_epic("epic-pricing")
        self.ok(run("add", str(source), stdin='{"type":"story","title":"Pricing contract"}'))
        self.ok(run("pull", str(source), "1"))
        self.ok(run("mark", str(source), "1", "in-progress"))
        moved = self.ok(run("move", str(source), "1", self.epic.name, cwd=other))
        dest = tk(self.epic)
        for name in ("tickets.toml", moved["file"], moved["plan"]):
            self.assertFalse((other / dest.relative_to(self.root) / name).exists(), name)
            self.assertTrue((dest / name).is_file(), name)

    def test_external_parent_path_survives_pull_and_move(self):
        project = Path(self.elsewhere())
        (project / "_bmad").mkdir()
        dest = self.pricing()
        for command, folder in (
            (["pull", str(dest), "1"], dest),
            (["move", str(dest), "1", str(self.epic)], self.epic),
        ):
            self.ok(run("--project-root", str(project), *command))
            leaf = next(tk(folder).glob("story-pricing-contract*.md"))
            self.assertIn(
                f"- parent — {(folder.resolve() / (folder.name + '.md')).as_posix()}", leaf.read_text(encoding="utf-8")
            )

    def test_store_is_read_from_the_project_found_when_root_lies_outside_it(self):
        outside = Path(self.elsewhere())
        shutil.copytree(self.initiative, outside / "initiative-checkout")
        self.write_store("linear", outside.as_posix())
        r = run("next", cwd=self.root)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("sync ticket status", r.stderr)
        self.assertEqual(self.ok(run("status", cwd=self.root))["store"], "linear")

    def test_the_skill_installs_the_script_and_a_lone_copy_runs(self):
        bmod = tomllib.loads((SCRIPT.parents[1] / "bmod.toml").read_text(encoding="utf-8"))
        self.assertIn("scripts/tickets.py", bmod["bmod"]["scripts"])
        installed = self.root / "_bmad" / "method" / "scripts"
        installed.mkdir(parents=True)
        shutil.copy(SCRIPT, installed)
        r = subprocess.run(
            [sys.executable, str(installed / "tickets.py"), "next"],
            text=True,
            capture_output=True,
            check=False,
            cwd=self.root,
        )
        self.assertEqual(self.ok(r)["folder"], "initiative-checkout")

    def test_mark_with_no_folder_blocks_a_ticket_in_the_active_initiative(self):
        pricing = self.pricing()
        r = run("mark", "1.2", "in-progress", "--blocked", "legal", cwd=self.root)
        self.assertEqual(self.ok(r)["plan"], str(tk(pricing).resolve() / "story-pricing-rules-result.md"))
        text = (tk(pricing) / "story-pricing-rules-result.md").read_text(encoding="utf-8")
        self.assertIn(f'\nblocked_at: "{date.today().isoformat()}"\nblocked_reason: "legal"\n', text)
        blocked = self.ok(run("next", cwd=self.root))["blocked"]
        self.assertIn(
            ("epic-pricing", 2, "in-progress", "legal"),
            [(e["epic"], e["id"], e["status"], e["blocked_reason"]) for e in blocked],
        )

    def test_a_parent_as_the_active_initiative_shows_its_initiatives_and_find_wants_one(self):
        self.shop()
        self.configure("initiative-shop")
        out = self.ok(run("status", cwd=self.root))
        self.assertEqual(
            [(r["slug"], r["folder"]) for r in out["initiatives"]][0], ("initiative-checkout", "initiative-checkout")
        )
        self.assertEqual(self.ok(run("next", cwd=self.root))["ready"], ["initiative-checkout"])
        self.fails(run("find", "1", cwd=self.root), "a parent initiative holds initiatives; name one of them")
        self.assertEqual(self.ok(run("find", "initiative-checkout", "story-scaffold", cwd=self.root))["id"], 1)

    def test_user_layer_overrides_the_base_config(self):
        self.configure("initiative-gone")
        self.configure("initiative-checkout", layer="config.user.toml")
        self.assertEqual(self.ok(run("next", cwd=self.root))["folder"], "initiative-checkout")


def load_tickets():
    spec = importlib.util.spec_from_file_location("tickets_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    spec = importlib.util.spec_from_file_location("frontmatter_under_test", FRONTMATTER)
    module.frontmatter = importlib.util.module_from_spec(spec)  # main() loads the project's copy
    spec.loader.exec_module(module.frontmatter)
    return module


class ContextTests(TreeCase):
    def setUp(self):
        super().setUp()
        self.output = self.root / "out"
        self.config = self.root / "_bmad/config.toml"
        self.config.write_text('[core]\noutput_folder="out"\n')
        self.personal = self.root / "_bmad/custom/config.user.toml"
        self.agreement = self.output / "working-agreement.toml"

    def current(self, *args):
        result = run("context", *args, cwd=self.root)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_ordinary_folder_unselected_root_and_missing_store(self):
        self.assertEqual(self.current()["scope"], "unselected")
        self.assertEqual(self.current(".")["scope"], "root")
        folder = self.output / "weekend"
        folder.mkdir()
        self.assertEqual(self.current("weekend")["records"], [{"folder": str(folder.resolve())}])
        self.config.write_text('[core]\noutput_folder="elsewhere"\n')
        self.assertEqual(self.current(".")["scope"], "root")
        self.assertEqual(self.current("missing")["scope"], "stale")
        self.assertFalse((self.root / "elsewhere").exists())

    def test_plain_plans_cite_people_but_ticket_sources_still_resolve(self):
        folder = self.output / "pickup"
        folder.mkdir()
        for name in ("pickup.md", "desk-plan.md"):
            with self.subTest(name=name):
                path = folder / name
                path.write_text('---\nsources: ["Front desk, 30 Dec", "Owner correction"]\n---\n# Pickup')
                out = self.current(f"pickup/{name}")
                self.assertEqual(out["problems"], [])
                self.assertNotIn("sources", out["records"][0])
        idea = self.output / "initiative-idea"
        idea.mkdir()
        (idea / "initiative-idea.md").write_text("---\ntype: idea\nsources: [Interview]\n---\n# Idea")
        self.assertEqual(self.current("initiative-idea")["problems"], [])

        leaf = self.output / "bug-pickup.md"
        leaf.write_text("---\ntype: bug\nsources: [desk.md]\n---\n# Pickup")
        out = self.current(leaf.name)
        self.assertEqual(out["records"][0]["sources"], [str(self.root.resolve() / "desk.md")])
        self.assertIn("missing sources reference desk.md", out["problems"][0])

    def test_facilitation_citations_are_not_ticket_paths(self):
        folder = self.output / "tablet"
        folder.mkdir()
        design = folder / "architecture.md"
        design.write_text(
            '---\ntemplate: architecture\nsources: ["Venue staff, 23 Dec", "brief.md", "../agreement.md"]\n'
            "companions: [shared.md]\n---\n# Check-in\n"
        )
        companion = folder / "shared.md"
        companion.write_text("# Shared behavior")
        out = self.current("tablet/architecture.md")
        self.assertEqual(out["problems"], [])
        self.assertEqual(out["records"], [{"file": str(design.resolve()), "companions": [str(companion.resolve())]}])

        # A ticket can use a template and still needs project-relative source checks.
        epic = self.output / "epic-door"
        epic.mkdir()
        (epic / "brief.md").write_text("# A different brief")
        (epic / "epic-door.md").write_text("---\ntype: epic\ntemplate: prd\nsources: [brief.md]\n---\n# Door")
        out = self.current("epic-door")
        self.assertEqual(out["records"][0]["sources"], [str(self.root.resolve() / "brief.md")])
        self.assertEqual(len(out["problems"]), 1)
        self.assertIn("missing sources reference brief.md", out["problems"][0])

    def test_document_companions_keep_absolute_paths_and_resolve_beside_document(self):
        folder = self.output / "design"
        folder.mkdir()
        chart = folder / "chart.csv"
        chart.write_text("count\n7\n")
        policy = self.root / "team policy.md"
        policy.write_text("# Terms")
        (folder / "brief.md").write_text(
            f'---\ncompanions: ["./chart.csv", "{policy.resolve().as_posix()}#Terms"]\n---\n# Brief'
        )
        out = self.current("design/brief.md")
        self.assertEqual(out["problems"], [])
        self.assertEqual(out["records"][0]["companions"], [str(chart.resolve()), f"{policy.resolve()}#Terms"])

    def test_ticket_sources_and_companions_use_the_same_project_path(self):
        source = self.root / "docs/delivery-windows.csv"
        source.parent.mkdir()
        source.write_text("delay\n10\n")
        (self.epic / "docs").mkdir()
        (self.epic / "docs/delivery-windows.csv").write_text("unrelated\n")
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        external = Path(outside.name) / "external.md"
        external.write_text("# External")
        (self.epic / "epic-cart.md").write_text(
            "---\ntype: epic\nsources: [docs/delivery-windows.csv]\n"
            f'companions: [docs/delivery-windows.csv, "{external.as_posix()}#policy"]\n---\n# Cart'
        )
        out = self.current(self.epic.relative_to(self.output).as_posix())
        self.assertEqual(out["problems"], [])
        record = out["records"][0]
        self.assertEqual(record["sources"], [str(source.resolve())])
        self.assertEqual(record["companions"], [*record["sources"], f"{external}#policy"])

    def test_bad_reference_does_not_hide_other_links_or_fields(self):
        local = self.output / "chart.csv"
        shared = self.root / "policy.md"
        local.write_text("count\n7\n")
        shared.write_text("# Policy")
        (self.output / "plan.md").write_text(
            '---\ntemplate: brief\ncompanions: ["../other", chart.csv, "{project-root}/policy.md#terms"]\n'
            'context: ["https://example.org/source"]\n---\n# Plan'
        )
        out = self.current("plan.md")
        self.assertEqual(len(out["problems"]), 1)
        self.assertIn("../other", out["problems"][0])
        record = out["records"][0]
        self.assertEqual(record["companions"], [str(local.resolve()), f"{shared.resolve()}#terms"])
        self.assertEqual(record["context"], ["https://example.org/source"])
        (self.output / "story-fix.md").write_text(
            "---\ntype: story\nsources: invalid\ncompanions: [policy.md]\ncontext: [policy.md]\n---\n# Fix"
        )
        out = self.current("story-fix.md")
        self.assertEqual(len(out["problems"]), 1)
        self.assertIn("sources", out["problems"][0])
        self.assertEqual(out["records"][0]["companions"], [str(shared.resolve())])
        self.assertEqual(out["records"][0]["context"], [str(shared.resolve())])

    def test_named_spec_reports_its_adjacent_result_without_reading_or_assuming_status(self):
        spec = self.epic / "spec-checkout.md"
        spec.write_text("# Checkout")
        request = spec.relative_to(self.output).as_posix()
        self.assertNotIn("result", self.current(request)["records"][0])
        result = self.epic / "spec-checkout-result.md"
        result.write_bytes(b"\xff")
        out = self.current(request)
        self.assertEqual(out["problems"], [])
        self.assertEqual(out["records"][0], {"file": str(spec.resolve()), "result": str(result.resolve())})
        self.assertFalse(any("result" in record for record in out["records"][1:]))

    def test_epic_result_only_appears_for_the_requested_epic(self):
        request = self.epic.relative_to(self.output).as_posix()
        self.assertNotIn("result", self.current(request)["records"][0])
        result = self.epic / "epic-cart-result.md"
        result.write_bytes(b"\xff")
        for item in (request, f"{request}/epic-cart.md"):
            out = self.current(item)
            self.assertEqual(out["problems"], [])
            self.assertEqual(out["records"][0]["result"], str(result.resolve()))
            self.assertNotIn("status", out["records"][0])
        self.add("story-other.md", "# Other")
        child = self.current(f"{request}/tickets/story-other.md")
        self.assertFalse(any("result" in record for record in child["records"]))

    def test_one_off_child_reads_only_its_line_and_ignores_invalid_tracking_setup(self):
        self.personal.write_text('[core]\nactive_initiative="another"\n')
        other = self.output / "another"
        other.mkdir()
        (other / "another.md").write_text("# Other work")
        (self.root / "_bmad/custom/ticketing-store-config.toml").write_text("broken = [")
        self.pricing()
        self.add("bug-a.md", ticket("", kind="bug"), self.add_backlog())
        self.agreement.write_text('status = "accepted"\n[requirements]\nreview="Team lead"\n')
        source = self.root / "evidence.md"
        source.write_text("Evidence")
        shared = self.root / "DESIGN.md"
        shared.write_text("Shared")
        epic = self.epic / "epic-cart.md"
        epic.write_text(
            '---\nsources: [evidence.md, "https://example.org/brief#terms"]\n'
            'companions: [DESIGN.md, "{project-root}/DESIGN.md#check"]\n---\n# Cart'
        )
        for folder in (self.initiative, self.epic):
            (folder / "journey.toml").write_text(f'# {folder.name}\nname = "Earlier copy"')
        child = tk(self.epic) / "story-change.md"
        child.write_text("# Change\n\n## Journey\n\nKeep it short.\n")
        self.add("story-change-result.md", plan("wrong", "built"))
        self.add("story-change-plan.md", plan("older"))
        args = SimpleNamespace(
            no_workspace=True, project_root=self.root, path=child.relative_to(self.output).as_posix()
        )
        tickets = load_tickets()
        with patch.object(tickets, "read_text", wraps=tickets.read_text) as reads:
            out = tickets.cmd_context(args)
        self.assertEqual(
            [call.args[0] for call in reads.call_args_list],
            [p.resolve() for p in (self.agreement, child, epic, self.initiative / "initiative-checkout.md")],
        )
        self.assertEqual(out["agreement"]["status"], "accepted")
        leaf, local, parent = out["records"]
        self.assertEqual(leaf["journey"], f"{child.resolve()}#Journey")
        self.assertEqual(leaf["result"].name, "story-change-result.md")
        self.assertEqual(leaf["plan"].name, "story-change-plan.md")
        self.assertNotIn("status", leaf)
        self.assertEqual(local["journey"], self.epic.resolve() / "journey.toml")
        self.assertEqual(parent["journey"], self.initiative.resolve() / "journey.toml")
        self.assertEqual(local["sources"], [source.resolve(), "https://example.org/brief#terms"])
        self.assertEqual(local["companions"], [shared.resolve(), f"{shared.resolve()}#check"])
        self.assertEqual(out["problems"], [])
        self.assertEqual(self.current(args.path)["target"], str(child.resolve()))
        self.assertEqual(self.current()["target"], str(other.resolve()))

    def test_named_file_under_backlog_root_or_nested_folder(self):
        backlog = self.add_backlog()
        (backlog / "journey.toml").write_text("unrelated = true")
        for base, item in (
            (".", "idea.md"),
            (".", "story-mini.md"),
            ("backlog", "bug-fix.md"),
            ("initiative-checkout", "tickets/epic-cart/tickets/spike-review.md"),
        ):
            request = (Path(base) / item).as_posix()
            path = self.output / base / item
            path.parent.mkdir(exist_ok=True)
            path.write_text("# Test\n\n```md\n## Journey\n```\n")
            self.assertNotIn("journey", self.current(request)["records"][0])
            path.write_text("# Test\n\n## Journey\n\nAgreed variation.")
            out = self.current(request)
            self.assertEqual(out["scope"], "selected")
            self.assertEqual(out["target"], str(path.resolve()))
            self.assertEqual(out["records"][0]["journey"], f"{path.resolve()}#Journey")
            self.assertEqual(len(out["records"]), 3 if base == "initiative-checkout" else 1)
            self.assertFalse(self.personal.exists())
            path.unlink()
            self.assertEqual(self.current(request)["scope"], "stale")
            self.assertEqual(self.current()["scope"], "unselected")

    def test_agreement_states_and_legacy_locations_do_not_mutate_or_follow_the_work(self):
        earlier = self.epic / "working-agreement.toml"
        earlier.write_text('status="accepted"\n')
        name = self.epic.relative_to(self.output).as_posix()
        self.assertIn(str(earlier.resolve()), self.current(name)["problems"][0])
        self.assertEqual(self.current(name)["agreement"]["status"], "unasked")
        for raw, status in (
            ('status="draft"', "draft"),
            ('status="declined"', "declined"),
            ('status="proposed"', "unconfirmed"),
            ("", "unconfirmed"),
            ("broken = [", "invalid"),
        ):
            self.agreement.write_text(raw)
            out = self.current(name)
            self.assertEqual(out["agreement"], {"file": str(self.agreement.resolve()), "status": status})
            self.assertEqual(self.agreement.read_text(), raw)
            self.assertEqual(earlier.read_text(), 'status="accepted"\n')
        self.assertEqual(self.current(".")["problems"][0], f"Cannot read agreement at {self.agreement.resolve()}")

    def test_named_document_uses_its_inline_journey_before_the_folder_default(self):
        folder = self.output / "weekend"
        folder.mkdir()
        (folder / "journey.toml").write_text('name = "Folder approach"')
        plan = folder / "weekend.md"
        plan.write_text("# Plan\n\n## Journey\n\nStart with an experiment.")
        self.assertEqual(self.current("weekend/weekend.md")["records"][0]["journey"], f"{plan.resolve()}#Journey")
        self.assertEqual(self.current("weekend")["records"][0]["journey"], str(folder.resolve() / "journey.toml"))
        (folder / "notes.md").write_text("# Notes")
        self.assertEqual(
            self.current("weekend/notes.md")["records"][1]["journey"], str(folder.resolve() / "journey.toml")
        )
        self.assertFalse(self.personal.exists())

    def test_bad_paths_and_links_never_fall_back_to_other_work(self):
        for bad in ("..", "/abs", "C:/abs", "a/./b", "a//b", "a/../b"):
            self.personal.write_text(f'[core]\nactive_initiative="{bad}"\n')
            self.assertEqual(self.current()["scope"], "stale")
            self.assertEqual(self.current(".")["scope"], "root")
        try:
            (self.output / "alias").symlink_to(self.initiative, target_is_directory=True)
            self.agreement.symlink_to(self.initiative / "initiative-checkout.md")
            (self.epic / "journey.toml").symlink_to(self.initiative / "initiative-checkout.md")
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(self.current("alias")["scope"], "stale")
        out = self.current(self.epic.relative_to(self.output).as_posix())
        self.assertEqual(out["agreement"]["status"], "invalid")
        self.assertNotIn("journey", out["records"][0])


class FrontmatterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.t = load_tickets()

    def parse(self, block):
        return self.t.parse_frontmatter(f"---\n{block}\n---\n", "x.md")

    def test_values_read_as_yaml_reads_them(self):
        for block, expected in (
            ("status: done # merged in #42", {"status": "done"}),
            ("status: 'built' # draft | built | done", {"status": "built"}),
            ("after:   # no prerequisites", {"after": ""}),
            ('title: "Fix #42"', {"title": "Fix #42"}),
            ("link: https://example.com/#anchor", {"link": "https://example.com/#anchor"}),
            ('after: ["a, b", c] # gates', {"after": ["a, b", "c"]}),
            ("id: 6\nhitl: true", {"id": 6, "hitl": True}),
            ("after: [1.10, 010, -2]", {"after": ["1.10", "010", -2]}),
            ("blocked_at: 2026-02-30\nrefined: yes", {"blocked_at": "2026-02-30", "refined": "yes"}),
            ("after:\n  - 1\n  - x", {"after": [1, "x"]}),
            ("notes: |\n  a\n  - b", {"notes": "a\n- b\n"}),
        ):
            with self.subTest(block=block):
                self.assertEqual(self.parse(block), expected)

    def test_invalid_yaml_names_the_file(self):
        with self.assertRaisesRegex(
            self.t.TicketError, r"^x\.md: frontmatter is not valid YAML at line 2: mapping values"
        ):
            self.parse("title: Fix: login")

    def test_an_edit_changes_only_its_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.md"
            path.write_text("---\nstatus: 'blocked' # was\nblocked_reason: x\nnotes: keep # me\n---\n")
            self.t.edit_frontmatter(path, {"status": "done", "blocked_reason": "", "assignee": self.t.quoted("a")})
            self.assertEqual(path.read_text(), '---\nstatus: done\nnotes: keep # me\nassignee: "a"\n---\n')

    def test_an_edit_replaces_a_whole_field_however_it_is_written(self):
        for block, values, expected in (
            ("status: blocked\nblocked_reason: |\n  first\n\n  second", {"blocked_reason": ""}, "status: blocked\n"),
            ('status: blocked\n"blocked_reason": x', {"blocked_reason": ""}, "status: blocked\n"),
            ("after:\n- 1\n- 2\nrisk: low", {"after": [3, self.t.quoted("x")]}, 'after: [3, "x"]\nrisk: low\n'),
            ("status: x", {"status": "a: b"}, "status: 'a: b'\n"),
        ):
            with self.subTest(block=block), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "plan.md"
                path.write_bytes(f"\ufeff---\n{block}\n---\n# x\n".replace("\n", "\r\n").encode())
                self.t.edit_frontmatter(path, values)
                written = f"\ufeff---\n{expected}---\n# x\n".replace("\n", "\r\n").encode()
                self.assertEqual(path.read_bytes(), written)

    def test_a_quoted_value_reads_back_exactly(self):
        for value in ("a   # b", "line\x85break\u2028and\u2029more", "del\x7f c1\x9f", 'it\'s "x" \\ y'):
            with self.subTest(value=value):
                text = self.t.frontmatter.dump({"reason": self.t.quoted(value)})
                self.assertEqual(self.t.parse_frontmatter(text, "x.md"), {"reason": value})


class TitleSlugTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.slug = staticmethod(load_tickets().title_slug)

    def test_a_title_with_no_ascii_letter_keeps_its_own(self):
        for title, expected in (
            ("修复登录", "修复登录"),
            ("Исправить Вход", "исправить-вход"),
            ("إصلاح تسجيل الدخول", "إصلاح-تسجيل-الدخول"),
            ("हिन्दी पाठ", "हिन्दी-पाठ"),
            ("ภาษาไทย ที่", "ภาษาไทย-ที่"),
            ("로그인 수정", "로그인-수정"),
            ("修复/登录 ✓", "修复-登录"),
            ("サーバー設定", "サーバー設定"),
            ("⽼人", "老人"),
            (unicodedata.normalize("NFD", "로그인 수정"), "로그인-수정"),
        ):
            with self.subTest(title=title):
                self.assertEqual(self.slug(title), expected)

    def test_a_slug_of_latin_text_is_what_it_was(self):
        def before(title):
            title = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode("ascii")
            return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60].rstrip("-") or "untitled"

        for title in (
            "Café ✓ menu",
            "Straße — Søren's Łódź plan",
            "Login—fix",
            "ﬁle ½ ™ ①",
            "Crème brûlée, naïve façade",
            "x" * 80,
            "a" * 59 + " b",
            "✓ — ✓",
            "\u0149 plan",
            "Hawai\u02bbi",
            "rock\u02bcn roll",
            "\u2132ix \u2183 \u2180",
            "10 \u2126 resistor",
            "Fix \u767b\u5f55 bug",
            "\uff21\uff30\uff29\uff1a\u4fee\u590d",
        ):
            with self.subTest(title=title):
                self.assertEqual(self.slug(title), before(title))

    def test_a_slug_is_safe_as_a_file_name(self):
        for title in ('a/b\\c:d*e?f"g<h>i|j\x00k', "修复/登录", "../..", "登" * 80, "\U00020000" * 80, "🚀🚀"):
            with self.subTest(title=title):
                slug = self.slug(title)
                self.assertTrue(slug == "untitled" or all(c.isalnum() or c == "-" for c in slug), slug)
                self.assertLessEqual(len(slug), 60)
                # `story-<slug>-<id>-plan.md` stays under the 255 bytes a file name may take.
                self.assertLessEqual(len(slug.encode("utf-8")), 180)
        self.assertEqual(self.slug("登" * 80), "登" * 60)
        self.assertEqual(self.slug("\U00020000" * 80), "\U00020000" * 45)
        self.assertEqual(self.slug("🚀🚀"), "untitled")


class FractalStoreAndMetadataTests(TreeCase):
    def setUp(self):
        super().setUp()
        shutil.copy(CONFIG_UTILS, self.root / "_bmad" / "scripts" / "config_utils.py")
        self.configure("initiative-checkout")

    def configure(self, initiative, output_folder="{project-root}/out"):
        line = f'active_initiative = "{initiative}"\n' if initiative is not None else ""
        (self.root / "_bmad" / "config.toml").write_text(
            f'[core]\noutput_folder = "{output_folder}"\n{line}', encoding="utf-8"
        )

    def ok(self, r):
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def fails(self, r, message=None):
        self.assertEqual(r.returncode, 1, r.stdout)
        err = json.loads(r.stderr)["error"]
        if message is not None:
            self.assertIn(message, err)
        return err

    def make_container(self, path, kind, body="", **fm_extra):
        path.mkdir(parents=True, exist_ok=True)
        lines = ["---", f"type: {kind}"]
        for k, v in fm_extra.items():
            lines.append(f"{k}: {v}")
        lines.append("---")
        if body:
            lines += ["", body]
        (path / f"{path.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        return path

    def test_program_with_nested_unlisted_and_nested_parent_rollup(self):
        prog = self.make_container(
            self.root / "out" / "program-shop",
            "program",
            "# Shop Program\n\n## Requirements\n\nR1: Unified shop.\n\n## Notes\n\n- Open question: Program Q1\n",
        )
        # Child 1: listed initiative-a with one refined/ready entry and one unrefined epic
        init_a = self.make_container(
            prog / "tickets" / "initiative-a",
            "initiative",
            "# Init A\n\n## Requirements\n\nR1: A.\n\n## Notes\n\n- Open question: Init A Q\n",
        )
        epic_a1 = self.make_container(
            init_a / "tickets" / "epic-a1",
            "epic",
            "# A1\n\n## Notes\n\n- Unknown: Epic A1 Q\n",
            refined="false",
        )
        (tk(epic_a1) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "A1 ready"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "A1 unknown"\nunknown = "Need API"\n'
        )
        (tk(init_a) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-a1"\n')

        # Child 2: unlisted nested initiative-b
        init_b = self.make_container(prog / "tickets" / "initiative-b", "initiative", "# Init B\n")
        epic_b1 = self.make_container(init_b / "tickets" / "epic-b1", "epic", "# B1\n")
        (tk(epic_b1) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "B1 story"\n')
        self.add("story-b1-story.md", ticket("in-progress", 1, refined="true"), epic_b1)
        (tk(init_b) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-b1"\n')

        # Child 3: listed nested parent initiative-group -> initiative-leaf
        init_grp = self.make_container(
            prog / "tickets" / "initiative-group",
            "initiative",
            "# Group\n\n## Notes\n\n- Open question: Group Q\n",
        )
        init_leaf = self.make_container(init_grp / "tickets" / "initiative-leaf", "initiative", "# Leaf\n")
        epic_leaf = self.make_container(init_leaf / "tickets" / "epic-leaf", "epic", "# Leaf Epic\n", refined="false")
        (tk(epic_leaf) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Leaf ready"\n')
        (tk(init_leaf) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-leaf"\n')
        (tk(init_grp) / "tickets.toml").write_text('[[initiative]]\nid = 1\nslug = "initiative-leaf"\ntitle = "Leaf"\n')

        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-a"\ntitle = "Init A"\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-group"\ntitle = "Group"\n'
        )

        st = self.ok(run("status", str(prog)))
        self.assertEqual(st["container_type"], "program")
        self.assertEqual(
            [(r["id"], r["slug"], r["folder"]) for r in st["initiatives"]],
            [
                (1, "initiative-a", "initiative-a"),
                (2, "initiative-group", "initiative-group"),
                (None, "initiative-b", "initiative-b"),
            ],
        )
        for r in st["initiatives"]:
            self.assertEqual(
                set(r.keys()), {"id", "slug", "title", "after", "folder", "status", "counts", "waiting_on"}
            )
        self.assertEqual(st["counts"], {"total": 4, "planned": 3, "in-progress": 1})
        self.assertEqual(
            st["unrefined_epics"],
            ["initiative-a/epic-a1", "initiative-group/initiative-leaf/epic-leaf"],
        )
        self.assertEqual(
            st["ready_entries"],
            ["initiative-a/1.1", "initiative-group/initiative-leaf/1.1"],
        )

        nxt = self.ok(run("next", str(prog)))
        self.assertEqual(nxt["initiatives"], st["initiatives"])
        self.assertEqual(nxt["ready"], ["initiative-a", "initiative-group", "initiative-b"])
        for forbidden in (
            "counts",
            "container_type",
            "unrefined_epics",
            "ready_entries",
        ):
            self.assertNotIn(forbidden, nxt)

        # Nested active_initiative works directly
        self.configure("program-shop/tickets/initiative-a")
        nested_st = self.ok(run("status", cwd=self.root))
        self.assertEqual(nested_st["folder"], "initiative-a")
        self.assertEqual(nested_st["container_type"], "initiative")
        self.assertEqual(nested_st["ready_entries"], ["1.1"])

        # Errors: [[epic]] or [[entry]] inside a program's tickets.toml
        (tk(prog) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-a1"\n')
        self.fails(run("status", str(prog)), "program holds initiatives")
        (tk(prog) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Nope"\n')
        self.fails(run("next", str(prog)), "program holds initiatives")

        # Cycle in [[initiative]] after
        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-a"\nafter = [{ initiative = 2 }]\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-group"\nafter = [{ initiative = 1 }]\n'
        )
        self.fails(run("status", str(prog)), "cycle through")

        # Top-level parent listing itself as a sibling child cycles and exits 1
        self_parent = self.make_container(self.root / "out" / "initiative-self", "initiative")
        (tk(self_parent) / "tickets.toml").write_text('[[initiative]]\nid = 1\nslug = "initiative-self"\n')
        self.fails(run("status", str(self_parent)), "cycle")

    def test_program_symlink_cycle_exits_1(self):
        real_init = self.make_container(self.root / "out" / "initiative-real", "initiative")
        real_epic = self.make_container(real_init / "tickets" / "epic-real", "epic")
        (tk(real_epic) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Symlinked"\n')
        (tk(real_init) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-real"\n')

        prog_ok = self.make_container(self.root / "out" / "program-symlink", "program")
        (prog_ok / "tickets").mkdir()
        alias = prog_ok / "tickets" / "initiative-alias"
        try:
            alias.symlink_to(real_init)
        except OSError:
            self.skipTest("symlinks unavailable")
        st_ok = self.ok(run("status", str(prog_ok)))
        self.assertEqual(st_ok["initiatives"][0]["slug"], "initiative-alias")
        self.assertEqual(st_ok["initiatives"][0]["folder"], "initiative-alias")
        self.assertEqual(st_ok["counts"], {"total": 1, "planned": 1})
        self.assertEqual(st_ok["ready_entries"], ["initiative-alias/1.1"])
        nxt_ok = self.ok(run("next", str(prog_ok)))
        self.assertEqual(nxt_ok["ready"], ["initiative-alias"])

        prog = self.make_container(self.root / "out" / "program-loop", "program")
        (prog / "tickets").mkdir()
        loop_link = prog / "tickets" / "initiative-loop"
        loop_link.symlink_to(prog)
        self.fails(run("status", str(prog)), "cycle")

    def test_program_rollup_gating_for_done_dropped_and_waiting_on(self):
        prog = self.make_container(self.root / "out" / "program-gated", "program")
        for slug, status, refined in (
            ("initiative-done", "done", "false"),
            ("initiative-dropped", "dropped", "false"),
            ("initiative-open", "", "false"),
            ("initiative-blocked", "", "false"),
        ):
            init = self.make_container(
                prog / "tickets" / slug,
                "initiative",
                f"# {slug}\n\n## Notes\n\n- Open question: Q in {slug}\n",
                status=status,
            )
            epic = self.make_container(init / "tickets" / f"epic-{slug}", "epic", refined=refined)
            (tk(epic) / "tickets.toml").write_text(f'[[entry]]\nid = 1\ntype = "story"\ntitle = "{slug} story"\n')
            (tk(init) / "tickets.toml").write_text(f'[[epic]]\nid = 1\nslug = "epic-{slug}"\n')

        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-done"\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-dropped"\n\n'
            '[[initiative]]\nid = 3\nslug = "initiative-open"\n\n'
            '[[initiative]]\nid = 4\nslug = "initiative-blocked"\nafter = [{ initiative = 3 }]\n'
        )

        st = self.ok(run("status", str(prog)))
        # All 4 existing children contribute to aggregate counts
        self.assertEqual(st["counts"], {"total": 4, "planned": 4})
        # Only open children contribute unrefined epics, even when waiting on another child
        self.assertEqual(
            st["unrefined_epics"],
            ["initiative-open/epic-initiative-open", "initiative-blocked/epic-initiative-blocked"],
        )
        # waiting_on-blocked excluded from ready_entries
        self.assertEqual(st["ready_entries"], ["initiative-open/1.1"])

    def test_empty_program_status_next_and_ticket_command_errors(self):
        prog = self.make_container(self.root / "out" / "program-alpha", "program")
        st = self.ok(run("status", str(prog)))
        self.assertEqual(st["folder"], "program-alpha")
        self.assertEqual(st["container_type"], "program")
        self.assertEqual(st["initiatives"], [])
        self.assertEqual(st["counts"], {"total": 0})
        self.assertEqual(st["unrefined_epics"], [])
        self.assertEqual(st["ready_entries"], [])

        nxt = self.ok(run("next", str(prog)))
        self.assertEqual(nxt["initiatives"], [])
        self.assertEqual(nxt["ready"], [])
        self.assertNotIn("container_type", nxt)

        for args in (
            ("find", str(prog), "1"),
            ("pull", str(prog), "1"),
            ("mark", str(prog), "1", "done"),
            ("note", str(prog), "1", "hello"),
            ("add", str(prog)),
            ("move", str(prog), "1", str(self.epic)),
            ("move", str(self.epic), "1", str(prog)),
        ):
            stdin = '{"type":"story","title":"x"}' if args[0] == "add" else None
            if args == ("move", str(self.epic), "1", str(prog)):
                (tk(self.epic) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "S"\n')
            self.fails(run(*args, stdin=stdin), "program holds initiatives")

        self.write_store("jira")
        self.fails(run("mirror", str(prog), stdin="[]"), "program holds initiatives")

    def test_legacy_sibling_parent_initiative_status_and_next(self):
        self.seed(s1="done")
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\nrefined: false\n---\n# Cart\n")
        parent = self.shop()
        st = self.ok(run("status", str(parent)))
        self.assertEqual(st["container_type"], "initiative")
        self.assertEqual(st["counts"], {"total": 5, "done": 1, "backlog": 4})
        self.assertEqual(st["unrefined_epics"], ["initiative-checkout/epic-cart"])
        self.assertEqual(st["ready_entries"], [])
        checkout, payments, refunds = st["initiatives"]
        self.assertEqual(
            set(checkout.keys()), {"id", "slug", "title", "after", "folder", "status", "counts", "waiting_on"}
        )
        self.assertIsNone(payments["folder"])
        self.assertIsNone(refunds["folder"])

        nxt = self.ok(run("next", str(parent)))
        self.assertEqual(nxt["initiatives"], st["initiatives"])
        self.assertEqual(nxt["ready"], ["initiative-checkout"])
        self.assertNotIn("counts", nxt)
        self.assertNotIn("container_type", nxt)

        # Unlisted nested tickets/initiative-* on parent initiative appears in ticket-command errors
        self.make_container(parent / "tickets" / "initiative-nested", "initiative")
        self.fails(
            run("find", str(parent), "1"),
            "initiative-shop: a parent initiative holds initiatives; name one of them: "
            "initiative-checkout, initiative-payments, initiative-refunds, initiative-nested",
        )

    def test_program_ignores_sibling_initiatives_and_empty_nested_tickets_dir(self):
        # out/initiative-checkout already exists from TreeCase.setUp(), sibling to program-shop
        prog = self.make_container(self.root / "out" / "program-isolated", "program")
        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-checkout"\ntitle = "C"\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-placeholder"\ntitle = "P"\n'
        )
        # Empty placeholder dirs (unlisted and listed) with no .md or tickets.toml must not fail
        (prog / "tickets" / "initiative-empty" / "tickets").mkdir(parents=True)
        (prog / "tickets" / "initiative-placeholder").mkdir(parents=True)

        st = self.ok(run("status", str(prog)))
        self.assertEqual(len(st["initiatives"]), 2)
        self.assertIsNone(st["initiatives"][0]["folder"])
        self.assertIsNone(st["initiatives"][1]["folder"])
        self.assertEqual(st["counts"], {"total": 0})
        nxt = self.ok(run("next", str(prog)))
        self.assertEqual(nxt["initiatives"], st["initiatives"])
        self.assertEqual(nxt["ready"], ["initiative-checkout", "initiative-placeholder"])

        # A nested parent initiative must not fall back to a sibling inside the program's tickets/ dir
        self.make_container(prog / "tickets" / "initiative-a", "initiative")
        grp = self.make_container(prog / "tickets" / "initiative-group", "initiative")
        (tk(grp) / "tickets.toml").write_text('[[initiative]]\nid = 1\nslug = "initiative-a"\ntitle = "A"\n')
        grp_st = self.ok(run("status", str(grp)))
        self.assertIsNone(grp_st["initiatives"][0]["folder"])
        self.assertEqual(grp_st["counts"], {"total": 0})

    def test_standalone_and_nested_epic_scoping_and_validation(self):
        # Standalone epic under output_folder
        epic_auth = self.make_container(
            self.root / "out" / "epic-auth",
            "epic",
            "# Auth\n\n## Requirements\n\nR1: Login.\n\n## Notes\n\n- Open question: Auth Q\n",
            refined="false",
        )
        (tk(epic_auth) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Login"\n')
        self.configure("epic-auth")
        for args in (("status", str(epic_auth)), ("status",)):
            st = self.ok(run(*args, cwd=self.root))
            self.assertEqual(st["container_type"], "epic")
            self.assertEqual(st["unrefined_epics"], ["epic-auth"])
            self.assertEqual(st["ready_entries"], ["1"])
        self.assertEqual(self.ok(run("next", cwd=self.root))["ready_to_start"][0]["id"], 1)
        self.assertEqual(self.ok(run("find", "1", cwd=self.root))["title"], "Login")

        # Nested epic-pricing beside sibling epic-cart must not leak the sibling's refinement state
        pricing = self.pricing()
        (self.epic / "epic-cart.md").write_text(
            "---\ntype: epic\nrefined: false\n---\n# Cart\n\n## Notes\n\n- Open question: Sibling Cart Q\n"
        )
        self.add("story-cart-q.md", ticket("draft", 1), self.epic)
        (self.initiative / "initiative-checkout.md").write_text(
            "---\ntype: initiative\n---\n# Checkout\n\n## Notes\n\n- Open question: Init Q\n"
        )
        pricing_st = self.ok(run("status", str(pricing)))
        self.assertEqual(pricing_st["container_type"], "epic")
        self.assertEqual(pricing_st["unrefined_epics"], [])

        # Invalid root type or status exits 1 on status, and on program-* for all commands
        bad = self.make_container(self.root / "out" / "epic-bad", "story")
        self.fails(run("status", str(bad)), "not one of program, initiative, epic")
        bad_prog = self.make_container(self.root / "out" / "program-bad", "story")
        self.fails(run("status", str(bad_prog)), "not one of program, initiative, epic")
        self.fails(run("next", str(bad_prog)), "not one of program, initiative, epic")
        self.fails(run("find", str(bad_prog), "1"), "not one of program, initiative, epic")
        bad_status = self.make_container(self.root / "out" / "epic-bad-st", "epic", status="waiting")
        self.fails(run("status", str(bad_status)), "in-progress, done, dropped")

        # Existing initiatives with non-canonical status or missing type still run find/mark/next cleanly
        for slug, init_md, status_err in (
            ("initiative-planned", "---\ntype: initiative\nstatus: planned\n---\n", "in-progress, done, dropped"),
            ("initiative-untyped", "# Untyped Container\n", "not one of program, initiative, epic"),
        ):
            leg = self.root / "out" / slug
            leg_ep = self.make_container(leg / "tickets" / "epic-work", "epic")
            (leg / f"{slug}.md").write_text(init_md)
            (tk(leg_ep) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Active"\n')
            (tk(leg) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-work"\n')
            self.assertEqual(self.ok(run("find", str(leg), "1.1"))["title"], "Active")
            self.assertEqual(self.ok(run("next", str(leg)))["ready_to_start"][0]["id"], 1)
            self.ok(run("mark", str(leg), "1.1", "in-progress"))
            self.assertEqual(self.ok(run("next", str(leg)))["in_progress"][0]["id"], 1)
            self.fails(run("status", str(leg)), status_err)

        # Misnested container dirs beside <folder>.md fail with earlier-layout error
        for sub_name in ("program-sub", "initiative-sub", "epic-sub"):
            mis = self.make_container(self.root / "out" / f"program-mis-{sub_name}", "program")
            (mis / sub_name).mkdir()
            self.fails(run("status", str(mis)), "uses the earlier layout")

    def test_status_does_not_open_planning_documents(self):
        epic = self.make_container(
            self.root / "out" / "epic-exchange",
            "epic",
            sources='["https://example.com/terms#returns"]',
            companions="[ux/DESIGN.md]",
        )
        for name in ("ux/DESIGN.md", "prd-exchange/prd-exchange.md"):
            doc = epic / name
            doc.parent.mkdir()
            doc.write_text("---\nstatus: final\n---\n")

        tickets = load_tickets()
        with patch.object(tickets, "read_text", wraps=tickets.read_text) as reads:
            status = tickets.status_view(epic)
        self.assertEqual({call.args[0] for call in reads.call_args_list}, {epic / "epic-exchange.md"})
        self.assertNotIn("unadopted_runs", status)
        self.assertNotIn("companions", status)

    def test_status_validates_source_and_companion_lists(self):
        epic = self.make_container(self.root / "out" / "epic-cart", "epic")
        for bad_fm, field in (
            ("sources: single.md", "sources"),
            ("companions: single.md", "companions"),
            ("sources: [123]", "sources"),
            ("companions: [true]", "companions"),
        ):
            (epic / "epic-cart.md").write_text(f"---\ntype: epic\n{bad_fm}\n---\n")
            self.fails(run("--project-root", str(self.root), "status", str(epic)), field)

    def test_status_tracks_explicit_blockers_independently_of_container_prose(self):
        (tk(self.epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Reserve"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Release"\nunknown = "Which depot?"\n'
        )
        ticket_file = self.epic / "epic-cart.md"
        before = self.ok(run("status", str(self.epic)))
        ticket_file.write_text(
            "---\ntype: epic\n---\n# Cart\n\n## Requirements\n\n- R1: Reserve stock.\n\n"
            "Open question: Which size?\nDecision: Use the size the customer selected.\n"
        )
        after = self.ok(run("status", str(self.epic)))
        self.assertEqual(after, before)
        self.assertEqual(after["ready_entries"], ["1"])
        self.assertEqual(after["tickets"][1]["unknown"], "Which depot?")
        self.assertNotIn("has_spec", after)
        self.assertNotIn("open_questions_count", after)

    def test_backlog_status_direct_and_with_backlog(self):
        backlog = self.add_backlog()
        self.add("bug-a.md", ticket("ready-for-dev", 3, kind="bug", refined="true"), backlog)
        self.add("bug-b.md", ticket("ready-for-dev", kind="bug", refined="true"), backlog)
        self.add("bug-c.md", ticket("draft", 4, kind="bug"), backlog)

        direct = self.ok(run("status", str(backlog)))
        self.assertIsNone(direct["container_type"])
        self.assertEqual(direct["unrefined_epics"], [])
        self.assertEqual(direct["ready_entries"], ["3", "bug-b.md"])

        with_active = self.ok(run("status", cwd=self.root))
        bl = with_active["backlog"]
        self.assertIsNone(bl["container_type"])
        self.assertEqual(bl["ready_entries"], ["bug-a.md", "bug-b.md"])

    def test_closed_containers_clear_unresolved_and_ready_entries(self):
        # 1. Done epic run directly
        done_epic = self.make_container(
            self.root / "out" / "epic-closed",
            "epic",
            "# Closed\n\n## Notes\n\n- Open question: Old Q\n",
            status="done",
            refined="false",
        )
        (tk(done_epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Ready"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Unknown"\nunknown = "Gap"\n'
        )
        epic_st = self.ok(run("status", str(done_epic)))
        self.assertEqual(epic_st["unrefined_epics"], [])
        self.assertEqual(epic_st["ready_entries"], [])

        # 2. Dropped initiative run directly
        dropped_init = self.make_container(
            self.root / "out" / "initiative-dropped-direct",
            "initiative",
            "# Dropped\n\n## Notes\n\n- Open question: Init Q\n",
            status="dropped",
        )
        sub_epic = self.make_container(
            dropped_init / "tickets" / "epic-sub",
            "epic",
            "# Sub\n\n## Notes\n\n- Open question: Sub Q\n",
            refined="false",
        )
        (tk(sub_epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Sub ready"\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Sub unknown"\nunknown = "Gap"\n'
        )
        (tk(dropped_init) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-sub"\n')
        init_st = self.ok(run("status", str(dropped_init)))
        self.assertEqual(init_st["unrefined_epics"], [])
        self.assertEqual(init_st["ready_entries"], [])

        # 3. Done program run directly (keeps aggregate counts, clears rollup lists)
        done_prog = self.make_container(
            self.root / "out" / "program-closed",
            "program",
            "# Closed Program\n\n## Notes\n\n- Open question: Prog Q\n",
            status="done",
        )
        child_init = self.make_container(
            done_prog / "tickets" / "initiative-child",
            "initiative",
            "# Child\n\n## Notes\n\n- Open question: Child Q\n",
        )
        child_epic = self.make_container(child_init / "tickets" / "epic-child", "epic", refined="false")
        (tk(child_epic) / "tickets.toml").write_text('[[entry]]\nid = 1\ntype = "story"\ntitle = "Ready"\n')
        (tk(child_init) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-child"\n')
        (tk(done_prog) / "tickets.toml").write_text('[[initiative]]\nid = 1\nslug = "initiative-child"\n')
        prog_st = self.ok(run("status", str(done_prog)))
        self.assertEqual(prog_st["counts"], {"total": 1, "planned": 1})
        self.assertEqual(prog_st["unrefined_epics"], [])
        self.assertEqual(prog_st["ready_entries"], [])

        # 4. Open initiative & program exclude done/dropped epic entries from ready_entries while keeping counts & next
        open_prog = self.make_container(self.root / "out" / "program-mixed-epics", "program")
        mixed_init = self.make_container(open_prog / "tickets" / "initiative-mixed", "initiative")
        ep_done = self.make_container(mixed_init / "tickets" / "epic-done", "epic", status="done")
        ep_drop = self.make_container(mixed_init / "tickets" / "epic-dropped", "epic", status="dropped")
        ep_open = self.make_container(mixed_init / "tickets" / "epic-open", "epic")
        for ep, title in ((ep_done, "Done S"), (ep_drop, "Drop S"), (ep_open, "Open S")):
            (tk(ep) / "tickets.toml").write_text(f'[[entry]]\nid = 1\ntype = "story"\ntitle = "{title}"\n')
        (tk(mixed_init) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-done"\n\n'
            '[[epic]]\nid = 2\nslug = "epic-dropped"\n\n'
            '[[epic]]\nid = 3\nslug = "epic-open"\n'
        )
        (tk(open_prog) / "tickets.toml").write_text('[[initiative]]\nid = 1\nslug = "initiative-mixed"\n')

        mixed_st = self.ok(run("status", str(mixed_init)))
        self.assertEqual(mixed_st["counts"], {"total": 3, "planned": 3})
        self.assertEqual(mixed_st["ready_entries"], ["3.1"])
        mixed_nxt = self.ok(run("next", str(mixed_init)))
        self.assertEqual([r["ref"] for r in mixed_nxt["ready_to_start"]], ["1.1", "2.1", "3.1"])

        open_prog_st = self.ok(run("status", str(open_prog)))
        self.assertEqual(open_prog_st["counts"], {"total": 3, "planned": 3})
        self.assertEqual(open_prog_st["ready_entries"], ["initiative-mixed/3.1"])

    def test_capabilities_sections_and_typed_ids_for_body(self):
        init = self.make_container(
            self.root / "out" / "initiative-caps",
            "initiative",
            "# Caps Init\n\n## Capabilities Matrix\n\n"
            "| ID | Capability | Outcome | OKRs |\n"
            "| --- | --- | --- | --- |\n"
            "| CAP-01 | Cart Management | Shoppers manage carts cleanly | OKR-1 |\n"
            "| **CAP-02** | Checkout | Shoppers pay safely | OKR-1 |\n",
        )

        epic = self.make_container(
            init / "tickets" / "epic-cart-flow",
            "epic",
            "# Cart Flow\n\n## Requirements\n\n"
            "- E01-REQ-01: WHEN a shopper adds an item, the cart service shall store it.\n"
            "- **E01-FR-02 — Legacy FR:** Shoppers can remove items.\n"
            "- MEAS-01 (OKR-1): WHEN checkout finishes, telemetry shall emit `order_paid`.\n"
            "- R3: Legacy fallback line.\n",
            covers="[CAP-01, CAP-02]",
        )

        epic_body = self.ok(run("body", str(epic / "epic-cart-flow.md")))["body"]
        self.assertIn("- covers — CAP-01 | Cart Management | Shoppers manage carts cleanly | OKR-1", epic_body)
        self.assertIn("- covers — **CAP-02** | Checkout | Shoppers pay safely | OKR-1", epic_body)

        story = tk(epic) / "story-cart.md"
        story.write_text(
            '---\nid: 1\ntype: story\ntitle: "Cart"\nparent: epic-cart-flow\n'
            "covers: [E01-REQ-01, E01-FR-02, MEAS-01, R3]\n---\n# Cart\n\n## Description\n\nCart.\n",
            encoding="utf-8",
        )
        story_body = self.ok(run("body", str(story)))["body"]
        self.assertIn("- covers — E01-REQ-01: WHEN a shopper adds an item", story_body)
        self.assertIn("- covers — **E01-FR-02 — Legacy FR:** Shoppers can remove items.", story_body)
        self.assertIn("- covers — MEAS-01 (OKR-1): WHEN checkout finishes", story_body)
        self.assertIn("- covers — R3: Legacy fallback line.", story_body)

    def test_trace_on_epic_detects_gaps_parked_drift_okrs_context_and_plans(self):
        design = self.root / "docs" / "DESIGN.md"
        design.parent.mkdir(parents=True, exist_ok=True)
        design.write_text("# Design\n", encoding="utf-8")

        epic = self.make_container(
            self.root / "out" / "epic-traced",
            "epic",
            "# Traced Epic\n\n## OKRs\n\n"
            "| ID | Measure |\n| --- | --- |\n"
            "| OKR-1 | Latency |\n| OKR-2 | Adoption |\n\n"
            "## Invariants\n\n- INV-1: Service shall enforce auth.\n\n"
            "## Requirements\n\n"
            "- REQ-01: WHEN user clicks save, app shall persist data.\n"
            "- REQ-02 (OKR-1): WHEN save completes, telemetry shall log duration.\n"
            "- REQ-03: App shall export CSV.\n"
            "- REQ-04 (OKR-2): Telemetry shall count daily users.\n\n"
            "## Notes\n\n- Parked: REQ-03 deferred by decision.\n",
        )
        (tk(epic) / "tickets.toml").write_text(
            "[[entry]]\n"
            "id = 1\n"
            'type = "story"\n'
            'title = "Save flow"\n'
            'covers = ["REQ-01", "REQ-02"]\n'
            'okrs = ["OKR-1"]\n'
            'invariants = ["INV-1"]\n'
            'context = ["docs/DESIGN.md", "docs/MISSING.md"]\n\n'
            "[[entry]]\n"
            "id = 2\n"
            'type = "story"\n'
            'title = "Extra covers"\n'
            'covers = ["REQ-99"]\n',
            encoding="utf-8",
        )
        (tk(epic) / "story-save-flow.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Save flow"\nparent: epic-traced\n'
            "covers: [REQ-01]\nokrs: [OKR-1]\ninvariants: [INV-1]\n"
            "context: [docs/DESIGN.md, docs/MISSING.md]\nrefined: true\n---\n# Save flow\n",
            encoding="utf-8",
        )
        (tk(epic) / "story-save-flow-plan.md").write_text(
            "---\nticket: 1\nstatus: in-progress\ncontext: [docs/DESIGN.md]\n---\n"
            "# Plan\n\nCovers REQ-01 and OKR-1 only.\n",
            encoding="utf-8",
        )

        # Ensure `tickets.py status` preserves legacy `drift` (after/hitl only, no covers drift key in status rows).
        st = self.ok(run("status", str(epic)))
        self.assertNotIn("drift", st["tickets"][0])

        tr = self.ok(run("--project-root", str(self.root), "trace", str(epic)))
        self.assertFalse(tr["clean"])
        self.assertEqual(tr["declared_ids"], ["REQ-01", "REQ-02", "REQ-03", "REQ-04"])
        self.assertEqual(tr["parked_ids"], ["REQ-03"])
        # Story 1 leaf overrode covers to [REQ-01], so REQ-02 and REQ-04 are uncovered; REQ-03 is parked.
        self.assertEqual(tr["uncovered_ids"], ["REQ-02", "REQ-04"])
        self.assertEqual(tr["dangling_covers"], [{"ref": "2", "missing": ["REQ-99"]}])
        self.assertEqual(
            tr["covers_drift"],
            [
                {
                    "ref": "1",
                    "file": "story-save-flow.md",
                    "entry": ["REQ-01", "REQ-02"],
                    "leaf": ["REQ-01"],
                }
            ],
        )
        self.assertEqual(tr["unmapped_okrs"], ["OKR-1", "OKR-2"])
        self.assertEqual(tr["declared_invariants"], ["INV-1"])
        self.assertEqual(tr["missing_context"], [{"ref": "1", "missing": ["docs/MISSING.md"]}])
        self.assertEqual(
            tr["plan_coverage"],
            [
                {
                    "ref": "1",
                    "plan": "story-save-flow-plan.md",
                    "missing_ids": ["INV-1"],
                    "missing_context": ["docs/MISSING.md"],
                }
            ],
        )

        # Fix gaps and re-trace to verify clean = True.
        (tk(epic) / "story-save-flow.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Save flow"\nparent: epic-traced\n'
            "covers: [REQ-01, REQ-02]\nokrs: [OKR-1]\ninvariants: [INV-1]\n"
            "context: [docs/DESIGN.md]\nrefined: true\n---\n# Save flow\n",
            encoding="utf-8",
        )
        (tk(epic) / "story-save-flow-plan.md").write_text(
            "---\nticket: 1\nstatus: built\ncontext: [docs/DESIGN.md]\n---\n# Plan\n\nREQ-01, REQ-02, INV-1, OKR-1\n",
            encoding="utf-8",
        )
        (tk(epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Save flow"\n'
            'covers = ["REQ-01", "REQ-02"]\nokrs = ["OKR-1"]\ninvariants = ["INV-1"]\n'
            'context = ["docs/DESIGN.md"]\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Usage count"\n'
            'covers = ["REQ-04"]\nokrs = ["OKR-2"]\n',
            encoding="utf-8",
        )
        clean_tr = self.ok(run("--project-root", str(self.root), "trace", str(epic)))
        self.assertTrue(clean_tr["clean"])
        self.assertEqual(clean_tr["uncovered_ids"], [])
        self.assertEqual(clean_tr["unmapped_okrs"], [])
        self.assertEqual(clean_tr["covers_drift"], [])
        self.assertEqual(clean_tr["missing_context"], [])

    def test_trace_on_initiative_supports_split_capabilities_and_legacy_trees(self):
        init = self.make_container(
            self.root / "out" / "initiative-cap-split",
            "initiative",
            "# Cap Split\n\n## OKRs\n\n- OKR-1: Core billing live.\n- OKR-2: Dunning recovery.\n\n"
            "## Capabilities Matrix\n\n"
            "| CAP-ID | Capability | Outcome |\n| --- | --- | --- |\n"
            "| CAP-01 | Billing | Subscribers pay |\n"
            "| CAP-02 | Catalog | Items render |\n",
        )
        ep1 = self.make_container(
            init / "tickets" / "epic-billing-mvp",
            "epic",
            "# Billing MVP\n\n## Requirements\n\n"
            "- E01-REQ-01 (OKR-1): WHEN subscription starts, billing shall create invoice.\n",
            covers="[CAP-01, CAP-02]",
            okrs="[OKR-1]",
        )
        (tk(ep1) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "MVP billing"\ncovers = ["E01-REQ-01"]\nokrs = ["OKR-1"]\n'
        )
        # Unrefined future epic sharing CAP-01 and claiming OKR-2.
        self.make_container(
            init / "tickets" / "epic-billing-dunning",
            "epic",
            "# Dunning\n\n## Done when\n\n- Retry failed charges (OKR-2).\n",
            covers="[CAP-01]",
            okrs="[OKR-2]",
            refined="false",
        )
        (tk(init) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-billing-mvp"\ncovers = ["CAP-01", "CAP-02"]\nokrs = ["OKR-1"]\n\n'
            '[[epic]]\nid = 2\nslug = "epic-billing-dunning"\ncovers = ["CAP-01"]\nokrs = ["OKR-2"]\n'
        )
        tr = self.ok(run("trace", str(init)))
        self.assertTrue(tr["clean"])
        self.assertEqual(tr["uncovered_ids"], [])
        self.assertEqual(tr["unmapped_okrs"], [])
        self.assertEqual(len(tr["epics"]), 2)

        self.add("orphan-result.md", plan(42, "built"), init)
        orphan = self.ok(run("trace", str(init)))
        self.assertFalse(orphan["clean"])
        self.assertIn("orphan-result.md", orphan["problems"][0])
        self.assertEqual(orphan["epics"], tr["epics"])

        # Legacy v7.0/v7.1 compatibility: R1/R2 + GWT story without okrs/invariants/context works cleanly.
        legacy_epic = self.make_container(
            self.root / "out" / "epic-legacy",
            "epic",
            "# Legacy\n\n## Requirements\n\n- R1 (E01-FR-01): Add item.\n- R2: Remove item.\n",
        )
        (tk(legacy_epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Legacy story"\ncovers = ["R1", "R2"]\n'
        )
        (tk(legacy_epic) / "story-legacy-story.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Legacy story"\nparent: epic-legacy\ncovers: [R1, R2]\nrefined: true\n---\n'
            "# Legacy story\n\n## Requirements\n\n1. **Add**\n   **Given** cart\n   **When** add\n   **Then** added\n",
            encoding="utf-8",
        )
        for cmd in ("status", "next", "trace"):
            out = self.ok(run(cmd, str(legacy_epic)))
            if cmd == "trace":
                self.assertTrue(out["clean"])
        self.assertIn("- covers — R1 (E01-FR-01): Add item.", self.ok(run("body", str(legacy_epic), "1"))["body"])

    def test_trace_checks_absolute_files_and_distinguishes_external_links_from_missing_paths(self):
        epic = self.make_container(
            self.root / "out" / "epic-hold", "epic", "# Holds\n\n## Requirements\n\n- EX-1: Hold stock.\n"
        )
        contract = self.root / "Vendor terms.adoc"
        contract.write_text("Release after 10 minutes.\n")
        entry = '[[entry]]\nid = 1\ntype = "story"\ntitle = "Hold"\ncovers = ["EX-1"]\n'

        def trace(*paths):
            (tk(epic) / "tickets.toml").write_text(entry + f"context = {json.dumps(paths)}\n")
            return self.ok(run("--project-root", str(self.root), "trace", str(epic)))

        link = "https://tracker.invalid/items/EX-1#rules"
        self.assertTrue(trace(f"{contract}#timing")["clean"])
        self.assertFalse(trace(link)["clean"])
        report = trace(str(contract), link, "missing.md")
        self.assertEqual(report["unchecked_context"], [{"ref": "1", "paths": [link]}])
        self.assertEqual(report["missing_context"], [{"ref": "1", "missing": ["missing.md"]}])

    def test_trace_review_hardening_cases(self):
        exp = self.root / "docs" / "EXPERIENCE.md"
        exp.parent.mkdir(parents=True, exist_ok=True)
        exp.write_text("# Experience\n\n## cart-flow\n", encoding="utf-8")

        # 1. Context resolution supports {project-root}/ and #fragment anchors; legacy done pre-S3 plans stay clean.
        epic = self.make_container(
            self.root / "out" / "epic-hardened",
            "epic",
            "# Hardened Epic\n\n## Requirements\n\n"
            "- REQ-01: WHEN user pays, billing shall record payment.\n"
            "- REQ-02: REQ-02 parked rationale mentions REQ-01 without parking REQ-01.\n"
            "- E2E tests shall verify payment flow.\n\n"
            "## Notes\n\n- Parked: REQ-02 deferred until REQ-01 ships.\n",
        )
        (tk(epic) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pay"\ncovers = ["REQ-01"]\n'
            'context = ["{project-root}/docs/EXPERIENCE.md#cart-flow"]\n'
        )
        (tk(epic) / "story-pay-plan.md").write_text("---\nticket: 1\nstatus: done\n---\n# Plan\n\nDone.\n")
        tr = self.ok(run("--project-root", str(self.root), "trace", str(epic)))
        self.assertTrue(tr["clean"])
        self.assertEqual(tr["declared_ids"], ["REQ-01", "REQ-02"])
        self.assertEqual(tr["parked_ids"], ["REQ-02"])
        self.assertEqual(tr["missing_context"], [])
        self.assertTrue(tr["plan_coverage"][0]["legacy_done"])

        # 2. Case-insensitive `## Capabilities matrix` + unrefined epic with broken active story fails initiative trace.
        init = self.make_container(
            self.root / "out" / "initiative-hardened",
            "initiative",
            "# Init\n\n## Capabilities matrix\n\n- CAP-1: Payment flow.\n",
        )
        bad_ep = self.make_container(
            init / "tickets" / "epic-pay",
            "epic",
            "# Pay\n",
            covers="[CAP-1]",
            refined="false",
        )
        (tk(bad_ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Pay"\ncovers = ["REQ-1"]\ncontext = ["docs/MISSING.md"]\n'
        )
        (tk(init) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-pay"\ncovers = ["CAP-1"]\n')
        init_tr = self.ok(run("--project-root", str(self.root), "trace", str(init)))
        self.assertEqual(init_tr["declared_ids"], ["CAP-1"])
        self.assertFalse(init_tr["clean"])

        # 3. Program trace combines child frontmatter and body OKRs and catches an unmapped child OKR.
        prog = self.make_container(
            self.root / "out" / "program-hardened",
            "program",
            "# Prog\n\n## OKRs\n\n- OKR-1: Speed.\n\n## Capabilities\n\n- INIT-01: Checkout init.\n",
        )
        ch_init = self.make_container(
            prog / "tickets" / "initiative-checkout",
            "initiative",
            "# Checkout Init\n\n## OKRs\n\n- OKR-2: Conversion.\n\n## Capabilities\n\n- CAP-01: Cart.\n",
            covers="[INIT-01]",
            okrs="[OKR-1]",
        )
        ch_ep = self.make_container(
            ch_init / "tickets" / "epic-cart",
            "epic",
            "# Cart\n\n## Requirements\n\n- REQ-01 (OKR-1): Cart shall save.\n- REQ-02 (OKR-2): Cart shall convert.\n",
            covers="[CAP-01]",
            okrs="[OKR-1, OKR-2]",
        )
        (tk(ch_ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Cart"\ncovers = ["REQ-01", "REQ-02"]\nokrs = ["OKR-1", "OKR-2"]\n'
        )
        (tk(ch_init) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-cart"\ncovers = ["CAP-01"]\nokrs = ["OKR-1", "OKR-2"]\n'
        )
        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-checkout"\ncovers = ["INIT-01"]\nokrs = ["OKR-1"]\n'
        )
        prog_tr = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertTrue(prog_tr["clean"])
        self.assertEqual(prog_tr["unmapped_okrs"], [])

        # False-negative check: initiative has epics that omit OKR-1 claimed at program level -> fails clean.
        (ch_ep / "epic-cart.md").write_text(
            '---\ntype: epic\ntitle: "Cart"\ncovers: [CAP-01]\nrefined: true\n---\n'
            "# Cart\n\n## Requirements\n\n- REQ-02 (OKR-2): Cart shall convert.\n",
            encoding="utf-8",
        )
        (ch_init / "initiative-checkout.md").write_text(
            '---\ntype: initiative\ntitle: "Checkout Init"\ncovers: [INIT-01]\n---\n'
            "# Checkout Init\n\n## OKRs\n\n- OKR-2: Conversion.\n\n## Capabilities\n\n- CAP-01: Cart.\n",
            encoding="utf-8",
        )
        (tk(ch_init) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-cart"\ncovers = ["CAP-01"]\nokrs = ["OKR-2"]\n'
        )
        broken_prog_tr = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertFalse(broken_prog_tr["clean"])
        self.assertEqual(broken_prog_tr["unmapped_okrs"], ["OKR-1"])

        # 4. cmd_trace with backlog/ + add/pull preserving okrs/invariants/context.
        backlog = self.add_backlog()
        (backlog / "bug-b1.md").write_text(
            '---\nid: 1\ntype: bug\ntitle: "Backlog bug"\n---\n# Backlog bug\n\n## Requirements\n\n- REQ-01: App shall fix it.\n',
            encoding="utf-8",
        )
        r_add = run(
            "add",
            str(epic),
            stdin=json.dumps(
                {
                    "type": "story",
                    "title": "Follow-up",
                    "covers": ["REQ-01"],
                    "okrs": ["OKR-1"],
                    "invariants": ["INV-1"],
                    "context": ["docs/EXPERIENCE.md"],
                }
            ),
        )
        self.assertEqual(r_add.returncode, 0, r_add.stderr)
        self.assertEqual(run("pull", str(epic), "2").returncode, 0)
        pulled = (tk(epic) / "story-follow-up.md").read_text(encoding="utf-8")
        for key in ("okrs: [OKR-1]", "invariants: [INV-1]", "context: [docs/EXPERIENCE.md]"):
            self.assertIn(key, pulled)
        bl_trace = self.ok(run("--project-root", str(self.root), "trace", str(backlog)))
        self.assertEqual(bl_trace["container_type"], None)
        default_trace = self.ok(run("--project-root", str(self.root), "trace"))
        self.assertIn("backlog", default_trace)

    def test_trace_and_body_pr_review_hardening_cases(self):
        # 1. Invalid story/plan invariants fail trace (ancestor invariants are honored),
        #    Dropped: waives coverage, HTML comments don't satisfy plans, {project-root} stays anchored,
        #    and tab-separated `##\tNotes` terminates Requirements.
        init = self.make_container(
            self.root / "out" / "initiative-inv-cap",
            "initiative",
            "# Init Inv Cap\n\n## OKRs\n\n- OKR-1: Integrity.\n\n## Constraints\n\n- INV-0: Ancestor invariant.\n\n"
            "## Capabilities\n\n- CAP-01 (OKR-1): Core billing.\n",
        )
        ep_ok = self.make_container(
            init / "tickets" / "epic-inv-ok",
            "epic",
            "# Epic Inv\n\n## Invariants\n\n- INV-1: Tenant isolation.\n\n## Capabilities\n\n"
            "- CAP-02 (OKR-1): Tax calculation.\n\n## Requirements\n\n"
            "- REQ-01: WHEN user pays, payment shall capture once.\n"
            "- REQ-02: Dropped legacy fallback.\n"
            "##\tNotes\n\n- Dropped: REQ-02 removed in scope trim.\n- REQ-99: Example in notes must not count.\n",
            covers="[CAP-01]",
            okrs="[OKR-1]",
        )
        (tk(ep_ok) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Sub cover"\n'
            'covers = ["REQ-01.2", "CAP-02"]\nokrs = ["OKR-1"]\ninvariants = ["INV-0", "INV-1", "INV-999"]\n'
            'context = ["{project-root}/docs/missing-at-root.md"]\n',
            encoding="utf-8",
        )
        (tk(ep_ok) / "story-sub-cover.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Sub cover"\nparent: epic-inv-ok\n'
            "covers: [REQ-01.2, CAP-02]\nokrs: [OKR-1]\ninvariants: [INV-0, INV-1, INV-999]\n"
            "context: ['{project-root}/docs/missing-at-root.md']\nrefined: true\n---\n# Sub cover\n",
            encoding="utf-8",
        )
        (tk(ep_ok) / "story-sub-cover-plan.md").write_text(
            "---\nticket: 1\nstatus: in-progress\ninvariants: [INV-998]\ncontext: ['{project-root}/docs/missing-at-root.md']\n---\n"
            "# Plan\n\n<!-- INV-1 INV-998 -->\nREQ-01.2 CAP-02 OKR-1\n",
            encoding="utf-8",
        )
        # Put a trap file inside epic folder — {project-root}/docs/... must NOT fall back here.
        trap_doc = ep_ok / "docs" / "missing-at-root.md"
        trap_doc.parent.mkdir(parents=True, exist_ok=True)
        trap_doc.write_text("# Trap inside epic\n", encoding="utf-8")
        (tk(init) / "tickets.toml").write_text('[[epic]]\nid = 1\nslug = "epic-inv-ok"\ncovers = ["CAP-01"]\n')

        init_tr = self.ok(run("--project-root", str(self.root), "trace", str(init)))
        self.assertFalse(init_tr["clean"])
        # CAP-02 (OKR-1) under Capabilities counts toward initiative OKR rollup even when epic covers only CAP-01.
        self.assertEqual(init_tr["unmapped_okrs"], [])
        ep_tr = init_tr["epics"][0]
        self.assertEqual(ep_tr["declared_ids"], ["REQ-01", "REQ-02", "CAP-02"])
        self.assertEqual(ep_tr["parked_ids"], ["REQ-02"])
        self.assertEqual(ep_tr["uncovered_ids"], [])
        self.assertEqual(ep_tr["dangling_invariants"], [{"ref": "1.1", "missing": ["INV-999", "INV-998"]}])
        self.assertEqual(
            ep_tr["missing_context"], [{"ref": "1.1", "missing": ["{project-root}/docs/missing-at-root.md"]}]
        )
        self.assertEqual(ep_tr["plan_coverage"][0]["missing_ids"], ["INV-0", "INV-1", "INV-999"])

        # Numeric sub-ID REQ-01.2 resolves through base REQ-01 in BOTH trace and tracker body.
        body_ok = self.ok(run("body", str(ep_ok), "1"))
        self.assertIn("- covers — REQ-01: WHEN user pays, payment shall capture once.", body_ok["body"])

        # Non-numeric dotted cover (REQ-01.note) is rejected by BOTH trace and body.
        (tk(ep_ok) / "story-sub-cover.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Sub cover"\nparent: epic-inv-ok\n'
            "covers: [REQ-01.note, CAP-02]\nrefined: true\n---\n# Sub cover\n",
            encoding="utf-8",
        )
        (tk(ep_ok) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Sub cover"\ncovers = ["REQ-01.note", "CAP-02"]\n',
            encoding="utf-8",
        )
        bad_sub_tr = self.ok(run("--project-root", str(self.root), "trace", str(ep_ok)))
        self.assertFalse(bad_sub_tr["clean"])
        self.assertEqual(bad_sub_tr["uncovered_ids"], ["REQ-01"])
        self.assertEqual(bad_sub_tr["dangling_covers"], [{"ref": "1.1", "missing": ["REQ-01.note"]}])
        bad_body = run("body", str(ep_ok), "1")
        self.assertEqual(bad_body.returncode, 1)

    def test_trace_round2_bugs_and_edge_cases(self):
        # 1. RULE-N, BR-N, C<n> invariants are collected; fenced examples are ignored; REQ-01 vs REQ-01.2
        #    crediting stays exact-first; REQ-01.note doesn't satisfy plan_coverage; HTML comments don't disable legacy_done.
        ep = self.make_container(
            self.root / "out" / "epic-round2",
            "epic",
            "# Round 2\n\n## OKRs\n\n- OKR-1: Core.\n- OKR-2: Sub.\n\n"
            "## Invariants\n\n- **RULE-1:** Never mutate closed ledgers.\n- **BR-1:** Round cents half-even.\n\n"
            "## Constraints\n\n- C1: Preserve legacy CSV header.\n\n"
            "## Requirements\n\n"
            "```markdown\n- REQ-99: Example only inside fence.\n```\n\n"
            "- REQ-01 (OKR-1): Parent requirement.\n"
            "- REQ-01.2 (OKR-2): Numeric child requirement.\n",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Only sub"\n'
            'covers = ["REQ-01.2"]\nokrs = ["OKR-2"]\ninvariants = ["RULE-1", "BR-1", "C1"]\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Commented done"\ncovers = ["REQ-01.2"]\n',
            encoding="utf-8",
        )
        (tk(ep) / "story-only-sub.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Only sub"\ncovers: [REQ-01.2]\n'
            "invariants: [RULE-1, BR-1, C1]\nrefined: true\n---\n# Only sub\n",
            encoding="utf-8",
        )
        (tk(ep) / "story-only-sub-plan.md").write_text(
            "---\nticket: 1\nstatus: in-progress\n---\n# Plan\n\nCovers REQ-01.2.note OKR-2 RULE-1 BR-1 C1\n",
            encoding="utf-8",
        )
        (tk(ep) / "story-commented-done-plan.md").write_text(
            "---\nticket: 2\nstatus: done\n---\n# Plan\n\n<!-- ## Frozen Contract -->\nDone.\n",
            encoding="utf-8",
        )
        tr = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertEqual(tr["declared_ids"], ["REQ-01", "REQ-01.2"])
        self.assertEqual(tr["uncovered_ids"], ["REQ-01"])
        self.assertEqual(tr["unmapped_okrs"], ["OKR-1"])
        self.assertEqual(tr["dangling_invariants"], [])
        self.assertEqual(tr["plan_coverage"][0]["missing_ids"], ["REQ-01.2"])
        self.assertTrue(tr["plan_coverage"][1]["legacy_done"])

        # Numeric cover still credits base when only base is declared, and REQ-01. satisfies plan check.
        (tk(ep) / "story-commented-done-plan.md").unlink()  # The next breakdown omits ticket 2.
        (ep / "epic-round2.md").write_text(
            '---\ntype: epic\ntitle: "Round 2"\n---\n# Round 2\n\n'
            "## OKRs\n\n- OKR-1: Core.\n\n## Invariants\n\n- RULE-1: Keep ledger.\n\n"
            "## Requirements\n\n- REQ-01 (OKR-1): Parent requirement.\n",
            encoding="utf-8",
        )
        (tk(ep) / "story-only-sub.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Only sub"\ncovers: [REQ-01.2]\ninvariants: [RULE-1]\nrefined: true\n---\n# Only sub\n',
            encoding="utf-8",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Only sub"\ncovers = ["REQ-01.2"]\ninvariants = ["RULE-1"]\n',
            encoding="utf-8",
        )
        (tk(ep) / "story-only-sub-plan.md").write_text(
            "---\nticket: 1\nstatus: in-progress\n---\n# Plan\n\nCovers REQ-01.2. RULE-1\n",
            encoding="utf-8",
        )
        tr_base = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr_base["clean"])

        # 2. Scalar `context:` on an unlisted story raises TicketError (exit 1).
        (tk(ep) / "story-scalar-ctx.md").write_text(
            '---\nid: 99\ntype: story\ntitle: "Scalar ctx"\ncontext: docs/MISSING.md\n---\n# Bad\n',
            encoding="utf-8",
        )
        self.fails(run("--project-root", str(self.root), "trace", str(ep)), "context must be a list of strings")
        (tk(ep) / "story-scalar-ctx.md").unlink()

        # 3. tracker_body legacy fallback must NOT match R3 to declared R3.1.
        r3_ep = self.make_container(
            self.root / "out" / "epic-r3",
            "epic",
            "# R3\n\n## Requirements\n\n- R3.1: Only sub-requirement.\n",
        )
        (tk(r3_ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Bad R3"\ncovers = ["R3"]\n',
            encoding="utf-8",
        )
        (tk(r3_ep) / "story-bad-r3.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Bad R3"\ncovers: [R3]\nrefined: true\n---\n# Bad R3\n',
            encoding="utf-8",
        )
        self.fails(run("body", str(r3_ep), "1"), "does not hold")

        # 4. Program skips dropped child initiative (even with broken deps) and validates direct-story initiative OKRs.
        prog = self.make_container(
            self.root / "out" / "program-direct-story",
            "program",
            "# Prog\n\n## OKRs\n\n- OKR-1: Retention.\n\n## Capabilities\n\n- INIT-01: Direct.\n",
        )
        dropped_init = self.make_container(
            prog / "tickets" / "initiative-dropped",
            "initiative",
            "# Dropped\n\n## Capabilities\n\n- CAP-9: Dropped.\n",
            status="dropped",
        )
        (tk(dropped_init) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Broken"\nafter = [999]\n',
            encoding="utf-8",
        )
        direct_init = self.make_container(
            prog / "tickets" / "initiative-direct",
            "initiative",
            "# Direct\n\n## Requirements\n\n- REQ-01 (OKR-1): Measured flow.\n- REQ-02: Other flow.\n",
            covers="[INIT-01]",
            okrs="[OKR-1]",
        )
        (tk(direct_init) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Direct"\ncovers = ["REQ-02"]\n',
            encoding="utf-8",
        )
        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-direct"\ncovers = ["INIT-01"]\nokrs = ["OKR-1"]\n\n'
            '[[initiative]]\nid = 2\nslug = "initiative-dropped"\nafter = []\n',
            encoding="utf-8",
        )
        prog_unmapped = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertFalse(prog_unmapped["clean"])
        self.assertEqual(prog_unmapped["unmapped_okrs"], ["OKR-1"])

        # Stub direct-story initiative (0 active stories) stays unpenalized; covering REQ-01 passes cleanly.
        (tk(direct_init) / "tickets.toml").write_text("", encoding="utf-8")
        prog_stub = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertEqual(prog_stub["unmapped_okrs"], [])

        (tk(direct_init) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Direct"\ncovers = ["REQ-01", "REQ-02"]\n',
            encoding="utf-8",
        )
        prog_mapped = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertTrue(prog_mapped["clean"])

        # 5. Legacy sibling initiative inherits logical parent's governing invariants.
        par_init = self.make_container(
            self.root / "out" / "initiative-logical-parent",
            "initiative",
            "# Logical Parent\n\n## Invariants\n\n- **RULE-1:** Enforce tenant check.\n\n## Capabilities\n\n- CAP-1: Core.\n",
        )
        sib_init = self.make_container(
            self.root / "out" / "initiative-logical-sibling",
            "initiative",
            "# Sibling\n\n## Requirements\n\n- REQ-01: Child uses parent invariant.\n",
            covers="[CAP-1]",
        )
        (tk(sib_init) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Sib"\ncovers = ["REQ-01"]\ninvariants = ["RULE-1"]\n',
            encoding="utf-8",
        )
        (tk(par_init) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-logical-sibling"\ncovers = ["CAP-1"]\n',
            encoding="utf-8",
        )
        sib_tr = self.ok(run("--project-root", str(self.root), "trace", str(par_init)))
        self.assertTrue(sib_tr["clean"])
        self.assertEqual(sib_tr["initiatives"][0]["dangling_invariants"], [])

    def test_trace_accepts_requirement_text_after_spaces_and_localized_punctuation(self):
        epic = self.make_container(
            self.root / "out" / "epic-export",
            "epic",
            "# Export\n\n## Requirements\n\n"
            "- REQ-01 Le serveur exporte les factures.\n"
            "- **REQ-02** O relatório inclui o total.\n"
            "- **REQ-03**：明細を表示する。\n"
            "4. `E01-REQ-04.1`\u3000合計を表示する。\n"
            "- E01-REQ-05（OKR-1）明細を保存する。\n"
            "- TLS-1.3 protects the connection.\n"
            "- SHA-256 identifies the export.\n"
            "- REQ-09. Le service enregistre la date.\n"
            "- **E01-REQ-10.2**. O serviço envia o recibo.\n"
            "- REQ-11.txt is a filename.\n"
            "- REQ-06suffix is not an ID.\n"
            "  - REQ-07 is a nested reference.\n"
            "```\n- REQ-08 is an example.\n```\n",
        )
        tr = self.ok(run("--project-root", str(self.root), "trace", str(epic)))
        self.assertEqual(
            tr["declared_ids"], ["REQ-01", "REQ-02", "REQ-03", "E01-REQ-04.1", "E01-REQ-05", "REQ-09", "E01-REQ-10.2"]
        )

    def test_trace_skips_wrapped_id_tokens_fenced_headings_and_frontmatter_only_mark_plans(self):
        ep_wrap = self.make_container(
            self.root / "out" / "epic-wrap-mark",
            "epic",
            "# Wrap Mark\n\n"
            "## Invariants\n\n"
            "- **INV-1 — Hash salt:** Vault shall hash tokens. See INV-99 for a proposed rule.\n\n"
            "## Requirements\n\n"
            "- **E01-REQ-01 — Hash:** WHEN a token is saved, vault shall hash with\n"
            "  SHA-256 and a per-tenant salt.\n"
            "  - AES-256: CBC mode note under item.\n"
            "- TLS-1.3 requires forward secrecy in prose without a separator.\n"
            "```markdown\n## Notes\n\n- Parked: E01-REQ-02 inside fence.\n```\n\n"
            "- **E01-REQ-02 — Audit:** WHEN audited, service shall log event.\n",
        )
        (tk(ep_wrap) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Hash tokens"\n'
            'covers = ["E01-REQ-01", "E01-REQ-02"]\ninvariants = ["INV-1"]\n',
            encoding="utf-8",
        )
        (tk(ep_wrap) / "story-hash-tokens.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Hash tokens"\nparent: epic-wrap-mark\n'
            "covers: [E01-REQ-01, E01-REQ-02]\ninvariants: [INV-1]\nrefined: true\n---\n# Hash tokens\n",
            encoding="utf-8",
        )

        # Marking blocked creates a frontmatter-only plan; trace must stay clean.
        self.ok(
            run(
                "--project-root",
                str(self.root),
                "mark",
                str(ep_wrap),
                "1",
                "draft",
                "--blocked",
                "waiting on security review",
            )
        )
        tr = self.ok(run("--project-root", str(self.root), "trace", str(ep_wrap)))
        self.assertEqual(tr["declared_ids"], ["E01-REQ-01", "E01-REQ-02"])
        self.assertEqual(tr["declared_invariants"], ["INV-1"])
        self.assertEqual(tr["uncovered_ids"], [])
        self.assertEqual(tr["plan_coverage"], [])
        self.assertTrue(tr["clean"])

        # Prose reference INV-99 is not declared, so claiming it still fails dangling_invariants.
        (tk(ep_wrap) / "story-hash-tokens.md").write_text(
            '---\nid: 1\ntype: story\ntitle: "Hash tokens"\nparent: epic-wrap-mark\n'
            "covers: [E01-REQ-01, E01-REQ-02]\ninvariants: [INV-1, INV-99]\nrefined: true\n---\n# Hash tokens\n",
            encoding="utf-8",
        )
        tr_dangling = self.ok(run("--project-root", str(self.root), "trace", str(ep_wrap)))
        self.assertEqual(tr_dangling["dangling_invariants"], [{"ref": "1", "missing": ["INV-99"]}])
        self.assertFalse(tr_dangling["clean"])

    def test_trace_excludes_parked_okrs_across_altitudes(self):
        prog = self.make_container(
            self.root / "out" / "program-parked-okr",
            "program",
            "# Program Parked OKR\n\n"
            "## OKRs\n\n"
            "- OKR-1: Active launch metric\n"
            "- OKR-2: Deferred 12-month retention metric\n\n"
            "## Capabilities\n\n"
            "- INIT-01: Core sync\n\n"
            "## Notes\n\n"
            "- Parked: OKR-2 deferred to phase 2.\n",
        )
        init = self.make_container(
            prog / "tickets" / "initiative-core-sync",
            "initiative",
            "# Core Sync\n\n"
            "## OKRs\n\n"
            "- OKR-1: Active launch metric\n"
            "- OKR-3: Deferred enterprise SLA metric\n\n"
            "## Capabilities\n\n"
            "- CAP-1: Sync engine\n\n"
            "## Notes\n\n"
            "- Parked: OKR-3 deferred to later release.\n",
            parent="program-parked-okr",
            covers="[INIT-01]",
        )
        ep = self.make_container(
            init / "tickets" / "epic-sync-engine",
            "epic",
            "# Sync Engine\n\n"
            "## OKRs\n\n"
            "- OKR-1: Active launch metric\n"
            "- OKR-4: Deferred cold-start benchmark\n\n"
            "## Requirements\n\n"
            "- E01-REQ-01 (OKR-1): WHEN sync finishes, telemetry shall emit `sync_ms`.\n\n"
            "## Notes\n\n"
            "- Parked: OKR-4 deferred pending load lab.\n",
            parent="initiative-core-sync",
            covers="[CAP-1]",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Emit sync telemetry"\n'
            'covers = ["E01-REQ-01"]\nokrs = ["OKR-1"]\n',
            encoding="utf-8",
        )
        (tk(init) / "tickets.toml").write_text(
            '[[epic]]\nid = 1\nslug = "epic-sync-engine"\ncovers = ["CAP-1"]\nokrs = ["OKR-1"]\n',
            encoding="utf-8",
        )
        (tk(prog) / "tickets.toml").write_text(
            '[[initiative]]\nid = 1\nslug = "initiative-core-sync"\ncovers = ["INIT-01"]\nokrs = ["OKR-1"]\n',
            encoding="utf-8",
        )

        tr = self.ok(run("--project-root", str(self.root), "trace", str(prog)))
        self.assertEqual(tr["unmapped_okrs"], [])
        self.assertEqual(tr["initiatives"][0]["unmapped_okrs"], [])
        self.assertEqual(tr["initiatives"][0]["epics"][0]["unmapped_okrs"], [])
        self.assertTrue(tr["clean"])

    def test_find_exposes_okrs_invariants_context_without_changing_status_keys(self):
        ctx_file = self.root / "docs" / "contract.yaml"
        ctx_file.parent.mkdir(parents=True, exist_ok=True)
        ctx_file.write_text("openapi: 3.1.0\n", encoding="utf-8")
        story_ctx = self.root / "docs" / "design.md"
        story_ctx.write_text("# Design\n", encoding="utf-8")

        ep = self.make_container(
            self.root / "out" / "epic-find-meta",
            "epic",
            "# Find Meta\n\n"
            "## OKRs\n\n| OKR-1 | Latency | 200ms | 100ms | 50ms | 20ms | metric | S1 |\n\n"
            "## Invariants\n\n- INV-1: Service shall reject expired tokens.\n\n"
            "## Requirements\n\n"
            "- REQ-01 (OKR-1): WHEN called, service shall respond under 100ms.\n"
            "- REQ-02: Service shall log errors.\n"
            "- R3: Legacy behavior stays intact.\n",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Unpulled EARS"\n'
            'description = "Fast endpoint"\nverify = "pytest"\n'
            'covers = ["REQ-01"]\nokrs = ["OKR-1"]\ninvariants = ["INV-1"]\n'
            'context = ["docs/contract.yaml"]\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Pulled override"\n'
            'covers = ["REQ-02"]\nokrs = []\ninvariants = []\n'
            'context = ["docs/contract.yaml"]\n\n'
            '[[entry]]\nid = 3\ntype = "story"\ntitle = "Legacy entry"\n'
            'covers = ["R3"]\n',
            encoding="utf-8",
        )
        (tk(ep) / "story-pulled-override.md").write_text(
            '---\nid: 2\ntype: story\ntitle: "Pulled override"\nparent: epic-find-meta\n'
            "covers: [REQ-02]\nokrs: [OKR-1]\ninvariants: [INV-1]\n"
            "context: [docs/contract.yaml, docs/design.md]\nrefined: true\n---\n# Pulled override\n",
            encoding="utf-8",
        )

        # Unpulled entry surfaces okrs, invariants, and context from tickets.toml.
        f1 = self.ok(run("--project-root", str(self.root), "find", str(ep), "1"))
        self.assertEqual(f1["okrs"], ["OKR-1"])
        self.assertEqual(f1["invariants"], ["INV-1"])
        self.assertEqual(f1["context"], ["docs/contract.yaml"])

        # Pulled story overrides okrs, invariants, and context from frontmatter.
        f2 = self.ok(run("--project-root", str(self.root), "find", str(ep), "2"))
        self.assertEqual(f2["okrs"], ["OKR-1"])
        self.assertEqual(f2["invariants"], ["INV-1"])
        self.assertEqual(f2["context"], ["docs/contract.yaml", "docs/design.md"])

        # Legacy entry defaults cleanly to empty lists; status/next rows keep original keys.
        f3 = self.ok(run("--project-root", str(self.root), "find", str(ep), "3"))
        self.assertEqual(f3["okrs"], [])
        self.assertEqual(f3["invariants"], [])
        self.assertEqual(f3["context"], [])

        st = self.ok(run("--project-root", str(self.root), "status", str(ep)))
        for row in st["tickets"]:
            self.assertNotIn("okrs", row)
            self.assertNotIn("invariants", row)
            self.assertNotIn("context", row)

        nxt = self.ok(run("--project-root", str(self.root), "next", str(ep)))
        for group in ("ready_to_refine", "ready_to_start", "in_progress", "blocked"):
            for row in nxt[group]:
                self.assertNotIn("okrs", row)
                self.assertNotIn("invariants", row)
                self.assertNotIn("context", row)

    def test_tickets_prefers_vendored_sibling_frontmatter_over_stale_workspace_copy(self):
        # Simulate an older workspace _bmad/scripts/frontmatter.py lacking typed= support.
        (self.root / "_bmad" / "scripts" / "frontmatter.py").write_text(
            "def split(text):\n    raise RuntimeError('stale split called')\n"
            "def load(block):\n    raise TypeError('typed not supported')\n",
            encoding="utf-8",
        )
        ep = self.make_container(
            self.root / "out" / "epic-stale-fm",
            "epic",
            "# Stale FM\n\n## Requirements\n\n- REQ-01: Service shall run.\n",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Run"\ncovers = ["REQ-01"]\n',
            encoding="utf-8",
        )
        tr = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr["clean"])

    def test_trace_validates_aligned_build_and_auto_plans(self):
        ctx_doc = self.root / "docs" / "spec.md"
        ctx_doc.parent.mkdir(parents=True, exist_ok=True)
        ctx_doc.write_text("# Spec\n", encoding="utf-8")

        ep = self.make_container(
            self.root / "out" / "epic-build-plans",
            "epic",
            "# Build Plans\n\n"
            "## OKRs\n\n| OKR-1 | Coverage | 0% | 90% | 95% | 100% | CI | S1, S2 |\n\n"
            "## Invariants\n\n- INV-1: Delivery skills shall never edit story files.\n\n"
            "## Requirements\n\n"
            "- REQ-01 (OKR-1): WHEN built, service shall emit metric.\n"
            "- REQ-02 (OKR-1): WHEN auto-built, service shall verify contract.\n",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Interactive build"\n'
            'covers = ["REQ-01"]\nokrs = ["OKR-1"]\ninvariants = ["INV-1"]\n'
            'context = ["docs/spec.md"]\n\n'
            '[[entry]]\nid = 2\ntype = "story"\ntitle = "Auto build"\n'
            'covers = ["REQ-02"]\nokrs = ["OKR-1"]\ninvariants = ["INV-1"]\n'
            'context = ["docs/spec.md"]\n',
            encoding="utf-8",
        )
        (tk(ep) / "story-interactive-build-plan.md").write_text(
            '---\ntitle: "Interactive build"\ntype: feature\nticket: 1\nstatus: in-review\n'
            "context: [docs/spec.md]\n---\n\n"
            '<frozen-after-approval reason="human-owned intent">\n'
            "## Intent\n\n**Traces:** REQ-01, INV-1, OKR-1\n\n"
            "## Boundaries & Constraints\n\n**Always:** INV-1\n\n"
            "## I/O & Edge-Case Matrix\n\n"
            "| ID | Scenario | Input | Output | Error |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| REQ-01 | Emit | ok | metric | none |\n"
            "</frozen-after-approval>\n",
            encoding="utf-8",
        )
        (tk(ep) / "story-auto-build-plan.md").write_text(
            '---\ntitle: "Auto build"\ntype: feature\nticket: 2\nstatus: built\n'
            "context: [docs/spec.md]\n---\n\n"
            "<intent-contract>\n"
            "## Intent\n\n**Traces:** REQ-02, INV-1, OKR-1\n"
            "</intent-contract>\n",
            encoding="utf-8",
        )

        tr = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr["clean"])
        self.assertEqual(len(tr["plan_coverage"]), 2)
        for item in tr["plan_coverage"]:
            self.assertEqual(item["missing_ids"], [])
            self.assertEqual(item["missing_context"], [])

        # Prefixed `{project-root}/` and `./` forms in plan context normalize cleanly.
        (tk(ep) / "story-auto-build-plan.md").write_text(
            '---\ntitle: "Auto build"\ntype: feature\nticket: 2\nstatus: built\n'
            'context: ["{project-root}/docs/spec.md"]\n---\n\n'
            "<intent-contract>\n## Intent\n\n**Traces:** REQ-02, INV-1, OKR-1\n</intent-contract>\n",
            encoding="utf-8",
        )
        tr_prefixed = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr_prefixed["clean"])

        # Dropping INV-1 and context from the auto plan flags missing_ids and missing_context.
        (tk(ep) / "story-auto-build-plan.md").write_text(
            '---\ntitle: "Auto build"\ntype: feature\nticket: 2\nstatus: built\n'
            "context: []\n---\n\n<intent-contract>\n## Intent\n\n**Traces:** REQ-02, OKR-1\n</intent-contract>\n",
            encoding="utf-8",
        )
        tr_bad = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertFalse(tr_bad["clean"])
        bad_row = next(x for x in tr_bad["plan_coverage"] if x["ref"] == "2")
        self.assertEqual(bad_row["missing_ids"], ["INV-1"])
        self.assertEqual(bad_row["missing_context"], ["docs/spec.md"])

        # A fresh plan uses the same result path as the receipt that will eventually replace it.
        plan = (tk(ep) / "story-auto-build-plan.md").rename(tk(ep) / "story-auto-build-result.md")
        plan.write_text("---\nticket: 2\nstatus: ready-for-dev\n---\n**Traces:** REQ-02, INV-1, OKR-1\n")
        pending = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertFalse(pending["clean"])
        row = next(x for x in pending["plan_coverage"] if x["ref"] == "2")
        self.assertEqual(row["missing_context"], ["docs/spec.md"])

    def test_result_metadata_alone_cannot_cover_a_requirement(self):
        (self.epic / "epic-cart.md").write_text(
            "---\ntype: epic\n---\n# Cart\n\n## Requirements\n\n- REQ-01: Show prices.\n"
        )
        self.add("story-price.md", ticket("", 1).replace("[R1]", "[REQ-01]"))
        self.add("story-price-result.md", "---\nticket: 1\nstatus: built\ncovers: [REQ-01]\n---\n# Verified\n")
        trace = self.ok(run("trace", str(self.epic)))
        self.assertEqual(trace["plan_coverage"][0]["missing_ids"], ["REQ-01"])
        self.assertFalse(trace["clean"])

    def test_trace_flags_a_completed_result_with_no_body(self):
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\n---\n## Requirements\n- R1: Show prices.\n")
        self.add("story-price.md", ticket("", 1))
        for suffix in ("plan", "result"):
            path = tk(self.epic) / f"story-price-{suffix}.md"
            for status in ("in-progress", "built", "done"):
                with self.subTest(status=status, suffix=suffix):
                    path.write_text(f"---\nticket: 1\nstatus: {status}\ncovers: [R1]\n---\n<!-- R1 -->\n")
                    trace = self.ok(run("trace", str(self.epic)))
                    if status == "in-progress":
                        self.assertTrue(trace["clean"], trace)
                        self.assertEqual(trace["plan_coverage"], [])
                    else:
                        self.assertFalse(trace["clean"], trace)
                        self.assertTrue(trace["plan_coverage"][0]["empty_result"])
                        self.assertEqual(trace["plan_coverage"][0]["missing_ids"], ["R1"])
            path.unlink()

    def test_done_tracker_state_cannot_exempt_a_fresh_checkpoint(self):
        self.write_store("linear")
        (self.epic / "epic-cart.md").write_text("---\ntype: epic\n---\n## Requirements\n- R1: Show prices.\n")
        (self.root / "pricing.md").write_text("Prices")
        leaf = ticket("", 1, tracker_id="OPS-8", tracker_status="done")
        self.add("story-price.md", leaf.replace("covers:", "context: [pricing.md]\ncovers:"))
        self.add("story-price-result.md", "---\nticket: 1\nstatus: ready-for-dev\n---\n# Plan\n")
        trace = self.ok(run("trace", str(self.epic)))
        self.assertFalse(trace["clean"], trace)
        row = trace["plan_coverage"][0]
        self.assertNotIn("legacy_done", row)
        self.assertEqual((row["missing_ids"], row["missing_context"]), (["R1"], ["pricing.md"]))

    def test_localized_proof_in_a_legacy_plan_still_requires_trace_ids(self):
        ep = self.root / "out/epic-prova"
        ep.mkdir(parents=True)
        (ep / "epic-prova.md").write_text(
            "---\ntype: epic\nrefined: true\n---\n## Invariants\n- INV-1: Verificar.\n"
            "## OKRs\n- OKR-1: Medir.\n## Requirements\n- REQ-01 (OKR-1): Emitir recibo.\n",
            encoding="utf-8",
        )
        (self.root / "prova.md").write_text("Prova", encoding="utf-8")
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Recibo"\ncovers = ["REQ-01"]\n'
            'invariants = ["INV-1"]\nokrs = ["OKR-1"]\ncontext = ["prova.md"]\n',
            encoding="utf-8",
        )
        plan = tk(ep) / "story-recibo-plan.md"
        for heading, ids, expected in (
            ("Verification & AC Proof", "REQ-01, INV-1, OKR-1", True),
            ("Verification & AC Proof", "REQ-01, OKR-1", False),
            ("Frozen Contract", "REQ-01, INV-1, OKR-1", False),
        ):
            plan.write_text(
                f"---\ntitle: Recibo\nticket: 1\nstatus: built\n---\n## {heading}\n| {ids} | teste | passou |\n",
                encoding="utf-8",
            )
            result = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
            self.assertEqual(result["clean"], expected, result)

    def test_result_receipt_baseline_flag_trace_and_legacy_plan_compat(self):
        ep = self.root / "out" / "epic-result"
        ep.mkdir(parents=True)
        (self.root / "docs").mkdir(exist_ok=True)
        (self.root / "docs" / "spec.md").write_text("# Spec\n", encoding="utf-8")
        (ep / "epic-result.md").write_text(
            '---\ntype: epic\ntitle: "Result"\nrefined: true\n---\n\n'
            "## Invariants\n\n- INV-1: Always verify.\n\n"
            "## Requirements\n\n- REQ-01 (OKR-1): Emit receipt.\n",
            encoding="utf-8",
        )
        (tk(ep) / "tickets.toml").write_text(
            '[[entry]]\nid = 1\ntype = "story"\ntitle = "Emit receipt"\n'
            'covers = ["REQ-01"]\ninvariants = ["INV-1"]\nokrs = ["OKR-1"]\ncontext = ["docs/spec.md"]\n',
            encoding="utf-8",
        )
        # mark --baseline creates <stem>-result.md with baseline_revision and preserves it on subsequent mark.
        first = self.ok(
            run("--project-root", str(self.root), "mark", str(ep), "1", "in-progress", "--baseline", "abc1234")
        )
        result_path = Path(first["plan"])
        self.assertEqual(result_path.name, "story-emit-receipt-result.md")
        self.assertEqual(first["baseline_revision"], "abc1234")
        second = self.ok(run("--project-root", str(self.root), "mark", str(ep), "1", "built", "--baseline", "def9999"))
        self.assertEqual(second["baseline_revision"], "abc1234")

        # Slim *-result.md with AC proof body passes trace without duplicating context: frontmatter.
        result_path.write_text(
            result_path.read_text(encoding="utf-8")
            + "\n## Verification & AC Proof\n\n| REQ-01, INV-1, OKR-1 | src/a.py:1 | pytest | pass |\n",
            encoding="utf-8",
        )
        tr_ok = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr_ok["clean"])
        self.assertEqual(tr_ok["plan_coverage"][0]["missing_context"], [])
        self.assertEqual(tr_ok["plan_coverage"][0]["missing_ids"], [])

        # Missing traced ID in *-result.md body fails trace both while built AND after marked done (not legacy_done).
        for status in ("built", "done"):
            result_path.write_text(
                f'---\ntitle: "Emit receipt"\nticket: 1\nstatus: {status}\nbaseline_revision: "abc1234"\n---\n\n'
                "## Verification & AC Proof\n\n| REQ-01 | src/a.py:1 | pytest | pass |\n",
                encoding="utf-8",
            )
            tr_missing = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
            self.assertFalse(tr_missing["clean"], f"expected clean=False for status={status}")
            self.assertNotIn("legacy_done", tr_missing["plan_coverage"][0])
            self.assertEqual(tr_missing["plan_coverage"][0]["missing_ids"], ["INV-1", "OKR-1"])
            self.assertEqual(tr_missing["plan_coverage"][0]["missing_context"], [])

        # Clean done *-result.md passes trace without legacy_done.
        result_path.write_text(
            '---\ntitle: "Emit receipt"\nticket: 1\nstatus: done\nbaseline_revision: "abc1234"\n---\n\n'
            "## Verification & AC Proof\n\n| REQ-01, INV-1, OKR-1 | src/a.py:1 | pytest | pass |\n",
            encoding="utf-8",
        )
        tr_done = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        self.assertTrue(tr_done["clean"])
        self.assertNotIn("legacy_done", tr_done["plan_coverage"][0])

        # Resumed compact receipt saved at a legacy *-plan.md path passes without duplicating context: frontmatter
        # and still enforces missing_ids when done.
        legacy_resume = tk(ep) / "story-resume-plan.md"
        legacy_resume.write_text(
            '---\ntitle: "Resume"\nticket: 3\nstatus: done\nbaseline_revision: "abc1234"\n---\n\n'
            "## Verification & AC Proof\n\n| REQ-01, INV-1, OKR-1 | src/b.py:1 | pytest | pass |\n",
            encoding="utf-8",
        )
        (tk(ep) / "tickets.toml").write_text(
            (tk(ep) / "tickets.toml").read_text(encoding="utf-8")
            + '\n[[entry]]\nid = 3\ntype = "story"\ntitle = "Resume"\n'
            'covers = ["REQ-01"]\ninvariants = ["INV-1"]\nokrs = ["OKR-1"]\ncontext = ["docs/spec.md"]\n',
            encoding="utf-8",
        )
        tr_resumed = self.ok(run("--project-root", str(self.root), "trace", str(ep)))
        resumed_cov = next(item for item in tr_resumed["plan_coverage"] if item["plan"] == "story-resume-plan.md")
        self.assertTrue(tr_resumed["clean"])
        self.assertEqual(resumed_cov["missing_context"], [])
        self.assertNotIn("legacy_done", resumed_cov)

        # Legacy *-plan.md left by deleted entry still reserves the slug for a new entry.
        (tk(ep) / "story-login-plan.md").write_text(
            '---\ntitle: "Login"\nticket: 99\nstatus: done\n---\n', encoding="utf-8"
        )
        (tk(ep) / "tickets.toml").write_text(
            (tk(ep) / "tickets.toml").read_text(encoding="utf-8")
            + '\n[[entry]]\nid = 2\ntype = "story"\ntitle = "Login"\n',
            encoding="utf-8",
        )
        found = self.ok(run("--project-root", str(self.root), "find", str(ep), "2"))
        self.assertEqual(Path(found["plan"]).name, "story-login-2-result.md")


if __name__ == "__main__":
    unittest.main()
