import datetime
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path
from unittest import mock

from helpers import chmod

REPO_ROOT = Path(__file__).resolve().parents[2]
SETUP_PY = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts" / "setup.py"
BMAD_SOURCE = "github:bmad-code-org/BMAD-METHOD/skills"
SHARED_SCRIPTS = (
    "bmod_utils.py",
    "config_utils.py",
    "render_skill.py",
    "resolve_config.py",
    "resolve_customization.py",
)
MINIMAL_CONFIG = """\
[core]
project_name = "{directory_name}"
output_folder = "{project-root}/_bmad-output"

[agents.bmad-agent-pm]
module = "bmm"
team = "software-development"
name = "John"
title = "Product Manager"
icon = "📋"
description = "Drives Jobs-to-be-Done."
"""
ARRAYS_OF_TABLES = ("config_questions", "knowledge")


def load_setup():
    sys.dont_write_bytecode = True
    spec = importlib.util.spec_from_file_location("bmad_setup", SETUP_PY)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def write(path: Path, content: str = "x\n") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def write_dest_bmad(
    root: Path,
    *,
    scripts: bool = True,
    assets: bool = True,
    config: str | None = MINIMAL_CONFIG,
) -> Path:
    bmad_dir = root / "bmad"
    write(bmad_dir / "SKILL.md", "---\nname: bmad\n---\n")
    dest_setup = bmad_dir / "scripts" / "setup.py"
    dest_setup.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SETUP_PY, dest_setup)
    if scripts:
        for name in SHARED_SCRIPTS:
            source = REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts" / name
            shutil.copy2(source, bmad_dir / "scripts" / name)
    if assets and config is not None:
        write(bmad_dir / "assets" / "config.template.toml", config)
    return bmad_dir


def module_answers_args(project: Path, answers: dict[str, dict[str, str]]) -> list[str]:
    path = project / ".bmad-help-setup-modules.toml"
    lines: list[str] = []
    for module, values in answers.items():
        lines.append(f"[modules.{json.dumps(module, ensure_ascii=False)}]")
        lines.extend(
            f"{json.dumps(key, ensure_ascii=False)} = {json.dumps(value, ensure_ascii=False)}"
            for key, value in values.items()
        )
        lines.append("")
    write(path, "\n".join(lines))
    return ["--module-answers", str(path)]


def toml_inline(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return "[" + ", ".join(toml_inline(item) for item in value) + "]"
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {toml_inline(item)}" for key, item in value.items()) + "}"
    raise TypeError(f"unsupported TOML fixture value: {value!r}")


def dump_table(name: str, data: dict[str, object]) -> list[str]:
    lines = [f"[{name}]"]
    arrays = {key: value for key, value in data.items() if key in ARRAYS_OF_TABLES and isinstance(value, list)}
    lines.extend(f"{key} = {toml_inline(value)}" for key, value in data.items() if key not in arrays)
    for key, items in arrays.items():
        for item in items:
            lines.append("")
            lines.append(f"[[{name}.{key}]]")
            lines.extend(f"{nested_key} = {toml_inline(nested_value)}" for nested_key, nested_value in item.items())
    return lines


def dump_bmod_toml(*, bmod: dict[str, object] | None = None, skill: dict[str, object] | None = None) -> str:
    lines: list[str] = []
    for name, data in (("bmod", bmod), ("skill", skill)):
        if data is None:
            continue
        if lines:
            lines.append("")
        lines.extend(dump_table(name, data))
    return "\n".join(lines) + "\n"


def write_bmod(
    root: Path,
    folder: str,
    code: str,
    *,
    skills: tuple[str, ...] | None = (),
    questions: tuple[dict[str, str], ...] = (),
    update_source: str = "file:skills",
    version: str = "1.2.3",
    extra_fields: dict[str, object] | None = None,
    skill: dict[str, object] | None = None,
) -> Path:
    """A module record. `skills=None` leaves the key out; `skill` adds a [skill] table to the same file."""
    record: dict[str, object] = {"code": code, "version": version, "update_source": update_source}
    if skills is not None:
        record["skills"] = list(skills)
    if questions:
        record["config_questions"] = list(questions)
    if extra_fields:
        record.update(extra_fields)
    write(root / folder / "bmod.toml", dump_bmod_toml(bmod=record, skill=skill))
    return root / folder


def write_skill(
    root: Path,
    folder: str,
    bmod: str,
    *,
    source: str = "file:skills",
    scripts: dict[str, bytes] | None = None,
    script_entries: tuple[str, ...] | None = None,
    extra_fields: dict[str, object] | None = None,
) -> Path:
    skill = root / folder
    scripts = scripts or {}
    table: dict[str, object] = {"bmod": bmod, "source": source}
    entries = tuple(scripts) if script_entries is None else script_entries
    if entries:
        table["scripts"] = list(entries)
    if extra_fields:
        table.update(extra_fields)
    write(skill / "SKILL.md", f"---\nname: {folder}\n---\n")
    write(skill / "bmod.toml", dump_bmod_toml(skill=table))
    for relative, content in scripts.items():
        path = skill / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return skill


def write_module_skill(
    root: Path,
    skill_id: str,
    module: str,
    *,
    questions: tuple[dict[str, str], ...] = (),
    scripts: dict[str, bytes] | None = None,
    script_entries: tuple[str, ...] | None = None,
    update_source: str = "file:skills",
    version: str = "1.2.3",
    extra_fields: dict[str, object] | None = None,
    skill_fields: dict[str, object] | None = None,
    bmod_folder: str | None = None,
) -> Path:
    """A module with one skill: the record in `bmod-<module>` and the skill beside it."""
    folder = bmod_folder or f"bmod-{module}"
    write_bmod(
        root,
        folder,
        module,
        skills=(skill_id,),
        questions=questions,
        update_source=update_source,
        version=version,
        extra_fields=extra_fields,
    )
    return write_skill(
        root,
        skill_id,
        folder,
        source=update_source,
        scripts=scripts,
        script_entries=script_entries,
        extra_fields=skill_fields,
    )


def write_core(root: Path, *, version: str = "1.2.3", update_source: str = "file:skills") -> None:
    """Give the bmad fixture its own bmod.toml and its module record."""
    write_bmod(root, "bmod-core-tools", "core-tools", skills=("bmad",), version=version, update_source=update_source)
    write(root / "bmad" / "bmod.toml", dump_bmod_toml(skill={"bmod": "bmod-core-tools", "source": update_source}))


def run_setup(project: Path, skill: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            "uv",
            "run",
            "--no-cache",
            str(skill / "scripts" / "setup.py"),
            "--project-root",
            str(project),
            "--skill",
            str(skill),
            *extra,
        ],
        text=True,
        capture_output=True,
        check=False,
    )


def run_setup_python(
    project: Path, skill: Path, *extra: str, timeout: float | None = None
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(skill / "scripts" / "setup.py"),
            "--project-root",
            str(project),
            "--skill",
            str(skill),
            *extra,
        ],
        encoding="utf-8",
        capture_output=True,
        check=False,
        timeout=timeout,
    )


def snapshot(root: Path) -> dict[Path, bytes | None]:
    """Every file with its bytes and every directory, so any write under root shows."""
    return {
        path.relative_to(root): path.read_bytes() if path.is_file() and not path.is_symlink() else None
        for path in root.rglob("*")
    }


def user_toml_files(root: Path) -> list[Path]:
    return sorted(root.rglob("*.user.toml"))


def scripts_match(dest: Path, src: Path) -> bool:
    setup = load_setup()
    dest_items = list(dest.iterdir())
    dest_files = {p.name: p.read_bytes() for p in dest_items if p.is_file() and not p.is_symlink()}
    src_files = {p.name: p.read_bytes() for p in src.iterdir() if p.is_file() and p.name in setup.SHARED_SCRIPTS}
    return len(dest_items) == len(dest_files) and dest_files == src_files


def symlink_to_temp_dir_succeeds() -> bool:
    with tempfile.TemporaryDirectory() as temp_dir:
        root = Path(temp_dir)
        target = root / "target"
        link = root / "link"
        target.mkdir()
        try:
            os.symlink(target, link, target_is_directory=True)
        except OSError:
            return False
        return link.is_symlink()


