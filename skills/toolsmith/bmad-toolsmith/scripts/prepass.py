#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""prepass: the deterministic pre-pass the review lenses read before opening any file.

One skill folder in, one JSON object out. Shared checks live in check_skill, imported from this folder,
so every count and finding matches what check_skill.py emits on its own.

shape_hint is inferred, first match wins:
  memory-agent         `_bmad/memory` in SKILL.md, or scripts/wake.py or scripts/init-sanctum.py present
  rendered             SKILL.md calls render_skill.py
  agent                customize.toml has an [agent] table
  single-skill-module  bmod.toml has both [bmod] and [skill]
  multi-skill-module   bmod.toml has [bmod] only (a module record)
  plain-skill          everything else; "unknown" when there is no SKILL.md or customize.toml does not parse

Usage:
  prepass.py <skill-folder>

Output, one JSON object on stdout:
  {"skill", "shape_hint", "files": [{"path", "tokens", "kind"}], "skill_md_tokens", "total_tokens", "token_method",
   "evals_dir", "tests_dir", "skill_path", "triggers": {"path", "exists", "positive", "negative", "error"?},
   "has_customize", "has_scripts", "scripts": [{"path", "has_pep723", "has_test", "has_argparse", "copy_of"?}],
   "description_chars", "has_use_when", "frontmatter_ok", "bmod_kind", "path_findings": [...], "script_findings": [...],
   "long_paragraphs": [{"path", "line", "words", "sentences", "longest_sentence"}], "toml_errors": [{"path", "error"}],
   "help_findings": [{"rule", "location", "detail"}], "customize_findings": [{"rule", "location", "detail"}],
   "repeated_passages": [{"text", "locations": [{"path", "line"}]}]}
  kind is one of entry, prompt, script, test, asset, config, other.
  token_method is "chars/4" (estimated as len(text) // 4).
  Token counts are reported, never judged: no field flags a file for its size.
  bmod_kind is none (no bmod.toml), skill (a module member), record (a record folder), record+skill (a
  single-skill module) or invalid (a file with neither table, or one that does not parse).
  long_paragraphs lists the dense lines of entry, prompt and .md asset files, a Markdown paragraph or bullet being
  one line: past 120 words, holding a sentence past 60 words, or at least 80 words in at least 6 sentences
  (sentences counts clauses joined by a semicolon too). Headings, tables, code fences and frontmatter are skipped.
  customize_findings checks the root customize.toml only (a skill's assets/ may hold templates that do not parse):
    unknown-token             a `{workflow.<key>}` or `{agent.<key>}` token in an entry or prompt file or in
                              customize.toml naming no key of that table (every one, with no customize.toml); in a
                              rendered skill also any `workflow.<key>` or `agent.<key>` inside a Jinja `{{ }}` or
                              `{% %}` construct, outside its string literals, unless the same file binds that name
                              (`{% for workflow in ... %}`, `{% set agent = ... %}`)
    unread-key                a [workflow] key no file outside customize.toml names: not as `{workflow.<key>}`, not
                              in a Jinja `{{ }}` or `{% %}` construct, not in a script or by its bare name
    persona-in-workflow       `identity`, `communication_style`, or `principles` declared under `[workflow]`
    unknown-agent-key         a key under `[agent]` not listed in standards.md
    missing-resolver-call     a non-rendered skill with customize.toml whose prompt files never call resolve_customization.py
    mixed-id-keys             an array-of-tables mixing `code` and `id` across its entries
    jinja-without-renderer    Jinja `{{ }}` or `{% %}` outside fences, inline code spans, and `{% raw %}` in a
                              non-rendered skill
    template-has-runtime-vars in a rendered skill or agent, a file whose name contains `template` carrying
                              `config.*`, `workflow.*`, or `agent.*` inside a Jinja construct
    entry-without-id          an array-of-tables entry with neither `code` nor `id`
    boolean-toggle            a true or false value, outside array-of-tables entries (where it is data) and
                              standard [workflow] execution-mode switches (`interactive`, `orchestrator`)
    agent-missing-field       [agent] without `name`, `title` or `icon`
    menu-item-target          an [[agent.menu]] item with both or neither of `skill` and `prompt`
  location is "<path>:<line>"; a key's line is found inside its own table. Nothing is reported when customize.toml does not parse; toml_errors has it.
  repeated_passages groups near-identical sentences (at least 8 words, outside code fences) found in two or
  more entry or prompt files; text is the first one, locations every place it appears.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from check_skill import scan_paths, scan_prepass, scan_scripts  # noqa: E402


def build(root: Path) -> dict:
    pre = scan_prepass(root, strict_read=True)
    scripts_result = scan_scripts(root)
    return {
        "skill": pre["skill"],
        "shape_hint": pre["shape_hint"],
        "files": pre["files"],
        "skill_md_tokens": pre["skill_md_tokens"],
        "total_tokens": pre["total_tokens"],
        "token_method": pre["token_method"],
        "evals_dir": pre["evals_dir"],
        "tests_dir": pre["tests_dir"],
        "skill_path": pre["skill_path"],
        "triggers": pre["triggers"],
        "has_customize": pre["has_customize"],
        "has_scripts": pre["has_scripts"],
        "scripts": [
            {
                "path": s["path"],
                "has_pep723": s["has_pep723"],
                "has_test": s["has_test"],
                "has_argparse": s["has_argparse"],
                **({"copy_of": s["copy_of"]} if "copy_of" in s else {}),
            }
            for s in scripts_result["scripts"]
        ],
        "description_chars": pre["description_chars"],
        "has_use_when": pre["has_use_when"],
        "frontmatter_ok": pre["frontmatter_ok"],
        "bmod_kind": pre["bmod_kind"],
        "toml_errors": pre["toml_errors"],
        "help_findings": pre["help_findings"],
        "path_findings": scan_paths(root)["findings"],
        "script_findings": scripts_result["findings"],
        "long_paragraphs": pre["long_paragraphs"],
        "customize_findings": pre["customize_findings"],
        "repeated_passages": pre["repeated_passages"],
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill", type=Path, help="skill folder to analyze")
    args = p.parse_args(argv)
    root = args.skill.expanduser().resolve()
    if not root.is_dir():
        p.error(f"not a directory: {args.skill}")
    try:
        result = build(root)
    except OSError as exc:
        print(f"prepass: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
