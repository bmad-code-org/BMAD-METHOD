import json
import subprocess
import sys
import tempfile
import tomllib
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[3] / "skills/core-tools/bmad"
SCRIPTS_DIR = SKILL_DIR / "scripts"
CATALOG_PATH = SKILL_DIR / "assets/model-catalog.toml"
SCRIPT = SCRIPTS_DIR / "detect_env.py"

sys.path.insert(0, str(SCRIPTS_DIR))

import detect_env  # noqa: E402
from config_utils import (  # noqa: E402
    ConfigError,
    central_config_layers,
    load_central_config,
    resolve_capabilities,
    resolve_models,
)


class DetectEnvTests(unittest.TestCase):
    def test_bundled_model_catalog_parses_cleanly(self):
        entries = detect_env.load_model_catalog(CATALOG_PATH)
        self.assertGreater(len(entries), 5)
        for entry in entries:
            self.assertIn(entry["tier"], ("quick", "standard", "deep", "router"))
            self.assertTrue(entry["id"])
            self.assertTrue(entry["name"])

    def test_strict_no_blind_guessing_for_codenames_and_custom_models(self):
        detected = [
            # Unknown codenames, future unlisted names, and private/local models must NEVER be guessed
            "Gemini 5 Krypton",
            "Project Obsidian 9",
            "acme-mini-pro-ultra-9",
            "local/my-fast-model",
            "local/gpt-mini-experiment",
            "my-rejev-model",
            # System-1 / decisioning (router) models
            "gemini-decision-1",
            "jev",
            "typesafe/jev-1",
            # Current verified public families across Western & Asian providers
            "claude-haiku-5",
            "anthropic/claude-opus-5-5",
            "claude-fable-5-2",
            "gpt-6-luna",
            "gpt-6.1-sol",
            "gpt-6.2-astra",
            "gemini-4-hydrogen",
            "gemini-4-neon",
            "gemini-4-carbon",
            "grok-4.20-0309-non-reasoning",
            "grok-4.7",
            "grok-4.20-reasoning",
            "deepseek-v4.1-flash",
            "deepseek-v4-pro",
            "qwen3.7-flash",
            "qwen3-coder",
            "qwen3.8-max-0902",
            "kimi-k3.1-pro-highspeed",
            "kimi-k3.1-pro",
            "glm-5.3-flash",
            "glm-5.3",
            "MiniMax-M3.1-Flash",
            "MiniMax-M3",
            {"id": "internal-router-v1", "label": "Internal Router", "tier": "router"},
        ]

        report = detect_env.classify_models(
            detected,
            harness="antigravity",
            catalog_path=CATALOG_PATH,
        )

        by_id = {entry["id"]: entry for entry in report["classified"]}
        for unknown in (
            "Gemini 5 Krypton",
            "Project Obsidian 9",
            "acme-mini-pro-ultra-9",
            "local/my-fast-model",
            "local/gpt-mini-experiment",
            "my-rejev-model",
        ):
            self.assertEqual(by_id[unknown]["source"], "unclassified", msg=f"must never guess {unknown}")
            self.assertIsNone(by_id[unknown]["suggested_tier"], msg=f"must have null tier for {unknown}")

        expected_tiers = {
            "gemini-decision-1": ("router", "Gemini Decision"),
            "jev": ("router", "Jev"),
            "typesafe/jev-1": ("router", "Jev"),
            "claude-haiku-5": ("quick", "Claude Haiku"),
            "anthropic/claude-opus-5-5": ("standard", "Claude Opus"),
            "claude-fable-5-2": ("deep", "Claude Fable"),
            "gpt-6-luna": ("quick", "GPT Luna"),
            "gpt-6.1-sol": ("standard", "GPT Sol"),
            "gpt-6.2-astra": ("deep", "GPT Astra"),
            "gemini-4-hydrogen": ("quick", "Gemini Hydrogen"),
            "gemini-4-neon": ("standard", "Gemini Neon"),
            "gemini-4-carbon": ("deep", "Gemini Carbon"),
            "grok-4.20-0309-non-reasoning": ("quick", "Grok Non-Reasoning"),
            "grok-4.7": ("standard", "Grok"),
            "grok-4.20-reasoning": ("deep", "Grok Reasoning"),
            "deepseek-v4.1-flash": ("quick", "DeepSeek Flash"),
            "deepseek-v4-pro": ("deep", "DeepSeek Pro"),
            "qwen3.7-flash": ("quick", "Qwen Flash"),
            "qwen3-coder": ("standard", "Qwen Coder"),
            "qwen3.8-max-0902": ("deep", "Qwen Max"),
            "kimi-k3.1-pro-highspeed": ("quick", "Kimi Pro Highspeed"),
            "kimi-k3.1-pro": ("deep", "Kimi Pro"),
            "glm-5.3-flash": ("quick", "GLM Flash"),
            "glm-5.3": ("standard", "GLM"),
            "MiniMax-M3.1-Flash": ("quick", "MiniMax Flash"),
            "MiniMax-M3": ("standard", "MiniMax"),
        }
        for model_id, (tier, name) in expected_tiers.items():
            self.assertEqual(by_id[model_id]["source"], "catalog", msg=model_id)
            self.assertEqual(by_id[model_id]["suggested_tier"], tier, msg=model_id)
            self.assertEqual(by_id[model_id]["catalog_name"], name, msg=model_id)

        # Layer 1 harness structured metadata wins over everything
        self.assertEqual(by_id["internal-router-v1"]["source"], "harness-metadata")
        self.assertEqual(by_id["internal-router-v1"]["suggested_tier"], "router")
        self.assertTrue(report["has_unclassified"])

        # Recommended starting tiers include only verified metadata/catalog matches,
        # and never include unclassified models
        rec = report["recommended_tiers"]
        self.assertIn("claude-haiku-5", rec["quick"])
        self.assertIn("gemini-4-neon", rec["standard"])
        self.assertIn("anthropic/claude-opus-5-5", rec["standard"])
        self.assertIn("claude-fable-5-2", rec["deep"])
        self.assertIn("gemini-4-carbon", rec["deep"])
        self.assertIn("gemini-decision-1", rec["router"])
        self.assertIn("jev", rec["router"])
        for tier_list in rec.values():
            self.assertNotIn("Gemini 5 Krypton", tier_list)
            self.assertNotIn("Project Obsidian 9", tier_list)
            self.assertNotIn("acme-mini-pro-ultra-9", tier_list)

    def test_seen_models_delta_detection(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")
            first = detect_env.classify_models(
                ["Gemini 4 Argon", "Gemini 4 Neon"],
                harness="antigravity",
                catalog_path=CATALOG_PATH,
                project_root=root,
            )
            self.assertEqual(first["new_models"], ["Gemini 4 Argon", "Gemini 4 Neon"])

            code, _ = detect_env.write_profile(
                {
                    "models": {
                        "quick": "Gemini 4 Argon",
                        "deep": ["Gemini 4 Neon", "opus 5.5"],
                        "antigravity": {"seen_models": ["Gemini 4 Argon", "Gemini 4 Neon"]},
                    }
                },
                scope="project",
                project_root=root,
            )
            self.assertEqual(code, 0)

            second = detect_env.classify_models(
                ["Gemini 4 Argon", "Gemini 4 Neon"],
                harness="antigravity",
                catalog_path=CATALOG_PATH,
                project_root=root,
            )
            self.assertEqual(second["new_models"], [])
            self.assertTrue(second["harness_configured"])

            third = detect_env.classify_models(
                ["Gemini 4 Argon", "Gemini 4 Neon", "Gemini 4 Carbon"],
                harness="antigravity",
                catalog_path=CATALOG_PATH,
                project_root=root,
            )
            self.assertEqual(third["new_models"], ["Gemini 4 Carbon"])

    def test_scan_environment_detects_clis_tool_skills_and_harness_hint(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            skills_root = Path(temp_dir) / ".gemini" / "skills"
            (skills_root / "orca-cli").mkdir(parents=True)
            (skills_root / "hyperframes").mkdir(parents=True)
            (root / "_bmad").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            fake_bins = {"git", "gh", "uv", "orca", "ffmpeg", "claude"}
            report = detect_env.scan_environment(
                project_root=root,
                roots=(skills_root,),
                env={},
                which_fn=lambda name: f"/usr/bin/{name}" if name in fake_bins else None,
            )

            self.assertEqual(report["harness_hint"], "antigravity")
            self.assertEqual(report["catalog_suggestions"]["provider"], "google")
            self.assertEqual(
                report["catalog_suggestions"]["tiers"],
                {
                    "quick": ["Gemini Hydrogen"],
                    "standard": ["Gemini Neon"],
                    "deep": ["Gemini Carbon"],
                    "router": ["Gemini Decision"],
                },
            )
            self.assertEqual(report["catalog_suggestions"]["router_options"], ["Gemini Decision", "Jev"])
            self.assertEqual(report["clis"]["by_group"]["vcs"], ["git", "gh"])
            self.assertTrue(report["clis"]["available"]["ffmpeg"])
            self.assertNotIn("glab", report["clis"]["available"])
            found_skills = {item["skill"] for item in report["installed_tool_skills"]}
            self.assertEqual(found_skills, {"orca-cli", "hyperframes"})
            self.assertFalse(report["existing"]["models_configured"])
            self.assertEqual(
                set(report["target_paths"]),
                {"project_team_config", "project_user_config"},
            )

    def test_write_keeps_the_files_comments_line_endings_and_byte_order_mark(self):
        team = (
            "# Team overrides: ask in #platform before changing these.\n"
            "[core]\n"
            'output_folder = "{project-root}/out"  # where artifacts land\n'
            "\n"
            "# The wiki the research skills read.\n"
            "[core.knowledge_sources.wiki]\n"
            'kind = "url"\n'
            'target = "https://wiki.example/old#top"  # the team handbook\n'
            'scope = ["research"]\n'
        )
        payload = {
            "knowledge_sources": {
                "wiki": {"kind": "url", "target": "https://wiki.example/handbook", "scope": ["research"]},
                "specs": {"kind": "path", "target": "docs/specs", "scope": ["planning"]},
            }
        }
        for newline, mark in ((b"\n", b""), (b"\r\n", b""), (b"\n", b"\xef\xbb\xbf")):
            with self.subTest(newline=newline, mark=mark), tempfile.TemporaryDirectory() as temp_dir:
                root = Path(temp_dir)
                (root / "_bmad" / "custom").mkdir(parents=True)
                (root / "_bmad" / "config.toml").write_text("[core]\n", encoding="utf-8")
                target = root / "_bmad" / "custom" / "config.toml"
                target.write_bytes(mark + team.encode().replace(b"\n", newline))

                code, _result = detect_env.write_profile(payload, scope="team", project_root=root)

                self.assertEqual(code, 0)
                data = target.read_bytes()
                self.assertTrue(data.startswith(mark + b"# Team overrides"), msg=data)
                self.assertEqual(data.count(b"\r\n"), data.count(b"\n") if newline == b"\r\n" else 0, msg=data)
                text = data.decode("utf-8-sig").replace("\r\n", "\n")
                self.assertIn('output_folder = "{project-root}/out"  # where artifacts land\n', text)
                self.assertIn("# The wiki the research skills read.\n[core.knowledge_sources.wiki]\n", text)
                self.assertIn('target = "https://wiki.example/handbook"  # the team handbook\n', text)
                parsed = tomllib.loads(text)["core"]["knowledge_sources"]
                self.assertEqual(parsed["specs"], {"kind": "path", "target": "docs/specs", "scope": ["planning"]})

    def test_write_renders_the_file_whole_when_a_changed_value_spans_lines(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text("[core]\n", encoding="utf-8")
            target = root / "_bmad" / "custom" / "config.toml"
            target.write_text(
                '[core.knowledge_sources.wiki]\nkind = "url"\ntarget = "https://wiki.example/old"\nscope = [\n  "research",\n]\n',
                encoding="utf-8",
            )
            payload = {
                "knowledge_sources": {"wiki": {"kind": "url", "target": "https://x.example", "scope": ["planning"]}}
            }

            detect_env.write_profile(payload, scope="team", project_root=root)

            wiki = tomllib.loads(target.read_text(encoding="utf-8"))["core"]["knowledge_sources"]["wiki"]
            self.assertEqual(wiki, {"kind": "url", "target": "https://x.example", "scope": ["planning"]})

    def test_write_preserves_unrelated_keys_and_round_trips_through_resolver(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")
            user_cfg = custom / "config.user.toml"
            user_cfg.write_text(
                '[modules.creative]\nvoice_guide = "~/voice.md"\nupdated = 2026-11-28\n',
                encoding="utf-8",
            )

            payload = {
                "models": {
                    "quick": "hydrogen high | local-fast",
                    "standard": [],
                    "deep": [
                        "neon orchestrator high",
                        {"model": "gpt-6.2-astra", "tool": "cli:codex"},
                    ],
                    "router": [
                        {"model": "gemini-decision-1", "tool": "mcp:gemini-decisions"},
                        {"model": "jev", "tool": "cli:jev"},
                    ],
                    "antigravity": {"seen_models": ["Gemini 4 Neon", "Gemini 4 Hydrogen"]},
                },
                "capabilities": {
                    "subagents": True,
                    "inline_visuals": False,
                    "computer_use": {"enabled": False, "tool": ""},
                    "browser_interaction": {"enabled": False, "provider": ""},
                    "antigravity": {
                        "inline_visuals": True,
                        "computer_use": {"enabled": True, "tool": "orca-computer-use"},
                        "browser_interaction": {"enabled": True, "provider": "orca-browser"},
                    },
                },
                "tooling": {
                    "ignore": ["noisy-mcp"],
                    "preferred": {"vcs": "gh", "image": "image-generator", "deep_research": "perplexity-mcp"},
                    "clis": {"git": True, "gh": True, "uv": True, "ffmpeg": True},
                    "deep_research": [
                        {"id": "perplexity-mcp", "kind": "mcp", "invoke": "perplexity_ask"},
                    ],
                    "media": [
                        {
                            "id": "image-generator",
                            "media_type": "image",
                            "kind": "subagent",
                            "invoke": "image-generator",
                        }
                    ],
                    "external_services": [
                        {
                            "id": "gdocs-cli",
                            "kind": "cli",
                            "categories": ["docs", "storage"],
                            "invoke": "gdocs",
                        }
                    ],
                },
            }

            code, result = detect_env.write_profile(
                payload,
                scope="project",
                project_root=root,
            )
            self.assertEqual(code, 0)
            self.assertEqual(result["status"], "written")
            self.assertEqual(result["scope"], "project")

            parsed = tomllib.loads(user_cfg.read_text(encoding="utf-8"))
            self.assertEqual(parsed["modules"]["creative"]["voice_guide"], "~/voice.md")

            layers = central_config_layers(root)
            models = resolve_models(layers, harness="antigravity")
            self.assertEqual(models["tiers"]["quick"], [{"model": "hydrogen high"}, {"model": "local-fast"}])
            self.assertEqual(models["tiers"]["standard"], [])
            self.assertEqual(
                models["tiers"]["deep"],
                [{"model": "neon orchestrator high"}, {"model": "gpt-6.2-astra", "tool": "cli:codex"}],
            )
            self.assertEqual(
                models["tiers"]["router"],
                [
                    {"model": "gemini-decision-1", "tool": "mcp:gemini-decisions"},
                    {"model": "jev", "tool": "cli:jev"},
                ],
            )

            caps = resolve_capabilities(load_central_config(root), harness="antigravity")
            self.assertTrue(caps["capabilities"]["inline_visuals"])
            self.assertEqual(caps["tooling"]["preferred"]["vcs"], "gh")
            self.assertEqual(caps["tooling"]["external_services"][0]["id"], "gdocs-cli")

            # Refreshing clis replaces stale entries instead of leaving uninstalled tools behind
            code2, _ = detect_env.write_profile(
                {"tooling": {"clis": {"git": True, "uv": True}}},
                scope="project",
                project_root=root,
            )
            self.assertEqual(code2, 0)
            refreshed = resolve_capabilities(load_central_config(root), harness="antigravity")
            self.assertEqual(refreshed["tooling"]["clis"], {"git": True, "uv": True})

    def test_global_scope_and_removed_cli_flags_are_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            with self.assertRaisesRegex(ConfigError, "invalid scope"):
                detect_env.write_profile({"models": {"quick": ["a"]}}, scope="global", project_root=root)

            with self.assertRaisesRegex(ConfigError, "--project-root is required"):
                detect_env.write_profile({"models": {"quick": ["a"]}}, scope="project", project_root=None)

            for bad_args in (
                ["scan", "--global-dir", temp_dir],
                [
                    "classify-models",
                    "--skill",
                    str(SKILL_DIR),
                    "--harness",
                    "antigravity",
                    "--models-json",
                    "[]",
                    "--global-dir",
                    temp_dir,
                ],
                ["write", "--scope", "global", "--project-root", str(root), "--input", "{}"],
                ["write", "--scope", "project", "--project-root", str(root), "--global-dir", temp_dir, "--input", "{}"],
                ["write", "--scope", "project", "--project-root", str(root), "--fallback-to-project", "--input", "{}"],
            ):
                res = subprocess.run(
                    [sys.executable, str(SCRIPT), *bad_args],
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertNotEqual(res.returncode, 0, msg=f"expected rejection for {bad_args}")

    def test_validation_rejects_bad_tooling_schema(self):
        with self.assertRaisesRegex(ConfigError, "invalid `media_type`"):
            detect_env._validate_write_payload(
                {"tooling": {"media": [{"id": "x", "media_type": "hologram", "kind": "cli", "invoke": "x"}]}}
            )
        with self.assertRaisesRegex(ConfigError, "duplicate id"):
            detect_env._validate_write_payload(
                {
                    "tooling": {
                        "deep_research": [
                            {"id": "dup", "kind": "mcp", "invoke": "a"},
                            {"id": "dup", "kind": "mcp", "invoke": "b"},
                        ]
                    }
                }
            )

    def test_cli_classify_and_write_end_to_end(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            (root / "_bmad").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            classify = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "classify-models",
                    "--skill",
                    str(SKILL_DIR),
                    "--harness",
                    "antigravity",
                    "--project-root",
                    str(root),
                    "--models-json",
                    json.dumps(["Project Obsidian 9", "claude-fable-5-2"]),
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(classify.returncode, 0, msg=classify.stderr)
            cls_out = json.loads(classify.stdout)
            self.assertEqual(cls_out["classified"][0]["source"], "unclassified")
            self.assertEqual(cls_out["classified"][1]["suggested_tier"], "deep")

            write = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "write",
                    "--scope",
                    "project",
                    "--project-root",
                    str(root),
                    "--input",
                    "-",
                ],
                input=json.dumps({"models": {"deep": "Gemini 4 Neon | opus 5.5"}}),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(write.returncode, 0, msg=write.stderr)
            written = json.loads(write.stdout)
            self.assertEqual(written["status"], "written")
            self.assertEqual(written["scope"], "project")
            self.assertEqual(Path(written["path"]), (root / "_bmad" / "custom" / "config.user.toml").resolve())

    def test_review_edge_cases_long_inline_json_nan_utf8_partial_toggle_and_project_clis(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            skills_root = Path(temp_dir) / ".gemini" / "skills"
            skills_root.mkdir(parents=True)
            # Plain file named like a known tool skill must NOT be reported as a skill directory
            (skills_root / "orca-cli").write_text("not a dir", encoding="utf-8")
            (skills_root / "hyperframes").mkdir()
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            scan = detect_env.scan_environment(
                project_root=root,
                roots=(skills_root,),
                env={},
                which_fn=lambda _: None,
            )
            self.assertEqual([item["skill"] for item in scan["installed_tool_skills"]], ["hyperframes"])

            # Duplicate detected IDs preserve later harness metadata without dropping it
            dup_report = detect_env.classify_models(
                ["claude-haiku-5", {"id": "claude-haiku-5", "tier": "deep"}],
                harness="antigravity",
                catalog_path=CATALOG_PATH,
                project_root=root,
            )
            self.assertEqual(dup_report["classified"][0]["source"], "harness-metadata")
            self.assertEqual(dup_report["classified"][0]["suggested_tier"], "deep")

            # Long inline JSON (> 300 bytes) parses cleanly without hitting ENAMETOOLONG
            long_models = [f"custom-private-model-{i:02d}" for i in range(25)]
            long_payload = json.dumps(long_models)
            self.assertGreater(len(long_payload), 300)
            long_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "classify-models",
                    "--skill",
                    str(SKILL_DIR),
                    "--harness",
                    "antigravity",
                    "--project-root",
                    str(root),
                    "--models-json",
                    long_payload,
                ],
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(long_res.returncode, 0, msg=long_res.stderr)
            self.assertEqual(len(json.loads(long_res.stdout)["classified"]), 25)

            # Reserved harness names normalizing to a model tier are rejected on write
            with self.assertRaisesRegex(ConfigError, "conflicts with reserved model tier"):
                detect_env.write_profile(
                    {"models": {"quick": ["a"], "Quick": {"seen_models": ["x"]}}},
                    scope="project",
                    project_root=root,
                )

            # Existing TOML with NaN + partial toggle update + literal `|` in seen_models
            user_cfg = custom / "config.user.toml"
            user_cfg.write_text(
                "metric = nan\n\n"
                "[core.capabilities]\n"
                'browser_interaction = { enabled = true, provider = "A" }\n\n'
                "[core.tooling.clis]\n"
                "git = true\n"
                "gh = true\n",
                encoding="utf-8",
            )
            code, _ = detect_env.write_profile(
                {
                    "models": {"antigravity": {"seen_models": ["vendor|preview"]}},
                    "capabilities": {"browser_interaction": {"provider": "B"}},
                },
                scope="project",
                project_root=root,
            )
            self.assertEqual(code, 0)
            caps_after = resolve_capabilities(load_central_config(root), harness="antigravity")
            self.assertEqual(caps_after["capabilities"]["browser_interaction"], {"enabled": True, "provider": "B"})
            models_after = resolve_models(central_config_layers(root), harness="antigravity")
            self.assertEqual(models_after["seen_models"], ["vendor|preview"])

            # Project-scope CLI snapshot replaces stale project CLIs
            proj_code, _ = detect_env.write_profile(
                {"tooling": {"clis": {"git": True}}},
                scope="project",
                project_root=root,
            )
            self.assertEqual(proj_code, 0)
            proj_caps = resolve_capabilities(load_central_config(root), harness="antigravity")
            self.assertEqual(proj_caps["tooling"]["clis"], {"git": True})

            # Invalid UTF-8 target reports ConfigError cleanly
            user_cfg.write_bytes(b"\xff\xfe[core]\n")
            with self.assertRaisesRegex(ConfigError, "failed to read"):
                detect_env.write_profile(
                    {"models": {"quick": ["a"]}},
                    scope="project",
                    project_root=root,
                )

    def test_write_and_scan_knowledge_sources_and_artifact_destinations(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            (root / "_bmad" / "custom").mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            # Write shared team knowledge source + artifact destination to _bmad/custom/config.toml
            team_code, team_report = detect_env.write_profile(
                {
                    "knowledge_sources": {
                        "eng-confluence": {
                            "kind": "mcp",
                            "tool": "atlassian",
                            "target": "space=ENG",
                            "scope": ["architecture", "product"],
                            "guidance": "Consult ADRs before assuming stack choices.",
                        }
                    },
                    "artifact_destinations": {
                        "team-confluence": {
                            "kind": "mcp",
                            "tool": "atlassian",
                            "target": "space=PRODUCT, parent=Planning",
                            "for": ["prd", "architecture"],
                            "mode": "ask",
                        }
                    },
                },
                scope="team",
                project_root=root,
            )
            self.assertEqual(team_code, 0)
            self.assertEqual(team_report["scope"], "team")
            team_path = root / "_bmad" / "custom" / "config.toml"
            self.assertEqual(Path(team_report["path"]), team_path)
            self.assertIn("[core.knowledge_sources.eng-confluence]", team_path.read_text(encoding="utf-8"))
            self.assertIn("[core.artifact_destinations.team-confluence]", team_path.read_text(encoding="utf-8"))

            # Sparse personal override on top of team destination succeeds via --scope project
            user_code, user_report = detect_env.write_profile(
                {
                    "artifact_destinations": {
                        "team-confluence": {"mode": "auto"},
                    }
                },
                scope="project",
                project_root=root,
            )
            self.assertEqual(user_code, 0)
            self.assertEqual(user_report["scope"], "project")

            # Incomplete brand-new active entry is rejected without corrupting disk
            with self.assertRaisesRegex(ConfigError, "non-empty `for`"):
                detect_env.write_profile(
                    {
                        "artifact_destinations": {
                            "incomplete-host": {"kind": "host", "target": "gh-pages"},
                        }
                    },
                    scope="team",
                    project_root=root,
                )

            # Personal source written to _bmad/custom/config.user.toml via --scope project
            personal_code, _ = detect_env.write_profile(
                {
                    "knowledge_sources": {
                        "personal-vault": {
                            "kind": "path",
                            "target": "~/vault",
                            "scope": ["research"],
                        }
                    }
                },
                scope="project",
                project_root=root,
            )
            self.assertEqual(personal_code, 0)

            # Scan reports both team + project personal merged state and project_team_config path
            scan = detect_env.scan_environment(
                project_root=root,
                env={},
                which_fn=lambda _: None,
            )
            self.assertTrue(scan["existing"]["knowledge_sources_configured"])
            self.assertTrue(scan["existing"]["artifact_destinations_configured"])
            self.assertEqual(
                {s["id"] for s in scan["existing"]["knowledge_sources"]},
                {"personal-vault", "eng-confluence"},
            )
            self.assertEqual(scan["existing"]["artifact_destinations"][0]["mode"], "auto")
            self.assertEqual(Path(scan["target_paths"]["project_team_config"]), team_path)

            # CLI write --scope team via stdin
            cli_res = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "write",
                    "--scope",
                    "team",
                    "--project-root",
                    str(root),
                    "--input",
                    "-",
                ],
                input=json.dumps(
                    {
                        "artifact_destinations": {
                            "staging-pages": {
                                "kind": "host",
                                "tool": "gh",
                                "target": "gh-pages",
                                "for": ["html-preview"],
                            }
                        }
                    }
                ),
                text=True,
                capture_output=True,
                check=False,
            )
            self.assertEqual(cli_res.returncode, 0, msg=cli_res.stderr)
            self.assertEqual(json.loads(cli_res.stdout)["scope"], "team")
            # Earlier team entries preserved alongside new entry
            team_text = team_path.read_text(encoding="utf-8")
            self.assertIn("[core.artifact_destinations.team-confluence]", team_text)
            self.assertIn("[core.artifact_destinations.staging-pages]", team_text)

            # Committed team config is NOT forced to 0o600 on POSIX
            if sys.platform != "win32":
                self.assertNotEqual(team_path.stat().st_mode & 0o777, 0o600)

            # --scope team rejects personal-only keys (`models`, `capabilities`, `tooling`)
            with self.assertRaisesRegex(ConfigError, "personal-only keys"):
                detect_env.write_profile(
                    {"models": {"quick": ["fast"]}, "knowledge_sources": {"a": {"kind": "url", "target": "https://x"}}},
                    scope="team",
                    project_root=root,
                )

            # --scope team MUST NOT borrow required fields from personal _bmad/custom/config.user.toml
            with self.assertRaisesRegex(ConfigError, "missing required `kind`"):
                detect_env.write_profile(
                    {"knowledge_sources": {"personal-vault": {"guidance": "Should fail in team scope"}}},
                    scope="team",
                    project_root=root,
                )

            # Entry named `computer_use` under knowledge_sources renders as regular subtable, not inline toggle
            cu_code, _ = detect_env.write_profile(
                {"knowledge_sources": {"computer_use": {"kind": "url", "target": "https://docs.example.com"}}},
                scope="team",
                project_root=root,
            )
            self.assertEqual(cu_code, 0)
            self.assertIn("[core.knowledge_sources.computer_use]", team_path.read_text(encoding="utf-8"))

            # Symlinked `_bmad/` parent is refused on team/project write
            if sys.platform != "win32":
                linked_proj = Path(temp_dir) / "linked-proj"
                linked_proj.mkdir()
                real_bmad = Path(temp_dir) / "real-bmad"
                (real_bmad / "custom").mkdir(parents=True)
                (linked_proj / "_bmad").symlink_to(real_bmad)
                with self.assertRaisesRegex(OSError, "symlink or junction"):
                    detect_env.write_profile(
                        {"knowledge_sources": {"s": {"kind": "url", "target": "https://example.com"}}},
                        scope="team",
                        project_root=linked_proj,
                    )


if __name__ == "__main__":
    unittest.main()
