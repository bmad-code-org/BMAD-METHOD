#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Unit tests for resolve_personas.py — pool merge, alias, party resolution."""

import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-forge-idea/scripts"))
import resolve_personas as rp  # noqa: E402

AGENTS = {
    "bmad-agent-analyst": {"name": "Mary", "icon": "📊", "title": "Analyst"},
    "bmad-agent-pm": {"name": "John", "icon": "📋", "title": "PM"},
}


class TestAlias(unittest.TestCase):
    def test_strips_known_prefixes(self):
        self.assertEqual(rp._alias("bmad-agent-analyst"), "analyst")
        self.assertEqual(rp._alias("bmad-founder-agent-advisor"), "advisor")
        self.assertEqual(rp._alias("bmad-foo"), "foo")

    def test_passes_through_unprefixed(self):
        self.assertEqual(rp._alias("morpheus"), "morpheus")


class TestBuildPool(unittest.TestCase):
    def test_installed_become_default_room_indexed_every_way(self):
        pool, idx, installed, custom = rp.build_pool(AGENTS, [])
        self.assertEqual(installed, ["bmad-agent-analyst", "bmad-agent-pm"])
        self.assertEqual(custom, [])
        self.assertEqual(idx["analyst"], "bmad-agent-analyst")  # alias
        self.assertEqual(idx["mary"], "bmad-agent-analyst")  # name (ci)
        self.assertEqual(pool["bmad-agent-analyst"]["source"], "installed")

    def test_pure_custom_member_stays_out_of_default_room(self):
        pool, _, installed, custom = rp.build_pool(
            AGENTS, [{"code": "morpheus", "name": "Morpheus", "persona": "riddles"}]
        )
        self.assertEqual(custom, ["morpheus"])
        self.assertNotIn("morpheus", installed)
        self.assertEqual(pool["morpheus"]["persona"], "riddles")

    def test_custom_override_lands_on_installed_slot_not_a_new_face(self):
        pool, _, installed, custom = rp.build_pool(AGENTS, [{"code": "analyst", "name": "Mary-Custom", "persona": "p"}])
        self.assertNotIn("analyst", pool)
        self.assertEqual(custom, [])  # an override is not a new face
        self.assertEqual(pool["bmad-agent-analyst"]["source"], "custom")
        self.assertEqual(pool["bmad-agent-analyst"]["name"], "Mary-Custom")

    def test_member_without_code_skipped(self):
        pool, _, _, custom = rp.build_pool(AGENTS, [{"name": "Nameless"}])
        self.assertEqual(custom, [])
        self.assertEqual(set(pool), {"bmad-agent-analyst", "bmad-agent-pm"})

    def test_module_alias_override_lands_on_installed_slot_without_a_duplicate(self):
        agents = {"bmad-founder-agent-advisor": {"name": "Ada"}}
        pool, idx, installed, custom = rp.build_pool(agents, [{"code": "advisor", "name": "Custom Advisor"}])
        self.assertEqual(list(pool), ["bmad-founder-agent-advisor"])
        self.assertEqual(installed, list(agents))
        self.assertEqual(custom, [])
        self.assertEqual(idx["advisor"], "bmad-founder-agent-advisor")
        self.assertEqual(pool["bmad-founder-agent-advisor"]["name"], "Custom Advisor")
        self.assertEqual(pool["bmad-founder-agent-advisor"]["source"], "custom")

    def test_ambiguous_alias_resolves_to_neither_but_full_codes_work(self):
        agents = {"bmad-agent-dev": {"name": "Amelia"}, "bmad-cis-agent-dev": {"name": "Alex"}}
        pool, idx, _, _ = rp.build_pool(agents, [{"code": "bmad-agent-dev", "title": "Custom Dev"}])
        self.assertNotIn("dev", idx)
        for code in agents:
            self.assertEqual(idx[code], code)
        (party,) = rp.resolve_parties([{"id": "devs", "members": ["dev", *agents]}], pool, idx)
        self.assertEqual([member["code"] for member in party["members"]], list(agents))

    def test_ambiguous_alias_keeps_the_owners_matching_name(self):
        agents = {"bmad-agent-dev": {"name": "Dev"}, "bmad-cis-agent-dev": {"name": "Alex"}}
        pool, idx, _, _ = rp.build_pool(agents, [])
        (party,) = rp.resolve_parties([{"id": "devs", "members": ["Dev"]}], pool, idx)
        self.assertEqual([member["code"] for member in party["members"]], ["bmad-agent-dev"])

    def test_alias_does_not_overwrite_a_full_code_or_name(self):
        for agents in (
            {"dev": {"name": "Developer"}, "bmad-agent-dev": {"name": "Amelia"}},
            {"bmad-agent-pm": {"name": "Dev"}, "bmad-agent-dev": {"name": "Amelia"}},
        ):
            with self.subTest(agents=agents):
                _, idx, _, _ = rp.build_pool(agents, [])
                self.assertEqual(idx["dev"], next(iter(agents)))

    def test_custom_rename_does_not_hijack_another_agents_name(self):
        # Override the analyst slot, renaming it to "John" — the PM's name.
        # The PM's name lookup must survive (last-writer-wins would corrupt it).
        _, idx, _, _ = rp.build_pool(AGENTS, [{"code": "analyst", "name": "John"}])
        self.assertEqual(idx["john"], "bmad-agent-pm")

    def test_brief_carries_model_and_capabilities(self):
        pool, _, _, _ = rp.build_pool(AGENTS, [{"code": "neo", "name": "Neo", "model": "opus", "capabilities": ["x"]}])
        brief = rp._brief(pool["neo"])
        self.assertEqual(brief["model"], "opus")
        self.assertEqual(brief["capabilities"], ["x"])

    def test_non_list_party_members_is_safe(self):
        pool, _, installed, custom = rp.build_pool(AGENTS, "not-a-list")
        self.assertEqual(custom, [])
        self.assertEqual(set(pool), {"bmad-agent-analyst", "bmad-agent-pm"})


