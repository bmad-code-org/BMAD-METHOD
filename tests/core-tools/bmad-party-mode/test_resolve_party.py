#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Unit tests for resolve_party.py — merge, alias, override, group resolution."""

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad-party-mode/scripts"))
import resolve_party as rp  # noqa: E402

AGENTS = {
    "bmad-agent-analyst": {"name": "Mary", "icon": "📊", "title": "Analyst"},
    "bmad-agent-pm": {"name": "John", "icon": "📋", "title": "PM"},
}


class TestAlias(unittest.TestCase):
    def test_strips_known_prefixes(self):
        self.assertEqual(rp._alias("bmad-agent-analyst"), "analyst")
        self.assertEqual(rp._alias("bmad-foo"), "foo")

    def test_passes_through_unprefixed(self):
        self.assertEqual(rp._alias("morpheus"), "morpheus")

    def test_strips_a_module_prefix_before_agent(self):
        self.assertEqual(rp._alias("bmad-cis-agent-storyteller"), "storyteller")


class TestBuildCollective(unittest.TestCase):
    def test_installed_agents_indexed_by_code_alias_and_name(self):
        col, idx, _ = rp.build_collective(AGENTS, [])
        self.assertEqual(set(col), {"bmad-agent-analyst", "bmad-agent-pm"})
        self.assertEqual(idx["analyst"], "bmad-agent-analyst")  # alias
        self.assertEqual(idx["mary"], "bmad-agent-analyst")  # name (ci)
        self.assertEqual(idx["bmad-agent-pm"], "bmad-agent-pm")  # full code
        self.assertEqual(col["bmad-agent-analyst"]["source"], "installed")

    def test_custom_member_appends(self):
        col, _, _ = rp.build_collective(AGENTS, [{"code": "morpheus", "name": "Morpheus", "persona": "riddles"}])
        self.assertIn("morpheus", col)
        self.assertEqual(col["morpheus"]["source"], "custom")
        self.assertEqual(col["morpheus"]["persona"], "riddles")

    def test_custom_overrides_installed_by_alias(self):
        col, _, _ = rp.build_collective(AGENTS, [{"code": "analyst", "name": "Mary-Custom", "persona": "p"}])
        # Override lands on the canonical installed code, not a new "analyst" entry.
        self.assertNotIn("analyst", col)
        self.assertEqual(col["bmad-agent-analyst"]["source"], "custom")
        self.assertEqual(col["bmad-agent-analyst"]["name"], "Mary-Custom")

    def test_member_without_code_skipped(self):
        col, _, _ = rp.build_collective(AGENTS, [{"name": "Nameless"}])
        self.assertEqual(set(col), {"bmad-agent-analyst", "bmad-agent-pm"})


class TestResolveMembers(unittest.TestCase):
    def setUp(self):
        self.col, self.idx, _ = rp.build_collective(AGENTS, [{"code": "morpheus", "name": "Morpheus"}])

    def test_resolves_in_listed_order_and_flags_unknowns(self):
        resolved, unresolved = rp.resolve_members(["morpheus", "analyst", "ghost"], self.col, self.idx)
        self.assertEqual([m["code"] for m in resolved], ["morpheus", "bmad-agent-analyst"])
        self.assertEqual(unresolved, ["ghost"])

    def test_empty(self):
        self.assertEqual(rp.resolve_members([], self.col, self.idx), ([], []))


class TestGroups(unittest.TestCase):
    GROUPS = [
        {"id": "wr", "name": "Writers", "members": ["analyst", "morpheus"]},
        {"id": "bad"},  # no name -> falls back to id; no members -> count 0
        {"name": "no-id"},  # dropped from menu
    ]

    def test_menu_is_names_only_with_counts_and_open_cast_flag(self):
        menu = rp.group_menu(self.GROUPS)
        self.assertEqual(
            menu,
            [
                {"id": "wr", "name": "Writers", "member_count": 2},
                {"id": "bad", "name": "bad", "member_count": 0, "open_cast": True},
            ],
        )

    def test_find_group(self):
        self.assertEqual(rp.find_group(self.GROUPS, "wr")["name"], "Writers")
        self.assertIsNone(rp.find_group(self.GROUPS, "missing"))


