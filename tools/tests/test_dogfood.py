from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

import pytest

TOOLS_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = TOOLS_DIR.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

import dogfood  # noqa: E402


def _make_skill(base: Path, *parts: str) -> Path:
    skill_dir = base.joinpath(*parts)
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text("---\nname: test\n---\n", encoding="utf-8", newline="\n")
    return skill_dir


def test_default_discovers_core_method_and_toolsmith_excluding_nested_assets() -> None:
    skills = dogfood.discover_module_skills(REPO_ROOT, dogfood.DEFAULT_MODULES)
    assert "bmad" in skills
    assert "bmod-core-tools" in skills
    assert "bmad-brainstorming" in skills
    assert "bmod-method" in skills
    assert "bmad-agent-dev" in skills
    assert "bmad-agent-po" in skills
    assert "bmod-toolsmith" in skills
    assert "bmad-toolsmith" in skills
    assert "bmad-eval" in skills
    # Other modules and nested template assets must not leak into default core+method+toolsmith.
    assert "bmad-creative-agent-director" not in skills
    assert "bmad-founder-agent-advisor" not in skills
    assert "sample-skill" not in skills


def test_toolsmith_discovery_ignores_nested_sample_skill() -> None:
    skills = dogfood.discover_module_skills(REPO_ROOT, ["toolsmith"])
    assert set(skills) == {"bmad-eval", "bmad-optimize", "bmad-toolsmith", "bmod-toolsmith"}
    assert "sample-skill" not in skills


def test_module_aliases_and_unknown_module(tmp_path: Path) -> None:
    _make_skill(tmp_path, "skills", "core-tools", "bmad")
    _make_skill(tmp_path, "skills", "method", "bmod-method")
    _make_skill(tmp_path, "skills", "creative", "bmad-creative-agent-director")

    skills = dogfood.discover_module_skills(tmp_path, ["core", "bmm", "creative"])
    assert skills == ["bmad", "bmod-method", "bmad-creative-agent-director"]

    with pytest.raises(SystemExit) as exc:
        dogfood.discover_module_skills(tmp_path, ["nonexistent"])
    assert exc.value.code == 1


def test_resolve_primary_skills_minimal_with_modules_and_conflicts(tmp_path: Path) -> None:
    _make_skill(tmp_path, "skills", "core-tools", "bmad")
    _make_skill(tmp_path, "skills", "core-tools", "bmad-review")
    _make_skill(tmp_path, "skills", "method", "bmod-method")
    _make_skill(tmp_path, "skills", "method", "bmad-agent-dev")
    _make_skill(tmp_path, "skills", "toolsmith", "bmad-toolsmith")
    _make_skill(tmp_path, "skills", "creative", "bmad-creative-agent-director")

    class Args:
        minimal = False
        skills = None
        modules = None
        with_modules = None

    # Default: full core-tools + method + toolsmith
    assert dogfood.resolve_primary_skills(Args(), {}, tmp_path) == [
        "bmad",
        "bmad-review",
        "bmad-agent-dev",
        "bmod-method",
        "bmad-toolsmith",
    ]

    # --minimal: exact MINIMAL_SKILLS
    a_min = Args()
    a_min.minimal = True
    assert dogfood.resolve_primary_skills(a_min, {}, tmp_path) == list(dogfood.MINIMAL_SKILLS)

    # --with creative: adds creative on top of default core-tools + method + toolsmith
    a_with = Args()
    a_with.with_modules = ["creative"]
    assert dogfood.resolve_primary_skills(a_with, {}, tmp_path) == [
        "bmad",
        "bmad-review",
        "bmad-agent-dev",
        "bmod-method",
        "bmad-toolsmith",
        "bmad-creative-agent-director",
    ]

    # dogfood.toml minimal = true honored when CLI doesn't override
    assert dogfood.resolve_primary_skills(Args(), {"minimal": True}, tmp_path) == list(dogfood.MINIMAL_SKILLS)

    # CLI --with overrides dogfood.toml minimal = true
    assert "bmad-creative-agent-director" in dogfood.resolve_primary_skills(a_with, {"minimal": True}, tmp_path)

    # --minimal combined with --with fails
    a_bad = Args()
    a_bad.minimal = True
    a_bad.with_modules = ["creative"]
    with pytest.raises(SystemExit) as exc:
        dogfood.resolve_primary_skills(a_bad, {}, tmp_path)
    assert exc.value.code == 1

    # Conflicting keys in dogfood.toml also fail loudly rather than dropping settings.
    for bad_settings in (
        {"minimal": True, "with_modules": ["creative"]},
        {"skills": ["bmad"], "modules": ["core"]},
    ):
        with pytest.raises(SystemExit) as exc:
            dogfood.resolve_primary_skills(Args(), bad_settings, tmp_path)
        assert exc.value.code == 1


