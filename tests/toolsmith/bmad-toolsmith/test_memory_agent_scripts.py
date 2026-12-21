"""Tests for the memory-agent shape's wake and init-sanctum templates: birth, resume after a cut-off birth, the waking map, capabilities and dominion."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ASSETS = Path(__file__).resolve().parents[3] / "skills/toolsmith/bmad-toolsmith" / "shapes" / "memory-agent" / "assets"
RESOLVER_SCRIPTS = Path(__file__).resolve().parents[3] / "skills" / "core-tools" / "bmad" / "scripts"
TEMPLATES = [
    "PERSONA-template.md",
    "CREED-template.md",
    "BOND-template.md",
    "HOW-I-REMEMBER-template.md",
    "CAPABILITIES-template.md",
]


def make_skill(root: Path) -> tuple[Path, Path]:
    """A built memory agent: scripts from the templates, sanctum seeds in assets/, one capability."""
    project = root / "project"
    skill = project / ".claude" / "skills" / "acme-agent-sage"
    (skill / "scripts").mkdir(parents=True)
    (skill / "assets").mkdir()
    (skill / "references").mkdir()
    shutil.copy(ASSETS / "wake-template.py", skill / "scripts" / "wake.py")
    shutil.copy(ASSETS / "init-sanctum-template.py", skill / "scripts" / "init-sanctum.py")
    shutil.copy(ASSETS / "frontmatter-template.py", skill / "scripts" / "frontmatter.py")
    for name in TEMPLATES:
        shutil.copy(ASSETS / name, skill / "assets" / name)
    (skill / "references" / "first-breath.md").write_text("birth\n", encoding="utf-8")
    (skill / "references" / "intake.md").write_text(
        "---\nname: Intake\ndescription: Keep and distill material\ncode: INTAKE\n---\n\nbody\n", encoding="utf-8"
    )
    # Built as an agent that names itself.
    customize = (ASSETS / "customize-template.toml").read_text(encoding="utf-8")
    (skill / "customize.toml").write_text(customize.replace('name = "{name}"', 'name = ""'), encoding="utf-8")
    (project / "_bmad" / "custom").mkdir(parents=True)
    (project / "_bmad" / "scripts").mkdir()
    for name in ("resolve_customization.py", "config_utils.py"):
        shutil.copy(RESOLVER_SCRIPTS / name, project / "_bmad" / "scripts" / name)
    return project, skill


def capability(folder: Path, file: str, code: str, name: str, extra: str = "") -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / file).write_text(
        f"---\nname: {name}\ndescription: {name} desc\ncode: {code}\n{extra}---\n\nbody\n", encoding="utf-8"
    )


def run(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *map(str, args)], capture_output=True, text=True, encoding="utf-8"
    )


class MemoryAgentScriptsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.project, self.skill = make_skill(Path(self._tmp.name))
        self.sanctum = self.project / "_bmad" / "memory" / "acme-agent-sage"
        self.wake = self.skill / "scripts" / "wake.py"
        self.init = self.skill / "scripts" / "init-sanctum.py"

    def tearDown(self):
        self._tmp.cleanup()

    def birth(self) -> None:
        """Scaffold the sanctum and finish First Breath, as its wrap-up does."""
        run(self.init, self.project, self.skill)
        (self.sanctum / "memory" / ".born").write_text("2026-10-01\n", encoding="utf-8")

    def test_no_sanctum_routes_to_first_breath(self):
        res = run(self.wake, self.project)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("MODE: FIRST_BREATH", res.stdout)
        self.assertIn("NO SANCTUM", res.stdout)

    def test_birth_writes_the_layout_and_copies_nothing_from_the_skill(self):
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 0, res.stderr)
        for name in ("PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md"):
            self.assertTrue((self.sanctum / name).is_file(), name)
        for rel in ("memory/sessions", "raw", "capabilities"):
            self.assertTrue((self.sanctum / rel).is_dir(), rel)
        for rel in ("INDEX.md", "references", "scripts"):
            self.assertFalse((self.sanctum / rel).exists(), rel)
        bond = (self.sanctum / "BOND.md").read_text(encoding="utf-8")
        self.assertNotIn("friend", bond)
        self.assertIn("learned at First Breath", bond)
        self.assertIn("- **Name:** {awaiting First Breath}", (self.sanctum / "PERSONA.md").read_text(encoding="utf-8"))
        creed = (self.sanctum / "CREED.md").read_text(encoding="utf-8")
        self.assertIn("`{project-root}/`", creed)
        self.assertNotIn(str(self.project), creed)

    def test_birth_writes_a_shipped_name_into_persona(self):
        customize = self.skill / "customize.toml"
        customize.write_text(
            customize.read_text(encoding="utf-8").replace('name = ""', 'name = "Sage"'), encoding="utf-8"
        )
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("- **Name:** Sage\n", (self.sanctum / "PERSONA.md").read_text(encoding="utf-8"))

    def test_cut_off_birth_is_finished_by_the_next_run(self):
        self.sanctum.mkdir(parents=True)
        (self.sanctum / "PERSONA.md").write_text("# Persona\n\nName: Sage\n", encoding="utf-8")
        res = run(self.wake, self.project)
        self.assertIn("MODE: FIRST_BREATH", res.stdout)
        self.assertIn("INCOMPLETE SANCTUM", res.stdout)
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("Finished sanctum", res.stdout)
        self.assertEqual((self.sanctum / "PERSONA.md").read_text(encoding="utf-8"), "# Persona\n\nName: Sage\n")
        self.assertTrue((self.sanctum / "CREED.md").is_file())
        res = run(self.wake, self.project)
        self.assertIn("MODE: FIRST_BREATH", res.stdout)
        self.assertIn("UNFINISHED BIRTH", res.stdout)

    def test_unfinished_birth_returns_to_first_breath_with_what_is_open(self):
        run(self.init, self.project, self.skill)
        bond = self.sanctum / "BOND.md"
        bond.write_text(
            bond.read_text(encoding="utf-8").replace("{learned at First Breath}", "Brian", 1), encoding="utf-8"
        )
        capability(self.sanctum / "capabilities", "private.md", "LEARNED", "Private routine")
        (self.sanctum / "PULSE.md").write_text("Private schedule", encoding="utf-8")
        out = run(self.wake, self.project).stdout
        self.assertIn("MODE: FIRST_BREATH", out)
        self.assertIn("UNFINISHED BIRTH", out)
        for text in ("Brian", "===== BOND.md", "still open", "Private routine", "Private schedule"):
            self.assertNotIn(text, out)
        self.assertEqual(run(self.wake, self.project, "--pulse", "--resume-setup").returncode, 2)
        out = run(self.wake, self.project, "--resume-setup").stdout
        self.assertIn("Private routine", out)
        self.assertIn("Private schedule", out)
        self.assertIn("**Name:** Brian", out)
        self.assertIn("===== BOND.md =====", out)
        still_open = out.split("===== still open =====")[1].split("=====")[0]
        self.assertIn("BOND.md: - **Call them:** {learned at First Breath}", still_open)
        self.assertNotIn("**Name:** Brian", still_open)
        self.assertNotIn("===== memory map =====", out)
        (self.sanctum / "memory" / ".born").write_text("2026-10-01\n", encoding="utf-8")
        self.assertIn("MODE: WAKING", run(self.wake, self.project).stdout)

    def test_retry_repairs_missing_or_empty_ignore_and_preserves_owner_files(self):
        self.sanctum.mkdir(parents=True)
        ignore = self.sanctum / ".gitignore"
        bond = self.sanctum / "BOND.md"
        bond.write_text("Existing notes", encoding="utf-8")
        for prior in (None, "", "# Local exclusions\n*\n"):
            with self.subTest(prior=prior):
                if prior is not None:
                    ignore.write_bytes(prior.encode())
                result = run(self.init, self.project, self.skill)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(ignore.read_bytes(), (prior or "*\n").encode())
                self.assertEqual(bond.read_text(encoding="utf-8"), "Existing notes")

    def test_pulse_before_birth_does_nothing(self):
        run(self.init, self.project, self.skill)
        out = run(self.wake, self.project, "--pulse").stdout
        self.assertIn("MODE: UNBORN", out)
        self.assertNotIn("=====", out)

    def test_finished_sanctum_is_left_alone(self):
        run(self.init, self.project, self.skill)
        (self.sanctum / "BOND.md").write_text("# Bond\n\nCall them: Brian\n", encoding="utf-8")
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("nothing to scaffold", res.stdout)
        self.assertNotIn("born", res.stdout)
        self.assertIn("Call them: Brian", (self.sanctum / "BOND.md").read_text(encoding="utf-8"))

    def test_waking_prints_self_and_map_not_memory(self):
        self.birth()
        people = self.sanctum / "memory" / "people"
        people.mkdir()
        (people / "ruben.md").write_text("Partner. SECRET-PEOPLE-BODY\n", encoding="utf-8")
        sessions = self.sanctum / "memory" / "sessions"
        (sessions / "2026-10-01-first-breath.md").write_text("born\n", encoding="utf-8")
        (sessions / "2026-10-03-pricing.md").write_text("talked\n", encoding="utf-8")
        (self.sanctum / "memory" / "pending.md").write_text("Ask about the launch date.\n", encoding="utf-8")
        raw = self.sanctum / "raw"
        (raw / "2026-10-02-oss-call.md").write_text("words\n", encoding="utf-8")
        (raw / "2026-10-02-deck.pdf").write_bytes(b"%PDF-1.7\x00\xff")
        (raw / "2026-09-30-oss-notes.md").write_text("words\n", encoding="utf-8")
        (raw / "2026-09-29-memo.md").write_text("words\n", encoding="utf-8")
        topics = self.sanctum / "memory" / "topics"
        topics.mkdir()
        (topics / "oss.md").write_text(
            "---\nsource:\n  - raw/2026-09-30-oss-notes.md\n  - raw/2026-09-29-memo.md\n---\nfacts\n", encoding="utf-8"
        )
        res = run(self.wake, self.project)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = res.stdout
        self.assertIn("MODE: WAKING", out)
        for name in ("PERSONA.md", "CREED.md", "BOND.md", "HOW-I-REMEMBER.md", "CAPABILITIES.md"):
            self.assertIn(f"===== {name} =====", out)
        self.assertIn("memory/people/ (1 files)", out)
        self.assertIn("memory/sessions/ (2 files)", out)
        self.assertIn("raw/ (4 files)", out)
        self.assertLess(
            out.index("memory/sessions/2026-10-03-pricing.md"), out.index("memory/sessions/2026-10-01-first-breath.md")
        )
        self.assertIn("Never tended; session notes: 2", out)
        (self.sanctum / "memory" / ".tended").write_text("2026-10-02\n", encoding="utf-8")
        again = run(self.wake, self.project).stdout
        self.assertIn("Tended: 2026-10-02; session notes since: 1", again)
        self.assertIn("memory/sessions/ (2 files)", again)
        self.assertNotIn(".tended", again.split("memory map")[1].split("Tended:")[0])
        self.assertIn("Undistilled raw (2):", out)
        undistilled = out.split("Undistilled raw")[1].split("=====")[0]
        self.assertIn("raw/2026-10-02-oss-call.md", undistilled)
        self.assertIn("raw/2026-10-02-deck.pdf", undistilled)
        self.assertNotIn("2026-09-30-oss-notes.md", undistilled)
        self.assertNotIn("2026-09-29-memo.md", undistilled)
        self.assertIn("===== pending.md =====", out)
        self.assertIn("Ask about the launch date.", out)
        self.assertNotIn("SECRET-PEOPLE-BODY", out)

    def test_session_note_written_after_tending_on_the_same_day_counts(self):
        self.birth()
        sessions = self.sanctum / "memory" / "sessions"
        early, late = sessions / "2026-10-05-morning.md", sessions / "2026-10-05-evening.md"
        stamp = self.sanctum / "memory" / ".tended"
        for path, written in ((early, 1000), (stamp, 2000), (late, 3000)):
            path.write_text("2026-10-05\n", encoding="utf-8")
            os.utime(path, (written, written))
        self.assertIn("Tended: 2026-10-05; session notes since: 1", run(self.wake, self.project).stdout)

    def test_pulse_appends_pulse_file_when_present(self):
        self.birth()
        res = run(self.wake, self.project, "--pulse")
        self.assertEqual("MODE: DISABLED", res.stdout.strip())
        self.assertNotIn("===== PULSE.md =====", res.stdout)
        (self.sanctum / "PULSE.md").write_text(
            "---\nenabled: true\n---\n# Pulse\n\nRead {project-root}/notes.md\n", encoding="utf-8"
        )
        res = run(self.wake, self.project, "--pulse")
        self.assertIn("===== PULSE.md =====", res.stdout)

    def test_pulse_accepts_json_examples_with_or_without_spaces(self):
        self.birth()
        for example in ('{"status":"failed"}', '{"status": "failed"}', '{ "status": "failed" }'):
            (self.sanctum / "PULSE.md").write_text(f"---\nenabled: true\n---\nCheck status.json for {example}.")
            self.assertIn("MODE: PULSE", run(self.wake, self.project, "--pulse").stdout)

    def test_map_paging_is_separate_from_raw_file_paging(self):
        self.birth()
        for n in range(47):
            folder = self.sanctum / "memory" / f"subject-{n:02}"
            folder.mkdir()
            (folder / "note.md").write_text("stored")
        first = run(self.wake, self.project).stdout
        self.assertIn("More folders: --map-offset 40", first)
        self.assertNotIn("subject-46", first)
        second = run(self.wake, self.project, "--map-offset", 40).stdout
        self.assertNotIn("subject-00", second)
        self.assertIn("subject-46", second)
        self.assertNotIn("More folders:", second)
        self.assertEqual(run(self.wake, self.project, "--map-offset", -1).returncode, 2)

    def test_inactive_pulse_and_private_birth(self):
        self.birth()
        self.assertEqual((self.sanctum / ".gitignore").read_text(), "*\n")
        for content in (
            "# legacy",
            "---\nenabled: false\n---\ntend",
            "---\nenabled: true\n---\n",
            "---\nenabled: true\nquiet_start: nope\n---\ntend",
            "---\nenabled: true\nquiet_start: '00:00'\nquiet_end: '00:00'\n---\ntend",
            "---\nenabled: true\n---\n{what to do}",
            "---\nenabled: true\n---\n{task}",
            "---\nenabled: true\n---\n# Tasks\n{pulse-domain-tasks}",
            "---\nenabled: true\n---\nRead the queue.\n{pulse-quiet-hours}",
            "---\nenabled: true\n---\n{if-dominion}Read notes.{/if-dominion}",
        ):
            (self.sanctum / "PULSE.md").write_text(content)
            self.assertEqual(run(self.wake, self.project, "--pulse").stdout.strip(), "MODE: DISABLED", content)

    def test_wake_pages_raw_and_pending(self):
        self.birth()
        for n in range(25):
            (self.sanctum / "raw" / f"{n:02}.md").touch()
        (self.sanctum / "memory" / "pending.md").write_text("p" * 3000 + "last")
        out = run(self.wake, self.project).stdout
        self.assertIn("--raw-offset 20", out)
        self.assertNotIn("raw/24.md", out)
        self.assertNotIn("ppplast", out)
        self.assertIn("raw/24.md", run(self.wake, self.project, "--raw-offset", "20").stdout)

    def name_the_agent(self) -> None:
        self.birth()
        persona = self.sanctum / "PERSONA.md"
        text = persona.read_text(encoding="utf-8").replace("- **Name:** {awaiting First Breath}", "- **Name:** Bubbles")
        persona.write_text(text, encoding="utf-8")

    def test_waking_says_when_an_update_removed_the_name_from_the_description(self):
        self.name_the_agent()
        skill_md = self.skill / "SKILL.md"
        skill_md.write_text(
            "---\nname: acme-agent-sage\ndescription: 'A companion.'\n---\n# Bubbles\n", encoding="utf-8"
        )
        self.assertIn("Your name, Bubbles, is missing", run(self.wake, self.project).stdout)
        skill_md.write_text(
            "---\nname: acme-agent-sage\ndescription: 'Use when the user asks to talk to Bubbles.'\n---\n",
            encoding="utf-8",
        )
        self.assertNotIn("===== description =====", run(self.wake, self.project).stdout)

    def test_waking_leaves_an_unnamed_agent_and_a_global_install_alone(self):
        self.birth()
        (self.skill / "SKILL.md").write_text("---\ndescription: 'A companion.'\n---\n", encoding="utf-8")
        self.assertNotIn("===== description =====", run(self.wake, self.project).stdout)
        self.name_the_agent()
        installed = self.project.parent / "global" / self.skill.name
        shutil.copytree(self.skill, installed)
        self.assertNotIn("===== description =====", run(installed / "scripts" / "wake.py", self.project).stdout)

    def capabilities_section(self, out: str) -> str:
        return out.split("===== capabilities =====")[1].split("=====")[0]

    def test_capabilities_come_from_the_skill_and_the_sanctum_at_every_waking(self):
        self.birth()
        table = self.capabilities_section(run(self.wake, self.project).stdout)
        self.assertIn("| [INTAKE] | Intake | Keep and distill material | built-in | `references/intake.md` |", table)
        self.assertNotIn("first-breath", table)
        capability(self.skill / "references", "plan.md", "PLAN", "Plan")
        learned = self.sanctum / "capabilities"
        capability(learned, "brief.md", "BRIEF", "Brief", "added: 2026-10-05\n")
        (learned / "quoted.md").write_text(
            "---\nname: 'Lee''s quiz'\ndescription: >\n  folded\n  text\ncode: QUIZ\n---\n", encoding="utf-8"
        )
        capability(learned, "intake.md", "INTAKE", "Intake, my way")
        table = self.capabilities_section(run(self.wake, self.project).stdout)
        self.assertIn("| [PLAN] | Plan |", table)
        self.assertIn("| [BRIEF] | Brief | Brief desc | learned | `capabilities/brief.md` |", table)
        self.assertIn("| [QUIZ] | Lee's quiz | folded text |", table)
        self.assertIn("| [INTAKE] | Intake, my way | Intake, my way desc | learned, replaces built-in |", table)
        self.assertNotIn("references/intake.md", table)
        capability(learned, "plan.md", "PLAN", "Plan", "retired: true\n")
        self.assertNotIn("[PLAN]", self.capabilities_section(run(self.wake, self.project).stdout))
        (learned / "brief.md").write_text("---\ncode: BRIEF\nretired: yes\n---\n", encoding="utf-8")
        capability(learned, "intake.md", "INTAKE", "Intake, my way", "retired: false\n")
        table = self.capabilities_section(run(self.wake, self.project).stdout)
        self.assertNotIn("[BRIEF]", table, "a retired capability needs no name")
        self.assertIn("| [INTAKE] | Intake, my way | Intake, my way desc | learned, replaces built-in |", table)

    def test_capability_with_broken_frontmatter_is_named_and_replaces_nothing(self):
        self.birth()
        learned = self.sanctum / "capabilities"
        learned.mkdir(exist_ok=True)
        (learned / "week.md").write_text(
            "---\nname: Week\ndescription: Review the week: wins, misses\ncode: WEEK\n---\n", encoding="utf-8"
        )
        (learned / "intake.md").write_text("---\ncode: INTAKE\n---\n", encoding="utf-8")
        (learned / "open.md").write_text("---\nname: Open\ncode: OPEN\n\nnever closed\n", encoding="utf-8")
        (self.skill / "references" / "glossary.md").write_text("# Terms\n", encoding="utf-8")
        section = self.capabilities_section(run(self.wake, self.project).stdout)
        self.assertIn("capabilities/week.md: its frontmatter does not parse", section)
        self.assertIn("capabilities/open.md: its frontmatter does not parse", section)
        self.assertIn("capabilities/intake.md: its frontmatter needs both `name` and `code`", section)
        self.assertIn("| [INTAKE] | Intake | Keep and distill material | built-in |", section)
        self.assertNotIn("glossary", section)

    def dominion(self, layer: str, body: str) -> None:
        with (self.project / "_bmad" / "custom" / layer).open("a", encoding="utf-8") as f:
            f.write(body)

    def test_no_dominion_prints_no_section(self):
        self.birth()
        self.assertNotIn("===== dominion =====", run(self.wake, self.project).stdout)

    def test_waking_maps_each_area_and_flags_what_is_wrong(self):
        self.birth()
        vault = self.project / "vault"
        (vault / "people").mkdir(parents=True)
        (vault / "decisions").mkdir()
        (vault / ".obsidian").mkdir()
        (vault / "README.md").write_text("# Vault\n", encoding="utf-8")
        (vault / "people" / "ruben.md").write_text("AREA-BODY\n", encoding="utf-8")
        (vault / "decisions" / "2026-10-01-pricing.md").write_text("x\n", encoding="utf-8")
        (vault / "decisions" / "2026-10-04-hiring.md").write_text("x\n", encoding="utf-8")
        (vault / ".obsidian" / "2026-12-01-cache.md").write_text("x\n", encoding="utf-8")
        notes = self.project / "notes"
        notes.mkdir()
        (notes / "a.md").write_text("x\n", encoding="utf-8")
        self.dominion(
            "acme-agent-sage.toml",
            '[[agent.dominion]]\nid = "vault"\npath = "vault"\naccess = "write"\nabout = "The business vault"\n\n'
            '[[agent.dominion]]\nid = "notes"\npath = "notes"\naccess = "write"\n\n'
            '[[agent.dominion]]\nid = "docs"\npath = "docs"\n',
        )
        journal = Path(self._tmp.name) / "safe" / "journal"
        journal.mkdir(parents=True)
        self.dominion(
            "acme-agent-sage.user.toml",
            f'[[agent.dominion]]\nid = "journal"\npath = "{journal.as_posix()}"\naccess = "write"\nprivate = true\n\n'
            '[[agent.dominion]]\nid = "notes"\npath = "notes"\naccess = "read"\n',
        )
        res = run(self.wake, self.project)
        self.assertEqual(res.returncode, 0, res.stderr)
        out = res.stdout.split("===== dominion =====")[1]
        self.assertIn(f"vault → {vault.resolve()} (write): The business vault", out)
        self.assertIn("decisions/ (2 files)", out)
        self.assertIn("people/ (1 files)", out)
        self.assertNotIn(".obsidian", out)
        self.assertLess(out.index("decisions/2026-10-04-hiring.md"), out.index("decisions/2026-10-01-pricing.md"))
        self.assertNotIn("AREA-BODY", out)
        self.assertIn(f"notes → {notes.resolve()} (read)", out)
        self.assertIn(f"journal → {journal.resolve()} (write, private: other agents keep out)", out)
        journal_block = out.split("journal →")[1]
        self.assertIn("No README.md", journal_block)
        self.assertIn("0 files; names not shown", journal_block)
        docs_block = out.split("docs →")[1].split("journal →")[0]
        self.assertIn("(read)", docs_block)
        self.assertIn("MISSING", docs_block)
        self.assertNotIn("No README.md", out.split("vault →")[1].split("notes →")[0])

    def test_whole_workspace_area_skips_bmad_folders_and_needs_no_readme(self):
        self.birth()
        (self.sanctum / "memory" / "sessions" / "2026-10-09-chat.md").write_text("x\n", encoding="utf-8")
        (self.project / "_bmad-output").mkdir()
        self.dominion("acme-agent-sage.toml", '[[agent.dominion]]\nid = "all"\npath = "."\naccess = "write"\n')
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertIn(f"all → {self.project.resolve()} (write)", out)
        self.assertNotIn("_bmad", out)
        self.assertNotIn("2026-10-09-chat.md", out)
        self.assertNotIn("No README.md", out)

    def test_private_area_shows_a_count_not_names(self):
        self.birth()
        diary = self.project / "diary" / "entries"
        diary.mkdir(parents=True)
        (diary / "2026-11-10-argued-with-sister.md").write_text("x\n", encoding="utf-8")
        (diary.parent / "README.md").write_text("# Diary\n", encoding="utf-8")
        self.dominion(
            "acme-agent-sage.user.toml",
            '[[agent.dominion]]\nid = "diary"\npath = "diary"\naccess = "write"\nprivate = true\n',
        )
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertIn("2 files; names not shown", out)
        self.assertNotIn("sister", out)
        self.assertNotIn("entries", out)

    def test_private_area_inside_a_wider_area_is_left_out_of_its_map(self):
        self.birth()
        for folder, file in (("diary", "2026-11-10-argued-with-sister.md"), ("notes", "2026-11-09-plan.md")):
            (self.project / folder).mkdir()
            (self.project / folder / file).write_text("x\n", encoding="utf-8")
        self.dominion(
            "acme-agent-sage.user.toml",
            '[[agent.dominion]]\nid = "all"\npath = "."\n\n'
            '[[agent.dominion]]\nid = "diary"\npath = "diary/"\nprivate = true\n',
        )
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertIn("notes/2026-11-09-plan.md", out)
        self.assertIn("1 files; names not shown", out)
        self.assertNotIn("sister", out)
        self.assertNotIn("diary/ (", out)

    def test_dominion_written_as_one_table_is_named(self):
        self.birth()
        self.dominion("acme-agent-sage.toml", '[agent.dominion]\nid = "notes"\npath = "notes"\n')
        out = run(self.wake, self.project).stdout
        self.assertIn("Dominion not read: agent.dominion is not a list", out.split("===== dominion =====")[1])

    def test_retired_area_is_dropped_and_malformed_entries_are_named(self):
        self.birth()
        for folder in ("log", "notes"):
            (self.project / folder).mkdir()
        self.dominion(
            "acme-agent-sage.toml",
            '[[agent.dominion]]\nid = "log"\npath = "log"\naccess = "write"\n\n'
            '[[agent.dominion]]\nid = "notes"\npath = "notes"\naccess = "rw"\n\n'
            '[[agent.dominion]]\nid = "gone"\npath = "gone"\n',
        )
        self.dominion(
            "acme-agent-sage.user.toml",
            '[[agent.dominion]]\nid = "gone"\npath = "gone"\nretired = true\n\n'
            '[[agent.dominion]]\nid = "log"\nabout = "only the about"\n',
        )
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertNotIn("gone", out)
        self.assertIn("log: no path, skipped", out)
        self.assertNotIn("log →", out)
        self.assertIn("notes: access 'rw' is neither write nor read; treated as read", out)
        self.assertIn(f"notes → {(self.project / 'notes').resolve()} (read)", out)

    def test_project_root_token_in_an_area_path_resolves(self):
        self.birth()
        (self.project / "journal").mkdir()
        (self.project / "journal" / "README.md").write_text("# Journal\n", encoding="utf-8")
        self.dominion(
            "acme-agent-sage.toml",
            '[[agent.dominion]]\nid = "journal"\npath = "{project-root}/journal"\naccess = "write"\n',
        )
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertIn(f"journal → {(self.project / 'journal').resolve()} (write)", out)
        self.assertNotIn("MISSING", out)

    @unittest.skipIf(sys.platform == "win32", "Windows ignores the read-only bit on a folder")
    def test_unwritable_sanctum_fails_with_one_line(self):
        memory = self.project / "_bmad" / "memory"
        memory.mkdir()
        memory.chmod(0o500)
        try:
            res = run(self.init, self.project, self.skill)
        finally:
            memory.chmod(0o700)
        self.assertEqual(res.returncode, 1)
        self.assertIn("Cannot write the sanctum", res.stderr)
        self.assertNotIn("Traceback", res.stderr)

    def test_unparseable_customize_fails_before_persona_is_written(self):
        (self.skill / "customize.toml").write_text('[agent]\nname = "Sage\n', encoding="utf-8")
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 1)
        self.assertIn("Cannot read", res.stderr)
        self.assertNotIn("Traceback", res.stderr)
        self.assertFalse((self.sanctum / "PERSONA.md").exists())

    def test_wrong_skill_path_fails_instead_of_claiming_success(self):
        res = run(self.init, self.project, self.project)
        self.assertEqual(res.returncode, 1)
        self.assertIn("No template for PERSONA.md", res.stderr)
        self.assertNotIn("complete", res.stdout)

    def test_unknown_flag_is_refused(self):
        res = run(self.wake, self.project, "--bogus")
        self.assertEqual(res.returncode, 2)
        self.assertIn("unrecognized arguments", res.stderr)

    def test_entry_without_id_is_named(self):
        self.birth()
        (self.project / "notes").mkdir()
        self.dominion("acme-agent-sage.toml", '[[agent.dominion]]\npath = "notes"\n')
        out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertIn("notes: no id", out)
        self.assertIn("notes → ", out)

    def test_first_breath_lists_capabilities_without_scanning_areas(self):
        with (self.skill / "customize.toml").open("r+", encoding="utf-8") as f:
            text = f.read().replace(
                "dominion = []", '[[agent.dominion]]\nid = "log"\npath = "training-log"\naccess = "write"'
            )
            f.seek(0)
            f.write(text)
            f.truncate()
        out = run(self.wake, self.project).stdout
        self.assertIn("MODE: FIRST_BREATH", out)
        self.assertIn("[INTAKE]", out)
        self.assertNotIn("log → ", out)
        self.assertNotIn("MISSING", out)

    def test_dominion_without_the_resolver_says_why(self):
        self.birth()
        (self.project / "_bmad" / "scripts" / "resolve_customization.py").unlink()
        out = run(self.wake, self.project).stdout
        self.assertIn("MODE: WAKING", out)
        self.assertIn("Dominion not read:", out)

    def test_nonexistent_paths_are_rejected_and_multiline_description_name_matches(self):
        res = run(self.wake, self.project / "does-not-exist")
        self.assertEqual(res.returncode, 2)
        res = run(self.init, self.project / "does-not-exist", self.skill)
        self.assertEqual(res.returncode, 2)
        res = run(self.init, self.project, self.skill / "does-not-exist")
        self.assertEqual(res.returncode, 2)

        self.birth()
        (self.sanctum / "PERSONA.md").write_text("- **Name:** Sage\n", encoding="utf-8")
        (self.skill / "SKILL.md").write_text(
            "---\nname: acme-agent-sage\ndescription: >-\n  Personal guide.\n  Use when the user asks for Sage.\n---\n\n# Sage\n",
            encoding="utf-8",
        )
        out = run(self.wake, self.project).stdout
        self.assertNotIn("===== description =====", out)

    def test_bom_broken_capability_and_broken_skill_md_frontmatter_are_reported(self):
        self.birth()
        (self.sanctum / "PERSONA.md").write_text("- **Name:** Sage\n", encoding="utf-8")
        learned = self.sanctum / "capabilities"
        (learned / "bom-bad.md").write_text("\ufeff---\nname: [unclosed\n---\nbody\n", encoding="utf-8")
        (self.skill / "SKILL.md").write_text("---\nname: [broken\n---\nbody\n", encoding="utf-8")
        (self.sanctum / "raw" / "2026-10-05-flow.md").write_text("raw\n", encoding="utf-8")
        topics = self.sanctum / "memory" / "topics"
        topics.mkdir(exist_ok=True)
        (topics / "flow.md").write_text("---\nsource: [raw/2026-10-05-flow.md]\n---\nfacts\n", encoding="utf-8")
        (topics / "body-only.md").write_text("# Note\n\nsource: raw/2026-10-06-unlisted.md\n", encoding="utf-8")
        (self.sanctum / "raw" / "2026-10-06-unlisted.md").write_text("raw\n", encoding="utf-8")
        out = run(self.wake, self.project).stdout
        self.assertIn("capabilities/bom-bad.md: its frontmatter does not parse", self.capabilities_section(out))
        self.assertIn("Frontmatter in", out)
        self.assertNotIn("is missing from the description", out)
        undistilled = out.split("Undistilled raw")[1].split("=====")[0]
        self.assertNotIn("2026-10-05-flow.md", undistilled)
        self.assertIn("2026-10-06-unlisted.md", undistilled)

    def test_bom_tended_pulse_open_questions_private_child_and_non_sanctum_templates(self):
        # Unrelated *-template.md in assets/ must NOT be scaffolded into the sanctum root.
        (self.skill / "assets" / "report-template.md").write_text("# Report\n", encoding="utf-8")
        (self.skill / "assets" / "PULSE-template.md").write_text("# Pulse\n- {pick a schedule}\n", encoding="utf-8")
        res = run(self.init, self.project, self.skill)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertFalse((self.sanctum / "REPORT.md").exists())
        self.assertTrue((self.sanctum / "PULSE.md").is_file())

        # Unfinished birth lists placeholders inside PULSE.md too.
        unfinished = run(self.wake, self.project, "--resume-setup").stdout
        still_open = unfinished.split("===== still open =====")[1].split("=====")[0]
        self.assertIn("PULSE.md: - {pick a schedule}", still_open)

        # Finish birth and verify BOM in memory/.tended does not freeze tending_line().
        (self.sanctum / "memory" / ".born").write_text("2026-10-01\n", encoding="utf-8")
        (self.sanctum / "memory" / ".tended").write_text("\ufeff2026-10-02\n", encoding="utf-8")
        (self.sanctum / "memory" / "sessions" / "2026-10-05-after.md").write_text("hi\n", encoding="utf-8")
        out = run(self.wake, self.project).stdout
        self.assertIn("Tended: 2026-10-02; session notes since: 1", out)

        # Child dominion under a private parent must not leak private filenames.
        secret_sub = self.project / "diary" / "entries"
        secret_sub.mkdir(parents=True)
        (secret_sub / "2026-10-06-very-private.md").write_text("secret\n", encoding="utf-8")
        self.dominion(
            "acme-agent-sage.user.toml",
            '[[agent.dominion]]\nid = "diary"\npath = "diary"\nprivate = true\n\n'
            '[[agent.dominion]]\nid = "entries"\npath = "diary/entries"\n',
        )
        dom_out = run(self.wake, self.project).stdout.split("===== dominion =====")[1]
        self.assertNotIn("very-private", dom_out)

        # Word-boundary name check: "Al" must not silently match "Always".
        (self.sanctum / "PERSONA.md").write_text("- **Name:** Al\n", encoding="utf-8")
        (self.skill / "SKILL.md").write_text(
            "---\nname: acme-agent-sage\ndescription: 'Always helpful. Use when asked.'\n---\n", encoding="utf-8"
        )
        self.assertIn("Your name, Al, is missing", run(self.wake, self.project).stdout)

    def test_wrong_skill_path_creates_no_sanctum_directory(self):
        res = run(self.init, self.project, self.project)
        self.assertEqual(res.returncode, 1)
        self.assertFalse(self.sanctum.exists())

    def test_duplicate_capability_prints_separate_warning_and_unreadable_identity_fails(self):
        self.birth()
        learned = self.sanctum / "capabilities"
        capability(learned, "a-dup.md", "DUP", "First")
        capability(learned, "b-dup.md", "DUP", "Second")
        out = run(self.wake, self.project).stdout
        cap_section = self.capabilities_section(out)
        self.assertIn("| [DUP] | Second |", cap_section)
        self.assertIn("Duplicate capability codes", cap_section)
        self.assertNotIn("Not listed, and replacing or retiring nothing:", cap_section)

        if sys.platform != "win32" and os.geteuid() != 0:
            creed = self.sanctum / "CREED.md"
            creed.chmod(0o000)
            try:
                res = run(self.wake, self.project)
            finally:
                creed.chmod(0o600)
            self.assertEqual(res.returncode, 1)
            self.assertNotIn("MODE: WAKING", res.stdout)
            self.assertIn("Cannot read required identity file", res.stderr)


if __name__ == "__main__":
    unittest.main()
