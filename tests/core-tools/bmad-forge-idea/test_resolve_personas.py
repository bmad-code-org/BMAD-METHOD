#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Unit tests for resolve_personas.py — pool merge, alias, party resolution."""

import contextlib
import io
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-forge-idea/scripts"))
import resolve_personas as rp  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))
import roster  # noqa: E402


def build_pool(*args):
    pool, index, installed = roster.build_collective(*args)
    return pool, index, installed, [key for key in pool if key not in installed]


def resolved_parties(groups, pool, index):
    return rp.resolve_parties(groups, pool, index, roster.resolve_members)


AGENTS = {
    "bmad-agent-analyst": {"name": "Mary", "icon": "📊", "title": "Analyst"},
    "bmad-agent-pm": {"name": "John", "icon": "📋", "title": "PM"},
}


class TestBuildPool(unittest.TestCase):
    def test_installed_become_default_room_indexed_every_way(self):
        pool, idx, installed, custom = build_pool(AGENTS, [])
        self.assertEqual(installed, ["bmad-agent-analyst", "bmad-agent-pm"])
        self.assertEqual(custom, [])
        self.assertEqual(idx["analyst"], "bmad-agent-analyst")  # alias
        self.assertEqual(idx["mary"], "bmad-agent-analyst")  # name (ci)
        self.assertEqual(pool["bmad-agent-analyst"]["source"], "installed")

    def test_pure_custom_member_stays_out_of_default_room(self):
        pool, _, installed, custom = build_pool(
            AGENTS, [{"code": "morpheus", "name": "Morpheus", "persona": "riddles"}]
        )
        self.assertEqual(custom, ["morpheus"])
        self.assertNotIn("morpheus", installed)
        self.assertEqual(pool["morpheus"]["persona"], "riddles")

    def test_custom_override_lands_on_installed_slot_not_a_new_face(self):
        pool, _, installed, custom = build_pool(AGENTS, [{"code": "analyst", "name": "Mary-Custom", "persona": "p"}])
        self.assertNotIn("analyst", pool)
        self.assertEqual(custom, [])  # an override is not a new face
        self.assertEqual(pool["bmad-agent-analyst"]["source"], "custom")
        self.assertEqual(pool["bmad-agent-analyst"]["name"], "Mary-Custom")

    def test_member_without_code_skipped(self):
        pool, _, _, custom = build_pool(AGENTS, [{"name": "Nameless"}])
        self.assertEqual(custom, [])
        self.assertEqual(set(pool), {"bmad-agent-analyst", "bmad-agent-pm"})

    def test_custom_rename_does_not_hijack_another_agents_name(self):
        # Override the analyst slot, renaming it to "John" — the PM's name.
        # The PM's name lookup must survive (last-writer-wins would corrupt it).
        _, idx, _, _ = build_pool(AGENTS, [{"code": "analyst", "name": "John"}])
        self.assertEqual(idx["john"], "bmad-agent-pm")

    def test_brief_carries_model_and_capabilities(self):
        pool, _, _, _ = build_pool(AGENTS, [{"code": "neo", "name": "Neo", "model": "opus", "capabilities": ["x"]}])
        brief = rp._brief(pool["neo"])
        self.assertEqual(brief["model"], "opus")
        self.assertEqual(brief["capabilities"], ["x"])

    def test_non_list_party_members_is_safe(self):
        pool, _, installed, custom = build_pool(AGENTS, "not-a-list")
        self.assertEqual(custom, [])
        self.assertEqual(set(pool), {"bmad-agent-analyst", "bmad-agent-pm"})