def test_parse_extra_spec_handles_skills_urls_ssh_ports_and_windows_drives() -> None:
    assert dogfood.parse_extra_spec("../bmad-cis") == ("../bmad-cis", None)
    assert dogfood.parse_extra_spec("../bmad-cis:bmod-cis,bmad-cis-storytelling") == (
        "../bmad-cis",
        ["bmod-cis", "bmad-cis-storytelling"],
    )
    assert dogfood.parse_extra_spec("https://github.com/bmad-code-org/bmad-plugins") == (
        "https://github.com/bmad-code-org/bmad-plugins",
        None,
    )
    assert dogfood.parse_extra_spec("https://github.com/bmad-code-org/bmad-plugins:foo,bar") == (
        "https://github.com/bmad-code-org/bmad-plugins",
        ["foo", "bar"],
    )
    assert dogfood.parse_extra_spec("git@github.com:bmad-code-org/bmad-plugins.git") == (
        "git@github.com:bmad-code-org/bmad-plugins.git",
        None,
    )
    assert dogfood.parse_extra_spec("git@github.com:bmad-code-org/bmad-plugins.git:foo,bar") == (
        "git@github.com:bmad-code-org/bmad-plugins.git",
        ["foo", "bar"],
    )
    assert dogfood.parse_extra_spec("https://git.example.com:8443/org/repo") == (
        "https://git.example.com:8443/org/repo",
        None,
    )
    assert dogfood.parse_extra_spec("https://git.example.com:8443/org/repo:foo") == (
        "https://git.example.com:8443/org/repo",
        ["foo"],
    )
    assert dogfood.parse_extra_spec(r"C:\repos\bmad-cis") == (r"C:\repos\bmad-cis", None)
    assert dogfood.parse_extra_spec(r"C:\repos\bmad-cis:bmod-cis") == (r"C:\repos\bmad-cis", ["bmod-cis"])


def test_resolve_extras_supports_local_flat_repo_main_fallback_and_remote(tmp_path: Path) -> None:
    oss = tmp_path / "oss"
    main_repo = oss / "bmad-bmm"
    main_repo.mkdir(parents=True)
    cis_repo = oss / "bmad-cis"
    _make_skill(cis_repo, "skills", "bmod-cis")
    _make_skill(cis_repo, "skills", "bmad-cis-storytelling")

    # Worktree sits outside oss/ (like Orca's ~/orca/workspaces/bmad-bmm/wt), so ../bmad-cis resolves via main_repo.
    worktree = tmp_path / "orca" / "workspaces" / "bmad-bmm" / "wt"
    worktree.mkdir(parents=True)

    settings = {"extras": [{"source": "../bmad-cis"}]}
    extras = dogfood.resolve_extras(
        ["bmad-code-org/bmad-plugins:foo", "bmad-code-org/other-pack"],
        settings,
        worktree,
        main_repo,
    )
    assert extras == [
        (str(cis_repo.resolve()), ["bmad-cis-storytelling", "bmod-cis"]),
        ("bmad-code-org/bmad-plugins", ["foo"]),
        ("bmad-code-org/other-pack", ["*"]),
    ]