class TestGroupDetail(unittest.TestCase):
    def setUp(self):
        self.col, self.idx, _ = rp.build_collective(AGENTS, [{"code": "morpheus", "name": "Morpheus"}])

    def test_scene_passes_through_when_present(self):
        g = {
            "id": "tos-10-forward",
            "name": "Ten Forward",
            "members": ["morpheus"],
            "scene": "Late evening, a few rounds in.",
        }
        d = rp.group_detail(g, self.col, self.idx)
        self.assertEqual(d["scene"], "Late evening, a few rounds in.")
        self.assertEqual([m["code"] for m in d["members"]], ["morpheus"])

    def test_scene_omitted_when_absent_or_empty(self):
        for g in ({"id": "g", "members": ["morpheus"]}, {"id": "g", "members": ["morpheus"], "scene": ""}):
            self.assertNotIn("scene", rp.group_detail(g, self.col, self.idx))

    def test_anchored_group_is_not_open_cast(self):
        g = {"id": "g", "members": ["morpheus"]}
        self.assertNotIn("open_cast", rp.group_detail(g, self.col, self.idx))

    def test_open_cast_group_flagged_with_empty_members(self):
        g = {
            "id": "rebels",
            "name": "Star Wars Rebels",
            "scene": "Figures from the Rebels universe drop in as the topic calls for them.",
        }
        d = rp.group_detail(g, self.col, self.idx)
        self.assertTrue(d["open_cast"])
        self.assertEqual(d["members"], [])
        self.assertEqual(d["scene"][:7], "Figures")

    def test_memory_enabled_follows_group_flag_and_defaults_off(self):
        on = rp.group_detail({"id": "g", "members": ["morpheus"], "memory": True}, self.col, self.idx)
        self.assertTrue(on["memory_enabled"])
        off = rp.group_detail({"id": "g", "members": ["morpheus"], "memory": False}, self.col, self.idx)
        self.assertFalse(off["memory_enabled"])
        absent = rp.group_detail({"id": "g", "members": ["morpheus"]}, self.col, self.idx)
        self.assertFalse(absent["memory_enabled"])  # opt-in per named group


class TestInstalledCodesIsDefaultRoom(unittest.TestCase):
    """The default room is installed agents only; pure customs stay in the pool."""

    def test_pure_custom_excluded_override_kept_in_default_room(self):
        col, _, installed = rp.build_collective(
            AGENTS,
            [
                {"code": "morpheus", "name": "Morpheus"},  # pure custom
                {"code": "analyst", "name": "Mary-Custom", "persona": "p"},  # override
                {"code": "sec-hawk", "name": "Vex"},  # shipped crew member
            ],
        )
        # Pure customs are in the pool...
        self.assertIn("morpheus", col)
        self.assertIn("sec-hawk", col)
        # ...but NOT in the default room.
        self.assertEqual(installed, ["bmad-agent-analyst", "bmad-agent-pm"])
        default_room = [col[c]["code"] for c in installed]
        self.assertEqual(default_room, ["bmad-agent-analyst", "bmad-agent-pm"])
        # An override keeps its installed slot (and its custom content).
        self.assertEqual(col["bmad-agent-analyst"]["name"], "Mary-Custom")