class BmadSetupTests(unittest.TestCase):
    def test_other_skill_without_setup_is_file_not_found(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project = Path(temp_dir) / "project"
            project.mkdir()
            missing = project / "_bmad" / "scripts" / "resolve_config.py"
            result = subprocess.run(
                ["uv", "run", str(missing), "--project-root", str(project)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            combined = result.stdout + result.stderr
            self.assertRegex(combined, r"No such file|not found|Errno 2|cannot find", msg=combined)

        for skill_md in (REPO_ROOT / "skills").rglob("SKILL.md"):
            if skill_md.parent.name == "bmad":
                continue
            self.assertFalse((skill_md.parent / "references" / "setup.md").exists())
            self.assertFalse((skill_md.parent / "scripts" / "setup.py").exists())

    def test_scripts_present_missing_config_toml_is_hard_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            skill = write_dest_bmad(root)
            project.mkdir()
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            for name in SHARED_SCRIPTS:
                shutil.copy2(skill / "scripts" / name, scripts / name)

            result = subprocess.run(
                [sys.executable, str(scripts / "resolve_config.py"), "--project-root", str(project)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("not found", result.stderr.lower())
            self.assertIn("config.toml", result.stderr)

            sys.path.insert(0, str(REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts"))
            try:
                from config_utils import ConfigError, load_central_config
            finally:
                sys.path.pop(0)
            with self.assertRaises(ConfigError):
                load_central_config(project)

            malformed = project / "_bmad" / "config.toml"
            malformed.write_text("[broken\n", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(scripts / "resolve_config.py"), "--project-root", str(project)],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("failed to parse", result.stderr)

    @unittest.skipIf(sys.platform == "win32", "POSIX mode bits")
    def test_new_bmad_gets_the_umask_mode_and_an_existing_one_keeps_its_own(self):
        for umask, expected in ((0o022, 0o755), (0o027, 0o750)):
            with self.subTest(umask=oct(umask)), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                project = root / "project"
                skill = write_dest_bmad(root)
                project.mkdir()
                previous = os.umask(umask)
                try:
                    result = run_setup_python(project, skill)
                finally:
                    os.umask(previous)
                self.assertEqual(result.returncode, 0, msg=result.stderr)
                self.assertEqual((project / "_bmad").stat().st_mode & 0o777, expected)

                # A rewrite keeps the mode the user gave _bmad.
                (project / "_bmad").chmod(0o751)
                shared = project / "_bmad" / "scripts" / SHARED_SCRIPTS[0]
                shared.write_text(shared.read_text(encoding="utf-8") + "# stale\n", encoding="utf-8")
                result = run_setup_python(project, skill)
                self.assertEqual(result.returncode, 0, msg=result.stderr)
                self.assertTrue(json.loads(result.stdout)["changed"], msg=result.stdout)
                self.assertEqual((project / "_bmad").stat().st_mode & 0o777, 0o751)

    @unittest.skipIf(sys.platform == "win32", "POSIX mode bits")
    def test_new_bmad_keeps_the_setgid_bit_a_shared_project_gives(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            skill = write_dest_bmad(root)
            project.mkdir()
            project.chmod(0o2775)
            probe = project / "probe"
            probe.mkdir()
            result = run_setup_python(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            setgid = (project / "_bmad").stat().st_mode & 0o2000
            self.assertEqual(setgid, probe.stat().st_mode & 0o2000)

    def test_first_setup_fixture_dest_bmad(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "demo-proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_first_run_tree(project, skill, project_name="demo-proj")

            parsed = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                parsed["agents"]["bmad-agent-pm"]["name"],
                "John",
            )

    def test_first_setup_copies_scripts(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            with mock.patch(
                "os.symlink",
                side_effect=AssertionError("setup must not create a symlink"),
            ) as symlink:
                code = setup.main(["--project-root", str(project), "--skill", str(skill)])
            self.assertEqual(code, 0)
            symlink.assert_not_called()
            self._assert_scripts_identity(project / "_bmad" / "scripts", skill / "scripts")

    def test_setup_leaves_the_skill_tests_out_of_project_scripts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            write(skill / "scripts" / "tests" / "test_resolve_config.py")
            write(project / "_bmad" / "scripts" / "tests" / "test_resolve_config.py")

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            self.assertFalse((project / "_bmad" / "scripts" / "tests").exists())
            self._assert_scripts_identity(project / "_bmad" / "scripts", skill / "scripts")
            self.assertEqual(status_report(self, project, skill)["shared_scripts"], "current")

    def test_already_present_paths_are_left_alone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "scripts" / "resolve_config.py", "# old-scripts\n")
            write(bmad / "config.toml", "# old-config\n")
            write(bmad / "config.user.toml", "# old-user\n")
            write(bmad / "core" / "config.yaml", "old: core\n")
            write(bmad / "bmm" / "config.yaml", "old: bmm\n")
            write(bmad / "custom" / "keep.txt", "custom-keep\n")
            write(bmad / "_config" / "bmad-help.csv", "old-catalog\n")
            output = project / "_bmad-output"
            write(output / "keep.txt", "output-keep\n")

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            self._assert_scripts_identity(bmad / "scripts", skill / "scripts")
            parsed = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(parsed["core"]["project_name"], "proj")
            self._assert_team_tables_match_template(parsed, skill, "proj")
            self.assertEqual(
                (bmad / "core" / "config.yaml").read_text(encoding="utf-8"),
                "old: core\n",
            )
            self.assertEqual(
                (bmad / "bmm" / "config.yaml").read_text(encoding="utf-8"),
                "old: bmm\n",
            )
            self.assertEqual(
                (bmad / "config.user.toml").read_text(encoding="utf-8"),
                "# old-user\n",
            )
            self.assertEqual(
                (bmad / "custom" / "keep.txt").read_text(encoding="utf-8"),
                "custom-keep\n",
            )
            self.assertEqual(
                (bmad / "_config" / "bmad-help.csv").read_text(encoding="utf-8"),
                "old-catalog\n",
            )
            self.assertEqual(
                (output / "keep.txt").read_text(encoding="utf-8"),
                "output-keep\n",
            )

    def test_already_present_creates_missing_siblings(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write(project / "_bmad" / "config.toml", "# keep-config\n")

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)

            parsed = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(parsed["core"]["project_name"], "proj")
            self._assert_team_tables_match_template(parsed, skill, "proj")
            scripts = project / "_bmad" / "scripts"
            self._assert_scripts_identity(scripts, skill / "scripts")
            self.assertFalse((project / "_bmad" / "core" / "config.yaml").exists())
            self.assertFalse((project / "_bmad" / "bmm" / "config.yaml").exists())
            self.assertTrue((project / "_bmad" / "custom").is_dir())
            self.assertFalse((project / "_bmad" / "_config" / "bmad-help.csv").exists())
            self.assertTrue((project / "_bmad-output").is_dir())

    def test_setup_leaves_legacy_catalog_alone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            legacy_catalog = project / "_bmad" / "_config" / "bmad-help.csv"
            write(legacy_catalog, "old-catalog\n")

            result = run_setup(project, skill)

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(legacy_catalog.read_text(encoding="utf-8"), "old-catalog\n")

    def test_second_setup_keeps_answers_and_fills_new_keys(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            first = run_setup(project, skill)
            self.assertEqual(first.returncode, 0, msg=first.stderr)

            bmad = project / "_bmad"
            team = (bmad / "config.toml").read_text(encoding="utf-8")
            write(
                bmad / "config.toml",
                team.replace('project_name = "proj"', 'project_name = "Renamed"'),
            )
            write(bmad / "custom" / "keep.txt", "custom-keep\n")
            write(bmad / "config.user.toml", "# keep-user\n")
            write(bmad / "custom" / "extra.user.toml", "# extra-user\n")

            write(
                skill / "assets" / "config.template.toml",
                MINIMAL_CONFIG.replace(
                    'output_folder = "{project-root}/_bmad-output"\n',
                    'output_folder = "{project-root}/_bmad-output"\nreview_language = "English"\n',
                ),
            )
            second = run_setup(project, skill)
            self.assertEqual(second.returncode, 0, msg=second.stderr)

            parsed = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(parsed["core"]["project_name"], "Renamed")
            self.assertEqual(parsed["core"]["review_language"], "English")
            self._assert_team_tables_match_template(parsed, skill, "proj")
            self.assertEqual(
                (bmad / "custom" / "keep.txt").read_text(encoding="utf-8"),
                "custom-keep\n",
            )
            self.assertEqual(
                (bmad / "config.user.toml").read_text(encoding="utf-8"),
                "# keep-user\n",
            )
            self.assertEqual(
                (bmad / "custom" / "extra.user.toml").read_text(encoding="utf-8"),
                "# extra-user\n",
            )
            self._assert_scripts_identity(bmad / "scripts", skill / "scripts")

    def test_broken_or_wrong_scripts_link_is_repaired(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            bmad.mkdir()
            elsewhere = root / "elsewhere"
            elsewhere.mkdir()
            os.symlink(elsewhere, bmad / "scripts", target_is_directory=True)

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(bmad / "scripts", skill / "scripts")

            scripts = bmad / "scripts"
            if scripts.is_symlink() or scripts.is_file():
                scripts.unlink()
            elif scripts.is_dir():
                shutil.rmtree(scripts)
            os.symlink(
                project / "missing-scripts",
                bmad / "scripts",
                target_is_directory=True,
            )
            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(bmad / "scripts", skill / "scripts")

    def test_existing_scripts_link_does_not_require_symlink_permission(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            bmad.mkdir()
            write(bmad / "custom" / "keep.txt", "keep\n")
            os.symlink(
                skill / "scripts",
                bmad / "scripts",
                target_is_directory=True,
            )

            with mock.patch("os.symlink", side_effect=OSError("operation not permitted")) as symlink:
                code = setup.main(["--project-root", str(project), "--skill", str(skill)])

            self.assertEqual(code, 0)
            symlink.assert_not_called()
            self._assert_scripts_identity(bmad / "scripts", skill / "scripts")
            self.assertEqual(
                (bmad / "custom" / "keep.txt").read_text(encoding="utf-8"),
                "keep\n",
            )

    def test_stale_scripts_copy_is_replaced(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            scripts = project / "_bmad" / "scripts"
            write(scripts / "resolve_config.py", "# stale\n")
            write(scripts / "leftover.py", "# leftover\n")

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(scripts, skill / "scripts")
            self.assertFalse((scripts / "leftover.py").exists())

    def test_identical_scripts_copy_with_extra_directory_is_replaced(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            for item in (skill / "scripts").iterdir():
                if item.is_file():
                    shutil.copy2(item, scripts / item.name)
            (scripts / "leftover").mkdir()

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(scripts, skill / "scripts")
            self.assertFalse((scripts / "leftover").exists())

    def test_expected_script_file_links_are_replaced_with_plain_files(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            for item in (skill / "scripts").iterdir():
                if item.is_file():
                    os.symlink(item, scripts / item.name)
            self.assertTrue(all(item.is_symlink() for item in scripts.iterdir()))

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(scripts, skill / "scripts")

    def test_identical_scripts_copy_stays_a_copy(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            scripts = project / "_bmad" / "scripts"
            scripts.mkdir(parents=True)
            for item in (skill / "scripts").iterdir():
                if item.is_file() and item.name in setup.SHARED_SCRIPTS:
                    shutil.copy2(item, scripts / item.name)
            marker = scripts / "resolve_config.py"
            source_marker = skill / "scripts" / marker.name
            os.utime(
                marker,
                ns=(946_684_800_000_000_000, 946_684_800_000_000_000),
            )
            preserved_mtime = marker.stat().st_mtime_ns
            self.assertNotEqual(preserved_mtime, source_marker.stat().st_mtime_ns)

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(scripts, skill / "scripts")
            self.assertEqual(marker.stat().st_mtime_ns, preserved_mtime)

    def test_right_scripts_symlink_is_replaced_with_copy(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            bmad.mkdir()
            scripts = project / "_bmad" / "scripts"
            os.symlink(skill / "scripts", scripts, target_is_directory=True)

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self._assert_scripts_identity(scripts, skill / "scripts")

    def test_user_layers_and_leftovers_survive_second_setup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "custom" / "keep.txt", "custom-keep\n")
            write(bmad / "config.user.toml", "# keep-user\n")
            write(bmad / "custom" / "notes.user.toml", "# custom-user\n")
            write(bmad / "_config" / "manifest.yaml", "leftover: installer\n")
            write(bmad / "_config" / "bmad-help.csv", "old-catalog\n")

            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(
                (bmad / "custom" / "keep.txt").read_text(encoding="utf-8"),
                "custom-keep\n",
            )
            self.assertEqual(
                (bmad / "config.user.toml").read_text(encoding="utf-8"),
                "# keep-user\n",
            )
            self.assertEqual(
                (bmad / "custom" / "notes.user.toml").read_text(encoding="utf-8"),
                "# custom-user\n",
            )
            self.assertEqual(
                (bmad / "_config" / "manifest.yaml").read_text(encoding="utf-8"),
                "leftover: installer\n",
            )
            self.assertEqual(
                (bmad / "_config" / "bmad-help.csv").read_text(encoding="utf-8"),
                "old-catalog\n",
            )

    def test_lists_ordered_missing_questions_without_writing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "demo-proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write(
                project / "_bmad" / "config.toml",
                "[modules.alpha]\nexisting = false\n",
            )
            write(project / "_bmad" / "custom" / "keep.txt", "keep\n")
            write_module_skill(
                root,
                "zeta-skill",
                "zeta",
                questions=(
                    {
                        "key": "choice",
                        "prompt": "Choose zeta",
                        "default": "{directory_name}/{project-root}/{unknown}",
                    },
                ),
            )
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=(
                    {
                        "key": "existing",
                        "prompt": "Do not ask",
                        "default": "ignored",
                    },
                    {
                        "key": "first",
                        "prompt": "First alpha",
                        "default": "one",
                    },
                    {
                        "key": "nested.second",
                        "prompt": "Second alpha",
                        "default": "two",
                    },
                ),
            )
            before = {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()}

            result = run_setup(project, skill, "--list-config-questions")

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            questions = json.loads(result.stdout)
            self.assertEqual(
                [(item["module"], item["key"], item["prompt"]) for item in questions],
                [
                    ("alpha", "first", "First alpha"),
                    ("alpha", "nested.second", "Second alpha"),
                    ("zeta", "choice", "Choose zeta"),
                ],
            )
            self.assertEqual(
                questions[2]["default"],
                "demo-proj/{project-root}/{unknown}",
            )
            self.assertEqual(
                {path.relative_to(project): path.read_bytes() for path in project.rglob("*") if path.is_file()},
                before,
            )
            self.assertFalse((project / "_bmad-output").exists())
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_answers_and_nested_scripts_are_installed_and_refreshed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(
                bmad / "config.toml",
                "[modules.alpha]\n"
                "existing = 42\n"
                '"naïve" = "café"\n'
                "release_date = 2026-08-18\n"
                "release_time = 14:35:22.123456\n"
                "release_datetime = 2026-08-18T14:35:22-07:00\n",
            )
            original_values = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))["modules"]["alpha"]
            write(bmad / "custom" / "keep.txt", "custom\n")
            write(bmad / "config.user.toml", "# user\n")
            questions = (
                {
                    "key": "existing",
                    "prompt": "Existing",
                    "default": "ignored",
                },
                {
                    "key": "nested.answer",
                    "prompt": "Nested",
                    "default": "default",
                },
                {
                    "key": "escaped",
                    "prompt": "Escaped",
                    "default": "default",
                },
            )
            script_path = "scripts/tools/check.py"
            module_skill = write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=questions,
                scripts={script_path: b"# module script\n"},
            )
            escaped = 'quote " slash \\ tab\t line\n control\x01'

            result = run_setup(
                project,
                skill,
                *module_answers_args(
                    project,
                    {
                        "alpha": {
                            "nested.answer": "chosen",
                            "escaped": escaped,
                        }
                    },
                ),
            )

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            parsed = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(parsed["modules"]["alpha"]["existing"], 42)
            for key in (
                "naïve",
                "release_date",
                "release_time",
                "release_datetime",
            ):
                self.assertEqual(parsed["modules"]["alpha"][key], original_values[key])
                self.assertIs(
                    type(parsed["modules"]["alpha"][key]),
                    type(original_values[key]),
                )
            self.assertIsInstance(parsed["modules"]["alpha"]["release_date"], datetime.date)
            self.assertIsInstance(parsed["modules"]["alpha"]["release_time"], datetime.time)
            self.assertIsInstance(
                parsed["modules"]["alpha"]["release_datetime"],
                datetime.datetime,
            )
            self.assertEqual(parsed["modules"]["alpha"]["nested"]["answer"], "chosen")
            self.assertEqual(parsed["modules"]["alpha"]["escaped"], escaped)
            installed = bmad / "alpha" / "scripts" / "tools" / "check.py"
            self.assertEqual(
                installed.read_bytes(),
                (module_skill / script_path).read_bytes(),
            )
            self.assertFalse((bmad / "scripts" / "tools" / "check.py").exists())
            self.assertEqual((bmad / "custom" / "keep.txt").read_text(), "custom\n")
            self.assertEqual((bmad / "config.user.toml").read_text(), "# user\n")

            expanded_questions = questions + (
                {
                    "key": "new_key",
                    "prompt": "New question",
                    "default": "new default",
                },
            )
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=expanded_questions,
                scripts={script_path: b"# refreshed\n"},
            )
            pending = run_setup(project, skill, "--list-config-questions")
            self.assertEqual(pending.returncode, 0, msg=pending.stderr)
            self.assertEqual(
                [item["key"] for item in json.loads(pending.stdout)],
                ["new_key"],
            )
            second = run_setup(
                project,
                skill,
                *module_answers_args(project, {"alpha": {"new_key": "new answer"}}),
            )
            self.assertEqual(second.returncode, 0, msg=second.stderr)
            reparsed = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(reparsed["modules"]["alpha"]["existing"], 42)
            self.assertEqual(reparsed["modules"]["alpha"]["escaped"], escaped)
            for key in (
                "naïve",
                "release_date",
                "release_time",
                "release_datetime",
            ):
                self.assertEqual(reparsed["modules"]["alpha"][key], original_values[key])
                self.assertIs(
                    type(reparsed["modules"]["alpha"][key]),
                    type(original_values[key]),
                )
            self.assertEqual(reparsed["modules"]["alpha"]["new_key"], "new answer")
            self.assertEqual(installed.read_bytes(), b"# refreshed\n")

    def test_unknown_fields_are_ignored_by_runtime_setup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=(
                    {
                        "key": "answer",
                        "prompt": "Future-compatible prompt",
                        "default": "yes",
                    },
                ),
                extra_fields={
                    "future_manifest_feature": {
                        "enabled": True,
                        "format": 2,
                    }
                },
                skill_fields={"future_skill_feature": ["anything"]},
            )

            pending = run_setup(project, skill, "--list-config-questions")
            self.assertEqual(pending.returncode, 0, msg=pending.stderr)
            self.assertEqual(
                json.loads(pending.stdout)[0]["prompt"],
                "Future-compatible prompt",
            )
            result = run_setup(
                project,
                skill,
                *module_answers_args(project, {"alpha": {"answer": "accepted"}}),
            )

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            parsed = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(parsed["modules"]["alpha"]["answer"], "accepted")

    def test_module_scripts_with_same_relative_path_stay_isolated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            relative = "scripts/shared/tool.py"
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                scripts={relative: b"# alpha\n"},
            )
            write_module_skill(
                root,
                "beta-skill",
                "beta",
                scripts={relative: b"# beta\n"},
            )

            result = run_setup(project, skill)

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            bmad = project / "_bmad"
            self.assertEqual((bmad / "alpha" / relative).read_bytes(), b"# alpha\n")
            self.assertEqual((bmad / "beta" / relative).read_bytes(), b"# beta\n")
            self.assertFalse((bmad / relative).exists())

    def test_existing_scalar_blocks_declared_descendant_without_overwrite(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            config = project / "_bmad" / "config.toml"
            write(config, '[modules.alpha]\noutput = "keep"\n')
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=(
                    {
                        "key": "output.directory",
                        "prompt": "Output directory",
                        "default": "out",
                    },
                ),
            )
            before = config.read_bytes()

            result = run_setup(
                project,
                skill,
                *module_answers_args(
                    project,
                    {"alpha": {"output.directory": "replacement"}},
                ),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(config), result.stderr)
            self.assertIn("parent value", result.stderr)
            self.assertEqual(config.read_bytes(), before)
            self.assertEqual(
                tomllib.loads(config.read_text(encoding="utf-8"))["modules"]["alpha"]["output"],
                "keep",
            )
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_two_skills_of_one_module_share_a_script_tree_and_a_clash_is_atomic(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write_bmod(root, "bmod-alpha", "alpha", skills=("alpha-one", "alpha-two"))
            write_skill(root, "alpha-one", "bmod-alpha", scripts={"scripts/shared.py": b"# same\n"})
            write_skill(
                root,
                "alpha-two",
                "bmod-alpha",
                scripts={"scripts/shared.py": b"# same\n", "scripts/two.py": b"# two\n"},
            )

            result = run_setup(project, skill)

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            placed = project / "_bmad" / "alpha" / "scripts"
            self.assertEqual(sorted(path.name for path in placed.iterdir()), ["shared.py", "two.py"])
            self.assertEqual((placed / "shared.py").read_bytes(), b"# same\n")

            write(project / "_bmad" / "custom" / "keep.txt", "keep\n")
            before = snapshot(project / "_bmad")
            (root / "alpha-two" / "scripts" / "shared.py").write_bytes(b"# different\n")

            clash = run_setup(project, skill)

            self.assertNotEqual(clash.returncode, 0)
            self.assertIn("two different scripts", clash.stderr)
            self.assertIn(str(root / "alpha-one" / "bmod.toml"), clash.stderr)
            self.assertIn(str(root / "alpha-two" / "bmod.toml"), clash.stderr)
            self.assertEqual(snapshot(project / "_bmad"), before)
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_missing_declared_script_and_invalid_answers_are_atomic(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write(project / "_bmad" / "config.toml", MINIMAL_CONFIG)
            write(project / "_bmad" / "custom" / "keep.txt", "keep\n")
            original = {
                path.relative_to(project / "_bmad"): path.read_bytes()
                for path in (project / "_bmad").rglob("*")
                if path.is_file()
            }
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                script_entries=("scripts/missing.py",),
            )

            missing = run_setup(project, skill)

            self.assertNotEqual(missing.returncode, 0)
            self.assertIn("scripts/missing.py", missing.stderr)
            self.assertEqual(
                {
                    path.relative_to(project / "_bmad"): path.read_bytes()
                    for path in (project / "_bmad").rglob("*")
                    if path.is_file()
                },
                original,
            )

            shutil.rmtree(root / "alpha-skill")
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                questions=(
                    {
                        "key": "answer",
                        "prompt": "Answer",
                        "default": "yes",
                    },
                ),
            )
            answer_path = project / ".bmad-help-setup-modules.toml"
            write(answer_path, "[modules.alpha]\nanswer = 7\n")

            invalid = run_setup(project, skill, "--module-answers", str(answer_path))

            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn("must be a string", invalid.stderr)
            self.assertEqual(
                {
                    path.relative_to(project / "_bmad"): path.read_bytes()
                    for path in (project / "_bmad").rglob("*")
                    if path.is_file()
                },
                original,
            )

    def test_an_unusable_bmod_file_is_a_problem_and_the_rest_of_the_install_carries_on(self):
        bodies = {
            "no-table": "x = 1\n",
            "not-toml": "[bmod\n",
            "bad-question": '[bmod]\nversion = "1.2.3"\ncode = "alpha"\nupdate_source = "file:skills"\n'
            'config_questions = "invalid"\n',
            "no-source": '[skill]\nbmod = "bmod-good"\nsource = "file:skills"\nrequired_skills = [{ skill = "x" }]\n',
        }
        for name, body in bodies.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                project = root / "proj"
                skill = write_dest_bmad(root)
                project.mkdir()
                write_module_skill(
                    root, "good-skill", "good", update_source="plugin:good", scripts={"scripts/tool.py": b"# tool\n"}
                )
                broken = root / "broken-folder" / "bmod.toml"
                write(broken, body)

                for extra in (("--status",), ()):
                    result = run_setup_python(project, skill, *extra)
                    self.assertEqual(result.returncode, 0, msg=result.stderr)
                    report = json.loads(result.stdout)
                    (problem,) = report["problems"]
                    self.assertEqual((problem["kind"], problem["folder"]), ("bmod-file", "broken-folder"))
                    self.assertIn(str(broken), problem["message"])
                    self.assertEqual([item["module"] for item in report["modules"]], ["good"])
                    self.assertFalse(report["current"])
                listed = run_setup_python(project, skill, "--list-config-questions")
                self.assertEqual(listed.returncode, 0, msg=listed.stderr)
                self.assertTrue((project / "_bmad" / "good" / "scripts" / "tool.py").is_file())

    def test_the_bmad_skills_own_unusable_file_leaves_its_version_unknown(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write(skill / "bmod.toml", "x = 1\n")

            report = json.loads(run_setup_python(project, skill).stdout)

            self.assertIsNone(report["bmad"]["version"])
            self.assertEqual([item["folder"] for item in report["problems"]], ["bmad"])
            self.assertEqual(report["status"], "created")

    def test_bmod_file_validation_rejects_recognized_bad_shapes(self):
        setup = load_setup()
        base = {"version": "1.2.3", "code": "alpha", "update_source": "file:skills"}
        skill_base = {"bmod": "bmod-alpha", "source": "file:skills"}
        question = {"key": "output", "prompt": "One", "default": "1"}
        cases: tuple[tuple[str, bytes, str], ...] = (
            ("malformed-toml", b"[bmod]\nversion = [\n", "TOML"),
            (
                "duplicate-toml-key",
                b'[bmod]\nversion = "1.2.3"\ncode = "alpha"\ncode = "beta"\nupdate_source = "file:skills"\n',
                "overwrite",
            ),
            ("neither-table", b'code = "alpha"\nversion = "1.2.3"\n', "[bmod]"),
            ("bmod-not-a-table", b'bmod = "alpha"\n', "must be a table"),
            (
                "missing-version",
                dump_bmod_toml(bmod={"code": "alpha", "update_source": "file:skills"}).encode(),
                "bmod.version",
            ),
            ("missing-skill-bmod", dump_bmod_toml(skill={"source": "file:skills"}).encode(), "skill.bmod"),
            ("missing-skill-source", dump_bmod_toml(skill={"bmod": "bmod-alpha"}).encode(), "skill.source"),
            ("unsafe-skill-bmod", dump_bmod_toml(skill={**skill_base, "bmod": "../escape"}).encode(), "unsafe"),
            (
                "duplicate-question",
                dump_bmod_toml(bmod={**base, "config_questions": [question, {**question, "prompt": "Two"}]}).encode(),
                "conflicts",
            ),
            (
                "question-prefix-collision",
                dump_bmod_toml(
                    bmod={**base, "config_questions": [question, {**question, "key": "output.directory"}]}
                ).encode(),
                "conflicts",
            ),
            (
                "question-unknown-key",
                dump_bmod_toml(bmod={**base, "config_questions": [{**question, "hint": "no"}]}).encode(),
                "unknown key 'hint'",
            ),
            (
                "question-missing-key",
                dump_bmod_toml(bmod={**base, "config_questions": [{"key": "output", "prompt": "One"}]}).encode(),
                "missing key 'default'",
            ),
            (
                "defaults-not-a-table",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\nconfig_defaults = "bad"\n',
                "must be a table",
            ),
            (
                "defaults-empty-subtable",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n[bmod.config_defaults.nested]\n',
                "empty table",
            ),
            (
                "defaults-list-value",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n[bmod.config_defaults]\nitems = ["a"]\n',
                "string, boolean, or finite number",
            ),
            (
                "defaults-nan-value",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n[bmod.config_defaults]\nratio = nan\n',
                "string, boolean, or finite number",
            ),
            (
                "defaults-dotted-segment-key",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n[bmod.config_defaults]\n"a.b" = "x"\n',
                "invalid key",
            ),
            (
                "defaults-module-prefixed-key",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n[bmod.config_defaults]\n"alpha" = "x"\n',
                "must not start with module",
            ),
            (
                "defaults-exact-collision-with-question",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n'
                b'[[bmod.config_questions]]\nkey = "output"\nprompt = "One"\ndefault = "1"\n'
                b'[bmod.config_defaults]\noutput = "2"\n',
                "conflicts",
            ),
            (
                "defaults-prefix-collision-with-question",
                b'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n'
                b'[[bmod.config_questions]]\nkey = "output"\nprompt = "One"\ndefault = "1"\n'
                b'[bmod.config_defaults.output]\nformat = "json"\n',
                "conflicts",
            ),
            *tuple(
                (
                    f"unsafe-script-{index}",
                    dump_bmod_toml(skill={**skill_base, "scripts": [entry]}).encode(),
                    repr(entry),
                )
                for index, entry in enumerate(("scripts", "scripts/", "scripts/../tool.py", "other/tool.py"))
            ),
            ("unsafe-module", dump_bmod_toml(bmod={**base, "code": "../escape"}).encode(), "unsafe"),
            ("case-insensitive-reserved-module", dump_bmod_toml(bmod={**base, "code": "ScRiPtS"}).encode(), "unsafe"),
            ("unsafe-member", dump_bmod_toml(bmod={**base, "skills": ["../escape"]}).encode(), "unsafe"),
            ("repeated-member", dump_bmod_toml(bmod={**base, "skills": ["one", "one"]}).encode(), "repeats"),
            (
                "requirement-without-source",
                dump_bmod_toml(bmod={**base, "required_skills": [{"skill": "other"}]}).encode(),
                "required_skills[0].source",
            ),
            (
                "requirement-without-skill",
                dump_bmod_toml(skill={**skill_base, "required_skills": [{"source": "file:skills"}]}).encode(),
                "required_skills[0].skill",
            ),
            (
                "requirement-unorderable-version",
                dump_bmod_toml(
                    bmod={**base, "required_skills": [{"skill": "bmad", "source": "file:skills", "version": "6.13"}]}
                ).encode(),
                "required_skills[0].version",
            ),
            (
                "requirement-unsafe-name",
                dump_bmod_toml(skill={**skill_base, "recommended_skills": ["../other"]}).encode(),
                "unsafe",
            ),
            (
                "requirement-wrong-type",
                dump_bmod_toml(bmod={**base, "required_skills": [7]}).encode(),
                "skill name or a table",
            ),
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            for name, raw, diagnostic in cases:
                path = root / name / "bmod.toml"
                with self.subTest(name=name), self.assertRaises(Exception) as caught:
                    setup.parse_bmod_file(path, raw)
                message = str(caught.exception)
                self.assertIn(str(path), message)
                self.assertIn(diagnostic.lower(), message.lower())

    def test_case_only_module_ids_name_both_sources_and_are_atomic(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "config.toml", MINIMAL_CONFIG)
            write(bmad / "custom" / "keep.txt", "keep\n")
            write_module_skill(root, "upper-skill", "Alpha", bmod_folder="bmod-upper")
            write_module_skill(root, "lower-skill", "alpha", bmod_folder="bmod-lower")
            before = {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()}

            result = run_setup(project, skill)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("differ only by case", result.stderr)
            self.assertIn(str(root / "bmod-upper" / "bmod.toml"), result.stderr)
            self.assertIn(str(root / "bmod-lower" / "bmod.toml"), result.stderr)
            self.assertEqual(
                {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()},
                before,
            )
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_symlinked_declared_script_is_rejected(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            module_skill = write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                script_entries=("scripts/link.py",),
            )
            outside = root / "outside.py"
            write(outside, "# outside\n")
            link = module_skill / "scripts" / "link.py"
            link.parent.mkdir(parents=True)
            os.symlink(outside, link)

            result = run_setup(project, skill)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(module_skill / "bmod.toml"), result.stderr)
            self.assertIn("scripts/link.py", result.stderr)
            self.assertFalse((project / "_bmad").exists())
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_symlinked_bmad_is_rejected_before_any_write(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            project.mkdir()
            skill = write_dest_bmad(root)
            real = root / "real-install" / "_bmad"
            write(real / "config.toml", "[core]\nkeep = 1\n")
            os.symlink(real, project / "_bmad", target_is_directory=True)
            before = {path.relative_to(real): path.read_bytes() for path in real.rglob("*") if path.is_file()}

            for extra in ((), ("--status",), ("--list-config-questions",)):
                with self.subTest(extra=extra):
                    result = run_setup_python(project, skill, *extra)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn("symlink", result.stderr)
                    self.assertIn(str(real.resolve().parent), result.stderr)

            self.assertTrue((project / "_bmad").is_symlink())
            self.assertEqual(
                {path.relative_to(real): path.read_bytes() for path in real.rglob("*") if path.is_file()},
                before,
            )
            self.assertEqual(list(project.glob("_bmad.*-*")), [])

    def test_declared_script_read_error_is_source_specific_and_atomic(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "config.toml", MINIMAL_CONFIG)
            write(bmad / "custom" / "keep.txt", "keep\n")
            module_skill = write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                scripts={"scripts/tool.py": b"# tool\n"},
            )
            declared = (module_skill / "scripts" / "tool.py").resolve()
            manifest = module_skill / "bmod.toml"
            before = {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()}
            real_read_bytes = Path.read_bytes

            def fail_declared(path: Path) -> bytes:
                if path == declared:
                    raise OSError("declared read failed")
                return real_read_bytes(path)

            with mock.patch.object(Path, "read_bytes", fail_declared):
                with self.assertRaises(Exception) as caught:
                    setup.main(
                        [
                            "--project-root",
                            str(project),
                            "--skill",
                            str(skill),
                        ]
                    )

            message = str(caught.exception)
            self.assertIn(str(declared), message)
            self.assertIn(str(manifest), message)
            self.assertIn("declared read failed", message)
            self.assertEqual(
                {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()},
                before,
            )
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_module_answer_collisions_and_diagnostics_name_source(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            collision = root / "collision.toml"
            write(
                collision,
                '[modules.alpha]\n"nested.answer" = "literal"\n[modules.alpha.nested]\nanswer = "table"\n',
            )
            with self.assertRaises(Exception) as caught:
                setup.load_module_answers(collision)
            self.assertIn(str(collision), str(caught.exception))
            self.assertIn("more than once", str(caught.exception))

            for mode in ("missing", "extra"):
                with self.subTest(mode=mode):
                    case_root = root / mode
                    project = case_root / "proj"
                    skill = write_dest_bmad(case_root)
                    project.mkdir()
                    questions = (
                        {
                            "key": "first",
                            "prompt": "First",
                            "default": "one",
                        },
                        {
                            "key": "second",
                            "prompt": "Second",
                            "default": "two",
                        },
                    )
                    write_module_skill(
                        case_root,
                        "alpha-skill",
                        "alpha",
                        questions=questions,
                    )
                    answer_path = project / "chosen-module-answers.toml"
                    if mode == "missing":
                        write(answer_path, '[modules.alpha]\nfirst = "one"\n')
                        diagnostic = "modules.alpha.second"
                    else:
                        write(
                            answer_path,
                            '[modules.alpha]\nfirst = "one"\nsecond = "two"\nextra = "three"\n',
                        )
                        diagnostic = "modules.alpha.extra"

                    result = run_setup(
                        project,
                        skill,
                        "--module-answers",
                        str(answer_path),
                    )

                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(str(answer_path), result.stderr)
                    self.assertIn(diagnostic, result.stderr)
                    self.assertFalse((project / "_bmad").exists())
                    self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    @unittest.skipIf(hasattr(os, "geteuid") and os.geteuid() == 0, "root bypasses file permission bits")
    def test_project_root_that_refuses_new_files_is_one_error_line(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            chmod(project, 0o555, deny="WD,AD")
            try:
                # The timeout: on Windows, older Pythons' mkdtemp retried here some two
                # billion times, and a hang must fail this test, not the job.
                result = run_setup_python(project, skill, timeout=60)
            finally:
                chmod(project, 0o755)

            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertTrue(result.stderr.startswith("error: "), result.stderr)
            self.assertIn("denied", result.stderr.lower())
            self.assertEqual(len(result.stderr.splitlines()), 1, result.stderr)
            self.assertEqual(list(project.iterdir()), [])

    def test_unparseable_team_toml_is_hard_error_and_tree_is_unchanged(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "config.toml", "[broken\n")
            write(bmad / "core" / "config.yaml", ":::not-yaml\n")
            write(bmad / "bmm" / "config.yaml", "- nested:\n  - list\n")
            before = {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()}

            result = run_setup(project, skill)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(bmad / "config.toml"), result.stderr)
            self.assertIn("cannot parse TOML", result.stderr)
            self.assertEqual(
                {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()},
                before,
            )
            self.assertFalse((project / "_bmad-output").exists())
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_no_user_toml_without_answers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(user_toml_files(project / "_bmad"), [])
            custom = project / "_bmad" / "custom"
            self.assertTrue(custom.is_dir())
            self.assertEqual([item.name for item in custom.iterdir()], [".gitignore"])

    def test_existing_user_toml_is_left_alone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            write(project / "_bmad" / "config.user.toml", "# keep-user\n")
            result = run_setup(project, skill)
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(
                (project / "_bmad" / "config.user.toml").read_text(encoding="utf-8"),
                "# keep-user\n",
            )

    def test_missing_scripts_does_not_leave_new_bmad(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root, scripts=False)
            project.mkdir()
            result = run_setup(project, skill)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(skill / "scripts"), result.stderr)
            self.assertFalse((project / "_bmad").exists())
            self.assertFalse((project / "_bmad-output").exists())

    def test_missing_assets_does_not_leave_new_bmad(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root, assets=False)
            project.mkdir()
            result = run_setup(project, skill)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(skill / "assets"), result.stderr)
            self.assertFalse((project / "_bmad").exists())
            self.assertFalse((project / "_bmad-output").exists())

    def test_script_copy_failure_preserves_existing_bmad_and_cleans_staging(
        self,
    ):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            skill = write_dest_bmad(root)
            project.mkdir()
            bmad = project / "_bmad"
            write(bmad / "scripts" / "resolve_config.py", "# original\n")
            write(bmad / "custom" / "keep.txt", "keep\n")
            write(bmad / "config.user.toml", "# user\n")
            (bmad / "empty-preserved").mkdir()
            before_inode = bmad.stat().st_ino
            before_files = {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()}
            before_dirs = {path.relative_to(bmad) for path in bmad.rglob("*") if path.is_dir()}
            real_copy2 = shutil.copy2
            script_copy_attempts = 0
            skill_scripts = (skill / "scripts").resolve()

            def fail_second_script_copy(source, dest, *args, **kwargs):
                nonlocal script_copy_attempts
                source_path = Path(source)
                dest_path = Path(dest)
                if source_path.parent.resolve() == skill_scripts and dest_path.parent.name.startswith("scripts.setup-"):
                    script_copy_attempts += 1
                    if script_copy_attempts == 2:
                        raise OSError("script copy failed")
                return real_copy2(source, dest, *args, **kwargs)

            with mock.patch.object(setup.shutil, "copy2", side_effect=fail_second_script_copy):
                with self.assertRaisesRegex(OSError, "script copy failed"):
                    setup.main(
                        [
                            "--project-root",
                            str(project),
                            "--skill",
                            str(skill),
                        ]
                    )

            self.assertEqual(script_copy_attempts, 2)
            self.assertEqual(bmad.stat().st_ino, before_inode)
            self.assertEqual(
                {path.relative_to(bmad): path.read_bytes() for path in bmad.rglob("*") if path.is_file()},
                before_files,
            )
            self.assertEqual(
                {path.relative_to(bmad) for path in bmad.rglob("*") if path.is_dir()},
                before_dirs,
            )
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def _assert_scripts_identity(self, dest: Path, src: Path) -> None:
        self.assertFalse(dest.is_symlink())
        self.assertTrue(dest.is_dir())
        self.assertTrue(scripts_match(dest, src))

    def _assert_team_tables_match_template(self, parsed: dict, skill: Path, project_name: str) -> None:
        expected = tomllib.loads(
            (skill / "assets" / "config.template.toml")
            .read_text(encoding="utf-8")
            .replace("{directory_name}", project_name)
        )
        self.assertEqual(parsed["core"]["output_folder"], expected["core"]["output_folder"])
        self.assertEqual(set(parsed["agents"]), set(expected["agents"]))
        for code, expected_agent in expected["agents"].items():
            got = parsed["agents"][code]
            for field in ("module", "team", "name", "title", "icon", "description"):
                self.assertEqual(got[field], expected_agent[field], field)

    def _assert_first_run_tree(
        self,
        project: Path,
        skill: Path,
        *,
        project_name: str,
    ) -> None:
        bmad = project / "_bmad"
        scripts = bmad / "scripts"
        skill_scripts = skill / "scripts"
        self._assert_scripts_identity(scripts, skill_scripts)

        parsed = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
        self.assertEqual(parsed["core"]["project_name"], project_name)
        self.assertEqual(parsed["core"]["output_folder"], "{project-root}/_bmad-output")
        self.assertNotIn("user_name", parsed["core"])
        self.assertNotIn("communication_language", parsed["core"])
        self.assertNotIn("document_output_language", parsed["core"])
        self.assertNotIn("user_skill_level", parsed.get("modules", {}).get("bmm", {}))
        self._assert_team_tables_match_template(parsed, skill, project_name)

        self.assertFalse((bmad / "core" / "config.yaml").exists())
        self.assertFalse((bmad / "bmm" / "config.yaml").exists())

        custom = bmad / "custom"
        self.assertTrue(custom.is_dir())
        self.assertEqual([item.name for item in custom.iterdir()], [".gitignore"])
        self.assertEqual(user_toml_files(bmad), [])

        self.assertFalse((bmad / "_config" / "bmad-help.csv").exists())

        self.assertTrue((project / "_bmad-output").is_dir())


def setup_report(test: unittest.TestCase, project: Path, skill: Path, *extra: str) -> dict:
    result = run_setup_python(project, skill, *extra)
    test.assertEqual(result.returncode, 0, msg=result.stderr)
    return json.loads(result.stdout)


def status_report(test: unittest.TestCase, project: Path, skill: Path, *extra: str) -> dict:
    return setup_report(test, project, skill, "--status", *extra)


class BmadSetupRepairTests(unittest.TestCase):
    def test_setup_adds_only_missing_answers_and_exactly_repairs(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, version="3.0.0")
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                version="2.0.0",
                questions=(
                    {"key": "existing", "prompt": "Existing value", "default": "old"},
                    {"key": "new.answer", "prompt": "New value", "default": "new default"},
                ),
                scripts={"scripts/tools/new.py": b"new payload\n"},
            )
            bmad = project / "_bmad"
            write(bmad / "config.toml", '[modules.alpha]\nexisting = "keep"\nnumber = 7\n')
            write(bmad / "config.user.toml", "# keep user\n")
            write(bmad / "custom" / "keep.txt", "keep custom\n")
            write(bmad / "alpha" / "keep.txt", "keep module\n")
            write(bmad / "alpha" / "scripts" / "obsolete.py", "obsolete\n")
            write(bmad / "scripts" / "stale.py", "stale\n")

            pending = run_setup_python(project, skill, "--list-config-questions")
            self.assertEqual(pending.returncode, 0, msg=pending.stderr)
            self.assertEqual(
                [(item["module"], item["key"]) for item in json.loads(pending.stdout)],
                [("alpha", "new.answer")],
            )
            report = setup_report(
                self,
                project,
                skill,
                *module_answers_args(project, {"alpha": {"new.answer": "chosen"}}),
            )

            self.assertEqual(report["mode"], "setup")
            self.assertEqual(report["status"], "repaired")
            self.assertTrue(report["changed"])
            self.assertEqual(report["bmad"], {"skill": "bmad", "version": "3.0.0", "module": "core-tools"})
            self.assertEqual(report["shared_scripts"], "repaired")
            self.assertEqual(report["config"], "updated")
            self.assertEqual(
                report["answers_added"],
                [{"module": "alpha", "key": "new.answer", "scope": "team", "file": "_bmad/config.toml"}],
            )
            self.assertEqual(
                report["answers"]["alpha"],
                [
                    {"key": "existing", "scope": "team", "file": "_bmad/config.toml", "value": "keep"},
                    {"key": "new.answer", "scope": "team", "file": "_bmad/config.toml", "value": "chosen"},
                ],
            )
            alpha = next(item for item in report["modules"] if item["module"] == "alpha")
            self.assertEqual(alpha["folder"], "bmod-alpha")
            self.assertEqual(alpha["version"], "2.0.0")
            self.assertEqual(alpha["skills"], ["alpha-skill"])
            self.assertEqual(alpha["scripts"], "repaired")
            core = next(item for item in report["modules"] if item["module"] == "core-tools")
            self.assertEqual(core["scripts"], "current")
            config = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["modules"]["alpha"]["existing"], "keep")
            self.assertEqual(config["modules"]["alpha"]["number"], 7)
            self.assertEqual(config["modules"]["alpha"]["new"]["answer"], "chosen")
            self.assertEqual((bmad / "alpha" / "scripts" / "tools" / "new.py").read_bytes(), b"new payload\n")
            self.assertFalse((bmad / "alpha" / "scripts" / "obsolete.py").exists())
            self.assertEqual((bmad / "alpha" / "keep.txt").read_text(), "keep module\n")
            self.assertEqual((bmad / "custom" / "keep.txt").read_text(), "keep custom\n")
            self.assertEqual((bmad / "config.user.toml").read_text(), "# keep user\n")
            self.assertTrue(scripts_match(bmad / "scripts", skill / "scripts"))
            self.assertFalse((bmad / "scripts").is_symlink())
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])
            self.assertEqual(list(project.glob("_bmad.old-*")), [])

    def test_first_setup_reports_created_and_the_second_changes_nothing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            write_module_skill(root, "alpha-skill", "alpha", scripts={"scripts/tool.py": b"payload\n"})

            first = setup_report(self, project, skill)
            self.assertEqual(first["status"], "created")
            self.assertTrue(first["changed"])
            self.assertEqual(first["shared_scripts"], "created")
            self.assertEqual(first["config"], "created")
            self.assertEqual(first["custom_gitignore"], "created")
            self.assertEqual(first["languages"]["communication_language"], {"fallback": "host-or-user"})
            self.assertEqual(first["languages"]["document_output_language"], {"fallback": "conversation"})
            self.assertEqual(first["pending_questions"], [])
            bmad = project / "_bmad"
            self.assertFalse((bmad / "core-tools").exists())
            self.assertTrue((bmad / "alpha" / "scripts" / "tool.py").is_file())
            self.assertFalse((bmad / "alpha" / "scripts" / ".gitkeep").exists())
            before = snapshot(project)
            inode = bmad.stat().st_ino

            second = setup_report(self, project, skill)

            self.assertEqual(second["status"], "current")
            self.assertFalse(second["changed"])
            self.assertEqual(second["shared_scripts"], "current")
            self.assertEqual(second["config"], "current")
            self.assertEqual(second["custom_gitignore"], "current")
            self.assertEqual(second["answers_added"], [])
            self.assertEqual({module["scripts"] for module in second["modules"]}, {"current"})
            self.assertTrue(second["current"])
            self.assertIsNone(second["next"])
            self.assertEqual(snapshot(project), before)
            self.assertEqual(bmad.stat().st_ino, inode)

    def test_setup_installs_only_allowlisted_shared_scripts_and_prunes_legacy_bloat(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = root / "bmad"
            write(skill / "SKILL.md", "---\nname: bmad\n---\n")
            write(skill / "assets" / "config.template.toml", MINIMAL_CONFIG)
            (skill / "scripts").mkdir(parents=True, exist_ok=True)
            for path in (REPO_ROOT / "skills" / "core-tools" / "bmad" / "scripts").glob("*.py"):
                shutil.copy2(path, skill / "scripts" / path.name)
            write_core(root)
            write_module_skill(root, "quiet-skill", "quiet")

            first = setup_report(self, project, skill)
            self.assertEqual(first["shared_scripts"], "created")
            bmad = project / "_bmad"
            installed_names = {p.name for p in (bmad / "scripts").iterdir()}
            self.assertEqual(installed_names, set(setup.SHARED_SCRIPTS))
            for excluded in ("setup.py", "migrate_v6.py", "validate_manifests.py", "stamp_release.py"):
                self.assertFalse((bmad / "scripts" / excluded).exists(), excluded)
            self.assertFalse((bmad / "core-tools").exists())
            self.assertFalse((bmad / "quiet").exists())
            self.assertTrue(status_report(self, project, skill)["current"])

            # Another skill writes structured [core] blocks through the shared copy, as bmad-customize does.
            written = subprocess.run(
                [sys.executable, str(bmad / "scripts" / "detect_env.py"), "write", "--scope", "project"]
                + ["--project-root", str(project), "--input", "-"],
                input='{"tooling": {"preferred": {"docs": "notion"}}}',
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(written.returncode, 0, written.stderr)
            user = tomllib.loads((bmad / "custom" / "config.user.toml").read_text(encoding="utf-8"))
            self.assertEqual(user["core"]["tooling"]["preferred"]["docs"], "notion")

            # Simulate an older project with leaked shared scripts and legacy module .gitkeep / pick_methods.py.
            for leaked in ("setup.py", "migrate_v6.py", "validate_manifests.py", "stamp_release.py"):
                write(bmad / "scripts" / leaked, "# legacy\n")
            write(bmad / "core-tools" / "scripts" / ".gitkeep", "")
            write(bmad / "core-tools" / "scripts" / "pick_methods.py", "# legacy\n")
            write(bmad / "quiet" / "scripts" / ".gitkeep", "")

            stale = status_report(self, project, skill)
            self.assertEqual(stale["shared_scripts"], "stale")
            self.assertEqual({item["scripts"] for item in stale["modules"]}, {"stale"})

            repaired = setup_report(self, project, skill)
            self.assertEqual(repaired["shared_scripts"], "repaired")
            self.assertEqual({item["scripts"] for item in repaired["modules"]}, {"repaired"})
            self.assertEqual({p.name for p in (bmad / "scripts").iterdir()}, set(setup.SHARED_SCRIPTS))
            self.assertFalse((bmad / "core-tools").exists())
            self.assertFalse((bmad / "quiet").exists())

            settled = setup_report(self, project, skill)
            self.assertFalse(settled["changed"])
            self.assertEqual(settled["shared_scripts"], "current")
            self.assertEqual({item["scripts"] for item in settled["modules"]}, {"current"})

    def test_setup_invalid_config_and_unreadable_script_are_atomic(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            module_skill = write_module_skill(root, "alpha-skill", "alpha", scripts={"scripts/tool.py": b"tool\n"})
            bmad = project / "_bmad"
            write(bmad / "config.toml", "invalid = [\n")
            write(bmad / "custom" / "keep.txt", "keep\n")
            before = (bmad / "custom" / "keep.txt").read_bytes()
            invalid = run_setup_python(project, skill)
            self.assertNotEqual(invalid.returncode, 0)
            self.assertIn(str(bmad / "config.toml"), invalid.stderr)
            self.assertEqual((bmad / "custom" / "keep.txt").read_bytes(), before)
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

            write(bmad / "config.toml", "[modules.alpha]\nkeep = 1\n")
            declared = (module_skill / "scripts" / "tool.py").resolve()
            real_read_bytes = Path.read_bytes

            def fail_selected(path: Path) -> bytes:
                if path == declared:
                    raise OSError("selected script unreadable")
                return real_read_bytes(path)

            with mock.patch.object(Path, "read_bytes", fail_selected):
                with self.assertRaisesRegex(Exception, "selected script unreadable"):
                    setup.setup(project, skill)
            self.assertEqual((bmad / "custom" / "keep.txt").read_bytes(), before)
            self.assertEqual(list(project.glob("_bmad.setup-*")), [])

    def test_setup_refuses_a_module_runtime_that_is_not_a_plain_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha")
            bmad = project / "_bmad"
            write(bmad / "config.toml", "[core]\nkeep = true\n")
            write(bmad / "alpha", "a file where the module folder belongs\n")
            before = snapshot(project)

            result = run_setup_python(project, skill)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(bmad / "alpha"), result.stderr)
            self.assertEqual(snapshot(project), before)

    def test_setup_replaces_symlinked_legacy_shared_scripts(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            legacy = root / "legacy-scripts"
            write(legacy / "resolve_config.py", "# legacy shared copy\n")
            bmad = project / "_bmad"
            write(bmad / "config.toml", "[core]\nkeep = true\n")
            (bmad / "scripts").symlink_to(legacy, target_is_directory=True)

            report = setup_report(self, project, skill)
            self.assertEqual(report["status"], "repaired")
            self.assertEqual(report["shared_scripts"], "repaired")
            scripts = bmad / "scripts"
            self.assertFalse(scripts.is_symlink())
            self.assertTrue(scripts.is_dir())
            self.assertTrue(scripts_match(scripts, skill / "scripts"))
            self.assertEqual([path.name for path in sorted(legacy.rglob("*"))], ["resolve_config.py"])
            self.assertEqual((legacy / "resolve_config.py").read_text(encoding="utf-8"), "# legacy shared copy\n")

            self.assertEqual(setup_report(self, project, skill)["status"], "current")

    def test_legacy_leftovers_are_left_alone(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            bmad = project / "_bmad"
            leftovers = {
                "_config/manifest.yaml": "leftover: installer\n",
                "_config/bmad-help.csv": "old-catalog\n",
                "config.user.toml": "# old-user\n",
                "core/config.yaml": "project_name: proj\n",
                "bmm/config.yaml": "project_name: proj\n",
                "core/v6-shims/shim.md": "shim\n",
            }
            write(bmad / "config.toml", "[core]\nkeep = true\n")
            for relative, content in leftovers.items():
                write(bmad / relative, content)

            status_report(self, project, skill)
            setup_report(self, project, skill)
            for relative, content in leftovers.items():
                self.assertEqual((bmad / relative).read_text(encoding="utf-8"), content)

    def test_a_missing_recommended_skill_is_listed_without_calling_it_a_fault(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, version="6.13.0")
            write_module_skill(root, "alpha-skill", "alpha", skill_fields={"recommended_skills": ["absent-skill"]})

            report = setup_report(self, project, skill)
            self.assertTrue(report["current"])
            self.assertEqual(report["unmet_requirements"], [])
            (entry,) = report["unmet_recommendations"]
            self.assertEqual(
                (entry["skill"], entry["requires"], entry["state"]), ("alpha-skill", "absent-skill", "missing")
            )

    def test_a_missing_required_skill_is_reported_with_its_install_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, version="6.13.0")
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                skill_fields={
                    "required_skills": [
                        {"skill": "absent-skill", "version": "1.0.0", "source": "github:acme/other-repo/skills"}
                    ]
                },
            )

            report = setup_report(self, project, skill)
            self.assertFalse(report["current"])
            self.assertEqual(
                report["unmet_requirements"],
                [
                    {
                        "skill": "alpha-skill",
                        "module": "alpha",
                        "requires": "absent-skill",
                        "minimum": "1.0.0",
                        "installed": None,
                        "state": "missing",
                        "source": "github:acme/other-repo/skills",
                        "channel": "skills-cli",
                        "install": "npx skills add acme/other-repo --skill absent-skill",
                    }
                ],
            )
            self.assertEqual(report["next"], "npx skills add acme/other-repo --skill absent-skill")

    def test_a_plain_requirement_takes_the_source_of_the_file_that_declares_it(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            write_bmod(
                root,
                "bmod-alpha",
                "alpha",
                skills=("alpha-skill",),
                update_source="plugin:alpha-plugin",
                extra_fields={"required_skills": ["module-need"]},
            )
            write_skill(
                root,
                "alpha-skill",
                "bmod-alpha",
                source="github:acme/alpha/skills",
                extra_fields={"required_skills": ["skill-need"]},
            )

            unmet = {entry["requires"]: entry for entry in setup_report(self, project, skill)["unmet_requirements"]}
            self.assertEqual(unmet["module-need"]["skill"], "bmod-alpha")
            self.assertEqual(unmet["module-need"]["source"], "plugin:alpha-plugin")
            self.assertEqual(unmet["module-need"]["channel"], "plugin")
            self.assertIsNone(unmet["module-need"]["install"])
            self.assertEqual(unmet["skill-need"]["skill"], "alpha-skill")
            self.assertEqual(unmet["skill-need"]["source"], "github:acme/alpha/skills")
            self.assertEqual(unmet["skill-need"]["install"], "npx skills add acme/alpha --skill skill-need")

    def test_a_requirement_that_names_the_declaring_skill_is_skipped(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", skill_fields={"required_skills": ["alpha-skill"]})

            self.assertEqual(setup_report(self, project, skill)["unmet_requirements"], [])


class BmadRequirementVersionTests(unittest.TestCase):
    def setUp(self):
        state = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(mock.patch.dict(os.environ, {"XDG_STATE_HOME": state}))

    def fixture(self, root: Path, *, core_version: str, record: bool = True) -> tuple[Path, Path]:
        project = root / "project"
        project.mkdir()
        skill = write_dest_bmad(root)
        write_core(root, version=core_version)
        if not record:
            shutil.rmtree(root / "bmod-core-tools")
        write_bmod(
            root,
            "bmod-alpha",
            "alpha",
            skills=("alpha-skill",),
            extra_fields={"required_skills": [{"skill": "bmad", "version": "6.13.0", "source": BMAD_SOURCE}]},
        )
        write_skill(root, "alpha-skill", "bmod-alpha")
        return project, skill

    def test_incompatible_dependency_pin_needs_a_choice_even_without_remote_versions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root, core_version="6.12.0")
            # The fixtures are installed beside the project, in global scope.
            state = root / "state"
            lock = state / "skills/.skill-lock.json"
            write(lock, json.dumps({"version": 3, "skills": {"bmod-core-tools": {"ref": "v6.12.0"}}}))
            with mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state)}):
                for report in (
                    setup_report(self, project, skill),
                    status_report(self, project, skill, "--module", "alpha"),
                ):
                    (entry,) = report["unmet_requirements"]
                    self.assertEqual(entry["pinned_ref"], "v6.12.0")
                    self.assertIn("6.13.0", entry["instruction"])
                    self.assertIsNone(entry["install"])
                    self.assertIsNone(report["next"])
                    self.assertFalse(report["current"])

    def test_a_version_is_checked_through_the_named_skills_module(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir), core_version="6.12.0")

            report = setup_report(self, project, skill)

            (unmet,) = report["unmet_requirements"]
            self.assertEqual(unmet["skill"], "bmod-alpha")
            self.assertEqual(unmet["requires"], "bmad")
            self.assertEqual(unmet["state"], "outdated")
            self.assertEqual(unmet["installed"], "6.12.0")
            self.assertEqual(unmet["minimum"], "6.13.0")
            self.assertEqual(unmet["install"], "bmad update")
            self.assertFalse(report["current"])
            self.assertEqual(report["next"], "bmad update")

    def test_a_met_minimum_and_its_next_build_are_accepted(self):
        for version in ("6.13.0", "6.13.0-next", "7.0.0"):
            with self.subTest(version=version), tempfile.TemporaryDirectory() as temp_dir:
                project, skill = self.fixture(Path(temp_dir), core_version=version)
                report = setup_report(self, project, skill)
                self.assertEqual(report["unmet_requirements"], [])
                self.assertTrue(report["current"])

    def test_a_single_skill_module_is_its_own_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(root, "solo", "solo", skills=None, version="1.0.0", skill={})
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                skill_fields={"required_skills": [{"skill": "solo", "version": "2.0.0", "source": "file:skills"}]},
            )

            (unmet,) = setup_report(self, project, skill)["unmet_requirements"]
            self.assertEqual((unmet["requires"], unmet["state"], unmet["installed"]), ("solo", "outdated", "1.0.0"))

    def test_a_required_skill_with_no_bmod_file_has_an_unknown_version(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root, core_version="6.13.0")
            write_bmod(
                root,
                "bmod-beta",
                "beta",
                skills=(),
                extra_fields={"required_skills": [{"skill": "old-skill", "version": "2.0.0", "source": BMAD_SOURCE}]},
            )
            (root / "old-skill").mkdir()
            (root / "old-skill" / "SKILL.md").write_text("# from before module records\n", encoding="utf-8")

            report = status_report(self, project, skill)

            (unmet,) = report["unmet_requirements"]
            self.assertEqual(
                (unmet["requires"], unmet["state"], unmet["installed"]), ("old-skill", "unknown-version", None)
            )
            self.assertEqual(unmet["install"], "bmad update")
            self.assertFalse(report["current"])
            self.assertEqual(report["next"], "bmad update")

    def test_a_missing_module_record_with_no_install_command_is_not_current(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir), core_version="6.13.0", record=False)

            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                self.assertEqual([entry["install"] for entry in report["missing_module_records"]], [None])
                self.assertFalse(report["current"])

    def test_a_skill_without_its_module_record_is_not_called_outdated(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir), core_version="6.12.0", record=False)

            report = status_report(self, project, skill)

            self.assertEqual(report["unmet_requirements"], [])
            self.assertEqual(
                report["missing_module_records"],
                [
                    {
                        "skill": "bmad",
                        "bmod": "bmod-core-tools",
                        "source": "file:skills",
                        "channel": "local",
                        "install": None,
                    }
                ],
            )


