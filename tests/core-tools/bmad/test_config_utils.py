import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "skills/core-tools/bmad/scripts"))

from unittest import mock

from config_utils import (  # noqa: E402
    ConfigError,
    central_config_layers,
    load_central_config,
    load_customization,
    load_toml,
    parse_model_entries,
    parse_model_list,
    resolve_capabilities,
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


if __name__ == "__main__":
    unittest.main()