class TestRoster(unittest.TestCase):
    GUESTS = {
        "pip": {"name": "Pip", "persona": "Asks why."},
        "bmad-agent-dev": {"name": "Amelia", "persona": "Exact.", "skill": "bmad-agent-dev", "installed": False},
    }

    def test_guests_join_the_pool_and_never_the_default_room(self):
        col, idx, installed = rp.build_collective(AGENTS, [], self.GUESTS)
        self.assertEqual(installed, ["bmad-agent-analyst", "bmad-agent-pm"])
        self.assertEqual(col["pip"]["source"], "roster")
        self.assertNotIn("amelia", idx)
        self.assertNotIn("bmad-agent-dev", col)

    def test_a_group_seats_the_guest_and_reports_the_missing_agent(self):
        col, idx, _ = rp.build_collective(AGENTS, [], self.GUESTS)
        detail = rp.group_detail({"id": "room", "members": ["analyst", "pip", "dev"]}, col, idx)
        self.assertEqual([m["name"] for m in detail["members"]], ["Mary", "Pip"])
        self.assertEqual(detail["unresolved"], ["dev"])

    def test_failed_discovery_does_not_promote_configured_profiles_to_agents(self):
        with mock.patch.object(rp, "_run_json", side_effect=[None, {"agents": AGENTS}]) as run:
            self.assertEqual(rp.load_roster(Path("project"), Path("skill")), ({}, {}, [], False, []))
        run.assert_called_once()

    def test_a_short_alias_two_codes_claim_resolves_to_neither(self):
        agents = {"bmad-agent-dev": {"name": "Amelia"}, "bmad-cis-agent-dev": {"name": "Devi"}}
        col, idx, _ = rp.build_collective(agents, [])
        members, unresolved = rp.resolve_members(["dev", "bmad-cis-agent-dev", "amelia"], col, idx)
        self.assertEqual([m["name"] for m in members], ["Devi", "Amelia"])
        self.assertEqual(unresolved, ["dev"])

    def test_what_the_roster_could_not_use_is_passed_on(self):
        absent = "module record bmod-demo is not installed; it is named by demo-one; install it with `npx skills add acme/tools --skill bmod-demo`"
        report = {
            "agents": {},
            "problems": [
                {"kind": "member", "problem": "demo: member 'x' is already defined by other"},
                {
                    "kind": "module",
                    "bmod": "bmod-demo",
                    "install": "npx skills add acme/tools --skill bmod-demo",
                    "problem": absent,
                },
            ],
        }
        original = rp._run_json
        rp._run_json = lambda cmd: report
        try:
            problems = rp.load_roster(Path("project"), Path("skill"))[4]
        finally:
            rp._run_json = original
        self.assertEqual(problems, ["demo: member 'x' is already defined by other", absent])

    def test_a_custom_group_replaces_a_roster_group_with_its_id(self):
        groups = rp.merge_groups(
            [{"id": "room", "name": "Shipped"}, {"id": "other", "name": "Other"}], [{"id": "room", "name": "Mine"}]
        )
        self.assertEqual([(g["id"], g["name"]) for g in groups], [("room", "Mine"), ("other", "Other")])

    def test_an_install_from_before_rosters_keeps_its_description_as_the_persona(self):
        col, _, _ = rp.build_collective({"bmad-agent-pm": {"name": "John", "description": "Asks why."}}, [])
        self.assertEqual(col["bmad-agent-pm"]["persona"], "Asks why.")


class TestResolverInvocation(unittest.TestCase):
    """The wrapper knows the project root, so it must not let the resolver
    infer one from the working directory (#2796)."""

    def _captured_command(self, tmp):
        captured = []
        original = rp._run_json
        rp._run_json = lambda cmd: captured.append(cmd) or {"workflow": {}}
        try:
            rp.load_workflow(Path(tmp) / "project", Path(tmp) / "skill")
        finally:
            rp._run_json = original
        return captured[0]

    def test_passes_project_root_to_the_customization_resolver(self):
        with tempfile.TemporaryDirectory() as tmp:
            cmd = self._captured_command(tmp)
            self.assertIn("--project-root", cmd)
            self.assertEqual(cmd[cmd.index("--project-root") + 1], str(Path(tmp) / "project"))


