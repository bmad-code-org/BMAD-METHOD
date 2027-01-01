"""Snapshot renderer tests against the current install layout and shipped skills.

Host skills live outside `_bmad/`. `_bmad/` is the project runtime setup
materializes: shared scripts, team config, custom overlays, and published
snapshots. Call `render()` for the success path. Use the installed CLI for
the agent-facing dispatch/HALT contract and for anything that needs a
separate process.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from helpers import chmod

SCRIPTS_SRC = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"
REPO = SCRIPTS_SRC.parents[3]
SKILLS_SRC = REPO / "skills"
CONFIG_TEMPLATE = (SCRIPTS_SRC.parent / "assets" / "config.template.toml").read_text(encoding="utf-8")
SHARED_SCRIPTS = (
    "bmod_utils.py",
    "config_utils.py",
    "render_skill.py",
    "resolve_config.py",
    "resolve_customization.py",
    "setup_check.py",
)
SHIPPED_SKILLS = ("bmad-agent-dev", "bmad-code-review")
RENDERED_SKILLS = (
    *SHIPPED_SKILLS,
    "bmad-walkthrough",
    "bmad-retrospective",
    "bmad-agent-po",
)
COMPILE_TOKEN = re.compile(
    r"\{\{\s*(?:config|workflow|agent)\.|\{\{\s*(?:rendered\(|initiative_folder|(?:(?:conversation|document)_)?language_guidance)|\{%"
)

sys.path.insert(0, str(SCRIPTS_SRC))
import render_skill as rs  # noqa: E402


def _team_config(project: Path) -> str:
    return CONFIG_TEMPLATE.replace("{directory_name}", project.name)


def _copy_skill(dest: Path, name: str) -> Path:
    shutil.copytree(
        next(SKILLS_SRC.glob(f"*/{name}")),
        dest,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    return dest


def _files(directory: Path) -> dict[str, bytes]:
    files = {
        path.relative_to(directory).as_posix(): path.read_bytes() for path in directory.rglob("*") if path.is_file()
    }
    return dict(sorted(files.items()))


def _markdown(directory: Path) -> str:
    return "\n".join(content.decode("utf-8") for name, content in _files(directory).items() if name.endswith(".md"))


def _namespace_dir(project: Path, skill_name: str) -> Path:
    resolved = project.resolve()
    root_hash = hashlib.sha256(str(resolved).encode("utf-8")).hexdigest()[:12]
    return resolved / "_bmad" / "render" / skill_name / root_hash


class PublishInternalsTests(unittest.TestCase):
    """Corruption and reuse branches of `_publish` without rendering a whole skill."""

    def test_identical_publish_reuses_and_rejects_each_corruption_mode(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            dest = Path(temp_dir) / "generation"
            outputs = {"workflow.md": b"hello\n"}
            manifest = {
                "schema_version": 1,
                "outputs": {"workflow.md": rs._hash_bytes(b"hello\n")},
            }
            rs._publish(dest, outputs, manifest)
            rs._publish(dest, outputs, manifest)
            self.assertEqual((dest / "workflow.md").read_bytes(), b"hello\n")

            with self.assertRaisesRegex(rs.RenderError, "collision or corruption"):
                rs._publish(dest, outputs, {**manifest, "extra": True})

            (dest / "Thumbs.db").write_bytes(b"stray")
            rs._publish(dest, outputs, manifest)
            self.assertEqual((dest / "Thumbs.db").read_bytes(), b"stray")

            (dest / "workflow.md").unlink()
            with self.assertRaisesRegex(
                rs.RenderError, rf"missing rendered files: workflow\.md in {re.escape(str(dest))}"
            ):
                rs._publish(dest, outputs, manifest)

            (dest / "workflow.md").write_bytes(b"hello\ncorrupt")
            with self.assertRaisesRegex(rs.RenderError, "hash mismatch"):
                rs._publish(dest, outputs, manifest)
            (dest / "workflow.md").write_bytes(b"hello\n")

            (dest / "manifest.json").write_text("{", encoding="utf-8")
            with self.assertRaisesRegex(rs.RenderError, "corrupt existing"):
                rs._publish(dest, outputs, manifest)

    def test_a_path_past_the_windows_limit_names_the_cause(self):
        manifest = {"schema_version": 1, "outputs": {"workflow.md": rs._hash_bytes(b"hello\n")}}
        too_long = "C:/" + "x" * rs._WINDOWS_PATH_LIMIT
        failure = FileNotFoundError(2, "No such file or directory", too_long)
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(Path, "write_bytes", side_effect=failure):
            with mock.patch.object(rs, "_WINDOWS", True):
                with self.assertRaisesRegex(rs.RenderError, "No such file or directory.*enable Windows long paths"):
                    rs._publish(Path(temp_dir) / "generation", {"workflow.md": b"hello\n"}, manifest)
            with mock.patch.object(rs, "_WINDOWS", False), self.assertRaises(FileNotFoundError):
                rs._publish(Path(temp_dir) / "generation", {"workflow.md": b"hello\n"}, manifest)
        # Another error on a long path keeps its own cause.
        disk_full = OSError(28, "No space left on device", too_long)
        with tempfile.TemporaryDirectory() as temp_dir, mock.patch.object(Path, "write_bytes", side_effect=disk_full):
            with mock.patch.object(rs, "_WINDOWS", True), self.assertRaisesRegex(OSError, "No space left on device"):
                rs._publish(Path(temp_dir) / "generation", {"workflow.md": b"hello\n"}, manifest)

    @unittest.skipIf(sys.platform == "win32", "POSIX mode bits")
    def test_new_generation_gets_the_umask_mode(self):
        manifest = {"schema_version": 1, "outputs": {"workflow.md": rs._hash_bytes(b"hello\n")}}
        for umask, expected in ((0o022, 0o755), (0o027, 0o750)):
            with self.subTest(umask=oct(umask)), tempfile.TemporaryDirectory() as temp_dir:
                dest = Path(temp_dir) / "generation"
                previous = os.umask(umask)
                try:
                    rs._publish(dest, {"workflow.md": b"hello\n"}, manifest)
                finally:
                    os.umask(previous)
                self.assertEqual(dest.stat().st_mode & 0o777, expected)

    @unittest.skipIf(sys.platform == "win32", "POSIX mode bits")
    def test_new_generation_keeps_the_setgid_bit_a_shared_parent_gives(self):
        manifest = {"schema_version": 1, "outputs": {"workflow.md": rs._hash_bytes(b"hello\n")}}
        with tempfile.TemporaryDirectory() as temp_dir:
            shared = Path(temp_dir) / "shared"
            shared.mkdir()
            shared.chmod(0o2775)
            probe = shared / "probe"
            probe.mkdir()
            rs._publish(shared / "generation", {"workflow.md": b"hello\n"}, manifest)
            setgid = (shared / "generation").stat().st_mode & 0o2000
            self.assertEqual(setgid, probe.stat().st_mode & 0o2000)


class RenderSkillTests(unittest.TestCase):
    def _workspace(
        self,
        *,
        name: str = "project",
        shared_bmad: Path | None = None,
        config: str | None = None,
    ) -> SimpleNamespace:
        outer = Path(tempfile.mkdtemp(prefix="bmad-render-"))
        self.addCleanup(shutil.rmtree, outer, True)
        project = outer / name
        project.mkdir(parents=True)
        (project / "nested" / "cwd").mkdir(parents=True)
        if shared_bmad is None:
            bmad = project / "_bmad"
            scripts = bmad / "scripts"
            scripts.mkdir(parents=True)
            for script in SHARED_SCRIPTS:
                shutil.copy2(SCRIPTS_SRC / script, scripts / script)
            (bmad / "custom").mkdir()
            (bmad / "config.toml").write_text(
                config if config is not None else _team_config(project),
                encoding="utf-8",
            )
        else:
            (project / "_bmad").symlink_to(shared_bmad)
            bmad = shared_bmad
        return SimpleNamespace(outer=outer, project=project, bmad=bmad)

    def _skill(self, ws: SimpleNamespace, name: str) -> Path:
        return _copy_skill(ws.outer / "skills" / name, name)

    def _cli(
        self,
        project: Path,
        skill: Path,
        *,
        cwd: Path | None = None,
        args: tuple[str, ...] = (),
        timeout: float | None = None,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                str(project / "_bmad" / "scripts" / "render_skill.py"),
                "--project-root",
                str(project),
                "--skill",
                str(skill),
                *args,
            ],
            cwd=cwd or project,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
            timeout=timeout,
        )

    def _entry(self, result: subprocess.CompletedProcess[str], project: Path, skill: Path) -> Path:
        """The CLI prints the rendered workflow; return the one published workflow.md it printed."""
        self.assertEqual(result.returncode, 0, msg=result.stdout + result.stderr)
        self.assertFalse(result.stdout.startswith("HALT:"), msg=result.stdout)
        printed = [
            path
            for path in _namespace_dir(project, skill.name).glob("*/workflow.md")
            if path.read_text(encoding="utf-8") == result.stdout
        ]
        self.assertEqual(len(printed), 1, msg=result.stdout)
        output = printed[0]
        self.assertTrue(output.is_absolute())
        return output

    def _assert_rendered(self, workflow: Path, project: Path, skill_name: str) -> Path:
        snap = workflow.parent
        self.assertEqual(workflow.name, "workflow.md")
        self.assertIn(f"{os.sep}render{os.sep}{skill_name}{os.sep}", str(workflow))
        self.assertFalse((snap / "SKILL.md").exists())
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["project_root"], str(project.resolve()))
        self.assertEqual(manifest["skill"], skill_name)
        actual = _files(snap)
        expected = [*manifest["outputs"], "manifest.json"]
        self.assertEqual(sorted(actual), sorted(expected))
        for name, digest in manifest["outputs"].items():
            self.assertEqual(rs._hash_bytes(actual[name]), digest, name)
        markdown = _markdown(snap)
        self.assertIsNone(COMPILE_TOKEN.search(markdown), markdown)
        self.assertNotIn("{skill-root}", markdown)
        if skill_name != "bmad-retrospective":
            artifacts = (project.resolve() / "_bmad-output").as_posix()
            self.assertIn(artifacts, markdown)
        return snap

    def _fixture_skill(self, ws: SimpleNamespace, defaults: str, workflow: str, **sources: str) -> Path:
        skill = ws.outer / "skills" / "fixture"
        skill.mkdir(parents=True)
        (skill / "customize.toml").write_text(defaults, encoding="utf-8")
        for name, content in {"workflow.md": workflow, **sources}.items():
            (skill / name).write_text(content, encoding="utf-8")
        return skill

    def _assert_halt(self, result: subprocess.CompletedProcess[str], ws: SimpleNamespace) -> None:
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(result.stdout.startswith("HALT:"), result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertFalse((ws.bmad / "render").exists())

    def test_invocation_precedence_flag_order_and_persistent_isolation(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = "shipped"\n', "{{ workflow.message }}\n")
        project_file = ws.bmad / "custom" / "fixture.toml"
        user_file = ws.bmad / "custom" / "fixture.user.toml"
        override_file = ws.project / "nested" / "cwd" / "invocation.toml"
        project_file.write_text('[workflow]\nmessage = "project"\n', encoding="utf-8")
        user_file.write_text('[workflow]\nmessage = "user"\n', encoding="utf-8")
        override_file.write_text('[workflow]\nmessage = "file"\n', encoding="utf-8")
        original = {
            path: path.read_bytes() for path in (project_file, user_file, override_file, skill / "customize.toml")
        }
        baseline = rs.render(ws.project, skill)
        self.assertEqual(baseline.read_text(), "user\n")
        from_file = rs.render(ws.project, skill, overrides=override_file)
        self.assertEqual(from_file.read_text(), "file\n")
        expected = None
        for args in (
            (
                "--set",
                "workflow.message=command = wins",
                "--overrides",
                "invocation.toml",
            ),
            (
                "--overrides",
                "invocation.toml",
                "--set",
                "workflow.message=command = wins",
            ),
        ):
            entry = self._entry(self._cli(ws.project, skill, cwd=override_file.parent, args=args), ws.project, skill)
            self.assertEqual(entry.read_text(), "command = wins\n")
            if expected is not None:
                self.assertEqual(entry, expected)
            expected = entry
        self.assertEqual(rs.render(ws.project, skill), baseline)
        for path, content in original.items():
            self.assertEqual(path.read_bytes(), content)
        user_file.unlink()
        self.assertEqual(rs.render(ws.project, skill).read_text(), "project\n")
        project_file.unlink()
        self.assertEqual(rs.render(ws.project, skill).read_text(), "shipped\n")

    def test_equivalent_invocation_forms_merge_structures_and_reuse_rendered(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            '[workflow]\nfacts = ["base"]\n[workflow.details]\nlabel = "base"\nkept = "kept"\n'
            '[[workflow.layers]]\nid = "a"\nname = "A"\ninstruction = "original"\n',
            "{{ workflow.facts }}\n{{ workflow.details.label }} {{ workflow.details.kept }}\n{{ workflow.layers }}\n",
        )
        override = ws.project / "overrides.toml"
        override.write_text(
            '[workflow]\nfacts = ["added"]\ndetails = { label = "changed" }\n'
            'layers = [{ id = "a", name = "Replaced", instruction = "replacement" }, '
            '{ id = "b", instruction = "new" }]\n',
            encoding="utf-8",
        )
        file_entry = rs.render(ws.project, skill, overrides=override)
        command_entry = rs.render(
            ws.project,
            skill,
            assignments=[
                'workflow.facts=["added"]',
                'workflow.details={ label = "changed" }',
                'workflow.layers=[{ id = "a", name = "Replaced", instruction = "replacement" }, '
                '{ id = "b", instruction = "new" }]',
            ],
        )
        self.assertEqual(file_entry, command_entry)
        self.assertEqual(_files(file_entry.parent), _files(command_entry.parent))
        content = command_entry.read_text()
        self.assertIn("- base\n- added", content)
        self.assertIn("changed kept", content)
        self.assertIn("Replaced (`a`)", content)
        self.assertIn("b (`b`)", content)
        self.assertNotIn("original", content)
        combined = rs.render(ws.project, skill, overrides=override, assignments=['workflow.facts=["command"]'])
        self.assertIn("- base\n- added\n- command", combined.read_text())

    def test_string_assignment_syntax_and_conflicting_paths_halt(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = "base"\n', "{{ workflow.message }}")
        for assignment, expected in (
            ("workflow.message=words = more words", "words = more words"),
            ('workflow.message="line\\nnext"', "line\nnext"),
            ("workflow.message='literal = text'", "literal = text"),
            ("workflow.message=", ""),
        ):
            with self.subTest(assignment=assignment):
                # The nonempty shipped default deliberately rejects empty prose.
                if not expected:
                    with self.assertRaisesRegex(rs.RenderError, "must not be empty"):
                        rs.render(ws.project, skill, assignments=[assignment])
                else:
                    self.assertEqual(rs.render(ws.project, skill, assignments=[assignment]).read_text(), expected)
        for assignments in (
            ["workflow.message=first", "workflow.message=second"],
            ['workflow={ message = "table" }', "workflow.message=child"],
            ["workflow.message=child", 'workflow={ message = "table" }'],
        ):
            with self.subTest(assignments=assignments):
                with self.assertRaisesRegex(rs.RenderError, "conflicts with earlier --set"):
                    rs.render(ws.project, skill, assignments=assignments)

    def test_undeclared_persistent_key_halts_and_unread_declared_key_renders(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = "base"\nunread = "base"\n', "{{ workflow.message }}")
        team = ws.bmad / "custom" / f"{skill.name}.toml"
        user = ws.bmad / "custom" / f"{skill.name}.user.toml"
        # A declared key this render never reads is still a valid persistent override.
        user.write_text('[workflow]\nunread = "changed"\n', encoding="utf-8")
        self.assertEqual(rs.render(ws.project, skill).read_text(), "base")
        generations = set((ws.bmad / "render" / skill.name).rglob("manifest.json"))
        for layer, content, expected in (
            (
                user,
                '[workflow]\nmessage = "ok"\nmesage = "typo"\n',
                r"user\.toml sets keys fixture does not declare: workflow\.mesage$",
            ),
            (
                team,
                '[[workflow.review_layers]]\nid = "stale"\nname = "Stale"\ninstruction = "x"\n',
                r"workflow\.review_layers$",
            ),
            (team, "[workflow.message]\nnested = true\n", r"workflow\.message\.nested$"),
            (team, 'message = "top level"\n', r"does not declare: message$"),
        ):
            with self.subTest(layer=layer.name, content=content):
                layer.write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(rs.RenderError, expected):
                    rs.render(ws.project, skill)
                self.assertEqual(set((ws.bmad / "render" / skill.name).rglob("manifest.json")), generations)
                layer.unlink()

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root bypasses file permission bits")
    def test_render_folder_that_refuses_new_files_halts(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = "shipped"\n', "{{ workflow.message }}\n")
        namespace = _namespace_dir(ws.project, "fixture")
        namespace.mkdir(parents=True)
        chmod(namespace, 0o555, deny="WD,AD")
        self.addCleanup(chmod, namespace, 0o755)

        # The timeout: on Windows, older Pythons' mkdtemp retried here some two
        # billion times, and a hang must fail this test, not the job.
        result = self._cli(ws.project, skill, timeout=60)

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertTrue(result.stdout.startswith("HALT:"), result.stdout)
        self.assertIn("denied", result.stdout.lower())
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertEqual(list(namespace.iterdir()), [])

    def test_the_setup_preflight_reads_only_the_roots_it_is_given(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, "[workflow]\n", "hello\n")
        source = "github:acme/tools/skills"
        (skill / "bmod.toml").write_text(
            f'[skill]\nbmod = "bmod-demo"\nsource = "{source}"\nrequired_skills = ["other-skill"]\n', encoding="utf-8"
        )
        record = skill.parent / "bmod-demo"
        record.mkdir()
        (record / "bmod.toml").write_text(
            f'[bmod]\ncode = "demo"\nversion = "1.0.0"\nupdate_source = "{source}"\nskills = ["fixture"]\n',
            encoding="utf-8",
        )
        elsewhere = ws.outer / "global"
        (elsewhere / "other-skill").mkdir(parents=True)
        (elsewhere / "other-skill" / "SKILL.md").write_text("Other skill", encoding="utf-8")

        self.assertNotIn("setup:", self._cli(ws.project, skill).stderr)
        named = self._cli(ws.project, skill, args=("--root", str(skill.parent)))
        self.assertIn("needs the `other-skill` skill", named.stderr)
        both = self._cli(ws.project, skill, args=("--root", str(skill.parent), "--root", str(elsewhere)))
        self.assertNotIn("setup:", both.stderr)

    def test_invalid_invocation_halts_before_publication(self):
        invalid = (
            ("--set", "workflow.message"),
            ("--set", ".workflow.message=x"),
            ("--set", "workflow.unknown=x"),
            ("--set", 'workflow.message="unterminated'),
            ("--set", "workflow.count=words"),
            # Declared but never reaches a token or condition in this render.
            ("--set", "workflow.count=7"),
            # Consumed, so the consumer rejects the type.
            ("--set", "workflow.items=7"),
            ("--set", "workflow.items=[true]"),
            ("--set", "workflow.count=2\nextra=3"),
            ("--overrides", "missing.toml"),
            ("--overrides",),
            ("--set",),
        )
        for args in invalid:
            with self.subTest(args=args):
                ws = self._workspace()
                skill = self._fixture_skill(
                    ws,
                    '[workflow]\nmessage = "base"\ncount = 1\nitems = ["base"]\n',
                    "{{ workflow.message }} {{ workflow.items }}\n",
                )
                self._assert_halt(self._cli(ws.project, skill, args=args), ws)
        for content in ("[workflow", '[workflow]\nunknown="x"', "[workflow]\ncount=7", "[workflow]\nitems=7"):
            with self.subTest(content=content):
                ws = self._workspace()
                skill = self._fixture_skill(ws, '[workflow]\ncount = 1\nitems = ["base"]\n', "{{ workflow.items }}\n")
                override = ws.project / "bad.toml"
                override.write_text(content, encoding="utf-8")
                self._assert_halt(self._cli(ws.project, skill, args=("--overrides", str(override))), ws)

    def test_agent_table_layers_like_workflow_and_merges_menu_by_code(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            "\n".join(
                [
                    "[agent]",
                    'name = "Sofia"',
                    'title = "Product Owner"',
                    'icon = "🧭"',
                    'role = "Own the backlog."',
                    'persistent_facts = ["shipped fact"]',
                    "[[agent.menu]]",
                    'code = "SPEC"',
                    'description = "Write the spec"',
                    'prompt = "Read `{skill-root}/references/spec.md` fully and follow it."',
                    "[[agent.menu]]",
                    'code = "TICKETS"',
                    'description = "Slice the work"',
                    'skill = "bmad-fixture-a"',
                    "[workflow]",
                    'spec_before = ""',
                    'checks = ["shipped check"]',
                    "",
                ]
            ),
            "{{ agent.icon }} {{ agent.name }}, {{ agent.title }}: {{ agent.role }}\n"
            "{{ agent.persistent_facts }}\n"
            "{% for item in agent.menu %}\n{{ item.code }}: {{ item.description }}\n{% endfor %}\n"
            "{{ agent.menu }}\n{{ workflow.spec_before }}{{ workflow.checks }}\n",
        )
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text(
            "\n".join(
                [
                    "[agent]",
                    'persistent_facts = ["team fact"]',
                    "[[agent.menu]]",
                    'code = "TICKETS"',
                    'description = "Slice the work our way"',
                    'skill = "bmad-fixture-a"',
                    "[workflow]",
                    'checks = ["team check"]',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        (ws.bmad / "custom" / f"{skill.name}.user.toml").write_text(
            '[agent]\npersistent_facts = ["user fact"]\n', encoding="utf-8"
        )
        entry = rs.render(
            ws.project,
            skill,
            assignments=['agent.menu=[{ code = "BOARD", description = "Show the board", skill = "bmad-fixture-a" }]'],
        )
        snap = entry.parent
        self.assertEqual(
            entry.read_text(encoding="utf-8"),
            "🧭 Sofia, Product Owner: Own the backlog.\n"
            "- shipped fact\n- team fact\n- user fact\n"
            "SPEC: Write the spec\nTICKETS: Slice the work our way\nBOARD: Show the board\n"
            "- code: SPEC\n  description: Write the spec\n"
            f"  prompt: Read `{snap.as_posix()}/references/spec.md` fully and follow it.\n"
            "- code: TICKETS\n  description: Slice the work our way\n  skill: bmad-fixture-a\n"
            "- code: BOARD\n  description: Show the board\n  skill: bmad-fixture-a\n"
            "- shipped check\n- team check\n",
        )
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(
            manifest["inputs"]["resolved_values"]["customization.agent.menu"],
            [
                {
                    "code": "SPEC",
                    "description": "Write the spec",
                    "prompt": "Read `{skill-root}/references/spec.md` fully and follow it.",
                },
                {"code": "TICKETS", "description": "Slice the work our way", "skill": "bmad-fixture-a"},
                {"code": "BOARD", "description": "Show the board", "skill": "bmad-fixture-a"},
            ],
        )
        self.assertEqual(
            manifest["inputs"]["resolved_values"]["customization.agent.persistent_facts"],
            ["shipped fact", "team fact", "user fact"],
        )
        for content, expected in (
            ('[[agent.menu]]\ncode = ""\ndescription = "blank"\n', "`code` must not be empty"),
            ('[[agent.menu]]\ncode = "SPEC"\ndescription = 7\n', r"agent\.menu\[0\]\.description must be a string"),
        ):
            with self.subTest(content=content):
                (ws.bmad / "custom" / f"{skill.name}.user.toml").write_text(content, encoding="utf-8")
                with self.assertRaisesRegex(ValueError, expected):
                    rs.render(ws.project, skill)
        # Layers merge by code, so only the shipped default can carry a duplicate.
        shipped_duplicate = self._workspace()
        duplicate = self._fixture_skill(
            shipped_duplicate,
            '[[agent.menu]]\ncode = "SPEC"\ndescription = "one"\n[[agent.menu]]\ncode = "SPEC"\ndescription = "two"\n',
            "{{ agent.menu }}\n",
        )
        with self.assertRaisesRegex(rs.RenderError, r"duplicate customization\.agent\.menu code `SPEC`"):
            rs.render(shipped_duplicate.project, duplicate)

    def test_undefined_agent_name_halts_with_source_location(self):
        ws = self._workspace()
        defaults = '[agent]\nname = "Sofia"\n[workflow]\nmessage = "base"\n'
        skill = self._fixture_skill(ws, defaults, "ok\n{{ agent.missing }}\n")
        result = self._cli(ws.project, skill)
        self._assert_halt(result, ws)
        self.assertEqual(result.stdout, "HALT: workflow.md:2: missing customization parameter `agent.missing`\n")
        (skill / "workflow.md").write_text("{{ agent.name }}\n", encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, "missing customization parameter `agent.title`"):
            rs.render(ws.project, skill, assignments=["agent.title=PO"])
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text('[agent]\ntitle = "PO"\n', encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, r"fixture\.toml sets keys fixture does not declare: agent\.title$"):
            rs.render(ws.project, skill)

    def test_skill_without_agent_table_renders_as_before_and_rejects_agent_references(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = "shipped"\n', "{{ workflow.message }}\n")
        entry = rs.render(ws.project, skill)
        self.assertEqual(entry.read_text(encoding="utf-8"), "shipped\n")
        manifest = json.loads((entry.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["inputs"]["resolved_values"], {"customization.workflow.message": "shipped"})
        (skill / "workflow.md").write_text("{{ workflow.message }} {{ agent.name }}\n", encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, r"^workflow\.md:1: missing customization parameter `agent\.name`$"):
            rs.render(ws.project, skill)
        (skill / "workflow.md").write_text("{{ workflow.message }} {{ workflow.name }}\n", encoding="utf-8")
        with self.assertRaisesRegex(
            rs.RenderError, r"^workflow\.md:1: missing customization parameter `workflow\.name`$"
        ):
            rs.render(ws.project, skill)
        (skill / "customize.toml").unlink()
        (skill / "workflow.md").write_text("{{ agent.name }}\n", encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, r"^workflow\.md:1: `agent\.name` requires customize\.toml$"):
            rs.render(ws.project, skill)

    def test_nested_conditions_omit_files_and_do_not_resolve_excluded_expressions(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            '[workflow]\nchoice = "left"\nenabled = true\n',
            '{% if workflow.choice == "left" %}\nLeft {{ rendered("left.md") }}\n'
            "{% if workflow.enabled %}\nEnabled\n{% else %}\n"
            '{{ config.missing }} {{ workflow.missing }} {{ rendered("missing.md") }}\n{% endif %}\n'
            '{% else %}\nRight {{ rendered("right.md") }}\n{% endif %}\n',
            **{
                "left.md": '{% if workflow.choice == "left" %}\nLeft detail\n{% endif %}\n',
                "right.md": '\n{% if workflow.choice != "left" %}\nRight detail\n{% endif %}\n',
            },
        )
        left = rs.render(ws.project, skill)
        before = _files(left.parent)
        # Standalone tag lines leave no blank lines behind.
        self.assertEqual(left.read_text(), f"Left {(left.parent / 'left.md').as_posix()}\nEnabled\n")
        self.assertEqual((left.parent / "left.md").read_text(), "Left detail\n")
        self.assertFalse((left.parent / "right.md").exists())
        right = rs.render(ws.project, skill, assignments=["workflow.choice=right"])
        self.assertNotEqual(left, right)
        self.assertEqual(right.read_text(), f"Right {(right.parent / 'right.md').as_posix()}\n")
        self.assertFalse((right.parent / "left.md").exists())
        self.assertTrue((right.parent / "right.md").exists())
        self.assertEqual(before, _files(left.parent))
        self.assertEqual(left, rs.render(ws.project, skill))
        manifest = json.loads((left.parent / "manifest.json").read_text())
        self.assertEqual(
            manifest["inputs"]["resolved_values"],
            {
                "customization.workflow.choice": "left",
                "customization.workflow.enabled": True,
            },
        )
        self.assertIn("right.md", manifest["inputs"]["source_sha256"])
        self.assertNotIn("right.md", manifest["outputs"])
        (skill / "right.md").write_text((skill / "right.md").read_text().replace("Right detail", "Changed detail"))
        self.assertNotEqual(left, rs.render(ws.project, skill))

    def test_typed_scalar_condition_inputs_identify_generations_even_for_identical_output(self):
        for default, condition, override in (
            ("true", "workflow.value == true", "false"),
            ("1", "workflow.value == 1", "2"),
            ("1.5", "workflow.value == 1.5", "2.5"),
            ('"one"', 'workflow.value == "one"', '"two"'),
            ("2026-09-07", 'workflow.value|string == "2026-09-07"', "2026-09-08"),
        ):
            with self.subTest(default=default):
                ws = self._workspace()
                skill = self._fixture_skill(
                    ws,
                    f"[workflow]\nvalue = {default}\n",
                    f"{{% if {condition} %}}\nSame\n{{% else %}}\nSame\n{{% endif %}}\n",
                )
                before = rs.render(ws.project, skill)
                after = rs.render(ws.project, skill, assignments=[f"workflow.value={override}"])
                self.assertEqual(before.read_bytes(), after.read_bytes())
                self.assertNotEqual(before, after)
                self.assertEqual(after, rs.render(ws.project, skill, assignments=[f"workflow.value={override}"]))

    def test_loops_iterate_list_values_and_direct_insertion_keeps_markdown_forms(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            '[workflow]\nfacts = ["one", "two"]\n[[workflow.layers]]\nid = "a"\nname = "A"\n'
            'instruction = "Read {skill-root}/a.md"\n[[workflow.layers]]\nid = "b"\ninstruction = ""\n',
            "{% for fact in workflow.facts %}\n* {{ fact }}\n{% endfor %}\n{{ workflow.facts }}\n"
            "{% for layer in workflow.layers if layer.instruction %}\n{{ layer.id }}: {{ layer.instruction }}\n"
            "{% endfor %}\n{{ workflow.layers }}\n",
        )
        entry = rs.render(ws.project, skill)
        snap = entry.parent
        self.assertEqual(
            entry.read_text(),
            f"* one\n* two\n- one\n- two\na: Read {snap.as_posix()}/a.md\n#### A (`a`)\n\nRead {snap.as_posix()}/a.md\n",
        )
        manifest = json.loads((snap / "manifest.json").read_text())
        self.assertEqual(
            manifest["inputs"]["resolved_values"],
            {
                "customization.workflow.facts": ["one", "two"],
                "customization.workflow.layers": [
                    {"id": "a", "name": "A", "instruction": "Read {skill-root}/a.md"},
                    {"id": "b", "name": "b", "instruction": ""},
                ],
            },
        )

    def test_template_errors_report_source_location_and_halt(self):
        templates = (
            '{% if workflow.value == "one" %}\ntext\n',
            "{% else %}\n",
            "{% endif %}\n",
            "{% if %}\n{% endif %}\n",
            "{{ workflow.value\n",
            "{{ workflow.unknown }}\n",
            "{{ nothing }}\n",
            "{{ workflow }}\n",
            "{{ config }}\n",
            "{{ config.nothing }}\n",
            "{{ config.core.nothing }}\n",
            "{{ workflow.items.missing }}\n",
            "{% for item in workflow.value %}{{ item }}{% endfor %}\n",
            "{% for item in workflow.count %}{{ item }}{% endfor %}\n",
            '{{ rendered("missing.md") }}\n',
            "{{ rendered(workflow.items) }}\n",
            '{{ halt("rejected") }}\n',
        )
        for template in templates:
            with self.subTest(template=template):
                ws = self._workspace()
                skill = self._fixture_skill(ws, '[workflow]\nvalue = "one"\ncount = 1\nitems = []\n', f"ok\n{template}")
                result = self._cli(ws.project, skill)
                self._assert_halt(result, ws)
                self.assertRegex(result.stdout, r"^HALT: workflow\.md:\d+: ")
        ws = self._workspace()
        skill = self._fixture_skill(
            ws, '[workflow]\nvalue = "one"\n', "entry\n", **{"detail.md": "\n\n{{ nothing }}\n"}
        )
        with self.assertRaisesRegex(rs.RenderError, r"^detail\.md:3: 'nothing' is undefined$"):
            rs.render(ws.project, skill)
        (skill / "detail.md").write_text("{{ workflow.missing }}\n", encoding="utf-8")
        with self.assertRaisesRegex(
            rs.RenderError, r"^detail\.md:1: missing customization parameter `workflow\.missing`$"
        ):
            rs.render(ws.project, skill)
        guard = '{% if workflow.value not in ("two", "three") %}{{ halt("value must be two or three, not " ~ workflow.value) }}{% endif %}\n'
        (skill / "detail.md").write_text(guard + "kept\n", encoding="utf-8")
        with self.assertRaisesRegex(rs.RenderError, r"^detail\.md:1: value must be two or three, not one$"):
            rs.render(ws.project, skill)
        self.assertEqual(
            _files(rs.render(ws.project, skill, assignments=["workflow.value=two"]).parent)["detail.md"], b"kept\n"
        )

    def test_excluded_entry_and_surviving_reference_to_excluded_file_halt(self):
        for workflow in (
            "{% if workflow.enabled == false %}\nExcluded\n{% endif %}\n",
            'Read {{ rendered("detail.md") }}\n',
        ):
            with self.subTest(workflow=workflow):
                ws = self._workspace()
                skill = self._fixture_skill(
                    ws,
                    "[workflow]\nenabled = true\n",
                    workflow,
                    **{"detail.md": "{% if workflow.enabled == false %}\nExcluded\n{% endif %}\n"},
                )
                self._assert_halt(self._cli(ws.project, skill), ws)

    def test_raw_blocks_keep_agent_placeholders_verbatim(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            "[workflow]\n",
            "epic: {% raw %}{{epic_number}}{% endraw +%}\nnext {% raw %}{{prev}}{% endraw %} {{ '{%' }} done\n",
        )
        self.assertEqual(rs.render(ws.project, skill).read_text(), "epic: {{epic_number}}\nnext {{prev}} {% done\n")

    def test_invocation_prose_keeps_template_syntax_opaque(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, '[workflow]\nmessage = ""\n', "{{ workflow.message }}\n")
        literal = "{% if workflow.missing %}\n{{ workflow.missing }} {{ config.missing }} {# note #}\n{% endif %}"
        literal += '\n{{ rendered("missing.md") }} {skill-root}/detail.md'
        entry = rs.render(ws.project, skill, assignments=[f"workflow.message={literal}"])
        self.assertEqual(entry.read_text(), literal.replace("{skill-root}", entry.parent.as_posix()) + "\n")

    def test_jinja2_version_is_part_of_the_generation_identity(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, "[workflow]\n", "stable\n")
        original = rs.render(ws.project, skill)
        manifest = json.loads((original.parent / "manifest.json").read_text())
        self.assertEqual(manifest["inputs"]["jinja2_version"], rs.jinja2.__version__)
        with mock.patch.object(rs.jinja2, "__version__", "0.0.0"):
            changed = rs.render(ws.project, skill)
        self.assertNotEqual(changed, original)
        self.assertEqual(changed.read_bytes(), original.read_bytes())
        self.assertTrue(original.exists())

    def test_shipped_skills_publish_root_bound_snapshots(self):
        for name in SHIPPED_SKILLS:
            with self.subTest(name):
                ws = self._workspace()
                skill = self._skill(ws, name)
                review = "medium" if name == "bmad-agent-dev" else "high"
                workflow = rs.render(ws.project, skill, assignments=[f"workflow.review={review}"])
                snap = self._assert_rendered(workflow, ws.project, name)
                expected = (
                    snap / "references" / "review-two-pass.md"
                    if name == "bmad-agent-dev"
                    else snap / "references" / "review-high-protocol.md"
                )
                self.assertTrue(expected.is_file())
                self.assertIn(expected.as_posix(), _markdown(snap))

    def test_rendered_skills_publish_snapshots_without_skill_root(self):
        for name in RENDERED_SKILLS:
            with self.subTest(name):
                ws = self._workspace()
                skill = self._skill(ws, name)
                workflow = rs.render(ws.project, skill)
                self._assert_rendered(workflow, ws.project, name)

    def test_eval_results_markdown_is_never_a_render_source(self):
        name = RENDERED_SKILLS[0]
        ws = self._workspace()
        skill = self._skill(ws, name)
        report = skill / ".eval-results" / "run" / "transcript.md"
        report.parent.mkdir(parents=True)
        report.write_text("{{ undefined_token }}\n", encoding="utf-8")
        workflow = rs.render(ws.project, skill)
        self._assert_rendered(workflow, ws.project, name)
        manifest = (workflow.parent / "manifest.json").read_text(encoding="utf-8")
        self.assertNotIn(".eval-results", json.dumps(json.loads(manifest)))

    def test_language_reminders_track_only_their_resolved_setting(self):
        ws = self._workspace()
        custom = ws.bmad / "custom"
        user = custom / "config.user.toml"
        team = custom / "config.toml"
        team.write_text('[core]\ndocument_output_language = "Français"\n', encoding="utf-8")
        user.write_text('[core]\ncommunication_language = "Deutsch"\n', encoding="utf-8")
        skill = self._fixture_skill(ws, "[workflow]\n", "{{ document_language_guidance }}")
        first = rs.render(ws.project, skill)
        self.assertIn("Français", first.read_text(encoding="utf-8"))
        self.assertNotIn("Deutsch", first.read_text(encoding="utf-8"))
        user.write_text('[core]\ncommunication_language = "日本語"\n', encoding="utf-8")
        self.assertEqual(first, rs.render(ws.project, skill))
        (skill / "workflow.md").write_text("{{ conversation_language_guidance }}", encoding="utf-8")
        reply = rs.render(ws.project, skill)
        self.assertIn("日本語", reply.read_text(encoding="utf-8"))
        self.assertNotIn("Français", reply.read_text(encoding="utf-8"))
        user.unlink()
        self.assertNotEqual(reply, rs.render(ws.project, skill))

    def test_language_source_changes_refresh_the_render_without_exposing_paths(self):
        ws = self._workspace()
        custom = ws.bmad / "custom"
        settings = '[core]\ndocument_output_language = "Français"\n'
        (custom / "config.toml").write_text(settings, encoding="utf-8")
        skill = self._fixture_skill(ws, "[workflow]\n", "{{ language_guidance }}")
        team = rs.render(ws.project, skill)
        self.assertIn("team", team.read_text(encoding="utf-8"))
        user = custom / "config.user.toml"
        user.write_text(settings, encoding="utf-8")
        personal = rs.render(ws.project, skill)
        self.assertNotEqual(team, personal)
        body = personal.read_text(encoding="utf-8")
        self.assertIn('"Français" (personal setting)', body)
        self.assertNotIn("team", body)
        self.assertNotIn(str(user), body)
        user.unlink()
        self.assertEqual(team, rs.render(ws.project, skill))

    def test_language_values_reach_workflows_and_writers_and_key_snapshots(self):
        ws = self._workspace()
        custom = ws.bmad / "custom"
        team = custom / "config.toml"
        user = custom / "config.user.toml"
        team.write_text('[core]\ncommunication_language = "Ignored"\n', encoding="utf-8")
        dev = self._skill(ws, "bmad-agent-dev")
        unset = rs.render(ws.project, dev)
        self.assertNotIn("Ignored", unset.read_text(encoding="utf-8"))
        team.write_text('[core]\ndocument_output_language = "English"\n', encoding="utf-8")
        project = rs.render(ws.project, dev)
        self.assertNotEqual(unset, project)
        user.write_text('[core]\ncommunication_language = "Português"\n', encoding="utf-8")
        personal = rs.render(ws.project, dev)
        self.assertNotEqual(project, personal)
        writers = {
            "bmad-agent-dev": "references/spec.md",
            "bmad-agent-po": "references/spec.md",
            "bmad-build": "step-02-plan.md",
            "bmad-build-auto": "step-02-plan.md",
            "bmad-code-review": "references/present-act.md",
        }
        for name in (*RENDERED_SKILLS, "bmad-distill", "bmad-build", "bmad-build-auto"):
            with self.subTest(name=name):
                path = personal if name == dev.name else rs.render(ws.project, self._skill(ws, name))
                for relative in ("workflow.md", writers.get(name, "workflow.md")):
                    body = (path.parent / relative).read_text(encoding="utf-8")
                    self.assertIn("Português", body)
                    self.assertIn("English", body)
        auto = rs.render(ws.project, dev, assignments=["workflow.interactive=false"])
        self.assertIn("Português", (auto.parent / "references/factory-contract.md").read_text(encoding="utf-8"))
        user.unlink()
        self.assertEqual(rs.render(ws.project, dev), project)

    def test_dev_agent_renders_the_active_initiative_branch(self):
        ws = self._workspace()
        (ws.bmad / "custom" / "config.user.toml").write_text(
            '[core]\nactive_initiative = "initiative-checkout"\n', encoding="utf-8"
        )
        skill = self._skill(ws, "bmad-agent-dev")
        snap = self._assert_rendered(rs.render(ws.project, skill), ws.project, "bmad-agent-dev")
        markdown = _markdown(snap)
        folder = (ws.project.resolve() / "_bmad-output" / "initiative-checkout").as_posix()
        self.assertIn(f"`{folder}`", (snap / "references" / "spec.md").read_text(encoding="utf-8"))
        self.assertIn(f"{folder}/<slug>-result.md", markdown)
        self.assertNotIn("no active ticket tree", markdown)

    def test_dev_agent_renders_each_pinned_mode(self):
        for interactive in ("true", "false"):
            for orchestrator in ("false", "true"):
                for review in ("none", "low", "medium", "high"):
                    for review_model in ("", "alt-reviewer-model"):
                        with self.subTest(
                            interactive=interactive,
                            orchestrator=orchestrator,
                            review=review,
                            review_model=review_model,
                        ):
                            ws = self._workspace()
                            skill = self._skill(ws, "bmad-agent-dev")
                            assignments = [
                                f"workflow.interactive={interactive}",
                                f"workflow.orchestrator={orchestrator}",
                                f"workflow.review={review}",
                            ]
                            if review_model:
                                assignments.append(f"workflow.review_model={review_model}")
                            workflow = rs.render(ws.project, skill, assignments=assignments)
                            self._assert_rendered(workflow, ws.project, "bmad-agent-dev")

    def test_dev_agent_defaults_to_interactive_medium_review(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        snap = rs.render(ws.project, skill).parent
        markdown = _markdown(snap)
        self.assertIn("Draft Spec (Interactive)", markdown)
        self.assertIn("Use the review level the user asked for, or `medium` if unspecified:", markdown)
        self.assertNotIn("Reviewer target:", markdown)
        self.assertIn((snap / "references" / "verify-review.md").as_posix(), markdown)
        self.assertIn((snap / "references" / "finalize.md").as_posix(), markdown)
        self.assertNotIn("review-low.md", markdown)
        self.assertIn((snap / "references" / "review-medium.md").as_posix(), markdown)
        self.assertIn((snap / "references" / "review-two-pass.md").as_posix(), markdown)
        self.assertIn((snap / "references" / "review-high.md").as_posix(), markdown)
        self.assertIn((snap / "references" / "review-high-protocol.md").as_posix(), markdown)

    def test_skill_root_binds_bundled_scripts_to_the_installed_skill(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-po")
        snap = self._assert_rendered(rs.render(ws.project, skill), ws.project, "bmad-agent-po")
        markdown = _markdown(snap)
        self.assertIn((skill / "scripts" / "memlog.py").as_posix(), markdown)
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["inputs"]["skill_root"], str(skill.resolve()))
        elsewhere = _copy_skill(ws.outer / "elsewhere" / "bmad-agent-po", "bmad-agent-po")
        other = rs.render(ws.project, elsewhere)
        self.assertNotEqual(other.parent, snap)
        self.assertIn((elsewhere / "scripts" / "memlog.py").as_posix(), _markdown(other.parent))

    def test_non_markdown_assets_are_copied_into_the_generation_and_reached_by_values(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws, '[workflow]\ntemplate = "{skill-root}/assets/x.toml"\n', "{{ workflow.template }}\n"
        )
        asset = skill / "assets" / "x.toml"
        asset.parent.mkdir()
        content = b'# keys\n[[entries]]\nid = 1\ntitle = "\xc3\xa9"\n'
        asset.write_bytes(content)
        workflow = rs.render(ws.project, skill)
        snap = workflow.parent
        copied = snap / "assets" / "x.toml"
        self.assertEqual(copied.read_bytes(), content)
        self.assertEqual(workflow.read_text(encoding="utf-8"), f"{copied.as_posix()}\n")
        manifest = json.loads((snap / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["outputs"]["assets/x.toml"], rs._hash_bytes(content))
        self.assertEqual(manifest["inputs"]["source_sha256"]["assets/x.toml"], rs._hash_bytes(content))
        self.assertEqual(rs.render(ws.project, skill), workflow)
        asset.write_bytes(content + b"\n[[entries]]\nid = 2\n")
        changed = rs.render(ws.project, skill)
        self.assertNotEqual(changed, workflow)
        self.assertEqual((changed.parent / "assets" / "x.toml").read_bytes(), asset.read_bytes())
        self.assertEqual(copied.read_bytes(), content)

    def test_cli_from_nested_cwd_dispatches_one_absolute_workflow(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        workflow = self._entry(self._cli(ws.project, skill, cwd=ws.project / "nested" / "cwd"), ws.project, skill)
        self._assert_rendered(workflow, ws.project, "bmad-agent-dev")
        self.assertFalse((ws.bmad / "scripts" / "__pycache__").exists())
        self.assertFalse((skill / "__pycache__").exists())

    def test_identical_input_and_unreferenced_config_reuse_bytes(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        first = rs.render(ws.project, skill)
        first_files = _files(first.parent)
        self.assertEqual(rs.render(ws.project, skill), first)
        with (ws.bmad / "config.toml").open("a", encoding="utf-8") as handle:
            handle.write('\nunreferenced_value = "ignored"\n')
        self.assertEqual(rs.render(ws.project, skill), first)
        current = _files(first.parent)
        for name, content in first_files.items():
            self.assertEqual(current[name], content, name)

    def test_referenced_config_and_source_changes_publish_new_generations(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        before = rs.render(ws.project, skill)
        before_files = _files(before.parent)
        (ws.bmad / "custom" / "config.toml").write_text(
            '[core]\noutput_folder = "{project-root}/impl-v2"\n',
            encoding="utf-8",
        )
        after_config = rs.render(ws.project, skill)
        self.assertNotEqual(after_config, before)
        self.assertIn("/impl-v2", after_config.read_text(encoding="utf-8"))
        self.assertTrue(before.exists())

        (skill / "references" / "build.md").write_text(
            (skill / "references" / "build.md").read_text(encoding="utf-8") + "\n<!-- effective change -->\n",
            encoding="utf-8",
        )
        after_source = rs.render(ws.project, skill)
        self.assertNotEqual(after_source, after_config)
        current = _files(before.parent)
        for name, content in before_files.items():
            self.assertEqual(current[name], content, name)

    def test_initiative_folder_follows_the_active_initiative_where_a_template_reaches_it(self):
        ws = self._workspace()
        skill = self._fixture_skill(ws, "[workflow]\n", "{{ initiative_folder }}\n")
        user_config = ws.bmad / "custom" / "config.user.toml"
        output_folder = (ws.project.resolve() / "_bmad-output").as_posix()
        unset = rs.render(ws.project, skill)
        self.assertEqual(unset.read_text(encoding="utf-8"), f"{output_folder}\n")
        user_config.write_text('[core]\nactive_initiative = "initiative-checkout"\n', encoding="utf-8")
        active = rs.render(ws.project, skill)
        self.assertNotEqual(active, unset)
        self.assertEqual(active.read_text(encoding="utf-8"), f"{output_folder}/initiative-checkout\n")
        for value, message in (("42", "must be a string"), ('""', "must not be empty")):
            with self.subTest(value=value):
                user_config.write_text(f"[core]\nactive_initiative = {value}\n", encoding="utf-8")
                with self.assertRaisesRegex(rs.RenderError, f"config.core.active_initiative {message}"):
                    rs.render(ws.project, skill)

        (skill / "workflow.md").write_text("plain\n", encoding="utf-8")
        user_config.unlink()
        unreferenced = rs.render(ws.project, skill)
        user_config.write_text('[core]\nactive_initiative = "initiative-checkout"\n', encoding="utf-8")
        self.assertEqual(rs.render(ws.project, skill), unreferenced)

    def test_shared_runtime_keeps_distinct_root_bound_snapshots(self):
        first = self._workspace()
        skill = self._skill(first, "bmad-agent-dev")
        second = self._workspace(name="other", shared_bmad=first.bmad)
        one = rs.render(first.project, skill)
        two = rs.render(second.project, skill)
        self.assertNotEqual(one, two)
        self.assertIn(first.project.resolve().as_posix(), one.read_text(encoding="utf-8"))
        self.assertIn(second.project.resolve().as_posix(), two.read_text(encoding="utf-8"))

    def test_concurrent_cli_renderers_reuse_one_complete_generation(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self._cli(ws.project, skill), range(2)))
        entries = [self._entry(result, ws.project, skill) for result in results]
        self.assertEqual(entries[0], entries[1])
        self.assertTrue((entries[0].parent / "manifest.json").is_file())

    def test_malformed_config_and_customization_halt_without_traceback(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        (ws.bmad / "custom" / "config.toml").write_text("[core\nbad", encoding="utf-8")
        result = self._cli(ws.project, skill)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("HALT:"), result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        self.assertNotIn("Traceback", result.stdout + result.stderr)

        (ws.bmad / "custom" / "config.toml").unlink()
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text("[workflow\nbad", encoding="utf-8")
        result = self._cli(ws.project, skill)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("failed to parse", result.stdout)

    def test_missing_wrong_type_and_non_string_layer_id_halt(self):
        template = _team_config(Path("project"))
        missing = template.replace(
            'output_folder = "{project-root}/_bmad-output"\n',
            "",
        )
        ws = self._workspace(config=missing)
        skill = self._skill(ws, "bmad-agent-dev")
        result = self._cli(ws.project, skill)
        self.assertIn("missing config value", result.stdout)

        wrong = template.replace(
            'output_folder = "{project-root}/_bmad-output"',
            "output_folder = 42",
        )
        ws = self._workspace(config=wrong)
        skill = self._skill(ws, "bmad-agent-dev")
        result = self._cli(ws.project, skill)
        self.assertIn("must be a string", result.stdout)

        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            '[[workflow.lenses]]\nid = "a"\nname = "A"\ninstruction = "check"\n',
            "{% for l in workflow.lenses %}{{ l.id }}{% endfor %}\n",
        )
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text(
            '[[workflow.lenses]]\nid = 42\nname = "bad"\ninstruction = "bad"\n',
            encoding="utf-8",
        )
        result = self._cli(ws.project, skill)
        self.assertIn("identifier `id` must be a string", result.stdout)

    def test_customization_prose_is_not_rescanned_as_source_tokens(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        literal = '{{ rendered("references/build.md") }}'
        compile_literal = "{{ workflow.review }}"
        (ws.bmad / "custom" / f"{skill.name}.user.toml").write_text(
            f"[workflow]\non_complete = 'Preserve {literal} and {compile_literal} as prose'\n",
            encoding="utf-8",
        )
        markdown = _markdown(rs.render(ws.project, skill).parent)
        self.assertIn(literal, markdown)
        self.assertIn(compile_literal, markdown)

    def test_menu_item_override_and_extra_review_lenses_render(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'extra_review_lenses = ["Check tenant isolation on every SQL query"]',
                    "[[agent.menu]]",
                    'code = "REVIEW"',
                    'description = "Team review shortcut"',
                    'skill = "bmad-code-review"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        snap = rs.render(ws.project, skill).parent
        self.assertIn("Team review shortcut", (snap / "workflow.md").read_text(encoding="utf-8"))
        self.assertIn(
            "Check tenant isolation on every SQL query",
            (snap / "references" / "review-two-pass.md").read_text(encoding="utf-8"),
        )
        self.assertIn(
            "Check tenant isolation on every SQL query",
            (snap / "references" / "review-high-protocol.md").read_text(encoding="utf-8"),
        )

    def test_review_layer_override_guard_and_empty_layer_halt(self):
        ws = self._workspace()
        skill = self._fixture_skill(
            ws,
            "\n".join(
                [
                    "[workflow]",
                    'review = "thorough"',
                    "[[workflow.thorough_lenses]]",
                    'id = "blind-hunter"',
                    'name = "Blind Hunter"',
                    'instruction = "Inspect the diff."',
                    "",
                ]
            ),
            "{{ workflow.thorough_lenses }}\n",
        )
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text(
            "\n".join(
                [
                    "[workflow]",
                    'review = "thorough"',
                    "[[workflow.thorough_lenses]]",
                    'id = "blind-hunter"',
                    'name = "Replacement"',
                    'instruction = "Run replacement review."',
                    'when = "the replacement condition holds"',
                    "",
                ]
            ),
            encoding="utf-8",
        )
        review = rs.render(ws.project, skill).read_text(encoding="utf-8")
        self.assertIn("Replacement (`blind-hunter`)", review)
        self.assertIn("Run only when: the replacement condition holds", review)
        self.assertIn("Run replacement review.", review)

        defaults = tomllib.loads((skill / "customize.toml").read_text(encoding="utf-8"))
        disabled = '[workflow]\nreview = "thorough"\n' + "\n".join(
            f'[[workflow.thorough_lenses]]\nid = "{layer["id"]}"\nname = "disabled"\ninstruction = ""\n'
            for layer in defaults["workflow"]["thorough_lenses"]
        )
        (ws.bmad / "custom" / f"{skill.name}.toml").write_text(disabled, encoding="utf-8")
        review = rs.render(ws.project, skill).read_text(encoding="utf-8")
        self.assertIn("No active review layers. HALT", review)

    def test_non_empty_on_complete_override_reaches_both_interactive_and_auto_builds(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        (ws.bmad / "custom" / f"{skill.name}.user.toml").write_text(
            '[workflow]\non_complete = "ON-COMPLETE-SENTINEL {project-root}"\n',
            encoding="utf-8",
        )
        interactive_snap = rs.render(ws.project, skill).parent
        self.assertIn(
            "ON-COMPLETE-SENTINEL {project-root}",
            (interactive_snap / "references" / "finalize.md").read_text(encoding="utf-8"),
        )
        auto_snap = rs.render(ws.project, skill, assignments=["workflow.interactive=false"]).parent
        self.assertIn(
            "ON-COMPLETE-SENTINEL {project-root}",
            (auto_snap / "references" / "finalize.md").read_text(encoding="utf-8"),
        )

    def test_installed_renderer_identity_change_publishes_a_new_generation(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        original = self._entry(self._cli(ws.project, skill), ws.project, skill)
        with (ws.bmad / "scripts" / "render_skill.py").open("a", encoding="utf-8") as handle:
            handle.write("\n# renderer identity change\n")
        changed = self._entry(self._cli(ws.project, skill), ws.project, skill)
        self.assertNotEqual(changed, original)
        self.assertTrue(original.exists())

    def test_convention_only_skill_renders_without_customization(self):
        ws = self._workspace()
        skill = ws.outer / "skills" / "plain-workflow"
        skill.mkdir(parents=True)
        (skill / "workflow.md").write_text('Read `{{ rendered("step.md") }}`.\n', encoding="utf-8")
        (skill / "step.md").write_text("No rendered values required.\n", encoding="utf-8")
        workflow = rs.render(ws.project, skill)
        self.assertIn(f"{os.sep}render{os.sep}plain-workflow{os.sep}", str(workflow))
        self.assertTrue((workflow.parent / "step.md").is_file())
        self.assertIn((workflow.parent / "step.md").as_posix(), workflow.read_text(encoding="utf-8"))

    def test_ambiguous_shorthand_and_source_symlink_escape_halt(self):
        config = _team_config(Path("project")) + '\n[modules.bmm]\noutput_folder = "{project-root}/dup"\n'
        ws = self._workspace(config=config)
        skill = self._fixture_skill(ws, "[workflow]\n", "{{ config.output_folder }}\n")
        result = self._cli(ws.project, skill)
        self.assertIn("ambiguous config value", result.stdout)

        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        outside = ws.outer / "outside.md"
        outside.write_text("outside\n", encoding="utf-8")
        (skill / "workflow.md").unlink()
        (skill / "workflow.md").symlink_to(outside)
        result = self._cli(ws.project, skill)
        self.assertIn("escapes skill directory", result.stdout)

    def test_shorthand_defined_with_equal_values_in_several_modules_resolves(self):
        config = _team_config(Path("project")) + '\n[modules.bmm]\noutput_folder = "{project-root}/_bmad-output"\n'
        ws = self._workspace(config=config)
        skill = self._fixture_skill(ws, "[workflow]\n", "{{ config.output_folder }}\n")
        output_folder = (ws.project.resolve() / "_bmad-output").as_posix()
        self.assertEqual(rs.render(ws.project, skill).read_text(encoding="utf-8"), f"{output_folder}\n")

    def test_shorthand_resolution_treats_only_equal_values_as_one(self):
        root = Path(tempfile.gettempdir())
        equal = {"modules": {"bmm": {"k": "{project-root}/out"}, "gds": {"k": "{project-root}/out"}}}
        self.assertEqual(rs._resolve_short_config(equal, "k", root), ("modules.bmm.k", f"{root.as_posix()}/out"))
        for differing in (
            {"modules": {"bmm": {"k": "a"}, "gds": {"k": "b"}}},
            {"modules": {"bmm": {"k": "a"}, "gds": {"k": "a"}, "cis": {"k": "b"}}},
            {"modules": {"bmm": {"k": 1}, "gds": {"k": True}}},
        ):
            with self.assertRaisesRegex(rs.RenderError, "ambiguous config value `k`"):
                rs._resolve_short_config(differing, "k", root)

    def test_the_project_name_stays_out_of_the_snapshot_path(self):
        ws = self._workspace(name="project-" + ("x" * 100))
        skill = self._skill(ws, "bmad-agent-dev")
        workflow = rs.render(ws.project, skill)
        self.assertEqual(workflow.parent.parent, _namespace_dir(ws.project, skill.name))
        self.assertNotIn("xxx", workflow.relative_to(ws.project.resolve()).as_posix())
        manifest = json.loads((workflow.parent / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["project_slug"], "project-" + "x" * 72)

    def test_snapshot_paths_stay_opaque_when_the_project_name_looks_like_tokens(self):
        ws = self._workspace(name="{{ workflow.on_complete }}-{{ config.output_folder }}")
        skill = self._skill(ws, "bmad-agent-dev")
        workflow = rs.render(ws.project, skill)
        text = workflow.read_text(encoding="utf-8")
        match = re.search(r"`([^`]*references/build\.md)`", text)
        self.assertIsNotNone(match, text)
        self.assertTrue(match.group(1).startswith(ws.project.resolve().as_posix()))
        self.assertTrue(Path(match.group(1)).is_file())

    def test_publication_failure_does_not_dispatch_or_alter_another_root(self):
        stable = self._workspace()
        skill = self._skill(stable, "bmad-agent-dev")
        original = rs.render(stable.project, skill)
        original_files = _files(original.parent)
        broken = self._workspace(name="broken", shared_bmad=stable.bmad)
        namespace = _namespace_dir(broken.project, skill.name)
        namespace.parent.mkdir(parents=True, exist_ok=True)
        namespace.write_text("not a directory\n", encoding="utf-8")
        result = self._cli(broken.project, skill)
        self.assertNotEqual(result.returncode, 0)
        self.assertTrue(result.stdout.startswith("HALT:"), result.stdout)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        current = _files(original.parent)
        for name, content in original_files.items():
            self.assertEqual(current[name], content, name)

    def test_corrupt_existing_destination_is_never_overwritten(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        workflow = rs.render(ws.project, skill)
        workflow.write_text(workflow.read_text(encoding="utf-8") + "corrupt", encoding="utf-8")
        result = self._cli(ws.project, skill)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("hash mismatch", result.stdout)
        self.assertTrue(workflow.read_text(encoding="utf-8").endswith("corrupt"))

    def test_stray_file_in_generation_is_ignored_and_missing_output_is_named(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        workflow = rs.render(ws.project, skill)
        stray = workflow.parent / "Thumbs.db"
        stray.write_bytes(b"explorer")
        result = self._cli(ws.project, skill)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(result.stdout, workflow.read_text(encoding="utf-8"))
        self.assertEqual(stray.read_bytes(), b"explorer")

        workflow.unlink()
        result = self._cli(ws.project, skill)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(len(result.stdout.splitlines()), 1, result.stdout)
        self.assertNotIn("Traceback", result.stdout + result.stderr)
        self.assertIn(f"missing rendered files: workflow.md in {workflow.parent}", result.stdout)
        self.assertIn("deleting that folder is safe", result.stdout)
        self.assertFalse(workflow.exists())

    def _run_raw_cli(
        self,
        script: Path,
        args: tuple[str, ...],
        *,
        cwd: Path,
        home: Path | None = None,
    ) -> subprocess.CompletedProcess[str]:
        env = os.environ.copy()
        if home is not None:
            env["HOME"] = str(home)
            env["USERPROFILE"] = str(home)
        return subprocess.run(
            [sys.executable, str(script), *args],
            cwd=cwd,
            env=env,
            text=True,
            encoding="utf-8",
            capture_output=True,
            check=False,
        )

    def test_project_root_optional_infers_script_project_and_preserves_symlinked_bmad(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        result = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", str(skill)),
            cwd=ws.outer,
            home=ws.outer / "home",
        )
        printed = self._entry(result, ws.project, skill)
        self.assertTrue(printed.resolve().is_relative_to(ws.project.resolve()))

        # A symlinked _bmad/ must keep the caller's project root, not jump to the shared parent.
        shared = self._workspace()
        ws_linked = self._workspace(name="consumer", shared_bmad=shared.bmad)
        linked_skill = self._skill(ws_linked, "bmad-agent-dev")
        linked_result = self._run_raw_cli(
            ws_linked.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", str(linked_skill)),
            cwd=ws.outer,
            home=ws.outer / "home",
        )
        linked_printed = self._entry(linked_result, ws_linked.project, linked_skill)
        expected_ns = _namespace_dir(ws_linked.project, linked_skill.name).name
        self.assertEqual(linked_printed.parent.parent.name, expected_ns)

    def test_project_root_optional_walks_up_from_cwd_or_halts_when_missing(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        nested = ws.project / "a" / "b"
        nested.mkdir(parents=True)
        result = self._run_raw_cli(
            SCRIPTS_SRC / "render_skill.py",
            ("--skill", str(skill)),
            cwd=nested,
            home=ws.outer / "home",
        )
        self._entry(result, ws.project, skill)

        empty = ws.outer / "no-bmad"
        empty.mkdir()
        missing = self._run_raw_cli(
            SCRIPTS_SRC / "render_skill.py",
            ("--skill", str(skill)),
            cwd=empty,
            home=ws.outer / "home",
        )
        self.assertEqual(missing.returncode, 1, missing.stdout + missing.stderr)
        self.assertIn("HALT: project root not found", missing.stdout)

    def test_skill_fallback_resolution_across_roots_project_and_home(self):
        ws = self._workspace()
        home = ws.outer / "home"
        proj_agents = _copy_skill(ws.project / ".agents" / "skills" / "bmad-agent-dev", "bmad-agent-dev")
        home_agents = _copy_skill(home / ".claude" / "skills" / "bmad-code-review", "bmad-code-review")
        extra_root = ws.outer / "extra-root"
        extra_skill = _copy_skill(extra_root / "bmad-agent-dev", "bmad-agent-dev")
        other_root = ws.outer / "other-root"
        _copy_skill(other_root / "bmad-agent-dev", "bmad-agent-dev")

        def assert_selected(result: subprocess.CompletedProcess[str], expected: Path) -> None:
            entry = self._entry(result, ws.project, expected)
            manifest = json.loads((entry.parent / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["inputs"]["skill_root"], str(expected.resolve()))

        # Misderived harness path and bare skill name resolve cleanly via project dot-skills root.
        for token in ("bmad-agent-dev", "/bogus/provider/skills/bmad-agent-dev"):
            res = self._run_raw_cli(
                ws.project / "_bmad" / "scripts" / "render_skill.py",
                ("--skill", token),
                cwd=ws.project,
                home=home,
            )
            assert_selected(res, proj_agents)

        # Tier 1: explicit --root precedence picks first matching root over another --root or project root.
        tiered = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", "/wrong/bmad-agent-dev", "--root", str(extra_root), "--root", str(other_root)),
            cwd=ws.project,
            home=home,
        )
        assert_selected(tiered, extra_skill)

        # Tier 3: global user-home dot-skills root resolves when absent from project roots.
        from_home = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", "__versions__/bmad-code-review"),
            cwd=ws.project,
            home=home,
        )
        assert_selected(from_home, home_agents)

        # Symlinked alias in another project tool folder deduplicates cleanly to one target.
        claude_dir = ws.project / ".claude" / "skills"
        claude_dir.mkdir(parents=True)
        (claude_dir / "bmad-agent-dev").symlink_to(proj_agents, target_is_directory=True)
        deduped = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", "bmad-agent-dev"),
            cwd=ws.project,
            home=home,
        )
        assert_selected(deduped, proj_agents)

        # Genuinely distinct duplicate project directories halt as ambiguous rather than guessing.
        (claude_dir / "bmad-agent-dev").unlink()
        _copy_skill(claude_dir / "bmad-agent-dev", "bmad-agent-dev")
        ambiguous = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", "bmad-agent-dev"),
            cwd=ws.project,
            home=home,
        )
        self.assertEqual(ambiguous.returncode, 1, ambiguous.stdout + ambiguous.stderr)
        self.assertIn("HALT: skill 'bmad-agent-dev' matches multiple directories", ambiguous.stdout)

        # Missing skill and regular-file skill paths halt cleanly.
        not_found = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", "/missing/nonexistent-skill"),
            cwd=ws.project,
            home=home,
        )
        self.assertEqual(not_found.returncode, 1)
        self.assertIn("HALT: skill directory not found", not_found.stdout)

        not_dir = ws.project / "plain-file.txt"
        not_dir.write_text("x", encoding="utf-8")
        file_err = self._run_raw_cli(
            ws.project / "_bmad" / "scripts" / "render_skill.py",
            ("--skill", str(not_dir)),
            cwd=ws.project,
            home=home,
        )
        self.assertEqual(file_err.returncode, 1)
        self.assertIn("HALT: skill path is not a directory", file_err.stdout)

    def _activation_command(self, ws, skill):
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        fenced = re.search(r"```bash\n(.*?)```", text, re.S)
        self.assertIsNotNone(fenced, f"{skill.name}: SKILL.md ships no bash command")
        return fenced.group(1).strip().replace("{project-root}", str(ws.project)).replace("{skill-root}", str(skill))

    def test_linked_checkout_reuses_installed_renderer_without_inheriting_selected_work(self):
        ws = self._workspace()
        (ws.bmad / "custom/config.user.toml").write_text('[core]\nactive_initiative="east"\n', encoding="utf-8")
        linked = ws.outer / "linked project"
        linked.mkdir()
        gitdir = ws.project / ".git/worktrees/linked"
        gitdir.mkdir(parents=True)
        (gitdir / "commondir").write_text("../..\n", encoding="utf-8")
        (linked / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")
        for name in ("bmad-agent-dev", "bmad-agent-po", "bmad-build", "bmad-build-auto"):
            with self.subTest(name):
                command = self._activation_command(ws, self._skill(ws, name))
                if "--in-memory" not in command:
                    command += " --in-memory"
                for cwd, selection in ((ws.project, '"east"'), (linked, "null")):
                    result = subprocess.run(
                        command, cwd=cwd, shell=True, text=True, encoding="utf-8", capture_output=True
                    )
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    self.assertIn(f'"active_initiative": {selection}', result.stdout)

    def test_skill_md_command_dispatches_for_every_rendered_skill(self):
        for name in RENDERED_SKILLS:
            with self.subTest(name):
                ws = self._workspace()
                skill = self._skill(ws, name)
                command = self._activation_command(ws, skill)
                self.assertNotIn("{", command)

                def invoke(cmd, project=ws.project):
                    return subprocess.run(
                        cmd,
                        cwd=project / "nested" / "cwd",
                        shell=True,
                        text=True,
                        encoding="utf-8",
                        capture_output=True,
                        check=False,
                    )

                if "--in-memory" in command:
                    advice = invoke(command)
                    self.assertEqual(advice.returncode, 0, advice.stdout + advice.stderr)
                    self.assertIn(f"rendered://{name}/", advice.stdout)
                    self.assertFalse(_namespace_dir(ws.project, name).exists())
                    if name == "bmad-agent-po":
                        asset = "assets/tickets-template.toml"
                        uri = f"rendered://{name}/{asset}"
                        self.assertIn(uri, advice.stdout)
                        for section in (asset, uri):
                            preview = invoke(f"{command} --section {section}")
                            self.assertEqual(preview.returncode, 0, preview.stdout + preview.stderr)
                            self.assertEqual(preview.stdout, (skill / asset).read_text(encoding="utf-8"))
                            self.assertFalse(_namespace_dir(ws.project, name).exists())
                    command = command.replace("--in-memory", "")
                dispatched = self._entry(invoke(command), ws.project, skill)
                self.assertEqual(dispatched.name, "workflow.md")
                self.assertTrue(dispatched.is_file())

    def test_require_version_accepts_supported_and_halts_on_newer_or_invalid_version(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        for version in ("1", str(rs.RENDERER_VERSION)):
            res = self._cli(ws.project, skill, args=("--require-version", version))
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        for bad, expected in (
            (str(rs.RENDERER_VERSION + 1), "bmad setup"),
            ("0", "positive integer"),
            ("two", "invalid int value"),
        ):
            ws_bad = self._workspace()
            skill_bad = self._skill(ws_bad, "bmad-agent-dev")
            res = self._cli(ws_bad.project, skill_bad, args=("--require-version", bad))
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("HALT:"), res.stdout)
            self.assertEqual(len(res.stdout.splitlines()), 1, res.stdout)
            self.assertIn(expected, res.stdout)
            self.assertFalse((ws_bad.bmad / "render").exists())

    def test_stale_pre_version_renderer_rejects_skill_md_command(self):
        ws = self._workspace()
        skill = self._skill(ws, "bmad-agent-dev")
        stale = (
            "#!/usr/bin/env python3\n"
            "# /// script\n"
            '# requires-python = ">=3.11"\n'
            "# dependencies = []\n"
            "# ///\n"
            "import argparse, sys\n"
            "class RenderError(ValueError): pass\n"
            "class _P(argparse.ArgumentParser):\n"
            "    def error(self, msg): raise RenderError(msg)\n"
            "p = _P()\n"
            "p.add_argument('--project-root', required=True)\n"
            "p.add_argument('--skill', required=True)\n"
            "p.add_argument('--overrides')\n"
            "p.add_argument('--set', action='append', default=[])\n"
            "try:\n"
            "    p.parse_args()\n"
            "except RenderError as e:\n"
            "    sys.stdout.write(f'HALT: {e}\\n')\n"
            "    sys.exit(1)\n"
        )
        (ws.bmad / "scripts" / "render_skill.py").write_text(stale, encoding="utf-8")
        command = self._activation_command(ws, skill)
        for flags, reason in (("", "--project-root"), (f' --project-root "{ws.project}"', "--require-version")):
            res = subprocess.run(
                command + flags, cwd=ws.project, shell=True, text=True, encoding="utf-8", capture_output=True
            )
            self.assertEqual(res.returncode, 1)
            self.assertIn("HALT:", res.stdout)
            self.assertIn(reason, res.stdout)
            self.assertNotIn("{{ rendered(", res.stdout)
        self.assertFalse((ws.bmad / "render").exists())


if __name__ == "__main__":
    unittest.main()
