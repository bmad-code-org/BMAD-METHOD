"""Run the shipped discovery and party scripts against partial installations."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[3] / "skills"
CORE = SKILLS / "core-tools"
PARTY = CORE / "bmad-party-mode"
FORGE = CORE / "bmad-forge-idea"
GUIDE = CORE / "bmad"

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
        result = subprocess.run([*command, *args], cwd=self.project, text=True, capture_output=True)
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
        self.assertEqual(len(self.party("--party", "product-team", roots=roots)["members"]), 5)
        for group in ("pitch-room", "creative-studio", "critique-table", "midnight-salon"):
            result = self.party("--party", group, roots=roots)
            self.assertFalse(result["unresolved"])
            self.assertTrue(result["members"])
        for name in ("bmod-method", "bmad-agent-pm"):
            shutil.copytree(SKILLS / "method" / name, self.root / name)
        result = self.party("--party", "product-team")
        self.assertEqual([m["name"] for m in result["members"]], ["John"])
        self.assertIn("bmad-agent-ux-designer", result["unresolved"])