class TestArguments(unittest.TestCase):
    def test_group_is_an_alias_of_party(self):
        for flag in ("--party", "--group"):
            args = rp.build_parser().parse_args(["--project-root", "p", "--skill", "s", flag, "writers-room"])
            self.assertEqual(args.party, "writers-room")

    def test_check_codes_parses_multiple_codes(self):
        args = rp.build_parser().parse_args(["--project-root", "p", "--skill", "s", "--check-codes", "analyst", "foo"])
        self.assertEqual(args.check_codes, ["analyst", "foo"])

    def test_check_codes_is_mutually_exclusive_with_party_and_list_groups(self):
        for flag in (["--list-groups"], ["--party", "g"]):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    rp.build_parser().parse_args(["--project-root", "p", "--skill", "s", "--check-codes", "foo", *flag])
            self.assertEqual(caught.exception.code, 2)


class TestCheckCodes(unittest.TestCase):
    def test_detects_alias_name_guest_custom_and_ignores_ambiguous_alias(self):
        agents = {
            **AGENTS,
            "bmad-agent-dev": {"name": "Amelia", "icon": "💻", "title": "Dev", "module": "bmm"},
            "foo-agent-dev": {"name": "Devon", "icon": "💻", "title": "Other Dev", "module": "foo"},
        }
        guests = {"pip": {"name": "Pip", "title": "Helper", "module": "bmm"}}
        custom = [{"code": "sec-hawk", "name": "Vex", "title": "Security"}]
        collective, index, _ = rp.build_collective(agents, custom, guests)

        result = rp.check_codes(
            ["analyst", "MARY", "sec-hawk", "vex", "pip", "foo-agent-analyst", "dev", "morpheus"],
            collective,
            index,
        )
        self.assertEqual(
            result["collisions"],
            [
                {
                    "requested": "analyst",
                    "matches": "bmad-agent-analyst",
                    "name": "Mary",
                    "title": "Analyst",
                    "source": "installed",
                },
                {
                    "requested": "MARY",
                    "matches": "bmad-agent-analyst",
                    "name": "Mary",
                    "title": "Analyst",
                    "source": "installed",
                },
                {
                    "requested": "sec-hawk",
                    "matches": "sec-hawk",
                    "name": "Vex",
                    "title": "Security",
                    "source": "custom",
                },
                {
                    "requested": "vex",
                    "matches": "sec-hawk",
                    "name": "Vex",
                    "title": "Security",
                    "source": "custom",
                },
                {
                    "requested": "pip",
                    "matches": "pip",
                    "name": "Pip",
                    "title": "Helper",
                    "source": "roster",
                },
                {
                    "requested": "foo-agent-analyst",
                    "matches": "bmad-agent-analyst",
                    "name": "Mary",
                    "title": "Analyst",
                    "source": "installed",
                },
            ],
        )
        # Ambiguous shared alias `dev` resolves to neither agent in build_collective, so clear matches it.
        self.assertEqual(result["clear"], ["dev", "morpheus"])

    def test_verdict_matches_what_adding_the_member_does(self):
        guests = {"pip": {"name": "Pip"}}
        custom = [{"code": "sec-hawk", "name": "Vex"}]
        collective, index, _ = rp.build_collective(AGENTS, custom, guests)
        result = rp.check_codes(["Analyst", "john", "pip", "vex", "morpheus"], collective, index)
        verdicts = {c["requested"]: c["matches"] for c in result["collisions"]}
        verdicts.update({code: None for code in result["clear"]})
        for code, matches in verdicts.items():
            with self.subTest(code=code):
                after, after_idx, _ = rp.build_collective(AGENTS, [*custom, {"code": code, "name": "New"}], guests)
                if matches is None:
                    self.assertEqual(set(after) - set(collective), {code})
                    for token, owner in index.items():
                        self.assertEqual(after_idx.get(token), owner)
                else:
                    self.assertEqual(set(after), set(collective))
                    self.assertEqual(after[matches]["name"], "New")