class TestResolveParties(unittest.TestCase):
    def setUp(self):
        self.pool, self.idx, _, _ = rp.build_pool(AGENTS, [{"code": "shark", "name": "Marcus", "title": "CFO"}])

    def test_resolves_members_by_alias_and_custom_code(self):
        parties = rp.resolve_parties(
            [{"id": "tank", "name": "Tank", "scene": "hostile", "members": ["shark", "analyst"]}], self.pool, self.idx
        )
        self.assertEqual(len(parties), 1)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Marcus", "Mary"])
        self.assertEqual(parties[0]["scene"], "hostile")

    def test_unknown_member_dropped_silently(self):
        parties = rp.resolve_parties([{"id": "g", "members": ["analyst", "ghost"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary"])

    def test_resolves_module_agents_by_short_alias(self):
        agents = {
            "bmad-founder-agent-advisor": {"name": "Ada"},
            "bmad-creative-agent-director": {"name": "Morgan"},
        }
        pool, idx, _, _ = rp.build_pool(agents, [])
        (party,) = rp.resolve_parties([{"id": "team", "members": ["advisor", "director"]}], pool, idx)
        self.assertEqual([member["code"] for member in party["members"]], list(agents))

    def test_member_resolution_is_case_insensitive(self):
        # A TOML author naturally writes "Analyst"/"Shark"; the filter accepts
        # them via the lowercase index, so resolution must too (no KeyError).
        parties = rp.resolve_parties([{"id": "g", "members": ["Analyst", "Shark"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary", "Marcus"])

    def test_non_string_member_does_not_crash(self):
        # Malformed members (int, list) must drop silently, never raise.
        parties = rp.resolve_parties([{"id": "g", "members": [123, ["x"], "analyst"]}], self.pool, self.idx)
        self.assertEqual([m["name"] for m in parties[0]["members"]], ["Mary"])

    def test_open_cast_group_flagged(self):
        parties = rp.resolve_parties([{"id": "rebels", "name": "Rebels", "scene": "the Ghost"}], self.pool, self.idx)
        self.assertTrue(parties[0]["open_cast"])
        self.assertEqual(parties[0]["members"], [])

    def test_group_without_id_skipped(self):
        self.assertEqual(rp.resolve_parties([{"name": "no id"}], self.pool, self.idx), [])


class TestOverrideMergeFallback(unittest.TestCase):
    """When party-mode isn't installed, user override TOMLs are read directly."""

    def test_arrays_append_scalars_override(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            custom = Path(d) / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "bmad-party-mode.toml").write_text(
                '[workflow]\ndefault_party = "a"\n[[workflow.party_members]]\ncode = "x"\nname = "X"\n'
            )
            (custom / "bmad-party-mode.user.toml").write_text(
                '[workflow]\ndefault_party = "b"\n[[workflow.party_members]]\ncode = "y"\nname = "Y"\n'
            )
            wf = rp.load_party_overrides(Path(d))
            self.assertEqual(wf["default_party"], "b")  # personal wins
            self.assertEqual([m["code"] for m in wf["party_members"]], ["x", "y"])  # appended

    def test_a_file_saved_with_a_byte_order_mark_is_read(self):
        with tempfile.TemporaryDirectory() as d:
            custom = Path(d) / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "bmad-party-mode.user.toml").write_bytes(b'\xef\xbb\xbf[workflow]\ndefault_party = "b"\n')

            self.assertEqual(rp.load_party_overrides(Path(d)), {"default_party": "b"})

    def test_invalid_utf8_override_file_returns_empty(self):
        with tempfile.TemporaryDirectory() as d:
            custom = Path(d) / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (custom / "bmad-party-mode.user.toml").write_bytes(b"\xff\xfe[workflow]\n")

            self.assertEqual(rp.load_party_overrides(Path(d)), {})


class TestResolverInvocation(unittest.TestCase):
    """The wrapper knows the project root, so it must not let the resolver
    infer one from the working directory (#2796)."""

    def _captured_command(self, tmp):
        captured = []
        original = rp._run_json
        rp._run_json = lambda cmd: captured.append(cmd) or {"workflow": {}}
        try:
            rp.load_party_workflow(Path(tmp) / "project", Path(tmp) / "skill")
        finally:
            rp._run_json = original
        return captured[0]

    def test_passes_project_root_to_the_customization_resolver(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = self._captured_command(tmp)
            self.assertIn("--project-root", cmd)
            self.assertEqual(cmd[cmd.index("--project-root") + 1], str(Path(tmp) / "project"))


class TestLoadRoster(unittest.TestCase):
    def _load(self, replies):
        calls = []
        original = rp._run_json

        def fake(cmd):
            calls.append(Path(cmd[1]).name)
            return replies.get(Path(cmd[1]).name)

        rp._run_json = fake
        try:
            return rp.load_roster(Path("/project"), Path("/skills/bmad-forge-idea")), calls
        finally:
            rp._run_json = original

    def test_reads_agents_guests_and_groups_from_the_roster(self):
        roster = {
            "agents": {"bmad-agent-pm": {"name": "John"}},
            "members": {
                "bmad-agent-pm": {"name": "John", "skill": "bmad-agent-pm", "installed": True},
                "skeptic": {"name": "The Skeptic", "persona": "Doubts everything."},
            },
            "groups": [{"id": "product-team", "members": ["bmad-agent-pm", "skeptic"]}],
        }
        (agents, guests, groups, resolved), calls = self._load({"roster.py": roster})
        self.assertEqual((sorted(agents), sorted(guests), resolved), (["bmad-agent-pm"], ["skeptic"], True))
        self.assertEqual(groups[0]["id"], "product-team")
        self.assertEqual(calls, ["roster.py"])

    def test_falls_back_to_the_config_agents_when_the_roster_script_is_absent(self):
        (agents, guests, groups, resolved), calls = self._load({"resolve_config.py": {"agents": AGENTS}})
        self.assertEqual((sorted(agents), guests, groups, resolved), (sorted(AGENTS), {}, [], True))
        self.assertEqual(calls, ["roster.py", "resolve_config.py"])

    def test_nothing_resolves_when_both_scripts_fail(self):
        (agents, _, _, resolved), _ = self._load({})
        self.assertEqual((agents, resolved), ({}, False))


class TestRosterInThePool(unittest.TestCase):
    def test_a_guest_joins_the_pool_but_not_the_default_room_and_a_roster_group_resolves(self):
        guests = {"skeptic": {"name": "The Skeptic", "persona": "Doubts everything."}}
        pool, index, installed, extra = rp.build_pool(AGENTS, [], guests)
        self.assertEqual((installed, extra), (list(AGENTS), ["skeptic"]))
        self.assertEqual(pool["skeptic"]["source"], "roster")
        groups = rp.merge_groups([{"id": "team", "members": ["pm", "skeptic"]}], [])
        (party,) = rp.resolve_parties(groups, pool, index)
        self.assertEqual([member["code"] for member in party["members"]], ["bmad-agent-pm", "skeptic"])

    def test_a_custom_group_replaces_a_roster_group_with_its_id(self):
        merged = rp.merge_groups([{"id": "team", "name": "Shipped"}], [{"id": "team", "name": "Mine"}, {"id": "x"}])
        self.assertEqual([(group["id"], group.get("name")) for group in merged], [("team", "Mine"), ("x", None)])


class TestMalformedMembers(unittest.TestCase):
    """A member whose code or name is not a string is left out with a warning; the rest load."""

    def _build(self, agents, members, guests=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            col, _, installed, _ = rp.build_pool(agents, members, guests)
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
        self.assertIn("persona 0 left out", err)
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


class TestRejectedOverride(unittest.TestCase):
    def test_a_rejected_override_warns_with_the_resolver_message_and_uses_the_shipped_party(self):
        with tempfile.TemporaryDirectory() as tmp:
            project, skill = Path(tmp) / "project", Path(tmp) / "skill"
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "resolve_customization.py").write_text(
                "import sys\nsys.stderr.write('party_members[0].code must be a string')\nsys.exit(1)\n"
            )
            skill.mkdir()
            (skill / "customize.toml").write_text('[workflow]\ndefault_party = "shipped"\n')
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                wf = rp.load_party_workflow(project, skill)
        self.assertEqual(wf, {"default_party": "shipped"})
        self.assertIn("not applied", err.getvalue())
        self.assertIn("party_members[0].code must be a string", err.getvalue())


if __name__ == "__main__":
    unittest.main()