class BmadDiscoveryTests(unittest.TestCase):
    def test_a_single_skill_module_holds_both_tables_in_one_file(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write(
                root / "release-notes" / "bmod.toml",
                "[bmod]\n"
                'code = "notes"\n'
                'version = "1.0.0"\n'
                'update_source = "github:acme/release-notes-skill"\n\n'
                "[[bmod.knowledge]]\n"
                'path = "help.md"\n\n'
                "[[bmod.config_questions]]\n"
                'key = "changelog_path"\n'
                'prompt = "Which file is the changelog?"\n'
                'default = "CHANGELOG.md"\n\n'
                "[skill]\n"
                'scripts = ["scripts/notes.py"]\n',
            )
            (root / "release-notes" / "scripts").mkdir()
            (root / "release-notes" / "scripts" / "notes.py").write_bytes(b"# notes\n")

            parsed = setup.parse_bmod_file(
                root / "release-notes" / "bmod.toml", (root / "release-notes" / "bmod.toml").read_bytes()
            )
            self.assertIsNone(parsed.bmod.skills)
            self.assertEqual(parsed.skill.bmod, None)
            self.assertEqual(parsed.skill.source, None)
            self.assertEqual([entry.path.as_posix() for entry in parsed.bmod.knowledge], ["help.md"])
            self.assertIsNone(parsed.bmod.knowledge[0].skills)

            (module,) = setup.discover_installation(skill).modules
            self.assertEqual(
                (module.module, module.folder, module.skills), ("notes", "release-notes", ("release-notes",))
            )

            report = setup_report(
                self,
                project,
                skill,
                "--module",
                "notes",
                *module_answers_args(project, {"notes": {"changelog_path": "NOTES.md"}}),
            )
            self.assertEqual(report["problems"], [])
            self.assertEqual(report["missing_module_records"], [])
            self.assertEqual(report["modules"][0]["skills"], ["release-notes"])
            self.assertEqual((project / "_bmad" / "notes" / "scripts" / "notes.py").read_bytes(), b"# notes\n")
            config = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(config["modules"]["notes"]["changelog_path"], "NOTES.md")

    def test_bmod_and_source_are_ignored_in_a_skill_table_beside_its_record(self):
        setup = load_setup()
        raw = (
            b'[bmod]\ncode = "notes"\nversion = "1.0.0"\nupdate_source = "file:skills"\n\n'
            b'[skill]\nbmod = "../anything"\nsource = 7\n'
        )
        parsed = setup.parse_bmod_file(Path("notes/bmod.toml"), raw)
        self.assertIsNone(parsed.skill.bmod)
        self.assertIsNone(parsed.skill.source)

    def test_a_record_with_no_skills_list_and_no_skill_table_has_no_skills(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = write_dest_bmad(root)
            write_bmod(root, "bmod-rooms", "rooms", skills=None)

            (module,) = setup.discover_installation(skill).modules

            self.assertEqual(module.skills, ())

    def test_unknown_keys_and_tables_are_ignored_at_every_level(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write(
                root / "bmod-alpha" / "bmod.toml",
                'builder_note = "top-level key"\n\n'
                "[bmod]\n"
                'code = "alpha"\n'
                'version = "1.2.3"\n'
                'update_source = "file:skills"\n'
                'skills = ["alpha-skill"]\n'
                'future_key = "anything"\n'
                'required_skills = [{ skill = "bmad", source = "file:skills", reason = "unknown key" }]\n\n'
                "[[bmod.knowledge]]\n"
                'path = "help.md"\n'
                'audience = "unknown key"\n\n'
                "[bmod.acme]\n"
                'support = "https://example.com/support"\n\n'
                "[bmod.acme.nested]\n"
                "deep = true\n\n"
                "[unrelated]\n"
                "format = 2\n",
            )
            write(
                root / "alpha-skill" / "bmod.toml",
                '[skill]\nbmod = "bmod-alpha"\nsource = "file:skills"\nfuture_key = [1, 2]\n\n'
                "[skill.acme]\nnote = true\n\n[other]\nkey = 1\n",
            )

            (module,) = setup.discover_installation(skill).modules
            self.assertEqual(module.skills, ("alpha-skill",))
            self.assertEqual(module.parsed.required_skills, (setup.Requirement("bmad", None, "file:skills"),))

            report = setup_report(self, project, skill)
            self.assertEqual(report["problems"], [])
            self.assertTrue(report["current"])

    def test_requirement_lists_mix_plain_names_and_tables(self):
        setup = load_setup()
        raw = (
            b'[skill]\nbmod = "bmod-alpha"\nsource = "file:skills"\n'
            b"required_skills = [\n"
            b'  "plain-skill",\n'
            b'  { skill = "other", source = "github:acme/tools/skills" },\n'
            b'  { skill = "bmad", version = "6.13.0", source = "github:bmad-code-org/BMAD-METHOD/skills" },\n'
            b"]\n"
        )
        parsed = setup.parse_bmod_file(Path("alpha-skill/bmod.toml"), raw)
        self.assertEqual(
            parsed.skill.required_skills,
            (
                setup.Requirement("plain-skill", None, None),
                setup.Requirement("other", None, "github:acme/tools/skills"),
                setup.Requirement("bmad", "6.13.0", BMAD_SOURCE),
            ),
        )
        self.assertEqual(parsed.skill.recommended_skills, ())

    def test_a_duplicate_module_code_is_reported_and_the_first_folder_wins(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            question = {"key": "answer", "prompt": "From the first record", "default": "yes"}
            write_bmod(root, "bmod-alpha", "alpha", version="1.0.0", questions=(question,))
            write_bmod(
                root,
                "zz-alpha-again",
                "alpha",
                version="9.0.0",
                questions=({**question, "prompt": "From the second record"},),
            )

            report = status_report(self, project, skill)

            (module,) = report["modules"]
            self.assertEqual((module["folder"], module["version"]), ("bmod-alpha", "1.0.0"))
            self.assertEqual([item["prompt"] for item in report["pending_questions"]], ["From the first record"])
            (problem,) = report["problems"]
            self.assertEqual(
                (problem["kind"], problem["module"], problem["folder"], problem["kept"]),
                ("duplicate-module", "alpha", "zz-alpha-again", "bmod-alpha"),
            )
            self.assertFalse(report["current"])

    def test_a_membership_mismatch_is_reported_both_ways_and_nothing_is_raised(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(root, "bmod-alpha", "alpha", skills=("alpha-skill", "borrowed-skill"))
            write_bmod(root, "bmod-beta", "beta", skills=())
            write_skill(root, "alpha-skill", "bmod-alpha")
            write_skill(root, "borrowed-skill", "bmod-beta", scripts={"scripts/tool.py": b"# tool\n"})
            write_skill(root, "unlisted-skill", "bmod-alpha")

            report = setup_report(self, project, skill)

            problems = {(item["kind"], item["skill"], item["bmod"]) for item in report["problems"]}
            self.assertEqual(
                problems,
                {
                    ("membership", "borrowed-skill", "bmod-alpha"),
                    ("membership", "borrowed-skill", "bmod-beta"),
                    ("membership", "unlisted-skill", "bmod-alpha"),
                },
            )
            self.assertFalse(report["current"])
            self.assertFalse((project / "_bmad" / "alpha" / "scripts" / "tool.py").exists())
            self.assertFalse((project / "_bmad" / "beta" / "scripts" / "tool.py").exists())

    def test_a_two_table_file_whose_skills_list_leaves_itself_out_is_reported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(root, "solo", "solo", skills=("other-skill",), update_source="plugin:solo", skill={})

            report = status_report(self, project, skill)

            (problem,) = report["problems"]
            self.assertEqual((problem["kind"], problem["skill"], problem["bmod"]), ("membership", "solo", "solo"))
            self.assertEqual(report["modules"][0]["absent_skills"], ["other-skill"])

    def test_listed_skills_that_are_not_installed_are_named(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(root, "bmod-alpha", "alpha", skills=("alpha-skill", "not-installed"))
            write_skill(root, "alpha-skill", "bmod-alpha")

            (module,) = status_report(self, project, skill)["modules"]

            self.assertEqual(module["skills"], ["alpha-skill"])
            self.assertEqual(module["absent_skills"], ["not-installed"])
            self.assertIsNone(module["absent_install"])

    def test_skills_the_user_did_not_install_get_one_install_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir).resolve()
            project = root / "project"
            installed = project / ".agents" / "skills"
            installed.mkdir(parents=True)
            skill = write_dest_bmad(installed)
            write_bmod(
                installed, "bmod-alpha", "alpha", skills=("alpha-skill", "one", "two"), update_source=BMAD_SOURCE
            )
            write_skill(installed, "alpha-skill", "bmod-alpha", source=BMAD_SOURCE)

            (module,) = setup_report(self, project, skill)["modules"]
            self.assertEqual(module["absent_skills"], ["one", "two"])
            self.assertEqual(module["absent_install"], "npx skills add bmad-code-org/BMAD-METHOD --skill one two")

            (global_module,) = setup_report(self, root / "other", skill)["modules"]
            self.assertTrue(global_module["absent_install"].endswith(" -g"))

    def test_bmad_runs_with_no_core_tools_record(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write(root / "bmad" / "bmod.toml", dump_bmod_toml(skill={"bmod": "bmod-core-tools", "source": BMAD_SOURCE}))
            command = "npx skills add bmad-code-org/BMAD-METHOD --skill bmod-core-tools"

            status = status_report(self, project, skill)

            self.assertEqual(status["bmad"], {"skill": "bmad", "version": None, "module": None})
            self.assertEqual(status["modules"], [])
            self.assertEqual(
                status["missing_module_records"],
                [
                    {
                        "skill": "bmad",
                        "bmod": "bmod-core-tools",
                        "source": BMAD_SOURCE,
                        "channel": "skills-cli",
                        "install": command,
                    }
                ],
            )
            self.assertEqual(status["next"], command)
            self.assertFalse(status["current"])

            report = setup_report(self, project, skill)
            self.assertEqual(report["status"], "created")
            self.assertIsNone(report["bmad"]["version"])
            self.assertEqual(report["next"], command)
            self.assertTrue((project / "_bmad" / "scripts" / "resolve_config.py").is_file())

            unknown = setup_report(self, project, skill, "--module", "core-tools")
            self.assertEqual(unknown["status"], "unknown-module")
            self.assertEqual([item["install"] for item in unknown["missing_module_records"]], [command])


class BmadModuleFilterTests(unittest.TestCase):
    def fixture(self, root: Path) -> tuple[Path, Path]:
        project = root / "project"
        project.mkdir()
        skill = write_dest_bmad(root)
        for code in ("alpha", "beta"):
            write_module_skill(
                root,
                f"{code}-skill",
                code,
                questions=({"key": "answer", "prompt": f"Answer for {code}", "default": "yes"},),
                scripts={"scripts/tool.py": code.encode()},
            )
        return project, skill

    def test_a_module_is_found_by_code_and_by_its_bmod_name(self):
        for name in ("beta", "bmod-beta"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temp_dir:
                project, skill = self.fixture(Path(temp_dir))

                listed = run_setup_python(project, skill, "--list-config-questions", "--module", name)
                self.assertEqual(listed.returncode, 0, msg=listed.stderr)
                self.assertEqual([item["module"] for item in json.loads(listed.stdout)], ["beta"])

                status = status_report(self, project, skill, "--module", name)
                self.assertEqual(status["module"], "beta")
                self.assertEqual([item["module"] for item in status["modules"]], ["beta"])
                self.assertEqual([item["module"] for item in status["pending_questions"]], ["beta"])
                self.assertEqual(status["next"], "bmad setup beta")

                report = setup_report(
                    self,
                    project,
                    skill,
                    "--module",
                    name,
                    *module_answers_args(project, {"beta": {"answer": "chosen"}}),
                )
                self.assertEqual(report["module"], "beta")
                self.assertEqual([item["module"] for item in report["modules"]], ["beta"])
                self.assertEqual(list(report["answers"]), ["beta"])
                self.assertEqual([item["module"] for item in report["pending_questions"]], ["alpha"])
                self.assertEqual(report["next"], "bmad setup")
                self.assertFalse(report["current"])
                bmad = project / "_bmad"
                config = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
                self.assertEqual(config["modules"]["beta"]["answer"], "chosen")
                self.assertNotIn("alpha", config["modules"])
                self.assertTrue((bmad / "beta" / "scripts" / "tool.py").is_file())
                self.assertFalse((bmad / "alpha").exists())
                # The install-wide parts run for a named module too.
                self.assertTrue(scripts_match(bmad / "scripts", skill / "scripts"))

    def test_a_module_code_wins_over_a_folder_with_the_same_name(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(root, "beta", "alpha", update_source="plugin:x")
            write_bmod(root, "bmod-gamma", "beta", update_source="plugin:x")
            write_bmod(root, "zeta", "bmod-beta", update_source="plugin:x")

            for name, code in (("beta", "beta"), ("alpha", "alpha"), ("bmod-beta", "bmod-beta"), ("zeta", "bmod-beta")):
                with self.subTest(name=name):
                    self.assertEqual(status_report(self, project, skill, "--module", name)["module"], code)

    def test_an_answer_for_another_module_is_refused_when_one_is_named(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))

            result = run_setup_python(
                project,
                skill,
                "--module",
                "beta",
                *module_answers_args(project, {"alpha": {"answer": "x"}, "beta": {"answer": "y"}}),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("modules.alpha.answer", result.stderr)
            self.assertFalse((project / "_bmad").exists())

    def test_a_failure_is_one_error_line_and_a_missing_answers_file_reads_plainly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))

            result = run_setup_python(project, skill)

            self.assertEqual(result.returncode, 1)
            self.assertEqual(
                result.stderr,
                "error: pending question modules.alpha.answer has no answer; "
                "pass --module-answers (run --list-config-questions first)\n",
            )
            self.assertEqual(result.stdout, "")
            self.assertFalse((project / "_bmad").exists())

    def test_an_unknown_name_lists_the_installed_modules_and_changes_nothing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root)
            before = snapshot(root)

            for extra, mode in (
                ((), "setup"),
                (("--status",), "status"),
                (("--list-config-questions",), "list-config-questions"),
            ):
                with self.subTest(mode=mode):
                    report = setup_report(self, project, skill, "--module", "nope", *extra)
                    self.assertEqual(
                        report,
                        {
                            "mode": mode,
                            "status": "unknown-module",
                            "changed": False,
                            "module": "nope",
                            "installed_modules": ["alpha", "beta"],
                            "missing_module_records": [],
                        },
                    )
            self.assertEqual(snapshot(root), before)

    def test_an_unknown_name_whose_skill_is_present_gives_the_install_command(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root)
            write_skill(root, "gamma-skill", "bmod-gamma", source="github:acme/gamma/skills")

            for name in ("gamma", "bmod-gamma"):
                with self.subTest(name=name):
                    report = setup_report(self, project, skill, "--module", name)
                    self.assertEqual(report["status"], "unknown-module")
                    (record,) = report["missing_module_records"]
                    self.assertEqual(record["skill"], "gamma-skill")
                    self.assertEqual(record["install"], "npx skills add acme/gamma --skill bmod-gamma")
            self.assertFalse((project / "_bmad").exists())


class BmadConfigScopeTests(unittest.TestCase):
    QUESTIONS = (
        {"key": "notes_folder", "prompt": "Where should notes go?", "default": "{directory_name}/notes"},
        {"key": "note_style", "scope": "user", "prompt": "Bullets or prose?", "default": "bullets"},
    )

    def fixture(self, root: Path) -> tuple[Path, Path]:
        project = root / "project"
        project.mkdir()
        skill = write_dest_bmad(root)
        write_module_skill(root, "alpha-skill", "alpha", questions=self.QUESTIONS)
        return project, skill

    def pending(self, project: Path, skill: Path) -> list[tuple[str, str]]:
        result = run_setup_python(project, skill, "--list-config-questions")
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        return [(item["key"], item["scope"]) for item in json.loads(result.stdout)]

    def answer_all(self, project: Path, skill: Path) -> dict:
        return setup_report(
            self,
            project,
            skill,
            *module_answers_args(project, {"alpha": {"notes_folder": "docs/notes", "note_style": "prose"}}),
        )

    def test_scope_is_team_by_default_and_only_team_or_user(self):
        setup = load_setup()
        base = '[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n\n[[bmod.config_questions]]\n'
        question = 'key = "style"\nprompt = "Style?"\ndefault = "plain"\n'
        path = Path("bmod-alpha/bmod.toml")

        self.assertEqual(setup.parse_bmod_file(path, (base + question).encode()).bmod.questions[0].scope, "team")
        for scope in ("team", "user"):
            parsed = setup.parse_bmod_file(path, (base + question + f'scope = "{scope}"\n').encode())
            self.assertEqual(parsed.bmod.questions[0].scope, scope)
        for bad in ('"project"', '"User"', '""', "7", "true"):
            with self.subTest(scope=bad), self.assertRaises(Exception) as caught:
                setup.parse_bmod_file(path, (base + question + f"scope = {bad}\n").encode())
            self.assertIn("scope", str(caught.exception))
            self.assertIn(str(path), str(caught.exception))

    def test_the_question_list_carries_each_scope(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))

            result = run_setup_python(project, skill, "--list-config-questions")

            self.assertEqual(result.returncode, 0, msg=result.stderr)
            self.assertEqual(
                json.loads(result.stdout),
                [
                    {
                        "module": "alpha",
                        "key": "notes_folder",
                        "prompt": "Where should notes go?",
                        "default": "project/notes",
                        "scope": "team",
                    },
                    {
                        "module": "alpha",
                        "key": "note_style",
                        "prompt": "Bullets or prose?",
                        "default": "bullets",
                        "scope": "user",
                    },
                ],
            )
            self.assertFalse((project / "_bmad").exists())

    def test_a_user_answer_lands_in_the_user_file_and_not_in_the_team_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))

            report = self.answer_all(project, skill)

            bmad = project / "_bmad"
            team = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            user = tomllib.loads((bmad / "custom" / "config.user.toml").read_text(encoding="utf-8"))
            self.assertEqual(team["modules"]["alpha"], {"notes_folder": "docs/notes"})
            self.assertEqual(user, {"modules": {"alpha": {"note_style": "prose"}}})
            self.assertEqual(
                report["answers_added"],
                [
                    {"module": "alpha", "key": "notes_folder", "scope": "team", "file": "_bmad/config.toml"},
                    {
                        "module": "alpha",
                        "key": "note_style",
                        "scope": "user",
                        "file": "_bmad/custom/config.user.toml",
                    },
                ],
            )
            self.assertEqual(
                report["answers"]["alpha"],
                [
                    {"key": "notes_folder", "scope": "team", "file": "_bmad/config.toml", "value": "docs/notes"},
                    {
                        "key": "note_style",
                        "scope": "user",
                        "file": "_bmad/custom/config.user.toml",
                        "value": "prose",
                    },
                ],
            )
            self.assertEqual(self.pending(project, skill), [])

            resolved = subprocess.run(
                [
                    sys.executable,
                    str(bmad / "scripts" / "resolve_config.py"),
                    "--project-root",
                    str(project),
                    "--key",
                    "modules.alpha",
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(resolved.returncode, 0, msg=resolved.stderr)
            self.assertIn("prose", resolved.stdout)
            self.assertIn("docs/notes", resolved.stdout)

    def test_deleting_the_user_file_makes_only_the_user_question_pending_again(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            self.answer_all(project, skill)
            bmad = project / "_bmad"
            team_before = (bmad / "config.toml").read_bytes()

            (bmad / "custom" / "config.user.toml").unlink()

            self.assertEqual(self.pending(project, skill), [("note_style", "user")])
            status = status_report(self, project, skill)
            self.assertEqual(
                [(item["key"], item["scope"]) for item in status["pending_questions"]], [("note_style", "user")]
            )
            self.assertEqual(status["next"], "bmad setup")
            report = setup_report(
                self, project, skill, *module_answers_args(project, {"alpha": {"note_style": "bullets"}})
            )
            self.assertEqual([item["key"] for item in report["answers_added"]], ["note_style"])
            self.assertEqual((bmad / "config.toml").read_bytes(), team_before)
            user = tomllib.loads((bmad / "custom" / "config.user.toml").read_text(encoding="utf-8"))
            self.assertEqual(user["modules"]["alpha"]["note_style"], "bullets")

    def test_a_user_question_is_pending_whatever_the_team_file_says(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            write(
                project / "_bmad" / "config.toml",
                '[modules.alpha]\nnotes_folder = "team"\nnote_style = "a teammate\'s answer"\n',
            )

            self.assertEqual(self.pending(project, skill), [("note_style", "user")])

    def test_an_existing_value_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            bmad = project / "_bmad"
            write(bmad / "config.toml", '[modules.alpha]\nnotes_folder = "team keeps this"\n')
            write(
                bmad / "custom" / "config.user.toml",
                '[core]\nuser_name = "Sam"\n\n[modules.alpha]\nnote_style = "user keeps this"\n\n'
                "[modules.other]\nflag = true\n",
            )
            user_before = (bmad / "custom" / "config.user.toml").read_bytes()
            self.assertEqual(self.pending(project, skill), [])

            refused = run_setup_python(
                project,
                skill,
                *module_answers_args(project, {"alpha": {"notes_folder": "new", "note_style": "new"}}),
            )
            self.assertNotEqual(refused.returncode, 0)
            self.assertIn("not a pending question", refused.stderr)

            report = setup_report(self, project, skill)
            self.assertEqual(report["answers_added"], [])
            self.assertEqual(
                [item["value"] for item in report["answers"]["alpha"]], ["team keeps this", "user keeps this"]
            )
            team = tomllib.loads((bmad / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(team["modules"]["alpha"]["notes_folder"], "team keeps this")
            self.assertEqual((bmad / "custom" / "config.user.toml").read_bytes(), user_before)

    def test_a_new_user_answer_keeps_every_value_already_in_the_user_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            bmad = project / "_bmad"
            write(
                bmad / "custom" / "config.user.toml",
                '[core]\nuser_name = "Sam"\n\n[modules.alpha]\nother = 42\n',
            )

            self.answer_all(project, skill)

            user = tomllib.loads((bmad / "custom" / "config.user.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                user,
                {"core": {"user_name": "Sam"}, "modules": {"alpha": {"other": 42, "note_style": "prose"}}},
            )

    def test_new_answers_keep_the_comments_and_layout_of_both_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root)
            write_module_skill(
                root,
                "beta-skill",
                "beta",
                questions=({"key": "style", "scope": "user", "prompt": "Style?", "default": "plain"},),
            )
            setup_report(
                self, project, skill, "--module", "beta", *module_answers_args(project, {"beta": {"style": "b"}})
            )
            bmad = project / "_bmad"
            team_text = (
                (bmad / "config.toml").read_text(encoding="utf-8")
                + "\n# why alpha is set up this way\n[modules.alpha]\nother = 1  # keep me\n\n"
                "# the table after alpha\n[modules.zeta]\nflag = true\n"
            )
            user_text = (
                '# my own notes\n[core]\nuser_name = "Sam"  # that is me\n\n'
                '[modules.beta]\nstyle = "b"\n# trailing comment\n'
            )
            write(bmad / "config.toml", team_text)
            write(bmad / "custom" / "config.user.toml", user_text)

            self.answer_all(project, skill)

            self.assertEqual(
                (bmad / "config.toml").read_text(encoding="utf-8"),
                team_text.replace("other = 1  # keep me\n", 'other = 1  # keep me\nnotes_folder = "docs/notes"\n'),
            )
            self.assertEqual(
                (bmad / "custom" / "config.user.toml").read_text(encoding="utf-8"),
                user_text + '\n[modules.alpha]\nnote_style = "prose"\n',
            )

    def test_keys_a_new_template_adds_keep_the_comments_and_layout_of_the_team_file(self):
        # A release that adds a key to config.template.toml used to re-render every project's committed
        # config.toml, dropping its comments and reordering its tables.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root)
            self.answer_all(project, skill)
            team_file = project / "_bmad" / "custom" / ".." / "config.toml"
            team_text = (
                "# the team's own notes\n"
                + team_file.read_text(encoding="utf-8")
                + "\n# the table after alpha\n[modules.zeta]\nother = 1  # keep me\n"
            )
            write(team_file, team_text)
            write(
                skill / "assets" / "config.template.toml",
                MINIMAL_CONFIG.replace(
                    "[agents.bmad-agent-pm]",
                    'review_language = "English"\nstrict = true\n\n[agents.bmad-agent-pm]',
                )
                + '\n[agents.bmad-agent-new]\nname = "Nia"\n',
            )

            self.assertEqual(setup_report(self, project, skill)["config"], "updated")

            expected = team_text.replace(
                'output_folder = "{project-root}/_bmad-output"\n',
                'output_folder = "{project-root}/_bmad-output"\nreview_language = "English"\nstrict = true\n',
            )
            expected += '\n[agents.bmad-agent-new]\nname = "Nia"\n'
            self.assertEqual(team_file.read_text(encoding="utf-8"), expected)
            self.assertEqual(setup_report(self, project, skill)["config"], "current")

    def test_a_table_that_cannot_be_placed_by_text_is_rendered_with_every_value_kept(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            user_file = project / "_bmad" / "custom" / "config.user.toml"
            write(user_file, '# comment\nmodules.alpha.other = 42\n\n[core]\nuser_name = "Sam"\n')

            self.answer_all(project, skill)

            self.assertEqual(
                tomllib.loads(user_file.read_text(encoding="utf-8")),
                {"core": {"user_name": "Sam"}, "modules": {"alpha": {"other": 42, "note_style": "prose"}}},
            )

    def test_an_unparseable_user_file_stops_setup_before_any_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            user_file = project / "_bmad" / "custom" / "config.user.toml"
            write(user_file, "[broken\n")
            before = snapshot(project)

            result = run_setup_python(project, skill)

            self.assertNotEqual(result.returncode, 0)
            self.assertIn(str(user_file), result.stderr)
            self.assertEqual(snapshot(project), before)

    def test_a_symlinked_user_file_is_never_written_through(self):
        if not symlink_to_temp_dir_succeeds():
            self.skipTest("symlinks not available")
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project, skill = self.fixture(root)
            outside = root / "outside.toml"
            write(outside, "[core]\nkeep = true\n")
            custom = project / "_bmad" / "custom"
            custom.mkdir(parents=True)
            os.symlink(outside, custom / "config.user.toml")

            result = run_setup_python(
                project,
                skill,
                *module_answers_args(project, {"alpha": {"notes_folder": "n", "note_style": "prose"}}),
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("symlink", result.stderr)
            self.assertEqual(outside.read_text(encoding="utf-8"), "[core]\nkeep = true\n")
            self.assertFalse((project / "_bmad" / "config.toml").exists())

    def test_the_custom_gitignore_is_written_once_and_never_edited(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            gitignore = project / "_bmad" / "custom" / ".gitignore"

            first = self.answer_all(project, skill)
            self.assertEqual(first["custom_gitignore"], "created")
            self.assertEqual(gitignore.read_text(encoding="utf-8"), "*.user.toml\n")

            for covered in ("# ours now\n*.toml\n", "config.user.toml\n", "  *  \n"):
                gitignore.write_text(covered, encoding="utf-8")
                second = setup_report(self, project, skill)
                self.assertEqual(second["custom_gitignore"], "current")
                self.assertFalse(second["changed"])
                self.assertEqual(second["problems"], [])
                self.assertEqual(gitignore.read_text(encoding="utf-8"), covered)

    def test_a_gitignore_that_does_not_cover_user_answers_is_reported_and_never_edited(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            self.answer_all(project, skill)
            gitignore = project / "_bmad" / "custom" / ".gitignore"
            gitignore.write_text("# *.user.toml\nnotes/\n", encoding="utf-8")

            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                self.assertEqual(report["custom_gitignore"], "unprotected")
                (problem,) = report["problems"]
                self.assertEqual(problem["kind"], "custom-gitignore")
                self.assertIn("may be committed", problem["message"])
                self.assertFalse(report["current"])
                self.assertIsNone(report["next"])
            self.assertEqual(gitignore.read_text(encoding="utf-8"), "# *.user.toml\nnotes/\n")

    def test_files_saved_with_a_byte_order_mark_are_read_and_left_alone(self):
        # Windows PowerShell 5.1 (Set-Content -Encoding UTF8) and Notepad's "UTF-8 with BOM" write one.
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            self.answer_all(project, skill)
            files = [
                project / "_bmad" / "config.toml",
                project / "_bmad" / "custom" / "config.user.toml",
                project / "_bmad" / "custom" / ".gitignore",
            ]
            for path in files:
                path.write_bytes(b"\xef\xbb\xbf" + path.read_bytes())
            before = {path: path.read_bytes() for path in files}

            self.assertEqual(self.pending(project, skill), [])
            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                self.assertEqual(report["custom_gitignore"], "current")
                self.assertEqual(report["problems"], [])
            self.assertFalse(report["changed"])
            self.assertEqual({path: path.read_bytes() for path in files}, before)

    def test_a_custom_folder_without_a_gitignore_gets_one(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            self.answer_all(project, skill)
            custom = project / "_bmad" / "custom"
            (custom / ".gitignore").unlink()
            write(custom / "keep.txt", "keep\n")

            status = status_report(self, project, skill)
            self.assertEqual(status["custom_gitignore"], "missing")
            self.assertEqual(status["next"], "bmad setup")
            report = setup_report(self, project, skill)

            self.assertEqual(report["custom_gitignore"], "created")
            self.assertEqual((custom / ".gitignore").read_text(encoding="utf-8"), "*.user.toml\n")
            self.assertEqual((custom / "keep.txt").read_text(encoding="utf-8"), "keep\n")

    def test_the_render_folder_is_ignored_by_git_and_its_gitignore_is_never_edited(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            project, skill = self.fixture(Path(temp_dir))
            self.answer_all(project, skill)
            render = project / "_bmad" / "render"
            self.assertEqual((render / ".gitignore").read_text(encoding="utf-8"), "*\n!.gitignore\n")

            # A project that set up before this rule existed is owed a setup, which adds it.
            (render / ".gitignore").unlink()
            write(render / "bmad-build" / "snapshot.md", "rendered\n")
            self.assertEqual(status_report(self, project, skill)["next"], "bmad setup")
            self.assertTrue(setup_report(self, project, skill)["changed"])
            self.assertEqual((render / ".gitignore").read_text(encoding="utf-8"), "*\n!.gitignore\n")
            self.assertEqual((render / "bmad-build" / "snapshot.md").read_text(encoding="utf-8"), "rendered\n")
            if shutil.which("git"):
                env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
                subprocess.run(["git", "init", "-q"], cwd=project, env=env, check=True)

                def check_ignore(path: str) -> subprocess.CompletedProcess:
                    command = ["git", "check-ignore", "-v", "--no-index", path]
                    return subprocess.run(command, cwd=project, env=env, capture_output=True, text=True)

                self.assertTrue(
                    check_ignore("_bmad/render/bmad-build/snapshot.md").stdout.startswith("_bmad/render/.gitignore:1:*")
                )
                self.assertTrue(
                    check_ignore("_bmad/render/.gitignore").stdout.startswith("_bmad/render/.gitignore:2:!.gitignore")
                )

            (render / ".gitignore").write_text("# ours now\n", encoding="utf-8")
            self.assertFalse(setup_report(self, project, skill)["changed"])
            self.assertEqual((render / ".gitignore").read_text(encoding="utf-8"), "# ours now\n")


class BmadStatusTests(unittest.TestCase):
    def test_status_changes_nothing_on_disk(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, update_source="file:sources")
            write_module_skill(
                root,
                "alpha-skill",
                "alpha",
                update_source="file:sources",
                questions=({"key": "answer", "prompt": "Answer", "default": "yes"},),
                scripts={"scripts/tool.py": b"tool\n"},
            )
            write_bmod(project / "sources", "bmod-alpha", "alpha", version="2.0.0")
            write(project / "skills-lock.json", "keep\n")

            before = snapshot(root)
            fresh = status_report(self, project, skill)
            self.assertEqual(snapshot(root), before)
            self.assertFalse(fresh["bmad_exists"])
            self.assertEqual(fresh["shared_scripts"], "missing")
            self.assertEqual(fresh["next"], "bmad update")

            bmad = project / "_bmad"
            write(bmad / "config.toml", "[core]\nkeep = true\n")
            write(bmad / "scripts" / "stale.py", "stale\n")
            write(bmad / "alpha" / "scripts" / "tool.py", "old\n")
            before = snapshot(root)
            stale = status_report(self, project, skill)
            self.assertEqual(snapshot(root), before)
            self.assertTrue(stale["bmad_exists"])
            self.assertEqual(stale["shared_scripts"], "stale")
            alpha = next(item for item in stale["modules"] if item["module"] == "alpha")
            self.assertEqual(alpha["scripts"], "stale")
            self.assertEqual(alpha["update"]["state"], "newer-available")
            self.assertEqual(alpha["update"]["source_version"], "2.0.0")
            self.assertEqual([item["key"] for item in stale["pending_questions"]], ["answer"])
            self.assertFalse(stale["current"])

    def test_status_names_setup_when_only_setup_is_owed_and_nothing_when_current(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, update_source="file:sources")
            write_bmod(project / "sources", "bmod-core-tools", "core-tools")

            self.assertEqual(status_report(self, project, skill)["next"], "bmad setup")
            setup_report(self, project, skill)
            current = status_report(self, project, skill)
            self.assertIsNone(current["next"])
            self.assertTrue(current["current"])
            self.assertEqual(current["bmad"]["version"], "1.2.3")

            # A newer bmad skill copy leaves _bmad/scripts stale; setup refreshes it and asks nothing.
            with (skill / "scripts" / "resolve_config.py").open("a", encoding="utf-8") as stream:
                stream.write("\n# newer\n")
            stale = status_report(self, project, skill)
            self.assertEqual(stale["shared_scripts"], "stale")
            self.assertEqual(stale["next"], "bmad setup")
            self.assertEqual(stale["pending_questions"], [])
            repaired = setup_report(self, project, skill)
            self.assertEqual((repaired["status"], repaired["shared_scripts"]), ("repaired", "repaired"))
            self.assertTrue(status_report(self, project, skill)["current"])

    def test_an_output_folder_moved_in_a_custom_layer_is_the_one_setup_keeps(self):
        # The skills read core.output_folder through the custom and user layers; setup and status must too,
        # or status owes setup forever and setup recreates the unused _bmad-output on every run.
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            setup_report(self, project, skill)
            write(project / "_bmad" / "custom" / "config.toml", '[core]\noutput_folder = "{project-root}/docs/work"\n')
            write(project / "_bmad" / "custom" / "config.user.toml", '[core]\noutput_folder = "docs/mine"\n')
            shutil.rmtree(project / "_bmad-output")

            self.assertEqual(status_report(self, project, skill)["next"], "bmad setup")
            self.assertTrue(setup_report(self, project, skill)["changed"])
            self.assertTrue((project / "docs" / "mine").is_dir())
            self.assertFalse((project / "docs" / "work").exists())
            self.assertFalse((project / "_bmad-output").exists())
            self.assertIsNone(status_report(self, project, skill)["next"])
            self.assertFalse(setup_report(self, project, skill)["changed"])

    def test_an_output_folder_moved_in_team_custom_layer_alone_is_the_one_setup_keeps(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            setup_report(self, project, skill)
            write(project / "_bmad" / "custom" / "config.toml", '[core]\noutput_folder = "{project-root}/docs/work"\n')
            shutil.rmtree(project / "_bmad-output")

            self.assertEqual(status_report(self, project, skill)["next"], "bmad setup")
            self.assertTrue(setup_report(self, project, skill)["changed"])
            self.assertTrue((project / "docs" / "work").is_dir())
            self.assertFalse((project / "_bmad-output").exists())
            self.assertIsNone(status_report(self, project, skill)["next"])
            self.assertFalse(setup_report(self, project, skill)["changed"])

    def test_status_owes_setup_whenever_setup_would_write(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            setup_report(self, project, skill)
            self.assertIsNone(status_report(self, project, skill)["next"])

            shutil.rmtree(project / "_bmad-output")
            self.assertEqual(status_report(self, project, skill)["next"], "bmad setup")
            self.assertTrue(setup_report(self, project, skill)["changed"])
            self.assertIsNone(status_report(self, project, skill)["next"])

            write(
                skill / "assets" / "config.template.toml",
                MINIMAL_CONFIG.replace(
                    "[agents.bmad-agent-pm]", 'review_language = "English"\n\n[agents.bmad-agent-pm]'
                ),
            )
            owed = status_report(self, project, skill)
            self.assertEqual(owed["next"], "bmad setup")
            self.assertFalse(owed["current"])
            self.assertEqual(setup_report(self, project, skill)["config"], "updated")
            settled = status_report(self, project, skill)
            self.assertIsNone(settled["next"])
            self.assertTrue(settled["current"])

    def test_status_reports_a_module_runtime_that_is_not_a_plain_directory(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", update_source="plugin:alpha")
            setup_report(self, project, skill)
            if (project / "_bmad" / "alpha").exists():
                shutil.rmtree(project / "_bmad" / "alpha")
            write(project / "_bmad" / "alpha", "a file where the module folder belongs\n")

            report = status_report(self, project, skill)

            (alpha,) = report["modules"]
            self.assertEqual(alpha["scripts"], "could-not-check")
            (problem,) = report["problems"]
            self.assertEqual((problem["kind"], problem["module"]), ("scripts", "alpha"))
            self.assertIn(str(project / "_bmad" / "alpha"), problem["message"])
            self.assertFalse(report["current"])

    def test_status_reports_the_update_state_of_every_module_read_only(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, update_source="file:sources")
            write_bmod(project / "sources", "bmod-core-tools", "core-tools")
            cases = (
                ("equal", "1.2.3", "1.2.3", "current"),
                ("newer", "1.2.3", "1.3.0", "newer-available"),
                ("ahead", "2.0.0", "1.9.9", "ahead"),
                ("dev", "2.0.0-dev.gabc", "2.0.0", "differing-unordered"),
                ("invalid", "tomorrow", "2.0.0", "differing-unordered"),
            )
            for module, installed, source, _state in cases:
                write_module_skill(root, f"{module}-skill", module, version=installed, update_source="file:sources")
                write_bmod(project / "sources", f"bmod-{module}", module, version=source)
            write_module_skill(root, "missing-source", "unreachable", update_source="file:sources")
            write_module_skill(root, "broken-source", "broken", update_source="file:sources")
            write(project / "sources" / "bmod-broken" / "bmod.toml", '[bmod]\ncode = "broken"\n')
            before = snapshot(root)

            report = status_report(self, project, skill)

            by_module = {item["module"]: item for item in report["modules"]}
            for module, _installed, _source, state in cases:
                self.assertEqual(by_module[module]["update"]["state"], state)
            self.assertEqual(by_module["unreachable"]["update"]["state"], "could-not-check")
            self.assertIn(
                str(project / "sources" / "bmod-unreachable" / "bmod.toml"),
                by_module["unreachable"]["update"]["reason"],
            )
            self.assertEqual(by_module["broken"]["update"]["state"], "could-not-check")
            self.assertIn("'bmod.version'", by_module["broken"]["update"]["reason"])
            self.assertEqual(report["bmad"]["version"], "1.2.3")
            self.assertFalse(report["current"])
            self.assertEqual(report["next"], "bmad update")
            self.assertEqual(snapshot(root), before)

    def test_source_resolution_uses_https_roots_and_pins_github_to_main(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "https-skill", "httpsmod", update_source="https://example.test/tree")
            write_module_skill(root, "github-skill", "githubmod", update_source=BMAD_SOURCE)
            modules = {module.module: module for module in setup.discover_installation(skill).modules}
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "1.2.3"\n'
            response.__exit__.return_value = False
            with mock.patch.object(setup.urllib.request, "urlopen", return_value=response) as opened:
                reports = [setup.module_update_report(project, modules[code]) for code in ("httpsmod", "githubmod")]
            urls = [call.args[0].full_url for call in opened.call_args_list]
            self.assertEqual(urls[0], "https://example.test/tree/bmod-httpsmod/bmod.toml")
            self.assertEqual(
                urls[1],
                "https://raw.githubusercontent.com/bmad-code-org/BMAD-METHOD/main/skills/bmod-githubmod/bmod.toml",
            )
            self.assertEqual([item["state"] for item in reports], ["current", "current"])
            self.assertEqual([item["source_version"] for item in reports], ["1.2.3", "1.2.3"])

    def test_a_module_installed_at_a_tag_is_pinned_not_newer_available(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root
            skill = write_dest_bmad(root)
            write_module_skill(root, "github-skill", "githubmod", update_source=BMAD_SOURCE, version="3.5.0")
            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "githubmod"]
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "3.6.0"\n'
            response.__exit__.return_value = False

            def update() -> dict:
                with mock.patch.object(setup.urllib.request, "urlopen", return_value=response):
                    return setup.module_update_report(project, module)

            self.assertEqual(update()["state"], "newer-available")
            for entry in ({"source": "bmad-code-org/BMAD-METHOD"}, {"ref": ""}):
                write(project / "skills-lock.json", json.dumps({"version": 1, "skills": {"bmod-githubmod": entry}}))
                self.assertEqual(update()["state"], "newer-available")

            write(
                project / "skills-lock.json",
                json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0"}}}),
            )
            report = update()
            self.assertEqual(report["state"], "pinned")
            self.assertEqual(report["pinned_ref"], "v3.5.0")
            self.assertEqual(report["source_version"], "3.6.0")
            self.assertEqual(
                report["install"],
                "npx skills add bmad-code-org/BMAD-METHOD#v3.6.0 --skill bmod-githubmod github-skill",
            )
            self.assertIn(report["install"], report["instruction"])

            for branch in ("main", "next", "0123456789abcdef0123456789abcdef01234567", "V6.12"):
                write(
                    project / "skills-lock.json",
                    json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": branch}}}),
                )
                self.assertEqual(update()["state"], "newer-available")

            write(
                project / "skills-lock.json",
                json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0", "source": "acme/other"}}}),
            )
            self.assertEqual(update()["state"], "newer-available")
            for source in ("bmad-code-org/BMAD-METHOD", "https://github.com/bmad-code-org/bmad-method.git"):
                write(
                    project / "skills-lock.json",
                    json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0", "source": source}}}),
                )
                self.assertEqual(update()["state"], "pinned")

            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "3.6.0-next"\n'
            write(
                project / "skills-lock.json",
                json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0"}}}),
            )
            report = update()
            self.assertEqual(report["state"], "pinned")
            self.assertNotIn("install", report)
            self.assertIn("not tagged yet", report["instruction"])
            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "3.6.0"\n'

            write(project / "skills-lock.json", "not json")
            self.assertEqual(update()["state"], "newer-available")

    def test_a_pinned_module_from_a_local_source_has_no_command_but_a_release(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", update_source="file:sources", version="3.5.0")
            write_bmod(root / "sources", "bmod-alpha", "alpha", version="3.6.0")
            write(root / "skills-lock.json", json.dumps({"version": 1, "skills": {"bmod-alpha": {"ref": "v3.5.0"}}}))
            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "alpha"]
            report = setup.module_update_report(root, module)
            self.assertEqual(report["state"], "pinned")
            self.assertNotIn("install", report)
            self.assertIn("from the module's source", report["instruction"])

    def test_a_pinned_module_that_is_current_stays_current(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root
            skill = write_dest_bmad(root)
            write_module_skill(root, "github-skill", "githubmod", update_source=BMAD_SOURCE, version="3.5.0")
            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "githubmod"]
            write(
                project / "skills-lock.json",
                json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0"}}}),
            )
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "3.5.0"\n'
            response.__exit__.return_value = False
            with mock.patch.object(setup.urllib.request, "urlopen", return_value=response):
                self.assertEqual(setup.module_update_report(project, module)["state"], "current")

    def test_a_globally_installed_module_reads_the_global_lock(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            state = root / "state"
            skill = write_dest_bmad(root)
            write_module_skill(root, "github-skill", "githubmod", update_source=BMAD_SOURCE, version="3.5.0")
            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "githubmod"]
            write(
                state / "skills" / ".skill-lock.json",
                json.dumps({"version": 1, "skills": {"bmod-githubmod": {"ref": "v3.5.0"}}}),
            )
            response = mock.MagicMock()
            response.__enter__.return_value.read.return_value = b'[bmod]\nversion = "3.6.0"\n'
            response.__exit__.return_value = False
            with (
                mock.patch.dict(os.environ, {"XDG_STATE_HOME": str(state)}),
                mock.patch.object(setup.urllib.request, "urlopen", return_value=response),
            ):
                report = setup.module_update_report(project, module)
            self.assertEqual(report["state"], "pinned")
            self.assertTrue(report["install"].endswith(" -g"))

    def test_a_pinned_module_is_settled_in_the_status_report(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root
            skill = write_dest_bmad(root)
            write_core(root, update_source="file:sources")
            write_module_skill(root, "alpha-skill", "alpha", update_source="file:sources", version="3.5.0")
            write_bmod(project / "sources", "bmod-alpha", "alpha", version="3.6.0")
            write(
                project / "skills-lock.json",
                json.dumps(
                    {"version": 1, "skills": {"bmod-alpha": {"ref": "v3.5.0"}, "bmod-core-tools": {"ref": "v1.2.3"}}}
                ),
            )
            write(project / "sources" / "bmod-core-tools" / "bmod.toml", '[bmod]\nversion = "1.2.3"\n')
            setup_report(self, project, skill)

            report = status_report(self, project, skill)

            alpha = next(item for item in report["modules"] if item["module"] == "alpha")
            self.assertEqual(alpha["update"]["state"], "pinned")
            self.assertEqual(alpha["update"]["pinned_ref"], "v3.5.0")
            self.assertTrue(report["current"], report)
            self.assertIsNone(report["next"])

    def test_a_github_source_with_no_path_reads_the_file_at_the_repo_root(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = write_dest_bmad(root)
            write_bmod(
                root, "release-notes", "notes", skills=None, update_source="github:acme/release-notes-skill", skill={}
            )
            (module,) = setup.discover_installation(skill).modules

            self.assertEqual(
                setup.source_file_location(root, module.parsed.update_source, module.folder),
                "https://raw.githubusercontent.com/acme/release-notes-skill/main/bmod.toml",
            )
            for bad in ("github:acme", "github:acme/", "github:/repo"):
                with self.subTest(source=bad), self.assertRaisesRegex(Exception, "owner/repo"):
                    setup.validate_source(bad, "bmod.update_source", root / "bmod.toml")

    def test_a_source_that_cannot_be_checked_does_not_make_the_install_not_current(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", update_source="file:nowhere")
            setup_report(self, project, skill)

            report = status_report(self, project, skill)

            (alpha,) = report["modules"]
            self.assertEqual(alpha["update"]["state"], "could-not-check")
            self.assertIn("bmod-alpha", alpha["update"]["reason"])
            self.assertIsNone(report["next"])
            self.assertTrue(report["current"])

    def test_status_reports_plugin_managed_modules_without_fetching(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "plugged", "alpha", update_source="plugin:bmad-method")
            setup_report(self, project, skill)

            report = status_report(self, project, skill)

            (alpha,) = report["modules"]
            self.assertEqual(alpha["update"]["state"], "plugin-managed")
            self.assertEqual(alpha["update"]["plugin"], "bmad-method")
            self.assertIn("update the plugin", alpha["update"]["instruction"])
            self.assertNotIn("source_version", alpha["update"])
            self.assertIsNone(report["next"])

    def test_status_reports_an_unusable_source_url_without_aborting_the_run(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, update_source="file:sources")
            write_bmod(project / "sources", "bmod-core-tools", "core-tools")
            write_module_skill(root, "broken-skill", "broken", update_source="https://[oops/tree")

            report = status_report(self, project, skill)

            self.assertFalse(report["current"])
            by_module = {item["module"]: item for item in report["modules"]}
            self.assertEqual(by_module["broken"]["update"]["state"], "could-not-check")
            self.assertIn("https://[oops/tree", by_module["broken"]["update"]["reason"])
            self.assertEqual(by_module["core-tools"]["update"]["state"], "current")

    def test_status_reports_a_script_it_cannot_read_as_a_problem(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", script_entries=("scripts/missing.py",))

            report = status_report(self, project, skill)

            (alpha,) = report["modules"]
            self.assertEqual(alpha["scripts"], "could-not-check")
            (problem,) = report["problems"]
            self.assertEqual((problem["kind"], problem["module"]), ("scripts", "alpha"))
            self.assertIn("scripts/missing.py", problem["message"])

    def test_semver_ordering_is_numeric_and_dev_or_invalid_is_unordered(self):
        setup = load_setup()
        self.assertEqual(setup.compare_semver("1.10.0", "1.9.9"), 1)
        self.assertEqual(setup.compare_semver("1.0.0-alpha.2", "1.0.0-alpha.10"), -1)
        self.assertEqual(setup.compare_semver("1.0.0", "1.0.0+build.2"), 0)
        self.assertEqual(setup.compare_semver("1.0.0-rc.1", "1.0.0"), -1)
        self.assertEqual(setup.compare_semver("1.0.0-alpha.1", "1.0.0-alpha"), 1)
        self.assertIsNone(setup.compare_semver("1.0.0-dev.gabc", "1.0.0"))
        self.assertIsNone(setup.compare_semver("latest", "1.0.0"))

    def test_mode_flags_reject_incompatible_combinations_and_removed_modes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root)
            answers = module_answers_args(project, {"core-tools": {"key": "value"}})

            for extra in (
                ("--status", "--list-config-questions"),
                ("--status", *answers),
                ("--list-config-questions", *answers),
                ("--doctor",),
                ("--update",),
            ):
                with self.subTest(extra=extra):
                    result = run_setup_python(project, skill, *extra)
                    self.assertEqual(result.returncode, 2, msg=result.stdout)
                    self.assertFalse((project / "_bmad").exists())


class BmadInstallMessageTests(unittest.TestCase):
    def test_messages_are_optional_strings(self):
        setup = load_setup()
        path = Path("bmod.toml")
        table = {"code": "alpha", "version": "1.0.0", "update_source": "file:skills"}
        parsed = setup.parse_bmod_table(table, path)
        self.assertEqual((parsed.pre_install_message, parsed.post_install_message), ("", ""))
        parsed = setup.parse_bmod_table({**table, "pre_install_message": "hi", "post_install_message": ""}, path)
        self.assertEqual((parsed.pre_install_message, parsed.post_install_message), ("hi", ""))
        for key in ("pre_install_message", "post_install_message"):
            with self.subTest(key=key), self.assertRaisesRegex(Exception, f"'bmod.{key}' must be a string"):
                setup.parse_bmod_table({**table, key: 3}, path)

    def test_status_carries_the_source_pre_message_only_when_an_update_is_available(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_core(root, version="1.0.0", update_source="file:sources")
            write_bmod(
                project / "sources",
                "bmod-core-tools",
                "core-tools",
                version="1.1.0",
                extra_fields={"pre_install_message": "Core 1.1 needs uv."},
            )
            for module, source_version in (("current", "1.0.0"), ("quiet", "1.1.0")):
                write_module_skill(root, f"{module}-skill", module, version="1.0.0", update_source="file:sources")
                write_bmod(
                    project / "sources",
                    f"bmod-{module}",
                    module,
                    version=source_version,
                    extra_fields={"pre_install_message": "" if module == "quiet" else "Not shown."},
                )

            report = status_report(self, project, skill)

            by_module = {item["module"]: item["update"] for item in report["modules"]}
            self.assertEqual(by_module["core-tools"]["state"], "newer-available")
            self.assertEqual(by_module["core-tools"]["pre_install_message"], "Core 1.1 needs uv.")
            self.assertEqual(by_module["current"]["state"], "current")
            self.assertNotIn("pre_install_message", by_module["current"])
            self.assertEqual(by_module["quiet"]["state"], "newer-available")
            self.assertNotIn("pre_install_message", by_module["quiet"])

    def test_a_source_pre_message_that_is_not_a_string_is_no_message(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(root, "alpha-skill", "alpha", version="1.0.0", update_source="file:sources")
            write_bmod(
                project / "sources", "bmod-alpha", "alpha", version="1.1.0", extra_fields={"pre_install_message": 3}
            )

            (alpha,) = status_report(self, project, skill)["modules"]

            self.assertEqual(alpha["update"]["state"], "newer-available")
            self.assertNotIn("pre_install_message", alpha["update"])

    def test_setup_reports_post_messages_and_whether_a_module_is_new(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_module_skill(
                root, "alpha-skill", "alpha", extra_fields={"post_install_message": "Run alpha-skill to start."}
            )
            write_module_skill(root, "quiet-skill", "quiet", extra_fields={"post_install_message": ""})
            write_module_skill(root, "blank-skill", "blank", extra_fields={"post_install_message": "\n  "})

            first = {item["module"]: item for item in setup_report(self, project, skill)["modules"]}
            second = {item["module"]: item for item in setup_report(self, project, skill)["modules"]}

            self.assertEqual(first["alpha"]["scripts"], "current")
            self.assertEqual(first["alpha"]["post_install_message"], "Run alpha-skill to start.")
            self.assertEqual(first["quiet"]["scripts"], "current")
            self.assertNotIn("post_install_message", first["quiet"])
            self.assertNotIn("post_install_message", first["blank"])
            self.assertEqual(second["alpha"]["scripts"], "current")
            self.assertEqual(second["alpha"]["post_install_message"], "Run alpha-skill to start.")
            self.assertEqual(second["quiet"]["scripts"], "current")

    def test_source_record_reads_the_version_and_pre_message_of_a_module_to_add(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(
                project / "sources", "bmod-alpha", "alpha", version="2.0.0", extra_fields={"pre_install_message": "Hi."}
            )
            write_bmod(project / "sources", "bmod-quiet", "quiet", version="1.0.0")
            before = snapshot(root)

            alpha = setup_report(self, project, skill, "--source-record", "file:sources", "bmod-alpha")
            quiet = setup_report(self, project, skill, "--source-record", "file:sources", "bmod-quiet")
            missing = setup_report(self, project, skill, "--source-record", "file:sources", "bmod-missing")

            self.assertEqual(snapshot(root), before)
            self.assertEqual((alpha["state"], alpha["version"], alpha["pre_install_message"]), ("read", "2.0.0", "Hi."))
            self.assertEqual(alpha["source"], str((project / "sources" / "bmod-alpha" / "bmod.toml").resolve()))
            self.assertEqual((quiet["state"], quiet["version"]), ("read", "1.0.0"))
            self.assertNotIn("pre_install_message", quiet)
            self.assertEqual(missing["state"], "could-not-check")
            self.assertIn("bmod-missing", missing["reason"])
            self.assertNotIn("pre_install_message", missing)
            for folder, source in (("../bmod-alpha", "file:sources"), ("bmod-alpha", "plugin:alpha")):
                with self.subTest(folder=folder, source=source):
                    bad = setup_report(self, project, skill, "--source-record", source, folder)
                    self.assertEqual(bad["state"], "could-not-check")

    def test_source_record_cannot_be_combined_with_other_modes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            result = run_setup_python(project, skill, "--status", "--source-record", "file:sources", "bmod-alpha")
            self.assertEqual(result.returncode, 2)
            self.assertIn("--source-record cannot be combined", result.stderr)

    def test_source_record_ignores_a_named_module(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(project / "sources", "bmod-alpha", "alpha", version="2.0.0")

            report = setup_report(
                self, project, skill, "--module", "alpha", "--source-record", "file:sources", "bmod-alpha"
            )

            self.assertEqual(report["state"], "read")
            self.assertEqual(report["version"], "2.0.0")


def retired_toml(renamed, removed) -> str:
    lines = [f"renamed = {toml_inline([{'from': old, 'to': new} for old, new in renamed])}"]
    lines.append(f"removed = {toml_inline(list(removed))}")
    return "\n".join(lines) + "\n"


class BmadRetiredSkillTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.project = self.root / "project"
        self.installed = self.project / ".agents" / "skills"
        self.installed.mkdir(parents=True)
        self.skill = write_dest_bmad(self.installed)
        write_core(self.installed)
        self.tool_skills = self.project / ".claude" / "skills"

    def method(
        self, *, renamed=(), removed=(), skills=("bmad-new", "bmad-code-review"), update_source=BMAD_SOURCE
    ) -> None:
        write_bmod(self.installed, "bmod-method", "method", skills=skills, update_source=update_source)
        write(self.installed / "bmod-method" / "retired.toml", retired_toml(renamed, removed))

    def tool_skill(self, name: str) -> Path:
        write(self.tool_skills / name / "SKILL.md", f"---\nname: {name}\n---\n")
        return self.tool_skills / name

    def test_a_renamed_skill_is_offered_for_removal_and_its_customization_moves(self):
        self.method(renamed=(("bmad-preview-ticketing", "bmad-new"),))
        self.tool_skill("bmad-preview-ticketing")
        custom = self.project / "_bmad" / "custom"
        write(custom / "bmad-preview-ticketing.toml", "[workflow]\nkeep = true\n")
        write(
            self.project / "skills-lock.json",
            json.dumps({"version": 1, "skills": {"bmad-preview-ticketing": {"source": "x"}, "bmad": {"source": "x"}}}),
        )

        report = setup_report(self, self.project, self.skill)
        self.assertEqual(
            report["retired_skills"],
            [
                {
                    "skill": "bmad-preview-ticketing",
                    "module": "method",
                    "renamed_to": "bmad-new",
                    "paths": [".claude/skills/bmad-preview-ticketing"],
                    "global": False,
                }
            ],
        )
        self.assertEqual(
            report["custom_renames"],
            [{"from": "_bmad/custom/bmad-preview-ticketing.toml", "to": "_bmad/custom/bmad-new.toml"}],
        )
        self.assertEqual((custom / "bmad-new.toml").read_text(), "[workflow]\nkeep = true\n")
        self.assertFalse((custom / "bmad-preview-ticketing.toml").exists())
        self.assertEqual(
            report["install_offers"],
            [
                {
                    "skill": "bmad-new",
                    "replaces": "bmad-preview-ticketing",
                    "module": "method",
                    "install": "npx skills add bmad-code-org/BMAD-METHOD --skill bmad-new",
                }
            ],
        )
        self.assertTrue(report["current"], msg="a user may keep what setup offers to clean up")

        removal = setup_report(
            self, self.project, self.skill, "--remove-retired", "bmad-preview-ticketing", "bmad-preview-ticketing"
        )
        self.assertEqual(removal["removed"], [".claude/skills/bmad-preview-ticketing"])
        self.assertEqual(
            removal["locks"], [{"file": "skills-lock.json", "entries_removed": ["bmad-preview-ticketing"]}]
        )
        self.assertFalse((self.tool_skills / "bmad-preview-ticketing").exists())
        lock = json.loads((self.project / "skills-lock.json").read_text())
        self.assertEqual(lock, {"version": 1, "skills": {"bmad": {"source": "x"}}})

        again = setup_report(self, self.project, self.skill)
        self.assertFalse(again["changed"])
        for key in ("retired_skills", "custom_renames", "custom_not_renamed", "custom_unused", "install_offers"):
            self.assertEqual(again[key], [], msg=key)

    def test_a_v6_skill_left_behind_is_offered_and_a_current_name_is_left_alone(self):
        self.method(removed=("bmad-sprint-planning",))
        self.tool_skill("bmad-sprint-planning")
        self.tool_skill("bmad-code-review")

        report = setup_report(self, self.project, self.skill)
        self.assertEqual([entry["skill"] for entry in report["retired_skills"]], ["bmad-sprint-planning"])
        self.assertEqual(report["install_offers"], [])

        setup_report(self, self.project, self.skill, "--remove-retired", "bmad-sprint-planning")
        self.assertFalse((self.tool_skills / "bmad-sprint-planning").exists())
        self.assertTrue((self.tool_skills / "bmad-code-review" / "SKILL.md").is_file())

    def test_a_removed_skills_customization_is_reported_and_kept(self):
        self.method(removed=("bmad-gone",))
        custom = self.project / "_bmad" / "custom"
        write(custom / "bmad-gone.toml", "x = 1\n")
        write(custom / "bmad-gone.user.toml", "y = 1\n")

        report = setup_report(self, self.project, self.skill)
        self.assertEqual(
            report["custom_unused"],
            [
                {"skill": "bmad-gone", "file": "_bmad/custom/bmad-gone.toml"},
                {"skill": "bmad-gone", "file": "_bmad/custom/bmad-gone.user.toml"},
            ],
        )
        self.assertTrue((custom / "bmad-gone.toml").is_file())

    def test_an_existing_new_customization_is_never_overwritten(self):
        self.method(renamed=(("bmad-old", "bmad-new"),))
        custom = self.project / "_bmad" / "custom"
        write(custom / "bmad-old.user.toml", "old = 1\n")
        write(custom / "bmad-new.user.toml", "new = 1\n")

        report = setup_report(self, self.project, self.skill)
        self.assertEqual(report["custom_renames"], [])
        self.assertEqual(
            report["custom_not_renamed"],
            [{"from": "_bmad/custom/bmad-old.user.toml", "to": "_bmad/custom/bmad-new.user.toml"}],
        )
        self.assertEqual((custom / "bmad-old.user.toml").read_text(), "old = 1\n")
        self.assertEqual((custom / "bmad-new.user.toml").read_text(), "new = 1\n")

    def test_two_renames_to_one_name_never_overwrite_a_customization(self):
        self.method(renamed=(("bmad-a", "bmad-new"), ("bmad-b", "bmad-new")))
        custom = self.project / "_bmad" / "custom"
        write(custom / "bmad-a.user.toml", "a = 1\n")
        write(custom / "bmad-b.user.toml", "b = 1\n")

        report = setup_report(self, self.project, self.skill)
        self.assertEqual(
            report["custom_renames"],
            [{"from": "_bmad/custom/bmad-a.user.toml", "to": "_bmad/custom/bmad-new.user.toml"}],
        )
        self.assertEqual(
            report["custom_not_renamed"],
            [{"from": "_bmad/custom/bmad-b.user.toml", "to": "_bmad/custom/bmad-new.user.toml"}],
        )
        self.assertEqual((custom / "bmad-new.user.toml").read_text(), "a = 1\n")
        self.assertEqual((custom / "bmad-b.user.toml").read_text(), "b = 1\n")

    def test_no_install_is_offered_when_the_new_name_is_in_another_active_root(self):
        self.method(renamed=(("bmad-old", "bmad-new"),))
        self.tool_skill("bmad-old")
        self.tool_skill("bmad-new")
        report = setup_report(self, self.project, self.skill, "--root", str(self.tool_skills))
        self.assertEqual(report["install_offers"], [])

    def test_removal_modes_cannot_be_combined_with_other_modes(self):
        self.method(removed=("bmad-old",))
        for extra in (("--status",), ("--list-config-questions",), ("--remove-copies", "x")):
            with self.subTest(extra=extra):
                result = run_setup_python(self.project, self.skill, "--remove-retired", "bmad-old", *extra)
                self.assertEqual(result.returncode, 2)

    def test_status_reports_the_same_and_changes_nothing(self):
        self.method(renamed=(("bmad-old", "bmad-new"),), update_source="file:skills")
        self.tool_skill("bmad-old")
        write(self.project / "_bmad" / "custom" / "bmad-old.toml", "x = 1\n")
        before = snapshot(self.project)

        report = status_report(self, self.project, self.skill)
        self.assertEqual(snapshot(self.project), before)
        self.assertEqual([entry["skill"] for entry in report["retired_skills"]], ["bmad-old"])
        self.assertEqual(len(report["custom_renames"]), 1)
        self.assertEqual(report["next"], "bmad setup")
        self.assertFalse(report["current"])

    def test_a_retired_skill_alone_does_not_owe_setup(self):
        self.method(removed=("bmad-old",), update_source="file:skills")
        self.tool_skill("bmad-old")
        setup_report(self, self.project, self.skill)
        report = status_report(self, self.project, self.skill)
        self.assertEqual([entry["skill"] for entry in report["retired_skills"]], ["bmad-old"])
        self.assertIsNone(report["next"])
        self.assertTrue(report["current"])

    @unittest.skipUnless(symlink_to_temp_dir_succeeds(), "symlinks unavailable")
    def test_a_linked_skill_is_removed_as_a_link_and_its_target_is_kept(self):
        self.method(removed=("bmad-old",))
        target = self.root / "elsewhere" / "bmad-old"
        write(target / "SKILL.md", "keep\n")
        self.tool_skills.mkdir(parents=True)
        os.symlink(target, self.tool_skills / "bmad-old", target_is_directory=True)

        removal = setup_report(self, self.project, self.skill, "--remove-retired", "bmad-old")
        self.assertEqual(removal["removed"], [".claude/skills/bmad-old"])
        self.assertFalse((self.tool_skills / "bmad-old").is_symlink())
        self.assertEqual((target / "SKILL.md").read_text(), "keep\n")

    @unittest.skipUnless(symlink_to_temp_dir_succeeds(), "symlinks unavailable")
    def test_a_tool_folder_linked_outside_the_project_is_not_cleaned(self):
        self.method(removed=("bmad-old",))
        outside = self.root / "shared-skills"
        write(outside / "bmad-old" / "SKILL.md", "keep\n")
        self.tool_skills.parent.mkdir(parents=True)
        os.symlink(outside, self.tool_skills, target_is_directory=True)

        report = setup_report(self, self.project, self.skill)
        self.assertEqual(report["retired_skills"], [])
        self.assertEqual((outside / "bmad-old" / "SKILL.md").read_text(), "keep\n")

    def test_every_tool_folder_in_the_project_is_cleaned(self):
        self.method(removed=("bmad-old",))
        self.tool_skill("bmad-old")
        write(self.project / ".agents" / "skills" / "bmad-old" / "SKILL.md", "x\n")
        write(self.project / "skills" / "bmad-old" / "SKILL.md", "not a tool folder\n")

        report = setup_report(self, self.project, self.skill)
        (entry,) = report["retired_skills"]
        self.assertEqual(entry["paths"], [".agents/skills/bmad-old", ".claude/skills/bmad-old"])
        setup_report(self, self.project, self.skill, "--remove-retired", "bmad-old")
        self.assertFalse((self.project / ".agents" / "skills" / "bmad-old").exists())
        self.assertTrue((self.project / "skills" / "bmad-old" / "SKILL.md").is_file())

    def test_a_global_install_cleans_its_own_folder_and_the_global_lock(self):
        home = self.root / "home"
        installed = home / ".claude" / "skills"
        skill = write_dest_bmad(installed)
        write_core(installed)
        write_bmod(
            installed,
            "bmod-method",
            "method",
            skills=("bmad-new",),
            update_source=BMAD_SOURCE,
        )
        write(installed / "bmod-method" / "retired.toml", retired_toml((("bmad-old", "bmad-new"),), ()))
        write(installed / "bmad-old" / "SKILL.md", "x\n")
        lock = home / ".agents" / ".skill-lock.json"
        write(lock, json.dumps({"version": 3, "skills": {"bmad-old": {}, "bmad": {}}}, indent=2))
        env = {key: value for key, value in os.environ.items() if key != "XDG_STATE_HOME"} | {
            "HOME": str(home),
            "USERPROFILE": str(home),
        }

        def run(*extra: str) -> dict:
            command = [sys.executable, str(skill / "scripts" / "setup.py"), "--project-root", str(self.project)]
            result = subprocess.run(
                [*command, "--skill", str(skill), *extra], env=env, text=True, capture_output=True, check=False
            )
            self.assertEqual(result.returncode, 0, msg=result.stderr)
            return json.loads(result.stdout)

        report = run()
        (entry,) = report["retired_skills"]
        self.assertEqual(entry["paths"], ["~/.claude/skills/bmad-old"])
        self.assertTrue(entry["global"])
        (offer,) = report["install_offers"]
        self.assertEqual(offer["install"], "npx skills add bmad-code-org/BMAD-METHOD --skill bmad-new -g")

        removal = run("--remove-retired", "bmad-old")
        self.assertEqual(removal["removed"], ["~/.claude/skills/bmad-old"])
        self.assertEqual(removal["locks"], [{"file": "~/.agents/.skill-lock.json", "entries_removed": ["bmad-old"]}])
        self.assertEqual(json.loads(lock.read_text()), {"version": 3, "skills": {"bmad": {}}})
        self.assertFalse(lock.read_text().endswith("\n"))
        self.assertFalse((installed / "bmad-old").exists())

    def test_only_retired_names_can_be_removed(self):
        self.method(removed=("bmad-old",), skills=("bmad-new", "bmad-code-review"))
        self.tool_skill("bmad-code-review")
        self.tool_skill("bmad-old")
        write(self.project / "skills-lock.json", "{ not json")
        for names in (("bmad-code-review",), ("bmad-old",)):
            with self.subTest(names=names):
                result = run_setup_python(self.project, self.skill, "--remove-retired", *names)
                self.assertEqual(result.returncode, 1)
                self.assertTrue(result.stderr.startswith("error: "), msg=result.stderr)
        self.assertTrue((self.tool_skills / "bmad-code-review").is_dir())
        self.assertTrue((self.tool_skills / "bmad-old").is_dir(), msg="a bad lock stops the run before any delete")

    def test_a_name_a_module_still_lists_is_not_retired(self):
        self.method(removed=("bmad-code-review",))
        self.tool_skill("bmad-code-review")
        self.assertEqual(setup_report(self, self.project, self.skill)["retired_skills"], [])

    def test_an_unusable_retired_file_is_a_problem_and_setup_carries_on(self):
        self.method()
        write(self.installed / "bmod-method" / "retired.toml", "removed = [\n")
        report = setup_report(self, self.project, self.skill)
        self.assertEqual([problem["kind"] for problem in report["problems"]], ["retired-file"])
        self.assertEqual(report["retired_skills"], [])

    def test_a_module_record_left_in_its_old_folder_is_retired_and_removed(self):
        write_bmod(self.installed, "bmod-demo", "demo", skills=("bmod-demo",), skill={"bmod": "bmod-demo"})
        write(self.installed / "bmod-demo" / "retired.toml", retired_toml((), ("demo-old",)))
        write_bmod(self.installed, "demo-old", "demo", update_source=BMAD_SOURCE)

        report = status_report(self, self.project, self.skill)
        self.assertEqual(
            [(problem["kind"], problem["folder"], problem["kept"]) for problem in report["problems"]],
            [("duplicate-module", "demo-old", "bmod-demo")],
        )
        self.assertEqual([entry["skill"] for entry in report["retired_skills"]], ["demo-old"])

        removal = setup_report(self, self.project, self.skill, "--remove-retired", "demo-old")
        self.assertEqual(removal["removed"], [".agents/skills/demo-old"])
        report = status_report(self, self.project, self.skill)
        self.assertEqual(report["problems"], [])
        self.assertEqual(report["retired_skills"], [])

    def test_bad_retired_lists_are_rejected(self):
        setup = load_setup()
        for extra, message in (
            ('renamed = [{ from = "a", to = "a" }]\n', "to itself"),
            ('renamed = [{ from = "a" }]\n', "must be a skill name"),
            ('renamed = ["a"]\n', "must be a table"),
            ('removed = ["a", "a"]\n', "repeats 'a'"),
            ('removed = ["a"]\nrenamed = [{ from = "a", to = "b" }]\n', "retires 'a' more than once"),
            ('removed = ["../a"]\n', "unsafe skill name"),
        ):
            with self.subTest(extra=extra), self.assertRaisesRegex(Exception, message):
                write(self.root / "retired.toml", extra)
                setup.read_retired_file(self.root)


class BmadRootTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.project = root / "project"
        self.global_skills = root / "home" / ".claude" / "skills"
        self.project_skills = self.project / ".claude" / "skills"
        self.project_skills.mkdir(parents=True)
        self.skill = write_dest_bmad(self.global_skills)
        write_core(self.global_skills)

    def test_a_module_in_another_active_root_is_set_up(self):
        write_module_skill(self.project_skills, "extra-skill", "extra", scripts={"scripts/tool.py": b"extra\n"})
        without = setup_report(self, self.project, self.skill, "--status")
        self.assertNotIn("extra", [module["module"] for module in without["modules"]])

        report = setup_report(self, self.project, self.skill, "--root", str(self.project_skills))
        self.assertIn("extra", [module["module"] for module in report["modules"]])
        self.assertEqual((self.project / "_bmad" / "extra" / "scripts" / "tool.py").read_bytes(), b"extra\n")
        self.assertEqual(report["duplicate_skills"], [])

    def test_a_skill_a_shadowed_global_module_still_ships_is_not_retired_there(self):
        # An older global copy still ships alpha-old, even if its guidance needs repair.
        write_skill(self.global_skills, "alpha-skill", "bmod-alpha")
        write_skill(self.global_skills, "alpha-old", "bmod-alpha")
        write_bmod(self.project_skills, "bmod-alpha", "alpha", skills=("alpha-skill",), version="2.0.0")
        write(self.project_skills / "bmod-alpha" / "retired.toml", 'removed = ["alpha-old"]\n')
        write_skill(self.project_skills, "alpha-skill", "bmod-alpha")
        write_skill(self.project_skills, "alpha-old", "bmod-alpha")
        roots = ("--root", str(self.project_skills), "--root", str(self.global_skills))

        for extra in ({}, {"guidance": "../invalid.md"}):
            write_bmod(
                self.global_skills,
                "bmod-alpha",
                "alpha",
                skills=("alpha-skill", "alpha-old"),
                version="1.0.0",
                extra_fields=extra,
            )
            status = setup_report(self, self.project, self.skill, *roots, "--status")
            (retired,) = [entry for entry in status["retired_skills"] if entry["skill"] == "alpha-old"]
            self.assertEqual(retired["paths"], [".claude/skills/alpha-old"])
            self.assertFalse(retired["global"])

        removal = setup_report(self, self.project, self.skill, *roots, "--remove-retired", "alpha-old")
        self.assertEqual(removal["removed"], [".claude/skills/alpha-old"])
        self.assertFalse((self.project_skills / "alpha-old").exists())
        self.assertTrue((self.global_skills / "alpha-old" / "SKILL.md").is_file())

    def test_a_module_replaced_whole_in_the_same_folder_does_not_protect_its_skills(self):
        write_bmod(self.project_skills, "bmod-new", "new", skills=("new-agent",))
        write(self.project_skills / "bmod-new" / "retired.toml", 'removed = ["bmod-old", "old-agent"]\n')
        write_skill(self.project_skills, "new-agent", "bmod-new")
        write_bmod(self.project_skills, "bmod-old", "old", skills=("old-agent",))
        write_skill(self.project_skills, "old-agent", "bmod-old")
        roots = ("--root", str(self.project_skills), "--root", str(self.global_skills))

        status = setup_report(self, self.project, self.skill, *roots, "--status")
        retired = {entry["skill"]: entry["paths"] for entry in status["retired_skills"]}
        self.assertEqual(retired.get("old-agent"), [".claude/skills/old-agent"])

        removal = setup_report(self, self.project, self.skill, *roots, "--remove-retired", "old-agent")
        self.assertEqual(removal["removed"], [".claude/skills/old-agent"])
        self.assertFalse((self.project_skills / "old-agent").exists())

    def test_a_skill_in_two_roots_is_a_duplicate_and_the_first_root_wins(self):
        write_bmod(self.global_skills, "bmod-alpha", "alpha", skills=("alpha-skill",), version="1.0.0")
        write_skill(self.global_skills, "alpha-skill", "bmod-alpha")
        write_bmod(self.project_skills, "bmod-alpha", "alpha", skills=("alpha-skill",), version="2.0.0")
        write_skill(self.project_skills, "alpha-skill", "bmod-alpha")

        report = status_report(self, self.project, self.skill, "--root", str(self.project_skills))
        alpha = next(module for module in report["modules"] if module["module"] == "alpha")
        self.assertEqual(alpha["version"], "2.0.0")
        self.assertEqual(
            [(entry["skill"], entry["used"]) for entry in report["duplicate_skills"]],
            [("alpha-skill", ".claude/skills/alpha-skill"), ("bmod-alpha", ".claude/skills/bmod-alpha")],
        )
        (first, _record) = report["duplicate_skills"]
        self.assertEqual(
            [(copy["version"], copy["global"]) for copy in first["copies"]], [("2.0.0", False), ("1.0.0", True)]
        )
        self.assertFalse(first["newer_copy_unused"])

    def test_an_older_copy_in_use_is_flagged_and_either_copy_can_go_but_not_both(self):
        write_bmod(self.global_skills, "bmod-alpha", "alpha", skills=("alpha-skill",), version="7.0.0")
        write_skill(self.global_skills, "alpha-skill", "bmod-alpha")
        write(self.project_skills / "alpha-skill" / "bmod.toml", '[skill]\nbmod = "bmod-alpha"\nsource = "file:x"\n')
        write_bmod(self.project_skills, "bmod-alpha", "alpha", skills=("alpha-skill",), version="6.0.0")
        write(self.project / "skills-lock.json", json.dumps({"version": 1, "skills": {"alpha-skill": {}}}) + "\n")
        roots = ("--root", str(self.project_skills))

        report = status_report(self, self.project, self.skill, *roots)
        skill_entry = next(entry for entry in report["duplicate_skills"] if entry["skill"] == "alpha-skill")
        self.assertTrue(skill_entry["newer_copy_unused"])

        paths = [copy["path"] for copy in skill_entry["copies"]]
        refused = run_setup_python(self.project, self.skill, *roots, "--remove-copies", *paths)
        self.assertEqual(refused.returncode, 1)
        self.assertIn("every copy", refused.stderr)
        self.assertTrue((self.project_skills / "alpha-skill").is_dir())

        removal = setup_report(self, self.project, self.skill, *roots, "--remove-copies", ".claude/skills/alpha-skill")
        self.assertEqual(removal["removed"], [".claude/skills/alpha-skill"])
        self.assertEqual(removal["locks"], [{"file": "skills-lock.json", "entries_removed": ["alpha-skill"]}])
        self.assertTrue((self.global_skills / "alpha-skill").is_dir())

    def test_a_copy_not_listed_as_a_duplicate_cannot_be_removed(self):
        write_module_skill(self.project_skills, "extra-skill", "extra")
        result = run_setup_python(
            self.project,
            self.skill,
            "--root",
            str(self.project_skills),
            "--remove-copies",
            ".claude/skills/extra-skill",
        )
        self.assertEqual(result.returncode, 1)
        self.assertTrue((self.project_skills / "extra-skill").is_dir())

    def test_an_unreadable_extra_root_is_skipped_even_when_the_bmad_folder_is_passed_first(self):
        result = run_setup_python(
            self.project,
            self.skill,
            "--status",
            "--root",
            str(self.global_skills),
            "--root",
            str(self.project / "missing" / "skills"),
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)

    def test_install_commands_follow_each_modules_own_scope(self):
        write_bmod(
            self.project_skills, "bmod-extra", "extra", skills=("extra-skill", "extra-more"), update_source=BMAD_SOURCE
        )
        write_skill(self.project_skills, "extra-skill", "bmod-extra", source=BMAD_SOURCE)
        write(
            self.project_skills / "bmod-extra" / "retired.toml",
            'renamed = [{ from = "extra-old", to = "extra-new" }]\n',
        )
        write(self.project_skills / "extra-old" / "SKILL.md", "x\n")

        report = setup_report(self, self.project, self.skill, "--root", str(self.project_skills))
        extra = next(module for module in report["modules"] if module["module"] == "extra")
        self.assertEqual(extra["scope"], "project")
        self.assertEqual(extra["absent_install"], "npx skills add bmad-code-org/BMAD-METHOD --skill extra-more")
        (offer,) = report["install_offers"]
        self.assertEqual(offer["install"], "npx skills add bmad-code-org/BMAD-METHOD --skill extra-new")
        core = next(module for module in report["modules"] if module["module"] == "core-tools")
        self.assertEqual(core["scope"], "global")

    def test_write_text_creates_files_with_lf_on_every_platform(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "_bmad" / "custom" / ".gitignore"
            setup.write_text(path, "*.user.toml\nrender/")
            self.assertEqual(path.read_bytes(), b"*.user.toml\nrender/\n")

    def test_a_lock_entry_is_dropped_only_from_the_scope_the_copy_was_in(self):
        write_bmod(self.global_skills, "bmod-method", "method", skills=())
        write(self.global_skills / "bmod-method" / "retired.toml", 'removed = ["bmad-old"]\n')
        write(self.project_skills / "bmad-old" / "SKILL.md", "x\n")
        write(self.project / "skills-lock.json", json.dumps({"version": 1, "skills": {"bmad-old": {}}}) + "\n")
        home = self.global_skills.parent.parent
        global_lock = home / ".agents" / ".skill-lock.json"
        write(global_lock, json.dumps({"version": 3, "skills": {"bmad-old": {}}}))
        env = {key: value for key, value in os.environ.items() if key != "XDG_STATE_HOME"} | {"HOME": str(home)}
        command = [sys.executable, str(self.skill / "scripts" / "setup.py"), "--project-root", str(self.project)]
        result = subprocess.run(
            [*command, "--skill", str(self.skill), "--remove-retired", "bmad-old"],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )
        self.assertEqual(result.returncode, 0, msg=result.stderr)
        self.assertEqual(
            json.loads(result.stdout)["locks"], [{"file": "skills-lock.json", "entries_removed": ["bmad-old"]}]
        )
        self.assertIn("bmad-old", json.loads(global_lock.read_text())["skills"])

    @unittest.skipUnless(symlink_to_temp_dir_succeeds(), "symlinks unavailable")
    def test_a_linked_copy_of_the_same_folder_is_not_a_duplicate(self):
        write_module_skill(self.global_skills, "alpha-skill", "alpha")
        linked = self.project / ".agents" / "skills"
        linked.parent.mkdir(parents=True)
        os.symlink(self.global_skills, linked, target_is_directory=True)
        report = status_report(self, self.project, self.skill, "--root", str(linked))
        self.assertEqual(report["duplicate_skills"], [])


class BmadKnowledgeEntryTests(unittest.TestCase):
    def parse(self, entries: str):
        setup = load_setup()
        body = f'[bmod]\ncode = "alpha"\nversion = "1.2.3"\nupdate_source = "file:skills"\n{entries}'
        return setup.parse_bmod_file(Path("bmod-alpha/bmod.toml"), body.encode()).bmod.knowledge

    def entry(self, path: str, extra: str = "") -> str:
        return f"\n[[bmod.knowledge]]\npath = {path}\n{extra}"

    def test_entries_keep_their_order_and_their_skills(self):
        knowledge = self.parse(
            self.entry('"references/help.md"', 'skills = "*"\n')
            + self.entry('"agents.md"', 'skills = ["one", "two"]\n')
            + self.entry('"notes.md"')
        )
        self.assertEqual(
            [entry.path.as_posix() for entry in knowledge], ["references/help.md", "agents.md", "notes.md"]
        )
        self.assertEqual([entry.skills for entry in knowledge], [None, ("one", "two"), None])

    def test_a_module_may_have_no_documents(self):
        self.assertEqual(self.parse(""), ())

    def test_a_list_of_plain_paths_is_rejected(self):
        with self.assertRaises(Exception) as caught:
            self.parse('knowledge = ["help.md"]\n')
        self.assertIn("must be a table", str(caught.exception))

    def test_an_entry_without_a_path_is_rejected(self):
        with self.assertRaises(Exception) as caught:
            self.parse('\n[[bmod.knowledge]]\nskills = "*"\n')
        self.assertIn("knowledge[0].path", str(caught.exception))

    def test_a_skills_value_that_is_neither_star_nor_a_list_is_rejected(self):
        with self.assertRaises(Exception) as caught:
            self.parse(self.entry('"help.md"', 'skills = "all"\n'))
        self.assertIn("knowledge[0].skills", str(caught.exception))

    def test_unsafe_paths_are_rejected(self):
        for path in (
            '"https://docs.example.com/help.md"',
            '"C:help.md"',
            '"references\\\\help.md"',
            '"../escape.md"',
            '"/etc/passwd"',
        ):
            with self.subTest(path=path), self.assertRaises(Exception) as caught:
                self.parse(self.entry(path))
            self.assertIn("unsafe value", str(caught.exception))

    def test_a_repeated_path_is_rejected(self):
        for second in ('"help.md"', '"./help.md"'):
            with self.subTest(second=second), self.assertRaises(Exception) as caught:
                self.parse(self.entry('"help.md"') + self.entry(second))
            self.assertIn("repeats", str(caught.exception))


class WindowsHardeningTests(unittest.TestCase):
    def test_reject_unusable_bmad_stops_on_junction_without_renaming(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / "shared-bmad"
            target.mkdir()
            bmad = root / "_bmad"
            bmad.mkdir()
            with (
                mock.patch.object(setup, "is_junction", side_effect=lambda p: p == bmad),
                mock.patch.object(setup, "_link_target", return_value=target),
            ):
                with self.assertRaises(Exception) as caught:
                    setup.reject_unusable_bmad(root)
            self.assertIn("junction", str(caught.exception))
            self.assertIn(str(target), str(caught.exception))

    def test_remove_skill_paths_keeps_the_locks_line_endings_and_byte_order_mark(self):
        setup = load_setup()
        bom = b"\xef\xbb\xbf"
        for newline, mark in ((b"\n", b""), (b"\r\n", b""), (b"\n", bom), (b"\r\n", bom)):
            with self.subTest(newline=newline, mark=mark), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                folder = root / ".agents" / "skills"
                write(folder / "bmad-old" / "SKILL.md", "x\n")
                lock = json.dumps({"version": 1, "skills": {"bmad-old": {}, "bmad": {}}}, indent=2) + "\n"
                (root / "skills-lock.json").write_bytes(mark + lock.encode().replace(b"\n", newline))

                setup.remove_skill_paths(root, (folder,), [("bmad-old", folder / "bmad-old")])

                data = (root / "skills-lock.json").read_bytes()
                expected = json.dumps({"version": 1, "skills": {"bmad": {}}}, indent=2) + "\n"
                self.assertEqual(data, mark + expected.encode().replace(b"\n", newline))

    def test_remove_skill_paths_unlinks_junction_without_rmtree_or_touching_target(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            target = root / ".agents" / "skills" / "bmad-old"
            write(target / "SKILL.md", "keep me\n")
            link = root / ".claude" / "skills" / "bmad-old"
            link.mkdir(parents=True)
            write(root / "skills-lock.json", json.dumps({"version": 1, "skills": {"bmad-old": {}}}) + "\n")
            unlinked: list[Path] = []

            def fake_unlink(p: Path) -> None:
                unlinked.append(p)
                p.rmdir()

            with (
                mock.patch.object(setup, "is_junction", side_effect=lambda p: p == link and p not in unlinked),
                mock.patch.object(setup, "unlink_force", side_effect=fake_unlink),
                mock.patch.object(setup, "rmtree_force", side_effect=AssertionError("should not rmtree a junction")),
            ):
                result = setup.remove_skill_paths(root, (link.parent,), [("bmad-old", link)])
            self.assertEqual(unlinked, [link])
            self.assertFalse(link.exists())
            self.assertTrue((target / "SKILL.md").is_file())
            self.assertEqual(result["locks"], [{"file": "skills-lock.json", "entries_removed": ["bmad-old"]}])
            self.assertEqual(json.loads((root / "skills-lock.json").read_text())["skills"], {})

    def test_a_removal_that_fails_partway_still_drops_what_it_removed_from_the_lock(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / ".agents" / "skills"
            for name in ("bmad-first", "bmad-held"):
                write(folder / name / "SKILL.md", "x\n")
            skills = {"bmad-first": {}, "bmad-held": {}, "bmad": {}}
            write(root / "skills-lock.json", json.dumps({"version": 1, "skills": skills}) + "\n")
            real_rmtree = setup.rmtree_force

            def held_open(path: Path, **kwargs) -> None:
                if path.name == "bmad-held":
                    raise PermissionError(13, "in use by another process", str(path / "SKILL.md"))
                real_rmtree(path, **kwargs)

            targets = [(name, folder / name) for name in ("bmad-first", "bmad-held")]
            with (
                mock.patch.object(setup, "rmtree_force", held_open),
                self.assertRaisesRegex(Exception, r"could not remove \.agents/skills/bmad-held .*close what holds it"),
            ):
                setup.remove_skill_paths(root, (folder,), targets)

            self.assertFalse((folder / "bmad-first").exists())
            self.assertTrue((folder / "bmad-held").is_dir())
            lock = json.loads((root / "skills-lock.json").read_text())["skills"]
            self.assertEqual(sorted(lock), ["bmad", "bmad-held"])

    def test_materialize_bmad_leaves_a_custom_junction_alone(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bmad = root / "_bmad"
            custom = bmad / "custom"
            custom.mkdir(parents=True)
            write(custom / "bmad-build.toml", "[workflow]\nroute = 'oneshot'\n")
            src = root / "skill-src"
            write(src / "scripts" / "setup.py", "print('ok')\n")
            with mock.patch.object(setup, "is_junction", side_effect=lambda p: p == custom):
                self.assertEqual(setup.custom_gitignore_state(root), "skipped")
                setup.materialize_bmad(root, src, '[core]\noutput_folder = "_bmad-output"\n', {})
            self.assertEqual(sorted(p.name for p in custom.iterdir()), ["bmad-build.toml"])

    def test_rmtree_force_clears_readonly_bits_inside_the_tree_only(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            outer = Path(tmp) / "outer"
            ro_dir = outer / "ro-dir"
            ro_file = ro_dir / "nested" / "file.txt"
            write(ro_file, "readonly\n")
            os.chmod(ro_file, 0o444)
            os.chmod(ro_file.parent, 0o555)
            outer_mode = outer.stat().st_mode
            setup.rmtree_force(ro_dir)
            self.assertFalse(ro_dir.exists())
            self.assertEqual(outer.stat().st_mode, outer_mode)

    def test_replace_dir_reports_a_backup_it_could_not_remove(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "_bmad" / "old.txt", "old\n")
            write(root / "staging" / "new.txt", "new\n")
            with mock.patch.object(setup, "rmtree_force", side_effect=PermissionError("denied")):
                with self.assertRaises(Exception) as caught:
                    setup.replace_dir(root / "staging", root / "_bmad")
            self.assertIn("_bmad was updated, but old backup", str(caught.exception))
            self.assertTrue((root / "_bmad" / "new.txt").is_file())

    def test_replace_dir_names_a_bmad_in_use_on_windows(self):
        setup = load_setup()
        in_use = PermissionError(13, "Access is denied")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            write(root / "_bmad" / "old.txt", "old\n")
            write(root / "staging" / "new.txt", "new\n")
            real_rename = Path.rename

            def rename(path, target):
                if Path(path).name == "_bmad":
                    raise in_use
                return real_rename(path, target)

            with mock.patch.object(Path, "rename", rename):
                with mock.patch.object(setup, "WINDOWS", True), self.assertRaises(Exception) as caught:
                    setup.replace_dir(root / "staging", root / "_bmad")
                self.assertNotIsInstance(caught.exception, PermissionError)
                self.assertIn("inside it may be in use", str(caught.exception))
                self.assertIn("Access is denied", str(caught.exception))
                with mock.patch.object(setup, "WINDOWS", False), self.assertRaises(PermissionError):
                    setup.replace_dir(root / "staging", root / "_bmad")
            self.assertEqual((root / "_bmad" / "old.txt").read_text(encoding="utf-8"), "old\n")
            self.assertEqual(list(root.glob("_bmad.old-*")), [])

    def test_ensure_file_fills_a_config_saved_with_a_byte_order_mark(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            config = Path(tmp) / "config.toml"
            config.write_bytes(b'\xef\xbb\xbf[core]\nproject_name = "x"\n')  # as PowerShell 5.1 writes UTF-8
            setup.ensure_file(config, '[core]\nproject_name = "x"\n\n[modules.method]\nrepo_topology = "monorepo"\n')
            data = tomllib.loads(config.read_text(encoding="utf-8-sig"))
        self.assertEqual(data, {"core": {"project_name": "x"}, "modules": {"method": {"repo_topology": "monorepo"}}})

    def test_write_force_keeps_a_files_line_endings_and_byte_order_mark(self):
        setup = load_setup()
        bom = b"\xef\xbb\xbf"
        with tempfile.TemporaryDirectory() as tmp:
            for old, expected in (
                (b"a = 1\nb = 2\n", b"a = 1\nc = 3\n"),
                (b"a = 1\r\nb = 2\r\n", b"a = 1\r\nc = 3\r\n"),
                (bom + b"a = 1\nb = 2\n", bom + b"a = 1\nc = 3\n"),
                (bom + b"a = 1\r\nb = 2\r\n", bom + b"a = 1\r\nc = 3\r\n"),
                (b"a = 1\nb = 2\nd = 4\r\n", b"a = 1\nc = 3\n"),  # one stray CRLF line does not convert the file
            ):
                with self.subTest(old=old):
                    path = Path(tmp) / "config.toml"
                    path.write_bytes(old)
                    setup.write_force(path, "a = 1\nc = 3\n")
                    self.assertEqual(path.read_bytes(), expected)
            new = Path(tmp) / "new.toml"
            setup.write_force(new, "a = 1\r\n")
            self.assertEqual(new.read_bytes(), b"a = 1\n")
            setup.write_force(path, "\ufeffa = 1\n")  # text read as plain utf-8 still holds the mark
            self.assertEqual(path.read_bytes(), b"a = 1\n")

    def test_write_force_replaces_an_existing_file_whole_and_keeps_its_mode(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.user.toml"
            path.write_bytes(b"a = 1\n")
            path.chmod(0o600)
            before = path.stat().st_ino
            setup.write_force(path, "a = 2\n", private=True)
            self.assertEqual(path.read_bytes(), b"a = 2\n")
            self.assertNotEqual(path.stat().st_ino, before)  # renamed over, never truncated in place
            self.assertEqual(sorted(p.name for p in Path(tmp).iterdir()), ["config.user.toml"])
            if sys.platform != "win32":
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_write_force_creates_new_private_file_atomically_and_cleans_up_on_error(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "config.user.toml"
            with mock.patch.object(setup.os, "replace", side_effect=OSError("disk full")):
                with self.assertRaisesRegex(OSError, "disk full"):
                    setup.write_force(target, 'user = "alex"\n', private=True)
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(tmp).iterdir()), [])
            setup.write_force(target, 'user = "alex"\n', private=True)
            self.assertEqual(target.read_bytes(), b'user = "alex"\n')
            if sys.platform != "win32":
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)

    def test_validate_module_answers_accepts_matching_saved_answer_on_retry_and_rejects_conflict(self):
        setup = load_setup()
        pending = (setup.ConfigQuestion(module="tea", key="user_q", prompt="User?", default="", scope="user"),)
        saved = {("tea", "team_q"): "alpha"}
        accepted = setup.validate_module_answers(
            {("tea", "team_q"): "alpha", ("tea", "user_q"): "beta"},
            pending,
            already_saved=saved,
        )
        self.assertEqual(accepted[("tea", "user_q")], "beta")
        with self.assertRaisesRegex(Exception, "not a pending question"):
            setup.validate_module_answers(
                {("tea", "team_q"): "different", ("tea", "user_q"): "beta"},
                pending,
                already_saved=saved,
            )

    def test_replace_dir_error_includes_module_path_for_nested_scripts(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "_bmad" / "method" / "scripts"
            write(dest / "tickets.py", "print(1)\n")
            with (
                mock.patch.object(setup, "WINDOWS", True),
                mock.patch.object(Path, "rename", side_effect=PermissionError(13, "Access is denied")),
                self.assertRaises(Exception) as caught,
            ):
                setup.build_beside(dest, lambda s: write(s / "tickets.py", "print(2)\n"))
            self.assertIn(str(dest), str(caught.exception))

    def test_stage_bmad_writes_config_only_after_every_script_tree(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            bmad = Path(tmp) / "_bmad"
            write(bmad / "config.toml", "[core]\n")
            scripts = write_dest_bmad(Path(tmp)) / "scripts"
            with mock.patch.object(setup, "ensure_plain_tree", side_effect=OSError("module copy failed")):
                with self.assertRaisesRegex(OSError, "module copy failed"):
                    setup.stage_bmad(
                        bmad,
                        scripts_src=scripts,
                        config_text='[core]\n\n[modules.tea]\na = "answer"\n',
                        module_trees={"tea": setup.PlainTree((), ())},
                        user_config_text="b = 1\n",
                    )
            self.assertEqual((bmad / "config.toml").read_text(encoding="utf-8"), "[core]\n")
            self.assertFalse((bmad / "custom" / "config.user.toml").exists())

    def test_rmtree_force_removes_a_symlink_without_touching_its_target(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target"
            write(target / "keep.txt", "keep\n")
            link = Path(tmp) / "link"
            try:
                link.symlink_to(target, target_is_directory=True)
            except OSError:
                self.skipTest("symlinks unavailable")
            setup.rmtree_force(link)
            self.assertFalse(setup.present(link))
            self.assertTrue((target / "keep.txt").is_file())

    @unittest.skipIf(sys.platform == "win32", "POSIX folder permissions")
    def test_rmtree_force_leaves_the_mode_of_a_link_target_in_a_read_only_folder(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "target.sh"
            write(target, "echo hi\n")
            os.chmod(target, 0o755)
            locked = Path(tmp) / "tree" / "locked"
            locked.mkdir(parents=True)
            (locked / "link").symlink_to(target)
            os.chmod(locked, 0o555)
            setup.rmtree_force(locked.parent)
            self.assertFalse(locked.parent.exists())
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755)

    def test_ensure_scripts_clears_readonly_bit_on_copied_scripts(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            write(src / "resolve_config.py", "print('ok')\n")
            os.chmod(src / "resolve_config.py", 0o444)
            dest = Path(tmp) / "dest"
            try:
                setup.ensure_scripts(dest, src)
                copied = dest / "resolve_config.py"
                self.assertTrue(copied.is_file())
                self.assertTrue(copied.stat().st_mode & 0o200)
            finally:
                os.chmod(src / "resolve_config.py", 0o644)

    def test_materialize_bmad_updates_readonly_config_files(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skill"
            write(skill / "scripts" / "setup.py", "print('ok')\n")
            write(root / "_bmad" / "config.toml", '[core]\noutput_folder = "_bmad-output"\n')
            write(root / "_bmad" / "custom" / "config.user.toml", "# old\n")
            os.chmod(root / "_bmad" / "config.toml", 0o444)
            os.chmod(root / "_bmad" / "custom" / "config.user.toml", 0o444)

            setup.materialize_bmad(
                root,
                skill,
                '[core]\noutput_folder = "_bmad-output"\nlanguage = "en"\n',
                {},
                user_config_text='[core]\nuser = "alex"\n',
            )

            self.assertIn('language = "en"', (root / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertIn('user = "alex"', (root / "_bmad" / "custom" / "config.user.toml").read_text(encoding="utf-8"))

    def test_materialize_bmad_keeps_files_other_sessions_write_in_bmad(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            skill = root / "skill"
            write(skill / "resolve_config.py", "print('new')\n")
            bmad = root / "_bmad"
            write(bmad / "scripts" / "resolve_config.py", "print('old')\n")
            sanctum = bmad / "memory" / "agent" / "sanctum.md"
            write(sanctum, "kept\n")
            before = (bmad.stat().st_ino, sanctum.stat().st_ino)
            real_copy2 = shutil.copy2

            def another_session_writes(source, dest, *args, **kwargs):
                write(bmad / "memory" / "agent" / "written-meanwhile.md", "new memory\n")
                return real_copy2(source, dest, *args, **kwargs)

            with mock.patch.object(setup.shutil, "copy2", side_effect=another_session_writes):
                setup.materialize_bmad(root, skill, '[core]\noutput_folder = "_bmad-output"\n', {})

            self.assertEqual((bmad.stat().st_ino, sanctum.stat().st_ino), before)
            self.assertEqual(sanctum.read_text(encoding="utf-8"), "kept\n")
            self.assertEqual((bmad / "memory" / "agent" / "written-meanwhile.md").read_text(), "new memory\n")
            self.assertEqual((bmad / "scripts" / "resolve_config.py").read_text(), "print('new')\n")
            self.assertEqual(sorted(p.name for p in root.iterdir()), ["_bmad", "skill"])

    @unittest.skipUnless(sys.platform == "win32", "Windows junctions and S_IREAD attributes")
    def test_windows_real_junction_and_readonly_cleanup(self):
        import _winapi

        setup = load_setup()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shared = root / "shared-custom"
            write(shared / "bmad-build.toml", "[workflow]\nroute = 'full'\n")
            project = root / "project"
            skill = root / "skill"
            write(skill / "scripts" / "setup.py", "print('v1')\n")
            bmad = project / "_bmad"
            bmad.mkdir(parents=True)
            _winapi.CreateJunction(str(shared), str(bmad / "custom"))
            setup.ensure_dir(project / "_bmad-output")
            setup.materialize_bmad(project, skill, '[core]\noutput_folder = "_bmad-output"\n', {})
            self.assertTrue(setup.is_junction(project / "_bmad" / "custom"))
            self.assertEqual((shared / "bmad-build.toml").read_text(), "[workflow]\nroute = 'full'\n")

            self.assertEqual(sorted(p.name for p in project.iterdir()), ["_bmad", "_bmad-output"])

            stale = project / "_bmad" / "stale-dir"
            ro = stale / "locked.txt"
            write(ro, "ro\n")
            os.chmod(ro, 0o444)
            _winapi.CreateJunction(str(shared), str(stale / "nested-link"))
            setup.rmtree_force(stale)
            self.assertFalse(stale.exists())
            self.assertEqual((shared / "bmad-build.toml").read_text(), "[workflow]\nroute = 'full'\n")

            j1 = root / "j1"
            j2 = root / "j2"
            _winapi.CreateJunction(str(shared), str(j1))
            _winapi.CreateJunction(str(shared), str(j2))
            setup.unlink_force(j1)
            setup.rmtree_force(j2)
            self.assertFalse(setup.present(j1))
            self.assertFalse(setup.present(j2))
            self.assertEqual((shared / "bmad-build.toml").read_text(), "[workflow]\nroute = 'full'\n")

    def test_first_setup_flag_covers_zero_script_modules_on_initial_and_question_setup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(
                root,
                "bmod-alpha",
                "alpha",
                skills=["alpha-skill"],
                extra_fields={"post_install_message": "Welcome Alpha"},
            )
            write_skill(root, "alpha-skill", bmod="bmod-alpha")

            first = setup_report(self, project, skill)
            by_mod = {m["module"]: m for m in first["modules"]}
            self.assertTrue(by_mod["alpha"]["first_setup"])
            self.assertEqual(by_mod["alpha"]["post_install_message"], "Welcome Alpha")

            second = setup_report(self, project, skill)
            by_mod_2 = {m["module"]: m for m in second["modules"]}
            self.assertFalse(by_mod_2["alpha"]["first_setup"])

            write_bmod(
                root,
                "bmod-beta",
                "beta",
                skills=["beta-skill"],
                questions=({"key": "mode", "prompt": "Mode?", "default": "fast"},),
                extra_fields={"post_install_message": "Welcome Beta"},
            )
            write_skill(root, "beta-skill", bmod="bmod-beta")

            third = setup_report(
                self,
                project,
                skill,
                "--module",
                "beta",
                *module_answers_args(project, {"beta": {"mode": "fast"}}),
            )
            by_mod_3 = {m["module"]: m for m in third["modules"]}
            self.assertTrue(by_mod_3["beta"]["first_setup"])

            fourth = setup_report(self, project, skill, "--module", "beta")
            by_mod_4 = {m["module"]: m for m in fourth["modules"]}
            self.assertFalse(by_mod_4["beta"]["first_setup"])

    def test_bmod_scripts_install_without_member_skill_scripts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "project"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(
                root,
                "bmod-demo",
                "demo",
                skills=["demo-skill"],
                extra_fields={"scripts": ["scripts/shared.py"]},
            )
            (root / "bmod-demo" / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "bmod-demo" / "scripts" / "shared.py").write_bytes(b"print('shared')\n")
            write_skill(root, "demo-skill", bmod="bmod-demo")

            report = setup_report(self, project, skill, "--module", "demo")
            self.assertEqual(report["problems"], [])
            self.assertEqual(
                (project / "_bmad" / "demo" / "scripts" / "shared.py").read_text(encoding="utf-8"),
                "print('shared')\n",
            )

    def test_bmod_scripts_nested_path_conflict_raises(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = write_dest_bmad(root)
            write_bmod(
                root,
                "bmod-demo",
                "demo",
                skills=["demo-skill"],
                extra_fields={"scripts": ["scripts/tool"]},
            )
            (root / "bmod-demo" / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "bmod-demo" / "scripts" / "tool").write_bytes(b"file\n")
            write_skill(root, "demo-skill", bmod="bmod-demo", scripts={"scripts/tool/helper.py": b"print('nested')\n"})

            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "demo"]
            with self.assertRaisesRegex(Exception, "conflicting script paths"):
                setup.read_module_scripts(module)

    def test_bmod_scripts_conflict_with_member_skill_script_raises(self):
        setup = load_setup()
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            skill = write_dest_bmad(root)
            write_bmod(
                root,
                "bmod-demo",
                "demo",
                skills=["demo-skill"],
                extra_fields={"scripts": ["scripts/shared.py"]},
            )
            write(root / "bmod-demo" / "scripts" / "shared.py", "print('record')\n")
            write_skill(root, "demo-skill", bmod="bmod-demo", scripts={"scripts/shared.py": b"print('skill')\n"})

            (module,) = [m for m in setup.discover_installation(skill).modules if m.module == "demo"]
            with self.assertRaisesRegex(Exception, "two different scripts"):
                setup.read_module_scripts(module)

    def test_config_defaults_seed_silently_trigger_first_setup_and_keep_edits(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "my-app"
            project.mkdir()
            skill = write_dest_bmad(root)
            write_bmod(
                root,
                "bmod-core",
                "coremod",
                skills=["core-skill"],
                extra_fields={"post_install_message": "Welcome Core"},
            )
            write_skill(root, "core-skill", bmod="bmod-core")
            first = setup_report(self, project, skill)
            self.assertEqual(first["status"], "created")

            # Add a defaults-only module with no scripts and no config_questions (like TEA).
            write(root / "bmod-tea" / "SKILL.md", "---\nname: bmod-tea\n---\n")
            write(
                root / "bmod-tea" / "bmod.toml",
                "[bmod]\n"
                'code = "tea"\n'
                'version = "4.6.3"\n'
                'update_source = "file:skills"\n'
                'skills = ["tea-runner"]\n'
                'post_install_message = "TEA is ready with defaults."\n\n'
                "[bmod.config_defaults]\n"
                'test_artifacts = "{project-root}/_bmad-output/test-artifacts"\n'
                'workspace_tag = "{directory_name}"\n'
                "auto_validate = true\n"
                "retries = 3\n"
                "ratio = 0.75\n\n"
                "[bmod.config_defaults.browser]\n"
                'mode = "auto"\n',
            )
            write_skill(root, "tea-runner", bmod="bmod-tea")

            listed = run_setup_python(project, skill, "--list-config-questions")
            self.assertEqual(listed.returncode, 0, msg=listed.stderr)
            self.assertEqual(json.loads(listed.stdout), [])

            status_before = status_report(self, project, skill)
            self.assertFalse(status_before["current"])
            self.assertEqual(status_before["next"], "bmad setup")
            self.assertEqual(
                [item["key"] for item in status_before["pending_defaults"]],
                ["test_artifacts", "workspace_tag", "auto_validate", "retries", "ratio", "browser.mode"],
            )

            added = setup_report(self, project, skill)
            self.assertEqual(added["status"], "repaired")
            self.assertTrue(added["changed"])
            self.assertEqual(added["answers_added"], [])
            self.assertEqual(
                [item["key"] for item in added["defaults_added"]],
                ["test_artifacts", "workspace_tag", "auto_validate", "retries", "ratio", "browser.mode"],
            )
            by_mod = {m["module"]: m for m in added["modules"]}
            self.assertTrue(by_mod["tea"]["first_setup"])
            self.assertEqual(by_mod["tea"]["post_install_message"], "TEA is ready with defaults.")
            self.assertFalse(by_mod["coremod"]["first_setup"])

            team = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(
                team["modules"]["tea"],
                {
                    "test_artifacts": "{project-root}/_bmad-output/test-artifacts",
                    "workspace_tag": "my-app",
                    "auto_validate": True,
                    "retries": 3,
                    "ratio": 0.75,
                    "browser": {"mode": "auto"},
                },
            )
            self.assertEqual(
                {item["key"]: item["value"] for item in added["answers"]["tea"]},
                {
                    "test_artifacts": "{project-root}/_bmad-output/test-artifacts",
                    "workspace_tag": "my-app",
                    "auto_validate": True,
                    "retries": 3,
                    "ratio": 0.75,
                    "browser.mode": "auto",
                },
            )

            status_after = status_report(self, project, skill)
            self.assertTrue(status_after["current"])
            self.assertEqual(status_after["pending_defaults"], [])
            self.assertIsNone(status_after["next"])

            # Edit one seeded value and confirm setup does not overwrite it and is idempotent.
            cfg_path = project / "_bmad" / "config.toml"
            cfg_path.write_text(
                cfg_path.read_text(encoding="utf-8").replace("retries = 3", "retries = 1"), encoding="utf-8"
            )
            again = setup_report(self, project, skill)
            self.assertFalse(again["changed"])
            self.assertEqual(again["defaults_added"], [])
            self.assertFalse({m["module"]: m for m in again["modules"]}["tea"]["first_setup"])
            team_again = tomllib.loads(cfg_path.read_text(encoding="utf-8"))
            self.assertEqual(team_again["modules"]["tea"]["retries"], 1)

    def test_mixed_questions_and_defaults_and_scoped_module_setup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            project = root / "proj"
            project.mkdir()
            skill = write_dest_bmad(root)
            write(root / "bmod-alpha" / "SKILL.md", "---\nname: bmod-alpha\n---\n")
            write(
                root / "bmod-alpha" / "bmod.toml",
                "[bmod]\n"
                'code = "alpha"\n'
                'version = "1.0.0"\n'
                'update_source = "file:skills"\n'
                'skills = ["alpha-skill"]\n\n'
                "[[bmod.config_questions]]\n"
                'key = "folder"\n'
                'prompt = "Folder?"\n'
                'default = "{project-root}/alpha"\n\n'
                "[bmod.config_defaults]\n"
                'mode = "auto"\n',
            )
            write_skill(root, "alpha-skill", bmod="bmod-alpha")

            write(root / "bmod-beta" / "SKILL.md", "---\nname: bmod-beta\n---\n")
            write(
                root / "bmod-beta" / "bmod.toml",
                "[bmod]\n"
                'code = "beta"\n'
                'version = "1.0.0"\n'
                'update_source = "file:skills"\n'
                'skills = ["beta-skill"]\n\n'
                "[bmod.config_defaults]\n"
                "enabled = true\n",
            )
            write_skill(root, "beta-skill", bmod="bmod-beta")

            listed = json.loads(run_setup_python(project, skill, "--list-config-questions").stdout)
            self.assertEqual([(q["module"], q["key"]) for q in listed], [("alpha", "folder")])

            scoped = setup_report(
                self,
                project,
                skill,
                "--module",
                "alpha",
                *module_answers_args(project, {"alpha": {"folder": "custom/alpha"}}),
            )
            self.assertEqual(scoped["next"], "bmad setup")
            self.assertEqual([item["key"] for item in scoped["answers_added"]], ["folder"])
            self.assertEqual([item["key"] for item in scoped["defaults_added"]], ["mode"])

            full = setup_report(self, project, skill)
            self.assertTrue(full["current"])
            self.assertIsNone(full["next"])
            team = tomllib.loads((project / "_bmad" / "config.toml").read_text(encoding="utf-8"))
            self.assertEqual(team["modules"]["alpha"], {"folder": "custom/alpha", "mode": "auto"})
            self.assertEqual(team["modules"]["beta"], {"enabled": True})


class CustomIncompatibleTests(unittest.TestCase):
    def _make_workspace(self, temp_dir: str) -> tuple[Path, Path, Path]:
        root = Path(temp_dir)
        project = root / "project"
        project.mkdir()
        skill = write_dest_bmad(root)
        write_bmod(
            root,
            "bmod-demo",
            "demo",
            skills=("bmad-demo-build", "bmad-demo-eval"),
            update_source="plugin:demo",
        )
        build_dir = write_skill(root, "bmad-demo-build", "bmod-demo", source="plugin:demo")
        write(
            build_dir / "customize.toml",
            "[agent]\n"
            'name = "Builder"\n'
            "persistent_facts = []\n\n"
            "[workflow]\n"
            'mode = "interactive"\n'
            'review = "quick"\n'
            "max_loops = 2\n"
            "verify_commands = []\n"
            'on_complete = ""\n',
        )
        write(
            build_dir / "workflow.md",
            '{% if workflow.mode not in ("interactive", "auto") %}\n'
            '{{ halt("workflow.mode invalid") }}\n'
            "{% endif %}\n"
            '{% if workflow.review not in ("quick", "thorough", "none") %}\n'
            '{{ halt("workflow.review invalid") }}\n'
            "{% endif %}\n"
            "{% if workflow.max_loops < 1 %}\n"
            '{{ halt("workflow.max_loops invalid") }}\n'
            "{% endif %}\n"
            "# Demo Build\n",
        )
        eval_dir = write_skill(root, "bmad-demo-eval", "bmod-demo", source="plugin:demo")
        write(
            eval_dir / "customize.toml",
            '[workflow]\nreports_folder = "_bmad-output"\n\n[workflow.harnesses]\n',
        )
        return root, project, skill

    def test_valid_overrides_and_open_subtables_pass_cleanly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _root, project, skill = self._make_workspace(temp_dir)
            setup_report(self, project, skill)
            custom = project / "_bmad" / "custom"
            write(
                custom / "bmad-demo-build.toml",
                '[agent]\npersistent_facts = ["Check tests"]\n\n'
                '[workflow]\nmode = "auto"\nreview = "thorough"\nmax_loops = 3\n'
                'verify_commands = ["pytest"]\non_complete = "Summarize"\n',
            )
            write(
                custom / "bmad-demo-eval.toml",
                '[workflow.harnesses.claude]\ncommand = ["claude"]\n',
            )
            # Reserved files (rules.toml, config.toml) are never flagged as skill overrides.
            write(custom / "rules.toml", "[[rules]]\nid = 'r1'\nmatch = '*'\n")

            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                self.assertEqual(report["custom_incompatible"], [])
                self.assertTrue(report["current"])
                self.assertIsNone(report["next"])

    def test_undeclared_keys_across_team_and_user_overrides_flagged_in_status_and_setup(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _root, project, skill = self._make_workspace(temp_dir)
            setup_report(self, project, skill)
            custom = project / "_bmad" / "custom"
            write(
                custom / "bmad-demo-build.toml",
                "[workflow]\n"
                'review = "quick"\n'
                'implementation_handoff = "manual"\n'
                'quick_lenses = ["spec"]\n'
                'thorough_lenses = ["spec", "security"]\n'
                'route = "full"\n'
                'route_selection = "auto"\n'
                'stop_gate = "strict"\n'
                "open_plan = true\n",
            )
            write(
                custom / "bmad-demo-build.user.toml",
                '[agent]\nlegacy_code = "DEV"\n',
            )

            expected = [
                {
                    "skill": "bmad-demo-build",
                    "file": "_bmad/custom/bmad-demo-build.toml",
                    "undeclared_keys": [
                        "workflow.implementation_handoff",
                        "workflow.open_plan",
                        "workflow.quick_lenses",
                        "workflow.route",
                        "workflow.route_selection",
                        "workflow.stop_gate",
                        "workflow.thorough_lenses",
                    ],
                },
                {
                    "skill": "bmad-demo-build",
                    "file": "_bmad/custom/bmad-demo-build.user.toml",
                    "undeclared_keys": ["agent.legacy_code"],
                },
            ]
            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                self.assertEqual(report["custom_incompatible"], expected)
                self.assertFalse(report["current"])
                self.assertIsNone(report["next"])

    def test_invalid_enum_bounds_type_mismatch_and_malformed_toml_reported(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            _root, project, skill = self._make_workspace(temp_dir)
            setup_report(self, project, skill)
            custom = project / "_bmad" / "custom"
            write(
                custom / "bmad-demo-build.toml",
                '[workflow]\nreview = "auto"\nmax_loops = 0\nverify_commands = "pytest"\n',
            )
            write(custom / "bmad-demo-eval.toml", "[broken toml\n")

            for report in (status_report(self, project, skill), setup_report(self, project, skill)):
                by_file = {entry["file"]: entry for entry in report["custom_incompatible"]}
                self.assertEqual(
                    set(by_file),
                    {"_bmad/custom/bmad-demo-build.toml", "_bmad/custom/bmad-demo-eval.toml"},
                )
                build_entry = by_file["_bmad/custom/bmad-demo-build.toml"]
                self.assertEqual(build_entry["undeclared_keys"], [])
                invalid_by_key = {item["key"]: item for item in build_entry["invalid_values"]}
                self.assertEqual(invalid_by_key["workflow.review"]["value"], "auto")
                self.assertEqual(invalid_by_key["workflow.review"]["allowed"], ["quick", "thorough", "none"])
                self.assertEqual(invalid_by_key["workflow.max_loops"]["value"], 0)
                self.assertEqual(invalid_by_key["workflow.max_loops"]["minimum"], 1)
                self.assertIn("must be a list", invalid_by_key["workflow.verify_commands"]["reason"])

                eval_entry = by_file["_bmad/custom/bmad-demo-eval.toml"]
                self.assertEqual(eval_entry["undeclared_keys"], [])
                self.assertIn("parse_error", eval_entry)
                self.assertFalse(report["current"])

    def test_module_scoping_and_post_rename_custom_incompatible(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root, project, skill = self._make_workspace(temp_dir)
            write_bmod(
                root,
                "bmod-other",
                "other",
                skills=("bmad-other-skill",),
                update_source="plugin:other",
            )
            other_dir = write_skill(root, "bmad-other-skill", "bmod-other", source="plugin:other")
            write(other_dir / "customize.toml", '[workflow]\nmode = "fast"\n')
            write(
                root / "bmod-demo" / "retired.toml",
                'renamed = [{ from = "bmad-old-build", to = "bmad-demo-build" }]\n',
            )
            setup_report(self, project, skill)

            custom = project / "_bmad" / "custom"
            write(custom / "bmad-old-build.toml", '[workflow]\nquick_lenses = ["a"]\n')
            write(custom / "bmad-other-skill.toml", '[workflow]\nobsolete = "x"\n')

            # Scoped to `other` only sees `bmad-other-skill`.
            scoped_status = status_report(self, project, skill, "--module", "other")
            self.assertEqual(
                [e["skill"] for e in scoped_status["custom_incompatible"]],
                ["bmad-other-skill"],
            )

            # Full setup renames bmad-old-build.toml -> bmad-demo-build.toml and immediately flags its undeclared key.
            full = setup_report(self, project, skill)
            self.assertEqual(
                full["custom_renames"],
                [{"from": "_bmad/custom/bmad-old-build.toml", "to": "_bmad/custom/bmad-demo-build.toml"}],
            )
            by_skill = {entry["skill"]: entry for entry in full["custom_incompatible"]}
            self.assertEqual(set(by_skill), {"bmad-demo-build", "bmad-other-skill"})
            self.assertEqual(by_skill["bmad-demo-build"]["undeclared_keys"], ["workflow.quick_lenses"])

    def test_polymorphic_on_complete_keyed_tables_quoted_keys_and_empty_list_elements(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root, project, skill = self._make_workspace(temp_dir)
            # Add keyed menu tables to rendered build skill and polymorphic on_complete to non-rendered eval skill.
            build_dir = root / "bmad-demo-build"
            write(
                build_dir / "customize.toml",
                "[agent]\n"
                'name = "Builder"\n'
                "persistent_facts = []\n\n"
                "[[agent.menu]]\n"
                'code = "BUILD"\n'
                'description = "Build"\n'
                'prompt = "Run build"\n\n'
                "[workflow]\n"
                'mode = "interactive"\n'
                'review = "quick"\n'
                "max_loops = 2\n"
                "verify_commands = []\n"
                'on_complete = ""\n',
            )
            eval_dir = root / "bmad-demo-eval"
            write(
                eval_dir / "customize.toml",
                '[workflow]\nreports_folder = "_bmad-output"\non_complete = ""\n\n[workflow.harnesses]\n',
            )
            setup_report(self, project, skill)
            custom = project / "_bmad" / "custom"

            # 1. Non-rendered skill allows list[str] for polymorphic workflow.on_complete.
            write(custom / "bmad-demo-eval.toml", '[workflow]\non_complete = ["Step 1", "Step 2"]\n')
            rep_poly = status_report(self, project, skill)
            self.assertEqual(rep_poly["custom_incompatible"], [])
            self.assertTrue(rep_poly["current"])

            # 2. Quoted dotted key, invalid keyed menu entry, non-string empty-list element, and bool-as-int all fail.
            write(
                custom / "bmad-demo-build.toml",
                '"workflow.mode" = "turbo"\n\n'
                "[workflow]\n"
                "max_loops = true\n"
                "verify_commands = [1, 2]\n"
                'on_complete = ["not allowed on rendered"]\n\n'
                "[[agent.menu]]\n"
                'code = ""\n'
                'description = "Bad"\n'
                'prompt = "Bad"\n',
            )
            rep_bad = status_report(self, project, skill)
            by_skill = {entry["skill"]: entry for entry in rep_bad["custom_incompatible"]}
            entry = by_skill["bmad-demo-build"]
            self.assertIn("workflow.mode", entry["undeclared_keys"])
            bad_keys = {item["key"] for item in entry["invalid_values"]}
            self.assertTrue(
                {"workflow.max_loops", "workflow.verify_commands", "workflow.on_complete", "agent.menu"}.issubset(
                    bad_keys
                )
            )


if __name__ == "__main__":
    unittest.main()
