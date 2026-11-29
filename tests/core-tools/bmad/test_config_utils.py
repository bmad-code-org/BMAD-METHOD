import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

from unittest import mock

from config_utils import (  # noqa: E402
    ConfigError,
    central_config_layers,
    expand_config_path,
    load_central_config,
    load_customization,
    load_toml,
    merge_legacy_external_handoffs,
    merge_legacy_external_sources,
    parse_model_entries,
    parse_model_list,
    resolve_artifact_destinations,
    resolve_capabilities,
    resolve_knowledge_sources,
    resolve_models,
    structural_merge,
)


class ConfigUtilsTests(unittest.TestCase):
    def test_structural_merge_recurses_appends_and_replaces_keyed_tables(self):
        base = {
            "nested": {"keep": True, "replace": "old"},
            "plain": ["base"],
            "items": [{"id": "one", "value": "old"}],
        }
        override = {
            "nested": {"replace": "new"},
            "plain": ["override"],
            "items": [
                {"id": "one", "value": "new"},
                {"id": "two", "value": "added"},
            ],
        }

        merged = structural_merge(base, override)

        self.assertEqual(merged["nested"], {"keep": True, "replace": "new"})
        self.assertEqual(merged["plain"], ["base", "override"])
        self.assertEqual(
            merged["items"],
            [
                {"id": "one", "value": "new"},
                {"id": "two", "value": "added"},
            ],
        )

    def test_non_string_keyed_identifier_is_rejected(self):
        with self.assertRaisesRegex(ConfigError, "identifier `id` must be a string"):
            structural_merge([{"id": "valid"}], [{"id": 42}])
        with self.assertRaisesRegex(ConfigError, "identifier `code` must be a string"):
            structural_merge([{"code": "valid", "id": "a"}], [{"code": 42, "id": "b"}])

    def test_non_string_code_falls_through_to_string_id_keyed_merge(self):
        base = [{"code": 1, "id": "a", "v": 1}, {"code": 2, "id": "b", "v": 1}]
        override = [{"code": 10, "id": "a", "v": 2}, {"code": 3, "id": "c", "v": 3}]
        self.assertEqual(
            structural_merge(base, override),
            [
                {"code": 10, "id": "a", "v": 2},
                {"code": 2, "id": "b", "v": 1},
                {"code": 3, "id": "c", "v": 3},
            ],
        )

    def test_all_non_string_key_candidates_fall_back_to_append(self):
        self.assertEqual(
            structural_merge([{"code": 200, "msg": "ok"}], [{"code": 404, "msg": "missing"}]),
            [{"code": 200, "msg": "ok"}, {"code": 404, "msg": "missing"}],
        )
        self.assertEqual(structural_merge([], [{"code": 200}]), [{"code": 200}])

    def test_present_malformed_optional_layer_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "optional.toml"
            path.write_text("[broken\n", encoding="utf-8")

            with self.assertRaisesRegex(ConfigError, "failed to parse"):
                load_toml(path)

    def test_layer_saved_with_a_byte_order_mark_loads(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "config.toml"
            path.write_bytes(b'\xef\xbb\xbf[core]\noutput_folder = "out"\n')

            self.assertEqual(load_toml(path), {"core": {"output_folder": "out"}})

    def test_invalid_utf8_layer_raises_config_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "bad.toml"
            path.write_bytes(b"\xff\xfe[core]\n")

            with self.assertRaisesRegex(ConfigError, "failed to read"):
                load_toml(path)

    def test_missing_optional_layer_is_empty(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "optional.toml"

            self.assertEqual(load_toml(path), {})

    def test_filesystem_layer_precedence(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            bmad = root / "_bmad"
            custom = bmad / "custom"
            skill = bmad / "bmm" / "sample-skill"
            custom.mkdir(parents=True)
            skill.mkdir(parents=True)
            (bmad / "config.toml").write_text('[value]\norder = "base-team"\n', encoding="utf-8")
            (bmad / "config.user.toml").write_text(
                '[value]\norder = "base-user"\nstray = "ignored"\n', encoding="utf-8"
            )
            (custom / "config.toml").write_text('[value]\norder = "custom-team"\n', encoding="utf-8")
            (custom / "config.user.toml").write_text('[value]\norder = "custom-user"\n', encoding="utf-8")
            (skill / "customize.toml").write_text('[value]\norder = "default"\n', encoding="utf-8")
            (custom / "sample-skill.toml").write_text('[value]\norder = "team"\n', encoding="utf-8")
            (custom / "sample-skill.user.toml").write_text('[value]\norder = "user"\n', encoding="utf-8")

            merged = load_central_config(root)
            self.assertEqual(merged["value"]["order"], "custom-user")
            # _bmad/config.user.toml is old-installer debris (setup.py's
            # LEGACY_LEFTOVERS), not a layer. Nothing writes it; nothing reads it.
            self.assertNotIn("stray", merged["value"])
            self.assertEqual(load_customization(root, skill)["value"]["order"], "user")

    def test_global_layer_precedence_and_sandbox_read_fallback(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            global_dir = Path(temp_dir) / "global-bmad"
            bmad = root / "_bmad"
            custom = bmad / "custom"
            custom.mkdir(parents=True)
            global_dir.mkdir(parents=True)

            (global_dir / "config.toml").write_text(
                '[core]\nglobal_only = "from-global"\nshared = "global"\n',
                encoding="utf-8",
            )
            (bmad / "config.toml").write_text(
                '[core]\nshared = "team"\nuser_override = "team"\n',
                encoding="utf-8",
            )
            (custom / "config.user.toml").write_text(
                '[core]\nuser_override = "project-user"\n',
                encoding="utf-8",
            )

            merged = load_central_config(root, global_dir=global_dir)
            self.assertEqual(merged["core"]["global_only"], "from-global")
            self.assertEqual(merged["core"]["shared"], "team")
            self.assertEqual(merged["core"]["user_override"], "project-user")

            # Unreadable global file falls back silently when ignore_os_error=True
            with mock.patch.object(Path, "read_text", side_effect=PermissionError("sandbox blocked")):
                self.assertEqual(load_toml(global_dir / "config.toml", ignore_os_error=True), {})

            # Malformed present global TOML still raises loud ConfigError
            (global_dir / "config.toml").write_text("[broken\n", encoding="utf-8")
            with self.assertRaisesRegex(ConfigError, "failed to parse"):
                load_central_config(root, global_dir=global_dir)

    def test_parse_model_list_supports_arrays_strings_and_pipe_shorthand(self):
        self.assertEqual(parse_model_list(None), [])
        self.assertEqual(parse_model_list(""), [])
        self.assertEqual(parse_model_list("neon orchestrator high | opus 5.5"), ["neon orchestrator high", "opus 5.5"])
        self.assertEqual(
            parse_model_list(["hydrogen high | local-fast", "local-fast", "  "]),
            ["hydrogen high", "local-fast"],
        )
        with self.assertRaisesRegex(ConfigError, "must be a string or list"):
            parse_model_list(123)
        with self.assertRaisesRegex(ConfigError, "entries must be strings"):
            parse_model_list(["ok", 99])

    def test_parse_model_entries_supports_strings_pipes_and_optional_tool_tables(self):
        self.assertEqual(parse_model_entries(None), [])
        self.assertEqual(
            parse_model_entries("neon orchestrator high | opus 5.5"),
            [{"model": "neon orchestrator high"}, {"model": "opus 5.5"}],
        )
        self.assertEqual(
            parse_model_entries(
                [
                    "gemini-4-neon",
                    {"model": "gpt-6.2-astra", "tool": "cli:codex"},
                    {"model": "jev", "tool": "mcp:jev"},
                    {"tool": "mcp:gemini-decisions"},
                    {"model": "jev", "tool": "mcp:jev"},
                ]
            ),
            [
                {"model": "gemini-4-neon"},
                {"model": "gpt-6.2-astra", "tool": "cli:codex"},
                {"model": "jev", "tool": "mcp:jev"},
                {"model": "", "tool": "mcp:gemini-decisions"},
            ],
        )
        with self.assertRaisesRegex(ConfigError, "must specify a non-empty"):
            parse_model_entries([{"model": "", "tool": ""}])
        with self.assertRaisesRegex(ConfigError, "unsupported keys"):
            parse_model_entries([{"model": "x", "bad": "y"}])

    def test_resolve_models_empty_defaults_fallback_and_replace_per_tier(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            global_dir = Path(temp_dir) / "global-bmad"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            global_dir.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            # Unconfigured defaults are all empty
            empty = resolve_models(central_config_layers(root, global_dir=global_dir), harness="antigravity")
            self.assertFalse(empty["configured"])
            self.assertEqual(empty["tiers"], {"quick": [], "standard": [], "deep": [], "router": []})

            # Global cross-harness preference lists (including optional tool field) + standard fallback
            (global_dir / "config.toml").write_text(
                "[core.models]\n"
                'quick = "hydrogen high | some local fast model"\n'
                'standard = ["neon standard"]\n'
                'deep = ["neon orchestrator high", { model = "gpt-6.2-astra", tool = "cli:codex" }]\n'
                "\n"
                "[core.models.antigravity]\n"
                'seen_models = ["Gemini 4 Argon", "Gemini 4 Neon"]\n',
                encoding="utf-8",
            )
            resolved = resolve_models(central_config_layers(root, global_dir=global_dir), harness="Antigravity")
            self.assertTrue(resolved["configured"])
            self.assertTrue(resolved["harness_configured"])
            self.assertEqual(
                resolved["tiers"]["quick"],
                [{"model": "hydrogen high"}, {"model": "some local fast model"}],
            )
            self.assertEqual(resolved["tiers"]["standard"], [{"model": "neon standard"}])
            self.assertEqual(
                resolved["tiers"]["deep"],
                [{"model": "neon orchestrator high"}, {"model": "gpt-6.2-astra", "tool": "cli:codex"}],
            )
            # Unset router falls back to standard
            self.assertEqual(resolved["tiers"]["router"], [{"model": "neon standard"}])
            self.assertEqual(resolved["seen_models"], ["Gemini 4 Argon", "Gemini 4 Neon"])

            # Project personal override replaces (does NOT append) a tier, and explicit [] clears to active model
            (custom / "config.user.toml").write_text(
                "[core.models]\n"
                "standard = []\n"
                'deep = ["override-deep"]\n'
                'router = [{ model = "jev", tool = "mcp:jev" }]\n'
                "\n"
                "[core.models.antigravity]\n"
                "quick = []\n"
                'seen_models = ["Gemini 4 Neon", "Gemini 4 Carbon"]\n',
                encoding="utf-8",
            )
            overridden = resolve_models(central_config_layers(root, global_dir=global_dir), harness="antigravity")
            self.assertEqual(overridden["tiers"]["standard"], [])
            self.assertEqual(overridden["tiers"]["deep"], [{"model": "override-deep"}])
            self.assertEqual(overridden["tiers"]["quick"], [])
            self.assertEqual(overridden["tiers"]["router"], [{"model": "jev", "tool": "mcp:jev"}])
            self.assertEqual(overridden["seen_models"], ["Gemini 4 Argon", "Gemini 4 Neon", "Gemini 4 Carbon"])

    def test_resolve_capabilities_harness_override_and_ignore_filtering(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            global_dir = Path(temp_dir) / "global-bmad"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            global_dir.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")
            (global_dir / "config.toml").write_text(
                "[core.capabilities]\n"
                "subagents = true\n"
                "inline_visuals = false\n"
                'computer_use = { enabled = false, tool = "" }\n'
                'browser_interaction = { enabled = true, provider = "chrome-devtools" }\n'
                "\n"
                "[core.capabilities.antigravity]\n"
                "inline_visuals = true\n"
                'computer_use = { enabled = true, tool = "orca-computer-use" }\n'
                'browser_interaction = { enabled = true, provider = "orca-browser" }\n'
                "\n"
                "[core.tooling]\n"
                'ignore = ["noisy-mcp"]\n'
                "\n"
                "[core.tooling.preferred]\n"
                'vcs = "gh"\n'
                'image = "image-generator"\n'
                "\n"
                "[core.tooling.clis]\n"
                "git = true\n"
                "gh = true\n"
                "noisy-mcp = true\n"
                "\n"
                "[[core.tooling.deep_research]]\n"
                'id = "perplexity-mcp"\n'
                'kind = "mcp"\n'
                'invoke = "perplexity_ask"\n'
                "\n"
                "[[core.tooling.deep_research]]\n"
                'id = "noisy-mcp"\n'
                'kind = "mcp"\n'
                'invoke = "noisy"\n'
                "\n"
                "[[core.tooling.media]]\n"
                'id = "image-generator"\n'
                'media_type = "image"\n'
                'kind = "subagent"\n'
                'invoke = "image-generator"\n',
                encoding="utf-8",
            )
            (custom / "config.user.toml").write_text(
                "[[core.tooling.media]]\n"
                'id = "image-generator"\n'
                'media_type = "image"\n'
                'kind = "cli"\n'
                'invoke = "custom-img {prompt}"\n',
                encoding="utf-8",
            )

            merged = load_central_config(root, global_dir=global_dir)
            ag = resolve_capabilities(merged, harness="antigravity")
            self.assertTrue(ag["capabilities"]["inline_visuals"])
            self.assertEqual(ag["capabilities"]["browser_interaction"], {"enabled": True, "provider": "orca-browser"})
            self.assertEqual(ag["capabilities"]["computer_use"], {"enabled": True, "tool": "orca-computer-use"})
            self.assertEqual([d["id"] for d in ag["tooling"]["deep_research"]], ["perplexity-mcp"])
            self.assertNotIn("noisy-mcp", ag["tooling"]["clis"])
            # Keyed id merge replaced instead of duplicating
            self.assertEqual(len(ag["tooling"]["media"]), 1)
            self.assertEqual(ag["tooling"]["media"][0]["kind"], "cli")

            # Another harness without override inherits base capabilities
            cc = resolve_capabilities(merged, harness="claude-code")
            self.assertFalse(cc["capabilities"]["inline_visuals"])
            self.assertEqual(cc["capabilities"]["browser_interaction"]["provider"], "chrome-devtools")

    def test_capabilities_configured_flag_and_partial_harness_override(self):
        # Tooling-only or unrelated-harness capabilities must NOT mark requested harness as configured
        merged = {
            "core": {
                "capabilities": {
                    "claude-code": {"inline_visuals": True},
                },
                "tooling": {"clis": {"git": True}},
            }
        }
        codex = resolve_capabilities(merged, harness="codex")
        self.assertFalse(codex["configured"])
        self.assertTrue(codex["tooling_configured"])
        cc = resolve_capabilities(merged, harness="claude-code")
        self.assertTrue(cc["configured"])

        # Partial harness override preserves inherited enabled=True and respects explicit false
        partial = {
            "core": {
                "capabilities": {
                    "browser_interaction": {"enabled": True, "provider": "A"},
                    "computer_use": {"enabled": True, "tool": "orca-computer-use"},
                    "antigravity": {
                        "browser_interaction": {"provider": "B"},
                        "computer_use": False,
                    },
                }
            }
        }
        ag = resolve_capabilities(partial, harness="antigravity")
        self.assertEqual(ag["capabilities"]["browser_interaction"], {"enabled": True, "provider": "B"})
        self.assertEqual(ag["capabilities"]["computer_use"], {"enabled": False, "tool": "orca-computer-use"})

    def test_reserved_tier_harness_slug_and_pipe_in_seen_models(self):
        layers = (
            {
                "core": {
                    "models": {
                        "quick": ["fast-a"],
                        "antigravity": {"seen_models": ["vendor|preview", "model-b"]},
                    }
                }
            },
        )
        # Harness named "Quick" normalizes to reserved tier "quick" and must not fail parsing core.models.quick
        quick_res = resolve_models(layers, harness="Quick")
        self.assertEqual(quick_res["tiers"]["quick"], [{"model": "fast-a"}])
        self.assertFalse(quick_res["harness_configured"])

        # Pipe character inside seen_models stays intact as a literal model ID
        ag_res = resolve_models(layers, harness="antigravity")
        self.assertEqual(ag_res["seen_models"], ["vendor|preview", "model-b"])

    def test_resolve_knowledge_sources_layering_filtering_path_expansion_and_tooling_join(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "workspace" / "repo"
            global_dir = Path(temp_dir) / "global-bmad"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            global_dir.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            # Unconfigured defaults
            empty = resolve_knowledge_sources(
                central_config_layers(root, global_dir=global_dir),
                project_root=root,
            )
            self.assertFalse(empty["configured"])
            self.assertEqual(empty["sources"], [])
            self.assertEqual(empty["disabled_ids"], [])

            # Global personal vault + Story 11 tooling inventory
            (global_dir / "config.toml").write_text(
                "[core.tooling]\n"
                'ignore = ["noisy-wiki"]\n\n'
                "[core.tooling.clis]\n"
                "gh = true\n"
                "gdocs = false\n\n"
                "[[core.tooling.external_services]]\n"
                'id = "vault-brain"\n'
                'kind = "mcp"\n'
                'categories = ["knowledge"]\n'
                'invoke = "vault_search"\n\n'
                "[core.knowledge_sources.personal-vault]\n"
                'kind = "mcp"\n'
                'tool = "vault-brain"\n'
                'target = "vault=main"\n'
                'scope = ["research", "company"]\n'
                'guidance = "Search prior notes first."\n\n'
                "[core.knowledge_sources.noisy-source]\n"
                'kind = "mcp"\n'
                'tool = "noisy-wiki"\n'
                'target = "wiki=legacy"\n',
                encoding="utf-8",
            )
            # Team sources in _bmad/custom/config.toml
            (custom / "config.toml").write_text(
                "[core.knowledge_sources.shared-obeya]\n"
                'kind = "path"\n'
                'target = "../_bmad-obeya"\n'
                'scope = ["product"]\n\n'
                "[core.knowledge_sources.eng-docs]\n"
                'kind = "cli"\n'
                'tool = "gh"\n'
                'target = "org/eng-handbook"\n'
                'scope = ["architecture", "product"]\n\n'
                "[core.knowledge_sources.general-handbook]\n"
                'kind = "url"\n'
                'target = "https://docs.example.com/handbook"\n',
                encoding="utf-8",
            )
            # Project user overrides: replace scope on eng-docs, disable noisy-source, add disabled tombstone
            (custom / "config.user.toml").write_text(
                "[core.knowledge_sources.eng-docs]\n"
                'scope = ["architecture"]\n'
                'guidance = "Read ADRs only."\n\n'
                "[core.knowledge_sources.noisy-source]\n"
                'mode = "disabled"\n\n'
                "[core.knowledge_sources.retired-source]\n"
                'mode = "disabled"\n',
                encoding="utf-8",
            )

            layers = central_config_layers(root, global_dir=global_dir)
            resolved = resolve_knowledge_sources(layers, project_root=root)
            self.assertTrue(resolved["configured"])
            by_id = {s["id"]: s for s in resolved["sources"]}
            self.assertEqual(set(by_id), {"personal-vault", "shared-obeya", "eng-docs", "general-handbook"})
            self.assertEqual(resolved["disabled_ids"], ["noisy-source", "retired-source"])

            # Tooling join from Story 11
            self.assertTrue(by_id["personal-vault"]["available"])
            self.assertEqual(by_id["personal-vault"]["service"]["invoke"], "vault_search")
            self.assertTrue(by_id["eng-docs"]["available"])
            self.assertIsNone(by_id["general-handbook"]["available"])

            # Replace-per-field semantics on scope (not appended) and sparse merge preserving kind/target/tool
            self.assertEqual(by_id["eng-docs"]["scope"], ["architecture"])
            self.assertEqual(by_id["eng-docs"]["kind"], "cli")
            self.assertEqual(by_id["eng-docs"]["guidance"], "Read ADRs only.")

            # Relative path expansion for kind="path"
            expected_obeya = (root.parent / "_bmad-obeya").as_posix()
            self.assertEqual(by_id["shared-obeya"]["resolved_target"], expected_obeya)

            # Scope filtering includes untagged general sources unless include_general=False
            arch_with_general = resolve_knowledge_sources(layers, scopes=["architecture"], project_root=root)
            self.assertEqual([s["id"] for s in arch_with_general["sources"]], ["eng-docs", "general-handbook"])
            arch_only = resolve_knowledge_sources(
                layers, scopes=["architecture"], project_root=root, include_general=False
            )
            self.assertEqual([s["id"] for s in arch_only["sources"]], ["eng-docs"])

            # include_disabled surfaces disabled + ignored flag
            all_sources = resolve_knowledge_sources(layers, project_root=root, include_disabled=True)
            noisy = next(s for s in all_sources["sources"] if s["id"] == "noisy-source")
            self.assertEqual(noisy["mode"], "disabled")
            self.assertTrue(noisy["ignored"])
            self.assertFalse(noisy["available"])

            # Legacy workflow.external_sources backward-compatible merge
            combined = merge_legacy_external_sources(
                arch_only["sources"],
                ["Consult corp:kb_search for internal standards.", "  "],
            )
            self.assertEqual(len(combined), 2)
            self.assertEqual(combined[0]["origin"], "central")
            self.assertEqual(combined[0]["id"], "eng-docs")
            self.assertEqual(
                combined[1],
                {"origin": "legacy", "directive": "Consult corp:kb_search for internal standards."},
            )

    def test_resolve_artifact_destinations_layering_routing_safety_and_legacy_merge(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "project"
            global_dir = Path(temp_dir) / "global-bmad"
            custom = root / "_bmad" / "custom"
            custom.mkdir(parents=True)
            global_dir.mkdir(parents=True)
            (root / "_bmad" / "config.toml").write_text('[core]\noutput_folder = "out"\n', encoding="utf-8")

            (global_dir / "config.toml").write_text(
                "[core.artifact_destinations.personal-vault]\n"
                'kind = "path"\n'
                'target = "{project-root}/../vault/published"\n'
                'for = ["research", "creative"]\n'
                'mode = "manual"\n',
                encoding="utf-8",
            )
            (custom / "config.toml").write_text(
                "[core.artifact_destinations.team-confluence]\n"
                'kind = "mcp"\n'
                'tool = "atlassian"\n'
                'target = "space=PRODUCT, parent=Planning"\n'
                'for = ["prd", "architecture"]\n'
                'guidance = "Update existing page when title matches."\n\n'
                "[core.artifact_destinations.staging-pages]\n"
                'kind = "host"\n'
                'tool = "gh"\n'
                'target = "gh-pages"\n'
                'for = ["html-preview", "mockups"]\n\n'
                "[core.artifact_destinations.archive-all]\n"
                'kind = "path"\n'
                'target = "{project-root}/published"\n'
                'for = ["*"]\n'
                'format = "both"\n',
                encoding="utf-8",
            )
            # Sparse personal override: opt team-confluence into auto, mute archive-all
            (custom / "config.user.toml").write_text(
                "[core.artifact_destinations.team-confluence]\n"
                'mode = "auto"\n\n'
                "[core.artifact_destinations.archive-all]\n"
                'mode = "disabled"\n',
                encoding="utf-8",
            )

            layers = central_config_layers(root, global_dir=global_dir)
            resolved = resolve_artifact_destinations(layers, project_root=root)
            self.assertTrue(resolved["configured"])
            self.assertEqual(resolved["policy"]["canonical_source"], "local")
            self.assertEqual(resolved["policy"]["default_mode"], "ask")
            self.assertTrue(resolved["policy"]["confirm_unless_auto"])
            self.assertTrue(resolved["policy"]["never_auto_draft"])
            self.assertEqual(resolved["disabled_ids"], ["archive-all"])

            by_id = {d["id"]: d for d in resolved["destinations"]}
            self.assertEqual(set(by_id), {"personal-vault", "team-confluence", "staging-pages"})

            # Default mode ("ask") and default format ("html" for host, "markdown" for mcp/path)
            self.assertEqual(by_id["staging-pages"]["mode"], "ask")
            self.assertTrue(by_id["staging-pages"]["requires_confirmation"])
            self.assertEqual(by_id["staging-pages"]["format"], "html")

            # Sparse override kept kind/target/for/tool and flipped mode -> auto
            self.assertEqual(by_id["team-confluence"]["mode"], "auto")
            self.assertFalse(by_id["team-confluence"]["requires_confirmation"])
            self.assertEqual(by_id["team-confluence"]["format"], "markdown")
            self.assertEqual(by_id["team-confluence"]["for"], ["prd", "architecture"])

            # Routing by category, format, and mode
            prd_dests = resolve_artifact_destinations(layers, categories=["prd"], project_root=root)
            self.assertEqual([d["id"] for d in prd_dests["destinations"]], ["team-confluence"])

            html_dests = resolve_artifact_destinations(layers, artifact_format="html", project_root=root)
            self.assertEqual([d["id"] for d in html_dests["destinations"]], ["staging-pages"])

            auto_only = resolve_artifact_destinations(layers, modes=["auto"], project_root=root)
            self.assertEqual([d["id"] for d in auto_only["destinations"]], ["team-confluence"])

            # Wildcard `*` matches any category when enabled (tested with include_disabled=True)
            with_wildcard = resolve_artifact_destinations(
                layers, categories=["board-pack"], project_root=root, include_disabled=True
            )
            self.assertEqual([d["id"] for d in with_wildcard["destinations"]], ["archive-all"])

            # Legacy workflow.external_handoffs merge
            combined = merge_legacy_external_handoffs(
                prd_dests["destinations"],
                ["Upload to Confluence space ENG"],
            )
            self.assertEqual(len(combined), 2)
            self.assertEqual(combined[0]["origin"], "central")
            self.assertEqual(
                combined[1],
                {"origin": "legacy", "directive": "Upload to Confluence space ENG", "requires_confirmation": True},
            )

    def test_knowledge_sources_and_artifact_destinations_validation_errors(self):
        with self.assertRaisesRegex(ConfigError, "must match"):
            resolve_knowledge_sources(
                ({"core": {"knowledge_sources": {"Bad Id": {"kind": "path", "target": "docs"}}}},)
            )
        with self.assertRaisesRegex(ConfigError, "unsupported keys"):
            resolve_knowledge_sources(
                ({"core": {"knowledge_sources": {"eng": {"kind": "path", "target": "docs", "scopes": ["a"]}}}},)
            )
        with self.assertRaisesRegex(ConfigError, "kind"):
            resolve_knowledge_sources(({"core": {"knowledge_sources": {"eng": {"kind": "host", "target": "docs"}}}},))
        with self.assertRaisesRegex(ConfigError, "missing required `target`"):
            resolve_knowledge_sources(({"core": {"knowledge_sources": {"eng": {"kind": "mcp"}}}},))
        with self.assertRaisesRegex(ConfigError, "non-empty `for`"):
            resolve_artifact_destinations(
                ({"core": {"artifact_destinations": {"pub": {"kind": "host", "target": "gh-pages"}}}},)
            )
        with self.assertRaisesRegex(ConfigError, "mode"):
            resolve_artifact_destinations(
                (
                    {
                        "core": {
                            "artifact_destinations": {
                                "pub": {"kind": "host", "target": "gh-pages", "for": ["html-preview"], "mode": "yolo"}
                            }
                        }
                    },
                )
            )
        with self.assertRaisesRegex(ConfigError, "format"):
            resolve_artifact_destinations(
                (
                    {
                        "core": {
                            "artifact_destinations": {
                                "pub": {"kind": "host", "target": "gh-pages", "for": ["html-preview"], "format": "pdf"}
                            }
                        }
                    },
                )
            )
        # Empty partial tables are rejected
        with self.assertRaisesRegex(ConfigError, "must not be an empty table"):
            resolve_knowledge_sources(({"core": {"knowledge_sources": {"empty-src": {}}}},))
        with self.assertRaisesRegex(ConfigError, "must not be an empty table"):
            resolve_artifact_destinations(({"core": {"artifact_destinations": {"empty-dst": {}}}},))

    def test_sources_and_destinations_edge_cases_filters_paths_tooling_and_overrides(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir) / "repo"
            root.mkdir()
            layers = (
                {
                    "core": {
                        "tooling": {
                            "ignore": ["muted-tool", "blocked-cli"],
                            "clis": {"gh": True, "gdocs": False},
                            "external_services": [
                                {"id": "gdocs-cli", "kind": "cli", "invoke": "gdocs", "categories": ["docs"]},
                                {"id": "blocked-svc", "kind": "cli", "invoke": "blocked-cli", "categories": ["docs"]},
                                {"id": "notion-mcp", "kind": "mcp", "invoke": "notion", "categories": ["docs"]},
                            ],
                        },
                        "knowledge_sources": {
                            "scoped-src": {
                                "kind": "mcp",
                                "tool": "gh",  # CLI tool on MCP entry must NOT spuriously report available=True
                                "target": "space=A",
                                "scope": ["product"],
                                "mode": "disabled",
                            },
                            "gdocs-src": {
                                "kind": "cli",
                                "tool": "gdocs-cli",  # CLI service shadowed to False in clis
                                "target": "folder=123",
                            },
                            "blocked-src": {
                                "kind": "cli",
                                "tool": "blocked-svc",  # invoke is in tooling.ignore
                                "target": "folder=456",
                            },
                        },
                        "artifact_destinations": {
                            "dual-format": {
                                "kind": "path",
                                "target": "{project-root}/exports",
                                "for": ["prd"],
                                "format": "both",
                                "mode": "auto",
                            },
                            "ignored-auto": {
                                "kind": "mcp",
                                "tool": "muted-tool",
                                "target": "space=MUTED",
                                "for": ["prd"],
                                "mode": "auto",
                            },
                        },
                    }
                },
                # Higher layer re-enables scoped-src and clears scope to [] (general)
                {
                    "core": {
                        "knowledge_sources": {
                            "scoped-src": {"mode": "active", "scope": []},
                        }
                    }
                },
            )

            # Bare string filter does NOT split into characters; blank filter raises instead of failing open
            with self.assertRaisesRegex(ConfigError, "at least one non-empty tag"):
                resolve_knowledge_sources(layers, scopes=[""], project_root=root)
            with self.assertRaisesRegex(ConfigError, "at least one non-empty tag"):
                resolve_artifact_destinations(layers, categories=["  "], project_root=root)
            self.assertEqual(
                [s["id"] for s in resolve_knowledge_sources(layers, scopes="product", project_root=root)["sources"]],
                ["scoped-src", "gdocs-src", "blocked-src"],
            )
            # include_general=False without scopes excludes untagged general sources
            self.assertEqual(
                resolve_knowledge_sources(layers, include_general=False, project_root=root)["sources"],
                [],
            )

            src_by_id = {s["id"]: s for s in resolve_knowledge_sources(layers, project_root=root)["sources"]}
            # Kind mismatch: MCP source with CLI-only `gh` stays unknown (None), not True
            self.assertIsNone(src_by_id["scoped-src"]["available"])
            # CLI external_service honors clis.gdocs = False
            self.assertFalse(src_by_id["gdocs-src"]["available"])
            # Service whose invoke is ignored reports ignored=True, available=False
            self.assertTrue(src_by_id["blocked-src"]["ignored"])
            self.assertFalse(src_by_id["blocked-src"]["available"])

            # Active destination with ignored tool forces requires_confirmation=True even with mode="auto"
            prd_html = resolve_artifact_destinations(
                layers, categories="prd", artifact_format="html", project_root=root
            )
            self.assertEqual([d["id"] for d in prd_html["destinations"]], ["dual-format"])
            prd_md = resolve_artifact_destinations(
                layers, categories="prd", artifact_format="markdown", project_root=root
            )
            md_by_id = {d["id"]: d for d in prd_md["destinations"]}
            self.assertEqual(set(md_by_id), {"dual-format", "ignored-auto"})
            self.assertTrue(md_by_id["ignored-auto"]["ignored"])
            self.assertFalse(md_by_id["ignored-auto"]["available"])
            self.assertTrue(md_by_id["ignored-auto"]["requires_confirmation"])
            # artifact_format="both" returns all matching destinations
            self.assertEqual(
                len(
                    resolve_artifact_destinations(layers, categories="prd", artifact_format="both", project_root=root)[
                        "destinations"
                    ]
                ),
                2,
            )

            # Higher-layer override clearing `for = []` on an active destination fails loudly
            with self.assertRaisesRegex(ConfigError, "non-empty `for`"):
                resolve_artifact_destinations(
                    (*layers, {"core": {"artifact_destinations": {"dual-format": {"for": []}}}})
                )

            # Malformed core.tooling.ignore raises ConfigError (does not fail open)
            with self.assertRaisesRegex(ConfigError, "core.tooling.ignore"):
                resolve_knowledge_sources(
                    (
                        {
                            "core": {
                                "tooling": {"ignore": 123},
                                "knowledge_sources": {"a": {"kind": "url", "target": "https://x"}},
                            }
                        },
                    )
                )

            # expand_config_path edge cases: ~/..., ~\..., unexpanded ~user/..., {project-root} when root is None
            home_str = Path.home().as_posix()
            self.assertEqual(expand_config_path("~/vault", project_root=root), f"{home_str}/vault")
            self.assertEqual(expand_config_path("~\\vault", project_root=root), f"{home_str}/vault")
            self.assertEqual(expand_config_path("{project-root}/docs", project_root=None), "{project-root}/docs")
            unknown_user = expand_config_path("~bmad_nonexistent_user_xyz/vault", project_root=root)
            self.assertTrue(unknown_user.startswith("~bmad_nonexistent_user_xyz"))


if __name__ == "__main__":
    unittest.main()
