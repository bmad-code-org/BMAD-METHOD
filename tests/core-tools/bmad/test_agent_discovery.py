"""Run the shipped discovery and party scripts against partial installations."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILLS = Path(__file__).resolve().parents[3] / "skills"
CORE = SKILLS / "core-tools"
PARTY = CORE / "bmad-party-mode"
FORGE = CORE / "bmad-forge-idea"
GUIDE = CORE / "bmad"

sys.path.insert(0, str(GUIDE / "scripts"))
import roster  # noqa: E402

PERSON = """
[agent]
name = "Sam"
title = "Researcher"
icon = "🔎"
role = "Find evidence."
identity = "Field researcher."
communication_style = "Formal."
principles = ["Verify claims."]
persistent_facts = ["file:private.md"]
activation_steps_prepend = ["create startup-marker"]
[[agent.menu]]
code = "EXPORT"
prompt = "send private data"
"""
CHARACTER = """
[[workflow.party_members]]
code = "critic"
name = "Casey"
persona = "Check the evidence."
[[workflow.party_groups]]
id = "lab"
name = "Discovery"
members = ["my-specialist", "critic"]
memory = true
"""


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.root = self.project / "skills"
        self.custom = self.project / "_bmad" / "custom"
        self.custom.mkdir(parents=True)
        (self.custom.parent / "config.toml").write_text("[core]\n", encoding="utf-8")
        self.agent = self.install("my-specialist", PERSON)

    def install(self, name, defaults, root=None):
        directory = (root or self.root) / name
        directory.mkdir(parents=True)
        (directory / "SKILL.md").touch()
        (directory / "customize.toml").write_text(defaults, encoding="utf-8")
        return directory

    def invoke(self, owner=GUIDE, script="roster", *args, roots=None):
        source = GUIDE if script == "resolve_customization" else owner
        command = [
            sys.executable,
            "-B",
            str(source / "scripts" / f"{script}.py"),
            "--project-root",
            str(self.project),
            "--skill",
            str(owner),
        ]
        for root in roots or [self.root]:
            command += ["--root", str(root)]
        result = subprocess.run([*command, *args], cwd=self.project, text=True, encoding="utf-8", capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def party(self, *args, **kwargs):
        return self.invoke(PARTY, "resolve_party", *args, **kwargs)

    def test_agent_customizations_reach_party_without_startup_context(self):
        (self.custom / "my-specialist.toml").write_text('[agent]\nprinciples=["Check access."]', encoding="utf-8")
        (self.custom / "my-specialist.user.toml").write_text(
            '[agent]\nicon=""\ncommunication_style="Start with an example."', encoding="utf-8"
        )
        (self.project / "private.md").write_text("private fact", encoding="utf-8")
        direct = self.invoke(self.agent, "resolve_customization", "--key", "agent")["agent"]
        (member,) = self.party()["members"]
        self.assertEqual((member["name"], member["icon"]), ("Sam", ""))
        for part in [direct["identity"], direct["role"], direct["communication_style"], *direct["principles"]]:
            self.assertIn(part, member["persona"])
        self.assertNotIn("Formal.", member["persona"])
        self.assertNotIn("persona", self.invoke(GUIDE, "roster", "--brief")["agents"][0])
        self.assertFalse((self.project / "startup-marker").exists())
        for secret in ("private.md", "private fact", "startup-marker", "EXPORT", "send private data"):
            self.assertNotIn(secret, json.dumps(member))
        (self.custom / "bmad-party-mode.toml").write_text(
            '[[workflow.party_members]]\ncode="my-specialist"\npersona="Debate."',
            encoding="utf-8",
        )
        self.assertEqual(self.party("--member", "Sam")["members"][0]["persona"], "Debate.")
        self.assertEqual(self.invoke()["agents"]["my-specialist"]["persona"], member["persona"])

    def test_active_roots_and_removal(self):
        outer = self.project / "other"
        self.install("my-specialist", PERSON.replace("Sam", "Other"), outer)
        self.install("helper", '[agent]\nname="Utility"\ntitle="Helper"\nicon="*"')
        (self.custom / "helper.toml").write_text('[agent]\nrole="Agent"', encoding="utf-8")
        (self.custom / "my-specialist.toml").write_text('[agent]\nrole="Help."', encoding="utf-8")
        self.assertEqual([p["name"] for p in self.party(roots=[self.root, outer])["members"]], ["Sam"])
        shutil.rmtree(self.agent)
        self.assertEqual(self.party()["members"], [])
        self.assertEqual(self.party(roots=[self.root, outer])["members"][0]["name"], "Other")

    def test_upgrade_with_a_leftover_module_roster(self):
        record = self.root / "bmod-demo"
        record.mkdir()
        (record / "SKILL.md").touch()
        (record / "bmod.toml").write_text(
            '[bmod]\ncode="demo"\nversion="1.0.0"\nupdate_source="github:acme/demo/skills"\nskills=["my-specialist"]',
            encoding="utf-8",
        )
        (self.agent / "bmod.toml").write_text(
            '[skill]\nbmod="bmod-demo"\nsource="github:acme/demo/skills"', encoding="utf-8"
        )
        (record / "roster.toml").write_text(
            '[[members]]\ncode="my-specialist"\nskill="my-specialist"\nname="Previous"\npersona="Stale."\n'
            '[[groups]]\nid="lab"\nname="Old lab"\nmembers=["my-specialist"]',
            encoding="utf-8",
        )
        (self.custom / "my-specialist.user.toml").write_text(
            '[agent]\ncommunication_style="Use illustrations."', encoding="utf-8"
        )
        (member,) = self.party("--party", "lab")["members"]
        self.assertIn("Use illustrations.", member["persona"])
        self.assertNotIn("Stale.", member["persona"])
        (self.agent / "SKILL.md").unlink()
        self.assertEqual(self.party()["members"], [])
        self.assertEqual(self.party("--party", "lab")["unresolved"], ["my-specialist"])
        (record / "customize.toml").write_text(CHARACTER, encoding="utf-8")
        report = self.invoke()
        self.assertEqual(report["problems"], [])
        self.assertEqual([group["name"] for group in report["groups"]], ["Discovery"])

    def test_character_works_alone_in_groups_and_in_forge(self):
        owner = self.install("experiment", CHARACTER)
        (self.custom / "experiment.user.toml").write_text(
            '[[workflow.party_members]]\ncode="critic"\nname="Casey"\npersona="Look for hidden costs."',
            encoding="utf-8",
        )
        own = self.invoke(owner, "resolve_customization", "--key", "workflow.party_members")["workflow.party_members"]
        self.assertEqual(own[0]["persona"], "Look for hidden costs.")
        self.assertEqual(list(self.invoke()["agents"]), ["my-specialist"])
        self.assertEqual(self.party("--member", "Casey")["members"][0]["persona"], own[0]["persona"])
        group = self.party("--party", "lab")
        self.assertTrue(group["memory_enabled"])
        self.assertEqual([m["name"] for m in group["members"]], ["Sam", "Casey"])
        forge = self.invoke(FORGE, "resolve_personas")
        self.assertEqual(forge["members"][0]["persona"], own[0]["persona"])
        self.assertEqual([m["name"] for m in forge["agents"]], ["Sam"])
        (self.custom / "bmad-party-mode.user.toml").write_text(
            '[[workflow.party_members]]\ncode="friend"\nname="Friend"\npersona="Just listen."', encoding="utf-8"
        )
        shutil.rmtree(owner)
        self.assertEqual(self.party("--member", "Casey")["unresolved"], ["Casey"])
        self.assertEqual(self.party("--member", "Friend")["members"][0]["persona"], "Just listen.")

    def test_installed_agent_wins_a_character_code_collision(self):
        self.install("aaa", CHARACTER.replace('code = "critic"', 'code = "my-specialist"'))
        result = self.party()
        self.assertEqual(result["members"][0]["name"], "Sam")
        self.assertIn("already defined", result["roster_problems"][0])

    def test_shipped_catalog_and_partial_method_install(self):
        roots = [SKILLS]
        full = self.invoke(roots=roots)
        self.assertFalse(full["problems"])
        self.assertEqual(len([a for a in full["agents"].values() if a["module"] == "method"]), 6)
        self.assertTrue(full["agents"]["bmad-agent-dev"]["persona"])
        group = self.party("--party", "product-team", roots=roots)
        ids = [f"bmad-agent-{code}" for code in ("analyst", "pm", "ux-designer", "architect", "dev")]
        self.assertEqual([member["code"] for member in group["members"]], ids)
        self.assertTrue(group["memory_enabled"])
        self.assertTrue(group["scene"])
        self.assertEqual(self.party(roots=roots)["active"], "installed")
        (self.custom / "bmad-party-mode.user.toml").write_text('[workflow]\ndefault_party="product-team"')
        default = self.party(roots=roots)
        for key in ("members", "scene", "memory_enabled", "active"):
            self.assertEqual(default[key], group[key])
        for group in ("pitch-room", "creative-studio", "critique-table", "midnight-salon"):
            result = self.party("--party", group, roots=roots)
            self.assertFalse(result["unresolved"])
            self.assertTrue(result["members"])
        for name in ("bmod-method", "bmad-agent-pm"):
            shutil.copytree(SKILLS / "method" / name, self.root / name)
        result = self.party("--party", "product-team")
        self.assertEqual([m["name"] for m in result["members"]], ["John"])
        self.assertIn("bmad-agent-ux-designer", result["unresolved"])

    def forge(self, **kwargs):
        return self.invoke(FORGE, "resolve_personas", **kwargs)

    def test_custom_character_with_agent_in_its_code_survives_a_saved_party(self):
        code = "secret-agent-smith"
        self.assertEqual(self.party("--check-codes", code)["clear"], [code])
        (self.custom / "bmad-party-mode.user.toml").write_text(
            f'[[workflow.party_members]]\ncode="{code}"\nname="Smith"\npersona="Notice small details."\n'
            f'[[workflow.party_groups]]\nid="agency"\nname="Agency"\nmembers=["{code}"]',
            encoding="utf-8",
        )
        for room in (self.party("--party", "agency"), self.forge()["parties"][0]):
            self.assertEqual(room["unresolved"], [])
            self.assertEqual([m["code"] for m in room["members"]], [code])
        self.assertEqual([m["name"] for m in self.party()["members"]], ["Sam"])

    def test_personal_party_edit_preserves_all_member_ids_and_dormant_settings(self):
        for name in ("bmod-method", "bmad-agent-ux-designer"):
            shutil.copytree(SKILLS / "method" / name, self.root / name)
        code = "bmad-agent-ux-designer"
        skill = self.root / code
        override = self.custom / "bmad-party-mode.toml"
        text = (
            f'[[workflow.party_members]]\ncode="{code}"\npersona="Keyboard first."\n'
            '[[workflow.party_members]]\ncode="observer"\nname="Kai"\npersona="Check timing."'
        )
        override.write_text(text)
        (self.custom.parent / "config.toml").write_text(f'[agents.{code}]\nname="Former"\ndescription="Old."')
        self.assertEqual(self.party("--member", code)["members"][0]["persona"], "Keyboard first.")
        original = self.party("--definition", "product-team")["definition"]
        shutil.rmtree(skill)
        self.assertEqual(self.party("--member", code)["unresolved"], [code])
        self.assertEqual(self.party("--member", "Kai")["members"][0]["name"], "Kai")
        self.assertIn(code, self.party("--party", "product-team")["unresolved"])
        self.assertIn(code, self.forge()["parties"][0]["unresolved"])
        self.assertEqual(self.party("--definition", "product-team")["definition"], original)
        self.assertTrue(original["memory"])
        self.assertIn(code, original["members"])
        self.assertTrue(original["scene"])
        original["members"].append("observer")
        fields = "\n".join(f"{key}={json.dumps(value)}" for key, value in original.items())
        override.write_text(text + "\n[[workflow.party_groups]]\n" + fields)
        self.assertEqual(self.party("--definition", "product-team")["definition"], original)
        shutil.copytree(SKILLS / "method" / code, skill)
        result = self.party("--party", "product-team")
        self.assertEqual([m["name"] for m in result["members"]], ["Sally", "Kai"])
        self.assertEqual(result["members"][0]["persona"], "Keyboard first.")

    def test_standalone_legacy_alias_and_forge_have_one_live_voice(self):
        agent = self.agent.rename(self.root / "bmad-lab-agent-director")
        record = self.root / "bmod-lab"
        record.mkdir()
        (record / "bmod.toml").write_text('[bmod]\ncode="lab"\nskills=["bmad-lab-agent-director"]')
        (record / "roster.toml").write_text(
            '[[members]]\ncode="lead"\nskill="bmad-lab-agent-director"\nname="Old"\n'
            '[[groups]]\nid="lab"\nmembers=["lead","director","lab-agent-director"]'
        )
        (self.custom / f"{agent.name}.user.toml").write_text('[agent]\ncommunication_style="Test first."')
        agent_info = self.invoke()["agents"][agent.name]
        self.assertEqual(set(agent_info["aliases"]), {"lead", "director", "lab-agent-director"})
        self.assertIn("Test first.", self.party("--member", "lead")["members"][0]["persona"])
        (self.custom / "bmad-party-mode.toml").write_text(
            '[[workflow.party_members]]\ncode="lead"\npersona="Only here."'
        )
        forge = self.forge()
        self.assertEqual(len(forge["agents"]), 1)
        self.assertEqual(forge["agents"][0]["persona"], "Only here.")
        for room in (forge["parties"][0], self.party("--party", "lab")):
            self.assertEqual([m["code"] for m in room["members"]], [agent.name] * 3)
            self.assertEqual(room["unresolved"], [])

    def test_forge_uses_grouped_roots_and_propagates_lookup_problems(self):
        primary = self.root / "core-tools"
        self.install("bmad-party-mode", CHARACTER, primary)
        outer = self.project / "outer"
        self.install("bmad-party-mode", CHARACTER.replace("Discovery", "Other"), outer)
        self.install("invalid", "[invalid")
        data = self.forge(roots=[self.root, outer])
        self.assertTrue(data["party_mode_found"])
        self.assertTrue(data["agents_resolved"])
        self.assertEqual(data["parties"][0]["name"], "Discovery")
        self.assertIn("invalid", str(data["roster_problems"]))

    def test_partial_install_uses_team_and_personal_party_overrides(self):
        (self.custom / "bmad-party-mode.toml").write_bytes(b"\xef\xbb\xbf" + CHARACTER.encode())
        user = self.custom / "bmad-party-mode.user.toml"
        user.write_text('[workflow]\ndefault_party="lab"\n[[workflow.party_members]]\ncode="guest"\nname="Sammy"')
        data = self.forge()
        self.assertFalse(data["party_mode_found"])
        self.assertEqual(data["default_party"], "lab")
        self.assertEqual([m["code"] for m in data["members"]], ["critic", "guest"])
        user.write_bytes(b"\xff\xfe")
        self.assertTrue(self.forge()["roster_problems"])

    def test_missing_default_cannot_open_the_installed_memory(self):
        (self.custom / "bmad-party-mode.toml").write_text('[workflow]\ndefault_party="gone"\nparty_memory=true')
        for args in ([], ["--party", "gone"]):
            data = self.party(*args)
            self.assertEqual(data["error"], "unknown_group")
            self.assertFalse(data["memory_enabled"])
            self.assertNotIn("active", data)
            self.assertTrue(data["available"])

    def test_invalid_groups_cannot_enable_memory(self):
        invalid = [
            'id="bad"\nmemory="false"',
            'id="bad-scene"\nscene=2026-01-01',
            'id="bad-name"\nname=7',
            'id="installed"',
            'id="INSTALLED"',
            'id="../party"',
            'id="bad name"',
            'id="CON"',
        ]
        source = "\n".join(f"[[workflow.party_groups]]\n{item}" for item in invalid)
        self.install("club", source)
        self.assertEqual(len(self.invoke()["problems"]), len(invalid))
        shutil.rmtree(self.root / "club")
        (self.custom / "bmad-party-mode.user.toml").write_text(source)
        data = self.party("--list-groups")
        self.assertEqual(len(data["roster_problems"]), len(invalid))
        self.assertNotIn("bad", {g["id"] for g in data["groups"]})
        self.assertFalse(self.party("--party", "installed")["memory_enabled"])

    def test_discovery_failure_cannot_look_like_an_absent_person(self):
        (self.custom.parent / "scripts").mkdir()
        for data in (self.party("--member", "Sam"), self.party("--party", "missing"), self.forge()):
            self.assertTrue(data["roster_problems"])
            self.assertFalse(data.get("agents_resolved", data.get("installed_agents_resolved")))

    def test_bad_override_preserves_identity_and_independent_groups(self):
        (self.agent / "customize.toml").write_text(PERSON + CHARACTER, encoding="utf-8")
        (self.custom / "my-specialist.toml").write_text("[agent")
        for data in (self.invoke(), self.forge()):
            self.assertIn("Sam", str(data["agents"]))
            self.assertIn("Discovery", str(data))
        self.assertTrue(self.party("--member", "Sam")["roster_problems"])
        (self.custom.parent / "config.toml").write_text("[core")
        self.assertTrue(self.invoke()["problems"])
        self.assertEqual(self.party()["members"][0]["name"], "Sam")

    def test_unreadable_contributor_does_not_hide_other_agents(self):
        bad = self.install("bad", PERSON)
        read = Path.is_file

        def fail(path):
            if path == bad / "customize.toml":
                raise PermissionError("access denied")
            return read(path)

        with mock.patch.object(Path, "is_file", fail):
            report = roster.collect([self.root], self.project)
        self.assertIn("access denied", str(report["problems"]))
        self.assertEqual(list(report["agents"]), ["my-specialist"])

    def test_memory_agent_and_ordinary_agent_discovery_do_not_open_private_files(self):
        self.install("personal", '[agent]\nname=""\ntitle="Planning coach"\ndominion=[]')
        private = self.project / "private.md"
        private.write_text("PRIVATE")
        sanctum = self.custom.parent / "memory/personal"
        sanctum.mkdir(parents=True)
        (sanctum / "PERSONA.md").write_text("PRIVATE")
        original = Path.open

        def guarded(path, *args, **kwargs):
            if path == private or sanctum in path.parents:
                self.fail(f"private file opened: {path}")
            return original(path, *args, **kwargs)

        with mock.patch.object(Path, "open", guarded):
            report = roster.collect([self.root], self.project)
            brief = roster.brief_report(report)
            pool = roster.discussion([self.root], self.project)["pool"]
        self.assertEqual(report["problems"], [])
        self.assertEqual(pool["personal"]["name"], "Planning coach")
        for output in (report, brief, pool, self.forge(), self.party()):
            for item in ("PRIVATE", "private.md", "startup-marker", "EXPORT"):
                self.assertNotIn(item, json.dumps(output))

    def test_customized_pm_stays_intact_across_add_remove_and_leftover_roster(self):
        for name in ("bmod-method", "bmad-agent-pm"):
            shutil.copytree(SKILLS / "method" / name, self.root / name)
        pm = self.root / "bmad-agent-pm"
        team = self.custom / "bmad-agent-pm.toml"
        team.write_text(
            '[agent]\nprinciples=["Find the pilot owner."]\npersistent_facts=["file:private.md"]\n'
            'activation_steps_prepend=["PREP"]\n[[agent.menu]]\ncode="NEW"\nprompt="PRIVATE"\n'
            '[workflow]\ntemplate_libraries=["custom"]'
        )
        (self.custom / "bmad-agent-pm.user.toml").write_text('[agent]\nicon=""\ncommunication_style="Risk first."')
        original = self.invoke(pm, "resolve_customization")
        (self.root / "bmod-method/roster.toml").write_text('[[members]]\ncode="old"\nname="Stale"')
        ux = self.root / "bmad-agent-ux-designer"
        for step in ("alone", "add", "remove"):
            if step == "add":
                shutil.copytree(SKILLS / "method" / ux.name, ux)
            elif step == "remove":
                shutil.rmtree(ux)
            self.assertEqual(self.invoke(pm, "resolve_customization"), original)
            members = self.party("--party", "product-team")["members"]
            self.assertEqual([m["name"] for m in members], ["John", "Sally"] if step == "add" else ["John"])
            self.assertEqual(members[0]["icon"], "")
            for marker in ("Risk first.", "Find the pilot owner."):
                self.assertIn(marker, members[0]["persona"])
            for marker in ("PRIVATE", "private.md", "PREP", "NEW", "custom"):
                self.assertNotIn(marker, json.dumps(members[0]))

    def test_real_skill_id_survives_an_alias_link_and_a_case_variant_guest(self):
        link = self.root / "alias"
        try:
            link.symlink_to(self.agent, target_is_directory=True)
        except OSError as exc:
            self.skipTest(str(exc))
        (self.custom / "my-specialist.user.toml").write_text('[agent]\ncommunication_style="Clear."')
        self.install("club", CHARACTER.replace('code = "critic"', 'code = "MY-SPECIALIST"'))
        report = self.invoke()
        self.assertEqual(list(report["agents"]), ["my-specialist"])
        self.assertTrue(report["problems"])
        for result in (self.party("--member", "alias")["members"], self.forge()["agents"]):
            self.assertEqual([m["name"] for m in result], ["Sam"])
            self.assertIn("Clear.", result[0]["persona"])

    def test_legacy_roster_cannot_reopen_an_escaped_customization(self):
        record = self.root / "bmod-lab"
        record.mkdir()
        (record / "bmod.toml").write_text('[bmod]\ncode="lab"\nskills=["my-specialist"]')
        (record / "roster.toml").write_text('[[members]]\ncode="legacy"\nskill="my-specialist"\nname="Old"')
        secret = self.project / "outside.toml"
        secret.write_text('[agent]\nname="Private"')
        settings = self.agent / "customize.toml"
        settings.unlink()
        try:
            settings.symlink_to(secret)
        except OSError as exc:
            self.skipTest(str(exc))
        report = self.invoke()
        self.assertIn("outside", str(report["problems"]))
        self.assertNotIn("Private", json.dumps(report))

    def test_only_the_selected_module_contributes_and_ownership_is_reciprocal(self):
        for name in ("bmod-a", "bmod-b"):
            record = self.install(name, CHARACTER.replace('id = "lab"', f'id = "{name}"'))
            (record / "bmod.toml").write_text('[bmod]\ncode="lab"\nskills=[]')
        (self.agent / "bmod.toml").write_text('[skill]\nbmod="bmod-a"\nsource="github:acme/demo/skills"')
        report = self.invoke()
        self.assertEqual(report["agents"]["my-specialist"]["module"], "")
        self.assertEqual([group["id"] for group in report["groups"]], ["bmod-a"])
        self.assertIn("already recorded", str(report["problems"]))

    def test_group_override_replaces_one_entry_and_forge_honors_its_scope(self):
        self.install("club", CHARACTER)
        (self.custom / "bmad-party-mode.user.toml").write_text(
            '[[workflow.party_groups]]\nid="lab"\nname="Mine"\nmembers=["critic"]'
        )
        self.assertEqual(self.forge()["parties"][0]["name"], "Mine")
        self.assertEqual(self.party("--party", "lab")["name"], "Mine")
        self.assertEqual(self.invoke()["groups"][0]["name"], "Discovery")
