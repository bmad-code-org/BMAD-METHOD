"""Installed guidance through the public entry points, without a live session."""

import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"
sys.path.insert(0, str(SCRIPTS))

import bmod_utils  # noqa: E402
import render_skill  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


class ModuleGuidanceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name).resolve()
        self.root = self.project / ".agents/skills"
        self.record = self.root / "bmod-forms"
        self.skill = self.root / "writer"
        self.custom = self.project / "_bmad/custom"
        self.note = self.custom / "config.user.toml"
        self.manifest = '[bmod]\ncode="forms"\nversion="1.0.0"\nupdate_source="file:local"\nskills=["writer"]\nguidance="guide.md"\n'
        write(self.project / "_bmad/config.toml", '[core]\noutput_folder="out"\n')
        write(self.record / "bmod.toml", self.manifest)
        self.guide = write(self.record / "guide.md", "\ufeffFirst decision.\n")
        write(self.skill / "bmod.toml", '[skill]\nbmod="bmod-forms"\nsource="file:local"\n')
        write(self.skill / "SKILL.md", "---\nname: writer\ndescription: Write.\n---\n")
        write(self.skill / "customize.toml", '[agent]\nname="Writer"\n')
        write(self.skill / "workflow.md", "Run this workflow.\n")
        self.plain = ("resolve_customization", "--skill", self.skill, "--key", "agent")
        self.render = ("render_skill", "--skill", self.skill, "--require-version", "5")
        self.lookup = ("knowledge", "--guidance", "--module", "forms")

    def cli(self, script, *args, ok=True, warning=None):
        result = subprocess.run(
            [
                sys.executable,
                "-B",
                SCRIPTS / f"{script}.py",
                "--project-root",
                self.project,
                "--root",
                self.root,
                *args,
            ],
            cwd=self.project,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        self.assertEqual(result.returncode == 0, ok, (result.stdout, result.stderr))
        if warning:
            self.assertIn(warning, result.stderr)
        return result.stdout if ok else result.stdout + result.stderr

    def test_selected_module_only_across_handoff_and_change(self):
        second = self.root / "other"
        write(second / "bmod.toml", '[bmod]\ncode="other"\nguidance="guide.md"\n[skill]\n')
        write(second / "guide.md", "Unrelated guidance.")
        digest = self.cli("knowledge", "--digest")
        self.assertIn("--guidance --module forms", digest)
        self.assertNotIn("First decision.", digest)
        self.assertNotIn("Unrelated guidance.", digest)
        direct = json.loads(self.cli(*self.lookup))
        self.assertEqual(direct["text"], "First decision.")
        self.assertEqual(json.loads(self.cli(*self.plain)), {"agent": {"name": "Writer"}})
        context = json.loads(self.cli(*self.plain, "--with-guidance"))["activation"]
        self.assertEqual(context, {"module_guidance": direct})
        reuse = ("--known-guidance", direct["id"])
        plain = (*self.plain, "--with-guidance", *reuse)
        held = json.loads(self.cli(*plain))["activation"]["module_guidance"]
        self.assertNotIn("text", held)
        self.assertEqual(held["id"], direct["id"])
        cached = self.cli(*self.render, *reuse)
        self.assertNotIn("First decision.", cached)
        self.assertIn("Run this workflow.", cached)
        self.assertIn("First decision.", self.cli(*self.render))
        write(self.guide, "New decision.")
        changed = json.loads(self.cli(*self.lookup, *reuse))
        self.assertEqual(changed["text"], "New decision.")
        self.assertNotEqual(changed["id"], direct["id"])
        self.assertEqual(json.loads(self.cli(*plain))["activation"]["module_guidance"], changed)
        self.assertIn("New decision.", self.cli(*self.render, *reuse))
        self.assertIn("Unrelated guidance.", self.cli("knowledge", "--guidance", "--module", "other"))
        self.assertIn("Missing module", self.cli("knowledge", "--guidance", "--module", "unknown", ok=False))

    def test_guidance_survives_missing_defaults_or_invalid_override(self):
        args = ("resolve_customization", "--skill", self.skill)
        write(self.note, '[core]\nworking_preferences="Use examples."\ncommunication_language="German"\n')
        write(self.custom / "writer.user.toml", "bad = [")
        self.cli(*args, ok=False)
        result = json.loads(self.cli(*args, "--with-guidance", warning="Using shipped defaults for writer."))
        self.assertEqual(result["agent"]["name"], "Writer")
        self.assertIn("German", str(result["config"]["languages"]))
        self.assertEqual(result["activation"]["working_preferences"], "Use examples.")
        (self.skill / "customize.toml").unlink()
        data = json.loads(self.cli(*args, "--with-guidance"))
        self.assertNotIn("agent", data)
        self.assertEqual(data["activation"], result["activation"])

    def test_selected_workflow_keys_exclude_harness_settings(self):
        write(
            self.skill / "customize.toml",
            '[workflow]\nicon="I"\nreports_folder="reports"\n[workflow.harness.env]\nsecret="Marker"\n',
        )
        output = self.cli(
            "resolve_customization",
            "--skill",
            self.skill,
            "--with-guidance",
            "--key",
            "workflow.icon",
            "--key",
            "workflow.reports_folder",
        )
        self.assertNotIn("Marker", output)
        self.assertEqual(json.loads(output)["workflow.reports_folder"], "reports")

    def test_standalone_module_guide_is_literal_and_never_cached(self):
        write(self.skill / "bmod.toml", '[bmod]\ncode="solo"\nguidance="guide.md"\n[skill]\n')
        write(self.skill / "guide.md", "Literal {{ example }}")
        for extra in ((), ("--in-memory",)):
            self.assertEqual(self.cli(*self.render, *extra).count("Literal {{ example }}"), 1)
        identity = json.loads(self.cli(*self.plain, "--with-guidance"))["activation"]["module_guidance"]["id"]
        self.assertNotIn("Literal", self.cli(*self.render, "--known-guidance", identity))
        self.assertFalse(list((self.project / "_bmad/render").rglob("guide.md")))
        self.assertIn("HALT", self.cli(*self.render, "--in-memory", "--section", "guide.md", ok=False))

        (self.skill / "guide.md").unlink()
        self.assertIn("Repair", self.cli(*self.render, "--known-guidance", identity))
        target = write(self.skill / "references/source.md", "Linked {{ example }}")
        try:
            (self.skill / "guide.md").symlink_to(target)
        except OSError as error:
            self.skipTest(str(error))
        self.assertEqual(self.cli(*self.render).count("Linked {{ example }}"), 1)
        self.assertFalse(list((self.project / "_bmad/render").rglob("source.md")))

    def test_unsafe_note_cannot_control_activation(self):
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        subprocess.run(["git", "init", "-q"], cwd=self.project, env=env, check=True)
        write(self.note, '[core]\nworking_preferences="Unsafe"\n')
        args = (*self.plain, "--with-guidance")
        self.assertNotIn("Unsafe", self.cli(*args))
        write(self.custom / ".gitignore", "*.user.toml\n")
        self.assertIn("Unsafe", self.cli(*args))
        subprocess.run(["git", "add", "-f", self.note], cwd=self.project, env=env, check=True)
        self.assertNotIn("Unsafe", self.cli(*args))
        self.assertNotIn("Unsafe", self.cli(*self.render, "--in-memory"))

    def test_alternate_library_owns_only_its_templates(self):
        text = "---\ntemplate: form\ndescription: Write.\n---\n\n# Form\n"
        base = write(self.record / "other/form.md", text)
        args = ("list_templates", "--folder", "other", "--with-guidance")
        self.assertEqual(json.loads(self.cli(*args, "--brief"))["templates"][0]["guidance_module"], "forms")
        result = json.loads(self.cli(*args, "--template", "form", "--resolve"))
        self.assertEqual(result["module_guidance"]["text"], "First decision.")
        self.assertEqual(result["pin"], {"template_folder": "other"})
        write(self.record / "doc-templates/form.md", text.replace("# Form", "# Other form"))
        replay_id = self.cli(
            "list_templates", "--folder", result["pin"]["template_folder"], "--template", "form", "--resolve"
        )
        self.assertNotIn("# Other form", replay_id)
        self.assertIn("First decision.", replay_id)
        pinned = json.loads(self.cli(*args, "--exact", base, "--resolve"))["pin"]
        self.assertEqual(pinned["template_folder"], "other")
        replay = (
            "list_templates",
            "--folder",
            pinned["template_folder"],
            "--exact",
            self.project / pinned["template_source"],
            "--resolve",
        )
        self.assertIn("First decision.", self.cli(*replay))
        custom = write(self.custom / "other/form.md", text)
        self.assertNotIn("First decision.", self.cli(*args, "--exact", custom, "--resolve"))
        self.assertNotIn("First decision.", self.cli("list_templates", "--exact", base, "--resolve"))

    def test_combined_entry_uses_selected_settings_and_module(self):
        write(self.note, '[core]\nworking_preferences="Draft first."\ncommunication_language="German"\n')
        write(self.custom / "config.toml", '[core]\nactive_initiative="i"\n[modules.forms]\ncolor="red"\n')
        data = json.loads(self.cli(*self.plain, "--with-guidance", "--config-key", "modules.forms.color"))
        config = data["config"]
        self.assertEqual(config["modules.forms.color"], "red")
        self.assertEqual(config["core.active_initiative"], "i")
        self.assertIn("German", str(config["languages"]))
        self.assertNotIn("Draft first.", str(config))
        self.assertEqual(data["activation"]["working_preferences"], "Draft first.")
        agent = self.root / "helper"
        write(agent / "customize.toml", '[agent]\nicon="Test icon"\n')
        args = ("knowledge", "--digest", "--activate", "--skill", agent)
        digest = self.cli(*args)
        self.assertIn("END DIGEST", digest)
        self.assertIn("Test icon", digest)
        self.assertIn("Draft first.", digest)
        self.assertNotIn("First decision.", digest)
        answer = self.cli(*args, "--module", "forms")
        self.assertEqual(answer.count("First decision."), 1)
        known = data["activation"]["module_guidance"]["id"]
        self.assertNotIn("First decision.", self.cli(*args, "--module", "forms", "--known-guidance", known))
        self.assertNotIn("Draft first.", self.cli(*args, "--module", "missing", ok=False))

    def test_in_memory_entry_and_section_use_the_same_customization_without_a_cache(self):
        write(self.skill / "workflow.md", "# {{ agent.name }}\n\n{{ rendered('references/example.md') }}\n")
        write(self.skill / "references/example.md", "Check {{ agent.name }}.")
        write(self.note, '[core]\nworking_preferences="{{ literal }}"\n')
        write(self.custom / "config.toml", '[core]\nactive_initiative="sample"\n')
        args = (*self.render, "--in-memory", "--set", "agent.name=Alice")
        before = {file: file.read_bytes() for file in self.project.rglob("*") if file.is_file()}
        workflow = self.cli(*args)
        self.assertEqual(workflow.count("First decision."), 1)
        self.assertIn("{{ literal }}", workflow)
        self.assertTrue(workflow.startswith("# Alice"))
        self.assertIn("sample", workflow)
        self.assertIn("rendered://writer/references/example.md", workflow)
        self.assertEqual(self.cli(*args, "--section", "references/example.md"), "Check Alice.")
        for name in ("../config.toml", "customize.toml", "missing.md"):
            failure = self.cli(*args, "--section", name, ok=False)
            self.assertIn("HALT", failure)
            self.assertNotIn("literal", failure)
        self.assertIn("HALT", self.cli(*self.render, "--section", "workflow.md", ok=False))
        self.assertEqual(before, {file: file.read_bytes() for file in self.project.rglob("*") if file.is_file()})
        self.assertFalse((self.project / "_bmad/render").exists())
        self.guide.unlink()
        repair = self.cli(*args)
        self.assertIn("Repair", repair)
        self.assertIn("# Alice", repair)

    def test_in_memory_asset_preserves_line_breaks_on_windows_stdout(self):
        asset = self.skill / "assets/raw.toml"
        asset.parent.mkdir()
        asset.write_bytes(b"key = 1\r\nnext = 2\r\n")
        argv = ["render_skill.py", "--project-root", str(self.project), "--root", str(self.root)]
        argv.extend(map(str, self.render[1:]))
        argv.extend(["--in-memory", "--section", "assets/raw.toml"])
        output = io.StringIO(newline="\r\n")
        with mock.patch.object(sys, "argv", argv), mock.patch.object(sys, "stdout", output):
            self.assertEqual(render_skill.main(), 0)
        self.assertEqual(output.getvalue(), "key = 1\r\nnext = 2\r\n")

    def test_in_memory_assets_require_a_text_file_in_assets(self):
        args = (*self.render, "--in-memory", "--section")
        assets = self.skill / "assets"
        write(assets / "raw.toml", "\ufeffkey = 'value'\n")
        self.assertEqual(self.cli(*args, "assets/raw.toml"), "key = 'value'\n")
        write(assets / "binary", "\x00binary")
        for name in ("assets/binary", "assets/../customize.toml", "rendered://other/assets/raw.toml"):
            self.assertIn("HALT", self.cli(*args, name, ok=False))
        try:
            (assets / "link").symlink_to(self.skill / "customize.toml")
        except OSError as error:
            self.skipTest(str(error))
        self.assertIn("HALT", self.cli(*args, "assets/link", ok=False))

    def test_handoff_reloads_the_same_text_on_upgrade_or_install_change(self):
        first = json.loads(self.cli(*self.lookup))
        write(self.record / "bmod.toml", self.manifest.replace("1.0.0", "1.1.0"))
        upgrade = json.loads(self.cli(*self.lookup, "--known-guidance", first["id"]))
        self.assertEqual(upgrade["text"], first["text"])
        self.assertNotEqual(upgrade["id"], first["id"])
        self.root = shutil.copytree(self.root, self.project / "replacement")
        other = json.loads(self.cli(*self.lookup, "--known-guidance", upgrade["id"]))
        self.assertEqual(other["text"], first["text"])
        self.assertNotEqual(other["id"], upgrade["id"])

    def test_broken_winner_does_not_borrow_from_another_install(self):
        shared = self.project / "global"
        shutil.copytree(self.root, shared)
        self.guide.unlink()
        result = self.cli(*self.lookup, "--root", shared, ok=False)
        self.assertIn("guide.md", result)
        self.assertIn("Repair", result)
        self.assertNotIn("First decision.", result)
        plain = json.loads(self.cli(*self.plain, "--with-guidance", "--root", shared))
        self.assertIn("problem", plain["activation"]["module_guidance"])
        self.assertEqual(plain["agent"]["name"], "Writer")
        self.assertIn("writer", self.cli("knowledge", "--digest"))

    def test_strict_and_discovery_paths_reject_unsafe_declarations(self):
        for invalid in (
            "",
            "a.txt",
            "../guide.md",
            "https://invalid/guide.md",
            "/guide.md",
            "C:/guide.md",
            "folder\\file.md",
            7,
        ):
            with self.subTest(invalid=invalid):
                manifest = write(self.record / "bmod.toml", self.manifest.replace('"guide.md"', json.dumps(invalid)))
                with self.assertRaisesRegex(ValueError, "bmod.guidance"):
                    bmod_utils.read_bmod_file(manifest)
                found = bmod_utils.scan([self.root])
                self.assertIn("bmod.guidance", str(found.problems))
                self.assertIn("problem", bmod_utils.module_guidance(found.modules[0]))

    def test_invalid_content_and_link_escape(self):
        module = bmod_utils.scan([self.root]).modules[0]
        for body in (b"\xff", b" \t\n", b"x" * (bmod_utils.READ_LIMIT + 1)):
            self.guide.write_bytes(body)
            self.assertIn("problem", bmod_utils.module_guidance(module))
        self.guide.unlink()
        self.guide.mkdir()
        self.assertIn("problem", bmod_utils.module_guidance(module))
        self.guide.rmdir()
        outside = write(self.project / "outside.md", "Outside body.")
        try:
            self.guide.symlink_to(outside)
        except OSError as error:
            self.skipTest(str(error))
        self.assertIn("problem", bmod_utils.module_guidance(module))

    def test_private_note_is_activation_only_and_independent_of_module(self):
        write(self.custom / "config.toml", '[core]\nworking_preferences="Team value"\n')
        self.assertNotIn("Team value", self.cli(*self.plain, "--with-guidance"))
        write(self.note, '[core]\nworking_preferences="""Private value.\nKeep it short."""\n')
        for args in (self.plain, ("resolve_config",), ("resolve_config", "--check"), self.lookup):
            output = self.cli(*args)
            self.assertNotIn("Private value", output)
            self.assertNotIn("Team value", output)
        for args in ((*self.plain, "--with-guidance"), self.render):
            self.assertIn("Private value.", self.cli(*args))
        write(self.note, '[core]\nworking_preferences="Replacement note."\n')
        self.assertIn("Replacement note.", self.cli(*self.render))
        snapshots = list((self.project / "_bmad/render").rglob("manifest.json"))
        self.assertEqual(len(snapshots), 1)
        for file in snapshots[0].parent.rglob("*"):
            if file.is_file():
                self.assertNotIn(b"Private value", file.read_bytes())
                self.assertNotIn(b"First decision", file.read_bytes())
        write(self.skill / "workflow.md", "{{ config.core.working_preferences }}")
        halt = self.cli(*self.render, ok=False)
        self.assertIn("HALT", halt)
        self.assertNotIn("Replacement note", halt)
        write(self.record / "bmod.toml", self.manifest.split("guidance=")[0])
        self.assertEqual(json.loads(self.cli(*self.lookup)), {})
        context = json.loads(self.cli(*self.plain, "--with-guidance"))["activation"]
        self.assertEqual(context["working_preferences"], "Replacement note.")
        self.assertNotIn("module_guidance", context)

    def test_workspace_note_and_isolation_for_both_activation_paths(self):
        workspace = self.project
        write(self.note, '[core]\nworking_preferences="Workspace only"\n')
        self.project = workspace / "repo"
        base = write(self.project / "_bmad/config.toml", '[core]\noutput_folder="out"\n')
        for args in ((*self.plain, "--with-guidance"), self.render):
            self.assertIn("Workspace only", self.cli(*args))
            self.assertNotIn("Workspace only", self.cli(*args, "--no-workspace"))
        write(base, '[core]\nstandalone=true\noutput_folder="out"\n')
        for args in ((*self.plain, "--with-guidance"), self.render):
            self.assertNotIn("Workspace only", self.cli(*args))
        second = self.project / "_bmad/custom/config.user.toml"
        write(second, '[core]\nworking_preferences="Local only"\n')
        self.assertIn("Local only", self.cli(*self.plain, "--with-guidance"))
        self.project = workspace
        self.assertNotIn("Local only", self.cli(*self.plain, "--with-guidance"))

    def test_invalid_notes_and_readonly_lookups(self):
        write(self.note, '[core]\nworking_preferences=["Never print this"]\n')
        before = {file: file.read_bytes() for file in self.project.rglob("*") if file.is_file()}
        diagnostic = self.cli("resolve_config", "--check", ok=False)
        self.assertIn("core.working_preferences", diagnostic)
        for output in (diagnostic, self.cli(*self.plain, "--with-guidance"), self.cli(*self.lookup)):
            self.assertNotIn("Never print this", output)
        after = {file: file.read_bytes() for file in self.project.rglob("*") if file.is_file()}
        self.assertEqual(before, after)

    def test_template_uses_verified_base_with_library_pin_and_extension(self):
        content = '---\ntemplate: form\ndescription: "Write."\nagents: [writer]\nguidance: local.md\n---\n\n# Form\n'
        base = write(self.record / "doc-templates/form.md", content)
        write(base.parent / "local.md", "Writing rules.")
        patch = write(self.custom / "facilitate-templates/extra.md", "---\nextends: form\n---\n\n## Extra\n")
        write(self.note, '[core]\nworking_preferences="Private selection."\n')
        args = ("list_templates", "--brief", "--with-guidance")
        first = json.loads(self.cli(*args, "--activate", self.skill))
        self.assertEqual(first["activation"]["working_preferences"], "Private selection.")
        owner = first["templates"][0]["guidance_module"]
        self.assertEqual(owner, "forms")
        current = json.loads(self.cli("knowledge", "--guidance", "--module", owner))
        kept = json.loads(
            self.cli("list_templates", "--template", "form", "--resolve", "--known-guidance", current["id"])
        )
        self.assertEqual(kept["module_guidance"]["id"], current["id"])
        self.assertNotIn("text", kept["module_guidance"])
        self.assertNotIn("First decision.", str(first))
        self.assertNotIn("Private selection.", str(first["templates"]))
        brief = self.cli(*args)
        self.assertNotIn("Private selection.", brief)
        self.assertNotIn("First decision", brief)
        self.assertEqual(json.loads(brief)["templates"][0]["guidance_module"], "forms")
        for args in (("--template", "form"), ("--exact", base, "--extension", patch)):
            call = ("list_templates", *args, "--resolve")
            original = json.loads(self.cli(*call))
            result = json.loads(self.cli(*call, "--with-guidance"))
            guide = original["module_guidance"]
            self.assertEqual(guide["text"], "First decision.")
            self.assertEqual(result, original)
            self.assertIn("Extra", result["resolved"]["markdown"])
            self.assertIn("Writing rules.", str(result["resolved"]["guidance"]))
            reuse = json.loads(self.cli(*call, "--known-guidance", guide["id"]))
            self.assertNotIn("text", reuse["module_guidance"])
        selected = self.cli("list_templates", "--exact", base, "--resolve", "--activate", self.skill)
        self.assertEqual(selected.count("First decision."), 1)
        self.assertIn("Private selection.", selected)
        selection = json.loads(selected)
        for key in ("resolved", "templates", "pin", "config"):
            self.assertNotIn("Private selection.", str(selection[key]))
        self.assertNotIn("Private selection.", self.cli("list_templates", "--exact", base, "--resolve"))
        custom = write(patch.parent / "form.md", content)
        write(custom.parent / "local.md", "Custom.")
        for args in (("--template", "form"), ("--exact", custom)):
            result = self.cli("list_templates", *args, "--resolve", "--activate", self.skill)
            self.assertNotIn("First decision", result)
            self.assertIn("Private selection.", result)
        write(self.custom / "facilitate-templates/broken.md", "---\n: broken")
        exact = json.loads(self.cli("list_templates", "--exact", base, "--resolve", "--with-guidance"))
        self.assertNotIn("Extra", exact["resolved"]["markdown"])
        self.assertEqual(exact["pin"]["template_extensions"], [])
        self.assertEqual(exact["module_guidance"]["module"], "forms")

    def test_replayed_module_library_must_remain_inside_the_installation(self):
        base = write(self.project / "other/form.md", "---\ntemplate: form\ndescription: Outside.\n---\n\n# Outside\n")
        for folder in ("", "../../other", str(base.parent)):
            for lookup in (("--template", "form"), ("--exact", base)):
                result = self.cli("list_templates", "--folder", folder, *lookup, "--resolve", ok=False)
                self.assertNotIn("# Outside", result)
                self.assertIn("relative module template folder", result)
        try:
            (self.record / "other").symlink_to(base.parent, target_is_directory=True)
        except OSError as error:
            self.skipTest(str(error))
        result = self.cli("list_templates", "--folder", "other", "--template", "form", "--resolve", ok=False)
        self.assertIn("escapes the installed module", result)
        self.assertNotIn("# Outside", result)

    def test_module_ownership_does_not_grant_template_resource_access(self):
        base = write(
            self.record / "doc-templates/form.md",
            "---\ntemplate: form\ndescription: Form.\nguidance: ../outside.md\n---\n\n# Form\n",
        )
        other = write(self.record / "outside.md", "Unapproved template resource.")
        args = ("list_templates", "--exact", base, "--resolve", "--with-guidance")
        blocked = self.cli(*args, ok=False)
        self.assertIn("--allow-resource", blocked)
        self.assertNotIn("Unapproved template resource.", blocked)
        self.assertNotIn("First decision.", blocked)
        allowed = json.loads(self.cli(*args, "--allow-resource", other))
        self.assertEqual(allowed["module_guidance"]["text"], "First decision.")
        self.assertIn("Unapproved template resource.", str(allowed["resolved"]["guidance"]))

    def test_single_skill_record_and_member_assets(self):
        form = write(self.skill / "assets/sample.md", "---\ntemplate: sample\ndescription: Sample.\n---\n\n# Sample\n")
        args = ("list_templates", "--exact", form, "--resolve", "--with-guidance")
        self.assertIn("First decision.", self.cli(*args))
        write(self.skill / "bmod.toml", '[bmod]\ncode="solo"\nguidance="mine.md"\n[skill]\n')
        write(self.skill / "mine.md", "My practices.")
        self.assertIn("My practices.", self.cli(*args))
        self.assertIn("My practices.", self.cli(*self.plain, "--with-guidance"))
        write(self.skill / "bmod.toml", '[skill]\nbmod="unknown"\n')
        self.assertNotIn("module_guidance", self.cli(*args))