def test_setup_bmad_filters_and_merges_pending_module_answers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_script = tmp_path / ".agents" / "skills" / "bmad" / "scripts" / "setup.py"
    setup_script.parent.mkdir(parents=True)
    setup_script.write_text("# stub\n", encoding="utf-8", newline="\n")

    calls: list[list[str]] = []
    captured_answers: dict = {}

    def fake_run(cmd: list[str], cwd: Path) -> str:
        calls.append(cmd)
        if "--list-config-questions" in cmd:
            return json.dumps(
                [
                    {"module": "method", "key": "repo_topology", "default": "monorepo", "scope": "team"},
                    {"module": "core-tools", "key": "design_system", "default": "", "scope": "team"},
                    {
                        "module": "creative",
                        "key": "record_folder",
                        "default": "{project-root}/creative",
                        "scope": "team",
                    },
                ]
            )
        if "--module-answers" in cmd:
            ans_path = Path(cmd[cmd.index("--module-answers") + 1])
            captured_answers.update(tomllib.loads(ans_path.read_text(encoding="utf-8-sig")))
        return json.dumps({"status": "ok", "problems": [], "unmet_requirements": []})

    monkeypatch.setattr(dogfood, "run", fake_run)

    dogfood.setup_bmad(tmp_path, {"answers": {"creative": {"record_folder": "{project-root}/my-creative"}}})

    assert len(calls) == 2
    assert captured_answers == {
        "modules": {
            "core-tools": {"design_system": ""},
            "creative": {"record_folder": "{project-root}/my-creative"},
            "method": {"repo_topology": "monorepo"},
        }
    }
    # Temp answers file is cleaned up after setup completes.
    ans_path = Path(calls[1][calls[1].index("--module-answers") + 1])
    assert not ans_path.exists()


def test_nested_and_emoji_module_answers_round_trip() -> None:
    settings = {
        "answers": {
            "creative": {
                "record_folder": "{project-root}/🎨-creative",
                "nested": {"answer": "chosen"},
            }
        }
    }
    known = dogfood.load_known_answers(settings)
    assert known[("creative", "record_folder")] == "{project-root}/🎨-creative"
    assert known[("creative", "nested.answer")] == "chosen"

    rendered = dogfood.format_module_answers_toml(
        {
            ("creative", "record_folder"): "{project-root}/🎨-creative",
            ("creative", "nested.answer"): "chosen",
        }
    )
    parsed = tomllib.loads(rendered)
    assert parsed == {
        "modules": {
            "creative": {
                "record_folder": "{project-root}/🎨-creative",
                "nested": {"answer": "chosen"},
            }
        }
    }


def test_main_resolves_relative_source_against_project_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    checkout = tmp_path / "checkout"
    _make_skill(checkout, "skills", "core-tools", "bmad")
    _make_skill(checkout, "skills", "method", "bmod-method")
    _make_skill(checkout, "skills", "toolsmith", "bmad-toolsmith")
    other_cwd = tmp_path / "other"
    other_cwd.mkdir()

    installed: list[tuple[Path, str, list[str]]] = []
    monkeypatch.chdir(other_cwd)
    monkeypatch.setattr(dogfood, "main_checkout", lambda root: None)
    monkeypatch.setattr(dogfood, "install_skills", lambda root, src, sk, ag: installed.append((root, src, sk)))
    monkeypatch.setattr(dogfood, "setup_bmad", lambda root, settings: None)
    monkeypatch.setattr(dogfood, "point_tickets", lambda root, main: None)

    assert dogfood.main(["--project-root", str(checkout), "--source", "."]) == 0
    assert installed == [(checkout.resolve(), str(checkout.resolve()), ["bmad", "bmod-method", "bmad-toolsmith"])]


def test_setup_bmad_omits_module_answers_when_none_pending(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    setup_script = tmp_path / ".agents" / "skills" / "bmad" / "scripts" / "setup.py"
    setup_script.parent.mkdir(parents=True)
    setup_script.write_text("# stub\n", encoding="utf-8", newline="\n")

    calls: list[list[str]] = []

    def fake_run(cmd: list[str], cwd: Path) -> str:
        calls.append(cmd)
        if "--list-config-questions" in cmd:
            return json.dumps([])
        return json.dumps({"status": "ok", "problems": [], "unmet_requirements": []})

    monkeypatch.setattr(dogfood, "run", fake_run)
    dogfood.setup_bmad(tmp_path, {})

    assert len(calls) == 2
    assert "--module-answers" not in calls[1]