class TestResolveParties(unittest.TestCase):
    def setUp(self):
        self.pool, self.idx, _, _ = build_pool(AGENTS, [{"code": "shark", "name": "Marcus", "title": "CFO"}])

    def test_resolves_members_by_alias_and_custom_code(self):
        parties = resolved_parties(
            [{"id": "tank", "name": "Tank", "scene": "hostile", "members": ["shark", "analyst"]}], self.pool, self.idx
        )
        self.assertEqual(len(parties), 1)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Marcus", "Mary"])
        self.assertEqual(parties[0]["scene"], "hostile")

    def test_unavailable_member_reported(self):
        parties = resolved_parties([{"id": "g", "members": ["analyst", "ghost"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary"])
        self.assertEqual(parties[0]["unresolved"], ["ghost"])

    def test_member_resolution_is_case_insensitive(self):
        # A TOML author naturally writes "Analyst"/"Shark"; the filter accepts
        # them via the lowercase index, so resolution must too (no KeyError).
        parties = resolved_parties([{"id": "g", "members": ["Analyst", "Shark"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary", "Marcus"])

    def test_non_string_member_does_not_crash(self):
        # Preserve invalid references for diagnostics without casting them.
        parties = resolved_parties([{"id": "g", "members": [123, ["x"], "analyst"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary"])
        self.assertEqual(parties[0]["unresolved"], [123, ["x"]])

    def test_open_cast_group_flagged(self):
        parties = resolved_parties([{"id": "rebels", "name": "Rebels", "scene": "the Ghost"}], self.pool, self.idx)
        self.assertTrue(parties[0]["open_cast"])
        self.assertEqual(parties[0]["members"], [])

    def test_group_without_id_skipped(self):
        self.assertEqual(resolved_parties([{"name": "no id"}], self.pool, self.idx), [])


class TestRosterInThePool(unittest.TestCase):
    def test_a_guest_joins_the_pool_but_not_the_default_room_and_a_roster_group_resolves(self):
        guests = {
            "skeptic": {"name": "The Skeptic", "persona": "Doubts everything."},
            "missing": {"name": "Removed specialist", "installed": False},
        }
        pool, index, installed, extra = build_pool(AGENTS, [], guests)
        self.assertEqual((installed, extra), (list(AGENTS), ["skeptic"]))
        self.assertEqual(pool["skeptic"]["source"], "roster")
        groups = [{"id": "team", "members": ["pm", "skeptic"]}]
        (party,) = resolved_parties(groups, pool, index)
        self.assertEqual([member["code"] for member in party["members"]], ["bmad-agent-pm", "skeptic"])


class TestMalformedMembers(unittest.TestCase):
    """A member whose code or name is not a string is left out with a warning; the rest load."""

    def _build(self, agents, members, guests=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            col, _, installed, _ = build_pool(agents, members, guests)
        return col, installed, err.getvalue()

    def test_custom_member_with_non_string_code_or_name_is_left_out(self):
        members = [
            {"code": 7, "name": "Seven"},
            {"code": 0, "name": "Zero"},
            {"code": "neo", "name": ["Neo"]},
            {"code": "trin", "name": "Trinity"},
        ]
        col, _, err = self._build(AGENTS, members)
        self.assertIn("trin", col)
        self.assertNotIn("neo", col)
        self.assertNotIn(7, col)
        self.assertIn("7", err)
        self.assertNotIn(0, col)
        self.assertIn("member 0 left out", err)
        self.assertIn("'neo'", err)

    def test_guest_with_non_string_name_is_left_out(self):
        col, _, err = self._build(AGENTS, [], {"pip": {"name": 3}, "kit": {"name": "Kit"}})
        self.assertNotIn("pip", col)
        self.assertIn("kit", col)
        self.assertIn("'pip'", err)

    def test_installed_agent_with_non_string_name_is_left_out(self):
        agents = {**AGENTS, "bmad-agent-odd": {"name": 42}}
        col, installed, err = self._build(agents, [])
        self.assertEqual(installed, ["bmad-agent-analyst", "bmad-agent-pm"])
        self.assertNotIn("bmad-agent-odd", col)
        self.assertIn("'bmad-agent-odd'", err)


if __name__ == "__main__":
    unittest.main()