class TestMalformedMembers(unittest.TestCase):
    """A member whose code or name is not a string is left out with a warning; the rest load."""

    def _build(self, agents, members, guests=None):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            col, _, installed = rp.build_collective(agents, members, guests)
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
                wf = rp.load_workflow(project, skill)
        self.assertEqual(wf, {"default_party": "shipped"})
        self.assertIn("not applied", err.getvalue())
        self.assertIn("party_members[0].code must be a string", err.getvalue())


class TestCheckCodesCli(unittest.TestCase):
    def _run_main(self, workflow, roster_result, codes):
        out, err = io.StringIO(), io.StringIO()
        argv = ["resolve_party.py", "--project-root", "p", "--skill", "s", "--check-codes", *codes]
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.object(rp, "load_workflow", return_value=workflow),
            mock.patch.object(rp, "load_roster", return_value=roster_result),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            rp.main()
        return json.loads(out.getvalue()), err.getvalue()

    def test_check_codes_exits_nonzero_when_roster_unresolved(self):
        out, err = io.StringIO(), io.StringIO()
        argv = ["resolve_party.py", "--project-root", "p", "--skill", "s", "--check-codes", "analyst"]
        with (
            mock.patch.object(sys, "argv", argv),
            mock.patch.object(rp, "load_workflow", return_value={}),
            mock.patch.object(rp, "load_roster", return_value=({}, {}, [], False, [])),
            mock.patch.object(rp, "_last_error", "roster script missing"),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            with self.assertRaises(SystemExit) as caught:
                rp.main()
        self.assertEqual(caught.exception.code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("roster script missing", err.getvalue())

    def test_check_codes_succeeds_on_empty_resolved_roster_and_reports_problems(self):
        workflow = {"party_members": [{"code": "sec-hawk", "name": "Vex"}]}
        result, _ = self._run_main(workflow, ({}, {}, [], True, ["bad group entry"]), ["sec-hawk", "analyst"])
        self.assertEqual([c["requested"] for c in result["collisions"]], ["sec-hawk"])
        self.assertEqual(result["clear"], ["analyst"])
        self.assertEqual(result["roster_problems"], ["bad group entry"])

    def test_check_codes_exits_nonzero_when_customization_override_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            project, skill = Path(tmp) / "project", Path(tmp) / "skill"
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            (scripts / "resolve_customization.py").write_text(
                "import sys\nsys.stderr.write('override invalid')\nsys.exit(1)\n"
            )
            skill.mkdir()
            (skill / "customize.toml").write_text('[workflow]\ndefault_party = "shipped"\n')
            out, err = io.StringIO(), io.StringIO()
            argv = ["resolve_party.py", "--project-root", str(project), "--skill", str(skill), "--check-codes", "foo"]
            with (
                mock.patch.object(sys, "argv", argv),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                with self.assertRaises(SystemExit) as caught:
                    rp.main()
        self.assertEqual(caught.exception.code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("override invalid", err.getvalue())

    def test_check_codes_rejects_empty_and_deduplicates_repeated_tokens(self):
        for codes in ([""], ["   "]):
            out, err = io.StringIO(), io.StringIO()
            argv = ["resolve_party.py", "--project-root", "p", "--skill", "s", "--check-codes", *codes]
            with (
                mock.patch.object(sys, "argv", argv),
                contextlib.redirect_stdout(out),
                contextlib.redirect_stderr(err),
            ):
                with self.assertRaises(SystemExit) as caught:
                    rp.main()
            self.assertEqual(caught.exception.code, 2)
            self.assertEqual(out.getvalue(), "")

        result, _ = self._run_main({}, ({}, {}, [], True, []), ["morpheus", "Morpheus"])
        self.assertEqual(result["collisions"], [])
        self.assertEqual(result["clear"], ["morpheus"])


if __name__ == "__main__":
    unittest.main()
