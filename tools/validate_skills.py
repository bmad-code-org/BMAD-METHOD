#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "markdown-it-py>=3",
#   "pydantic>=2",
#   "pyyaml>=6.0.2,<7",
#   "tree-sitter>=0.23",
#   "tree-sitter-bash>=0.23",
# ]
# ///
"""Deterministic Skill Validator

Validates 13 deterministic rules across skill directories.
Acts as a fast first-pass complement to the inference-based skill validator.

What it checks:
- SKILL-01: SKILL.md exists
- SKILL-02: SKILL.md frontmatter has name
- SKILL-03: SKILL.md frontmatter has description
- SKILL-04: name format (lowercase, hyphens, no forbidden substrings; `bmod-` for a module record)
- SKILL-05: name matches directory basename
- SKILL-06: description quality (length, "Use when"/"Use if"; the fixed text for a module record)
- SKILL-07: SKILL.md has body content after frontmatter
- SKILL-08: SKILL.md frontmatter parses as a YAML mapping with string name and description
- PATH-02: no installed_path variable
- PATH-06: script calls use {skill-root}, not a bare scripts/ path
- PATH-07: {project-root} and {skill-root} arguments in uv run calls are double-quoted
- SEQ-02: no time estimates
- TPL-01: template files must not contain render-time {{ config.* }} / {{ workflow.* }} / {{ agent.* }} expressions
- CATALOG-01: bundled modules under skills/ match skills/core-tools/bmad/assets/modules.toml

Usage:
  uv run --python 3.11 tools/validate_skills.py                    # All skills, human-readable
  uv run --python 3.11 tools/validate_skills.py path/to/skill-dir  # Single skill
  uv run --python 3.11 tools/validate_skills.py --strict           # Exit 1 on HIGH+ findings
  uv run --python 3.11 tools/validate_skills.py --json             # JSON output
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from typing import Annotated

import tree_sitter_bash as tsbash
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator
from tree_sitter import Language, Node, Parser

sys.dont_write_bytecode = True

TOOLS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(TOOLS_DIR)
SRC_DIR = os.path.join(PROJECT_ROOT, "skills")
if TOOLS_DIR not in sys.path:
    sys.path.insert(0, TOOLS_DIR)
sys.path.insert(0, os.path.join(SRC_DIR, "core-tools", "bmad", "scripts"))
import frontmatter  # noqa: E402
from _common import reconfigure_stdio  # noqa: E402
from _markdown import extract_non_fenced_code, iter_fenced_blocks, strip_fenced_code_blocks  # noqa: E402

# JS RegExp#toString() forms — Python's re.Pattern repr is not load-bearing for messages.
NAME_REGEX_DISPLAY = r"/^(?:bmad|bmad-[a-z0-9]+(?:-[a-z0-9]+)*)$/"

NAME_REGEX = re.compile(r"^(?:bmad|bmad-[a-z0-9]+(?:-[a-z0-9]+)*)$")
# A module record: a folder whose bmod.toml has [bmod] and no [skill]. Nobody runs it.
RECORD_NAME_REGEX_DISPLAY = r"/^bmod-[a-z0-9]+(?:-[a-z0-9]+)*$/"
RECORD_NAME_REGEX = re.compile(r"^bmod-[a-z0-9]+(?:-[a-z0-9]+)*$")
RECORD_DESCRIPTION = "Required bmod metadata. Never invoke this skill."
TIME_ESTIMATE_PATTERNS = [
    re.compile(r"takes?\s+\d+\s*min", re.I),
    re.compile(r"~\s*\d+\s*min", re.I),
    re.compile(r"estimated\s+time", re.I),
    re.compile(r"\bETA\b"),
]
TEMPLATE_FILENAME_REGEX = re.compile(r"template", re.I)
COMPILE_TIME_SUB_REGEX = re.compile(
    r"\{\{-?\s*(?:(?:config|workflow|agent)\.|(?:initiative_folder|(?:(?:conversation|document)_)?language_guidance)\b)[^}]*\}\}"
)
INSTALLED_PATH_RE = re.compile(r"installed_path", re.I)
BARE_SCRIPT_RE = re.compile(r"\buv\s+run\b[^`]*?\s(?:\./)?scripts/")
UV_RUN_RE = re.compile(r"\buv\s+run\b")
ROOT_ANCHOR_RE = re.compile(r"\{(?:project-root|skill-root)\}")
SHELL_FENCE_LANGS = {"", "bash", "sh", "zsh", "shell", "console", "pwsh", "powershell", "cmd"}
_BASH_PARSER = Parser(Language(tsbash.language()))
USE_WHEN_RE = re.compile(r"use\s+when\b", re.I)
USE_IF_RE = re.compile(r"use\s+if\b", re.I)
DEPRECATED_RE = re.compile(r"^\s*deprecated\b", re.I)

SKIP_DIRS = {"node_modules", ".git", ".eval-results"}
SCAN_EXTENSIONS = {".md", ".yaml", ".yml"}

SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}


# --- Output Escaping ---


def escape_annotation(s: str) -> str:
    return s.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def escape_table_cell(s: str) -> str:
    return str(s).replace("|", "\\|")


def _relpath(to_path: str, start: str) -> str:
    # A reported path is a repo path: "/" on every platform.
    rel = os.path.relpath(to_path, start).replace(os.sep, "/")
    return "" if rel == "." else rel


def _finding(
    rule: str,
    title: str,
    severity: str,
    file: str,
    detail: str,
    fix: str,
    line: int | None = None,
) -> dict:
    item = {
        "rule": rule,
        "title": title,
        "severity": severity,
        "file": file,
        "detail": detail,
        "fix": fix,
    }
    if line is not None:
        item["line"] = line
    return item


# --- Frontmatter Parsing ---


def frontmatter_fields(content: str) -> dict:
    """The frontmatter's fields as text, or {} when there are none or they are not YAML."""
    try:
        return frontmatter.load(frontmatter.split(content)[0])
    except ValueError:
        return {}


def skill_frontmatter(content: str) -> tuple[dict | None, tuple[str, int | None] | None]:
    """Read SKILL.md frontmatter as the skills CLI and agents do. Return (fields, (detail, line) or None).

    Fields are typed, an absent value as ""; they are {} with no frontmatter block, which is left to SKILL-02
    and SKILL-03, and None when the block is not a YAML mapping."""
    try:
        block = frontmatter.split(content)[0]
    except ValueError:
        return {}, None
    try:
        fields = frontmatter.load(block, typed=True)
    except ValueError as error:
        cause = error.__cause__
        if cause is None:
            return None, ("Frontmatter must be a YAML mapping.", None)
        mark = getattr(cause, "problem_mark", None)
        line = mark.line + 2 if mark is not None else None  # the block starts on the line after `---`
        problem = getattr(cause, "problem", None) or str(cause).splitlines()[0]
        return None, (f"Frontmatter is not valid YAML: {problem}.", line)
    fields = {key: "" if value is None else value for key, value in fields.items()}
    for key in ("name", "description"):  # a block scalar's final newline is not part of it
        if isinstance(fields.get(key), str):
            fields[key] = fields[key].rstrip("\n")
    for key in ("name", "description"):
        value = fields.get(key, "")
        if not isinstance(value, str):
            return fields, (f"Frontmatter `{key}` must be a string, got {type(value).__name__}.", None)
    return fields, None


# --- Safe File Reading ---


def safe_read_file(file_path: str, findings: list[dict], rel_file: str | None) -> str | None:
    try:
        with open(file_path, encoding="utf-8-sig", errors="replace", newline="") as f:
            return f.read()
    except OSError as error:
        findings.append(
            _finding(
                "READ-ERR",
                "File Read Error",
                "MEDIUM",
                rel_file or os.path.basename(file_path),
                f"Cannot read file: {error}",
                "Check file permissions and ensure the file exists.",
            )
        )
        return None


# --- Code Block Stripping & Bash AST Checking ---


def strip_code_blocks(content: str) -> str:
    return strip_fenced_code_blocks(content)


def _node_text(node: Node, src: bytes) -> str:
    return src[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _is_uv_run_command(cmd_node: Node, src: bytes) -> bool:
    """Return True when a tree-sitter `command` node invokes `uv run`."""
    words: list[str] = []
    for child in cmd_node.named_children:
        if child.type in ("variable_assignment", "file_redirect", "heredoc_redirect"):
            continue
        words.append(_node_text(child, src))
    return any(words[i] == "uv" and words[i + 1] == "run" for i in range(len(words) - 1))


def _check_shell_arg(node: Node, src: bytes, bad: list[tuple[int, str]]) -> None:
    """Inspect one shell argument/destination/value node for unquoted root anchors."""
    if node.type == "string":
        # Double-quoted string: valid itself, but still check nested $(...) substitutions.
        _check_substitutions(node, src, bad)
        return
    if node.type == "concatenation":
        children = node.named_children
        if (
            len(children) == 2
            and children[0].type == "word"
            and children[1].type == "string"
            and _node_text(children[0], src).endswith("=")
            and not ROOT_ANCHOR_RE.search(_node_text(children[0], src))
        ):
            _check_substitutions(children[1], src, bad)
            return
    if node.type in ("command_substitution", "process_substitution"):
        _check_all_commands(node, src, bad)
        return
    text = _node_text(node, src)
    if ROOT_ANCHOR_RE.search(text):
        bad.append((node.start_point.row, text))


def _check_substitutions(node: Node, src: bytes, bad: list[tuple[int, str]]) -> None:
    """Check commands inside any nested `$(...)` or `<(...)` substitutions."""
    for child in node.named_children:
        if child.type in ("command_substitution", "process_substitution"):
            _check_all_commands(child, src, bad)
        else:
            _check_substitutions(child, src, bad)


def _check_command_node(cmd_node: Node, src: bytes, bad: list[tuple[int, str]]) -> None:
    """Check every argument, assignment value, and redirect attached to a command node."""
    for child in cmd_node.named_children:
        if child.type == "variable_assignment":
            val = child.child_by_field_name("value")
            if val is not None:
                _check_shell_arg(val, src, bad)
        elif child.type == "file_redirect":
            dest = child.child_by_field_name("destination")
            if dest is not None:
                _check_shell_arg(dest, src, bad)
        elif child.type != "heredoc_redirect":
            _check_shell_arg(child, src, bad)


def _check_all_commands(root: Node, src: bytes, bad: list[tuple[int, str]]) -> None:
    """Check every command and redirect nested inside a substitution subtree."""
    if root.type == "command":
        _check_command_node(root, src, bad)
        return
    if root.type == "file_redirect":
        dest = root.child_by_field_name("destination")
        if dest is not None:
            _check_shell_arg(dest, src, bad)
        return
    for child in root.named_children:
        _check_all_commands(child, src, bad)


def _walk_uv_run_nodes(node: Node, src: bytes, bad: list[tuple[int, str]]) -> None:
    """Walk a parsed Bash AST and check every `uv run` command (plus its redirects)."""
    if node.type == "redirected_statement":
        body = node.child_by_field_name("body")
        if body is not None and body.type == "command" and _is_uv_run_command(body, src):
            _check_command_node(body, src, bad)
            for child in node.named_children:
                if child.type == "file_redirect":
                    dest = child.child_by_field_name("destination")
                    if dest is not None:
                        _check_shell_arg(dest, src, bad)
            return
    if node.type == "command" and _is_uv_run_command(node, src):
        _check_command_node(node, src, bad)
        return
    for child in node.named_children:
        _walk_uv_run_nodes(child, src, bad)


def _unquoted_root_tokens(cmd: str) -> list[tuple[int, str]]:
    """Return `(0-based row, token)` for each `{project-root}`/`{skill-root}` token in a `uv run` command not double-quoted."""
    if not UV_RUN_RE.search(cmd) or not ROOT_ANCHOR_RE.search(cmd):
        return []
    src = cmd.encode("utf-8")
    tree = _BASH_PARSER.parse(src)
    bad: list[tuple[int, str]] = []
    _walk_uv_run_nodes(tree.root_node, src, bad)
    return bad


def find_unquoted_root_in_uv_run(content: str) -> list[tuple[int, str]]:
    """Return (1-based line, token) for unquoted {project-root}/{skill-root} arguments in uv run commands."""
    hits: list[tuple[int, str]] = []

    for block in iter_fenced_blocks(content):
        if block.lang in SHELL_FENCE_LANGS:
            for row, tok in _unquoted_root_tokens(block.body):
                hits.append((block.body_start_line + row, tok))

    inline_spans, prose_lines = extract_non_fenced_code(content)
    for span in inline_spans:
        for row, tok in _unquoted_root_tokens(span.content):
            hits.append((span.line + row, tok))
    for line_num, line in prose_lines:
        for row, tok in _unquoted_root_tokens(line):
            hits.append((line_num + row, tok))

    hits.sort(key=lambda item: item[0])
    return hits


# --- Skill Discovery ---


def _raise_walk_error(error: OSError) -> None:
    raise error


def discover_skill_dirs(root_dirs: list[str]) -> list[str]:
    skill_dirs: list[str] = []
    for root_dir in root_dirs:
        if not os.path.exists(root_dir):
            continue
        for current_dir, dirs, files in os.walk(root_dir, onerror=_raise_walk_error):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(current_dir, d)))
            if current_dir != root_dir and "SKILL.md" in files:
                # A SKILL.md further down is a template the skill emits, not a skill.
                skill_dirs.append(current_dir)
                dirs.clear()
    skill_dirs.sort()
    return skill_dirs


# --- File Collection ---


def collect_skill_files(skill_dir: str, findings: list[dict]) -> list[str]:
    files: list[str] = []

    def on_error(error: OSError) -> None:
        bad_dir = error.filename or skill_dir
        rel_file = _relpath(bad_dir, skill_dir)
        findings.append(
            _finding(
                "READ-ERR",
                "File Read Error",
                "MEDIUM",
                rel_file or os.path.basename(bad_dir),
                f"Cannot read file: {error}",
                "Check file permissions and ensure the file exists.",
            )
        )

    for current_dir, dirs, filenames in os.walk(skill_dir, onerror=on_error):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not os.path.islink(os.path.join(current_dir, d)))
        for name in sorted(filenames):
            if name in SKIP_DIRS:
                continue
            full_path = os.path.join(current_dir, name)
            if not os.path.islink(full_path) and os.path.isfile(full_path):
                files.append(full_path)
    return files


# --- Rule Checks ---


def is_module_record(skill_dir: str) -> bool:
    try:
        with open(os.path.join(skill_dir, "bmod.toml"), encoding="utf-8-sig") as handle:
            data = tomllib.loads(handle.read())
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return False
    return "bmod" in data and "skill" not in data


def validate_skill(skill_dir: str) -> list[dict]:
    findings: list[dict] = []
    dir_name = os.path.basename(skill_dir)
    skill_md_path = os.path.join(skill_dir, "SKILL.md")

    all_files = collect_skill_files(skill_dir, findings)

    if not os.path.exists(skill_md_path):
        findings.append(
            _finding(
                "SKILL-01",
                "SKILL.md Must Exist",
                "CRITICAL",
                "SKILL.md",
                "SKILL.md not found in skill directory.",
                "Create SKILL.md as the skill entrypoint.",
            )
        )
        return findings

    skill_content = safe_read_file(skill_md_path, findings, "SKILL.md")
    if skill_content is None:
        return findings
    skill_fm, yaml_error = skill_frontmatter(skill_content)
    if yaml_error is not None:
        detail, line = yaml_error
        findings.append(
            _finding(
                "SKILL-08",
                "SKILL.md Frontmatter Must Be Valid YAML",
                "CRITICAL",
                "SKILL.md",
                detail,
                "Fix the frontmatter so a YAML parser reads it: in a single-quoted value, write an apostrophe as `''`.",
                line,
            )
        )

    if skill_fm is not None and "name" not in skill_fm:
        findings.append(
            _finding(
                "SKILL-02",
                "SKILL.md Must Have name in Frontmatter",
                "CRITICAL",
                "SKILL.md",
                "Frontmatter is missing the `name` field.",
                "Add `name: <skill-name>` to the frontmatter.",
            )
        )
    elif skill_fm and skill_fm["name"] == "":
        findings.append(
            _finding(
                "SKILL-02",
                "SKILL.md Must Have name in Frontmatter",
                "CRITICAL",
                "SKILL.md",
                "Frontmatter `name` field is empty.",
                "Set `name` to the skill directory name (kebab-case).",
            )
        )

    if skill_fm is not None and "description" not in skill_fm:
        findings.append(
            _finding(
                "SKILL-03",
                "SKILL.md Must Have description in Frontmatter",
                "CRITICAL",
                "SKILL.md",
                "Frontmatter is missing the `description` field.",
                "Add `description: <what it does and when to use it>` to the frontmatter.",
            )
        )
    elif skill_fm and skill_fm["description"] == "":
        findings.append(
            _finding(
                "SKILL-03",
                "SKILL.md Must Have description in Frontmatter",
                "CRITICAL",
                "SKILL.md",
                "Frontmatter `description` field is empty.",
                "Add a description stating what the skill does and when to use it.",
            )
        )

    name = (skill_fm or {}).get("name")
    name = name if isinstance(name, str) else None
    description = (skill_fm or {}).get("description")
    description = description if isinstance(description, str) else None

    dmi = (skill_fm or {}).get("disable-model-invocation")
    is_manual = dmi is True or dmi == "true"
    is_deprecated = bool(description and DEPRECATED_RE.search(description))
    is_record = is_module_record(skill_dir)
    name_regex = RECORD_NAME_REGEX if is_record else NAME_REGEX
    name_display = RECORD_NAME_REGEX_DISPLAY if is_record else NAME_REGEX_DISPLAY

    if name and not name_regex.search(name):
        findings.append(
            _finding(
                "SKILL-04",
                "name Format",
                "HIGH",
                "SKILL.md",
                f'name "{name}" does not match pattern: {name_display}',
                "Rename to comply with lowercase letters, numbers, and hyphens only (max 64 chars).",
            )
        )

    if name and name != dir_name:
        findings.append(
            _finding(
                "SKILL-05",
                "name Must Match Directory Name",
                "HIGH",
                "SKILL.md",
                f'name "{name}" does not match directory name "{dir_name}".',
                f'Change name to "{dir_name}" or rename the directory.',
            )
        )

    if description:
        if len(description) > 1024:
            findings.append(
                _finding(
                    "SKILL-06",
                    "description Quality",
                    "MEDIUM",
                    "SKILL.md",
                    f"description is {len(description)} characters (max 1024).",
                    "Shorten the description to 1024 characters or less.",
                )
            )

        if is_record:
            if description != RECORD_DESCRIPTION:
                findings.append(
                    _finding(
                        "SKILL-06",
                        "description Quality",
                        "MEDIUM",
                        "SKILL.md",
                        f'a module record\'s description must be exactly "{RECORD_DESCRIPTION}"',
                        "Replace the description with the fixed text.",
                    )
                )
        elif (
            not is_deprecated
            and not is_manual
            and not USE_WHEN_RE.search(description)
            and not USE_IF_RE.search(description)
        ):
            findings.append(
                _finding(
                    "SKILL-06",
                    "description Quality",
                    "MEDIUM",
                    "SKILL.md",
                    'description does not contain "Use when" or "Use if" trigger phrase.',
                    'Append a "Use when..." clause to explain when to invoke this skill.',
                )
            )

    try:
        body = frontmatter.split(skill_content)[1]
    except ValueError as error:
        body = "" if "not terminated" in str(error) else skill_content
    if body.strip() == "":
        findings.append(
            _finding(
                "SKILL-07",
                "SKILL.md Must Have Body Content",
                "HIGH",
                "SKILL.md",
                "SKILL.md has no content after frontmatter. L2 instructions are required.",
                "Add markdown body with skill instructions after the closing ---.",
            )
        )

    for file_path in all_files:
        ext = os.path.splitext(file_path)[1]
        if ext not in SCAN_EXTENSIONS:
            continue

        rel_file = _relpath(file_path, skill_dir)
        content = safe_read_file(file_path, findings, rel_file)
        if content is None:
            continue

        if "installed_path" in frontmatter_fields(content):
            findings.append(
                _finding(
                    "PATH-02",
                    "No installed_path Variable",
                    "HIGH",
                    rel_file,
                    "Frontmatter contains `installed_path:` key.",
                    "Remove `installed_path` from frontmatter. Use relative paths instead.",
                )
            )

        stripped = strip_code_blocks(content)
        for i, line in enumerate(stripped.split(os.linesep)):
            if INSTALLED_PATH_RE.search(line):
                findings.append(
                    _finding(
                        "PATH-02",
                        "No installed_path Variable",
                        "HIGH",
                        rel_file,
                        "`installed_path` reference found in content.",
                        "Remove all installed_path usage. Use relative paths (`./path` or `../path`) instead.",
                        line=i + 1,
                    )
                )

        # Unstripped: script calls usually sit in code blocks.
        for i, line in enumerate(content.split(os.linesep)):
            if BARE_SCRIPT_RE.search(line):
                findings.append(
                    _finding(
                        "PATH-06",
                        "Script Calls Must Use {skill-root}",
                        "HIGH",
                        rel_file,
                        "`uv run scripts/...` resolves from the working directory, not the skill.",
                        'Call the script as `uv run "{skill-root}/scripts/..."`.',
                        line=i + 1,
                    )
                )

        for line_num, tok in find_unquoted_root_in_uv_run(content):
            findings.append(
                _finding(
                    "PATH-07",
                    "Quote Path Arguments in Shell Commands",
                    "HIGH",
                    rel_file,
                    f"`{tok}` in a `uv run` call is not wrapped in double quotes; paths with spaces will split.",
                    'Wrap the complete `{project-root}` or `{skill-root}` argument in double quotes, e.g. `"{skill-root}/scripts/..."` or `"{project-root}"`.',
                    line=line_num,
                )
            )

    for file_path in all_files:
        ext = os.path.splitext(file_path)[1]
        if ext not in SCAN_EXTENSIONS:
            continue

        rel_file = _relpath(file_path, skill_dir)
        content = safe_read_file(file_path, findings, rel_file)
        if content is None:
            continue
        stripped = strip_code_blocks(content)

        for i, line in enumerate(stripped.split(os.linesep)):
            for pattern in TIME_ESTIMATE_PATTERNS:
                if pattern.search(line):
                    findings.append(
                        _finding(
                            "SEQ-02",
                            "No Time Estimates",
                            "LOW",
                            rel_file,
                            f'Time estimate pattern found: "{line.strip()}"',
                            "Remove time estimates — AI execution speed varies too much.",
                            line=i + 1,
                        )
                    )
                    break

    for file_path in all_files:
        if os.path.splitext(file_path)[1] != ".md":
            continue
        base = os.path.basename(file_path)
        if not TEMPLATE_FILENAME_REGEX.search(base):
            continue

        rel_file = _relpath(file_path, skill_dir)
        content = safe_read_file(file_path, findings, rel_file)
        if content is None:
            continue

        for i, line in enumerate(content.split(os.linesep)):
            match = COMPILE_TIME_SUB_REGEX.search(line)
            if match:
                findings.append(
                    _finding(
                        "TPL-01",
                        "Template files must not contain render-time expressions",
                        "HIGH",
                        rel_file,
                        f"Template file contains render-time expression `{match.group(0)}` — this would be baked at render time and leak a machine-local value into every spec produced from the template.",
                        "Remove the render-time expression from the artifact template. Use single-curly `{var}` if the value should be resolved at LLM runtime by the consumer of the generated spec.",
                        line=i + 1,
                    )
                )

    return findings


BUNDLED_SOURCE_PREFIX = "github:bmad-code-org/BMAD-METHOD/skills/"
NonEmptyStr = Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)]


class ModuleCatalogEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    code: NonEmptyStr
    name: NonEmptyStr
    summary: NonEmptyStr
    best_for: NonEmptyStr
    source: NonEmptyStr
    record_folder: NonEmptyStr
    docs_url: NonEmptyStr
    tier: NonEmptyStr
    replaces: list[NonEmptyStr] | None = None

    @field_validator("source")
    @classmethod
    def _validate_source(cls, value: str) -> str:
        if not value.startswith("github:"):
            raise ValueError(f"source {value!r} must start with 'github:'")
        return value

    @field_validator("docs_url")
    @classmethod
    def _validate_docs_url(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError(f"docs_url {value!r} must start with 'https://'")
        return value


class ModuleCatalog(BaseModel):
    model_config = ConfigDict(extra="allow")

    modules: list[ModuleCatalogEntry] = Field(min_length=1)


# Resolve postponed annotations even when loaded dynamically via importlib without sys.modules registration.
ModuleCatalogEntry.model_rebuild(_types_namespace={"NonEmptyStr": NonEmptyStr})
ModuleCatalog.model_rebuild(_types_namespace={"ModuleCatalogEntry": ModuleCatalogEntry})


def _format_pydantic_loc(loc: tuple[str | int, ...]) -> str:
    parts: list[str] = []
    for seg in loc:
        if isinstance(seg, int):
            if parts:
                parts[-1] = f"{parts[-1]}[{seg}]"
            else:
                parts.append(f"[{seg}]")
        else:
            parts.append(str(seg))
    return ".".join(parts) or "modules.toml"


def validate_module_catalog(bmad_skill_dir: str, src_dir: str) -> list[dict]:
    """Validate `skills/core-tools/bmad/assets/modules.toml` schema and bundled-module parity."""
    findings: list[dict] = []
    rel_file = "assets/modules.toml"
    catalog_path = os.path.join(bmad_skill_dir, "assets", "modules.toml")
    if not os.path.isfile(catalog_path):
        findings.append(
            _finding(
                "CATALOG-01",
                "Module Catalog Missing or Invalid",
                "HIGH",
                rel_file,
                "Expected official module catalog at skills/core-tools/bmad/assets/modules.toml.",
                "Create skills/core-tools/bmad/assets/modules.toml listing all bundled and partner modules.",
            )
        )
        return findings

    try:
        with open(catalog_path, encoding="utf-8-sig") as fh:
            data = tomllib.loads(fh.read())
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        findings.append(
            _finding(
                "CATALOG-01",
                "Module Catalog Missing or Invalid",
                "HIGH",
                rel_file,
                f"Cannot parse modules.toml: {error}",
                "Fix the TOML syntax in skills/core-tools/bmad/assets/modules.toml.",
            )
        )
        return findings

    try:
        catalog = ModuleCatalog.model_validate(data)
    except ValidationError as exc:
        for err in exc.errors():
            loc = _format_pydantic_loc(err["loc"])
            msg = err["msg"].removeprefix("Value error, ")
            findings.append(
                _finding(
                    "CATALOG-01",
                    "Module Catalog Schema Error",
                    "HIGH",
                    rel_file,
                    f"{loc}: {msg}.",
                    "Fix the invalid field in skills/core-tools/bmad/assets/modules.toml.",
                )
            )
        return findings

    catalog_by_code: dict[str, ModuleCatalogEntry] = {}
    for entry in catalog.modules:
        if entry.code in catalog_by_code:
            findings.append(
                _finding(
                    "CATALOG-01",
                    "Duplicate Module Catalog Code",
                    "HIGH",
                    rel_file,
                    f"Module code {entry.code!r} appears more than once in modules.toml.",
                    "Keep one [[modules]] entry per module code.",
                )
            )
            continue
        catalog_by_code[entry.code] = entry

    bundled: dict[str, list[tuple[str, str, str]]] = {}
    if os.path.isdir(src_dir):
        for root_dir, dirs, files in os.walk(src_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            if "bmod.toml" not in files:
                continue
            bmod_path = os.path.join(root_dir, "bmod.toml")
            try:
                with open(bmod_path, encoding="utf-8-sig") as fh:
                    bmod_data = tomllib.loads(fh.read())
            except (OSError, UnicodeError, tomllib.TOMLDecodeError):
                continue
            bmod_table = bmod_data.get("bmod")
            if not isinstance(bmod_table, dict):
                continue
            code = bmod_table.get("code")
            update_source = bmod_table.get("update_source")
            if isinstance(code, str) and isinstance(update_source, str):
                rel_bmod = os.path.relpath(bmod_path, src_dir).replace("\\", "/")
                bundled.setdefault(code, []).append((update_source, os.path.basename(root_dir), rel_bmod))

    for code, records in sorted(bundled.items()):
        if len(records) > 1:
            paths = ", ".join(rel_bmod for _src, _folder, rel_bmod in records)
            findings.append(
                _finding(
                    "CATALOG-01",
                    "Duplicate Bundled Module Code",
                    "HIGH",
                    rel_file,
                    f"Bundled module code {code!r} is declared by multiple bmod.toml files: {paths}.",
                    "Give each bundled module a unique [bmod].code.",
                )
            )
        entry = catalog_by_code.get(code)
        if entry is None:
            for _update_source, record_folder, _rel_bmod in records:
                findings.append(
                    _finding(
                        "CATALOG-01",
                        "Bundled Module Missing From Catalog",
                        "HIGH",
                        rel_file,
                        f"Bundled module {code!r} ({record_folder}) is missing from modules.toml.",
                        f"Add a [[modules]] entry for {code!r} in skills/core-tools/bmad/assets/modules.toml.",
                    )
                )
            continue
        for update_source, record_folder, _rel_bmod in records:
            if entry.source != update_source:
                findings.append(
                    _finding(
                        "CATALOG-01",
                        "Bundled Module Catalog Source Mismatch",
                        "HIGH",
                        rel_file,
                        f"Module {code!r} source {entry.source!r} does not match bmod.toml update_source {update_source!r}.",
                        "Align modules.toml source with the module's bmod.toml update_source.",
                    )
                )
            if entry.record_folder != record_folder:
                findings.append(
                    _finding(
                        "CATALOG-01",
                        "Bundled Module Catalog Record Folder Mismatch",
                        "HIGH",
                        rel_file,
                        f"Module {code!r} record_folder {entry.record_folder!r} does not match folder {record_folder!r}.",
                        "Align modules.toml record_folder with the module record directory name.",
                    )
                )

    for code, entry in sorted(catalog_by_code.items()):
        if entry.source.startswith(BUNDLED_SOURCE_PREFIX) and code not in bundled:
            findings.append(
                _finding(
                    "CATALOG-01",
                    "Stale Bundled Module Catalog Entry",
                    "HIGH",
                    rel_file,
                    f"Module {code!r} points to {entry.source!r}, but no matching bundled module exists under skills/.",
                    "Remove the stale entry or point source to its external repository.",
                )
            )

    return findings


# --- Output Formatting ---


def format_human_readable(
    results: list[dict],
    project_root: str,
    src_dir: str,
    strict: bool,
    json_output: bool,
    github_actions: bool,
) -> tuple[str, bool]:
    output: list[str] = []
    total_findings = 0
    severity_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}

    mode = "STRICT (exit 1 on HIGH+)" if strict else "WARNING (exit 0)"
    if json_output:
        mode += " + JSON"
    output.extend(
        [
            f"\nValidating skills in: {src_dir}",
            f"Mode: {mode}\n",
        ]
    )

    total_skills = 0
    skills_with_findings = 0

    for result in results:
        skill_dir = result["skillDir"]
        findings = result["findings"]
        total_skills += 1
        rel_dir = _relpath(skill_dir, project_root)

        if findings:
            skills_with_findings += 1
            output.append(f"\n{rel_dir}")

            for f in findings:
                total_findings += 1
                severity_counts[f["severity"]] += 1
                location = f" (line {f['line']})" if f.get("line") else ""
                output.extend(
                    [
                        f"  [{f['severity']}] {f['rule']} — {f['title']}",
                        f"    File: {f['file']}{location}",
                        f"    {f['detail']}",
                    ]
                )

                if github_actions:
                    abs_file = os.path.join(skill_dir, f["file"])
                    gh_file = _relpath(abs_file, project_root)
                    line = f.get("line") or 1
                    level = "notice" if f["severity"] == "LOW" else "warning"
                    message = escape_annotation(f"{f['rule']}: {f['detail']}")
                    print(f"::{level} file={gh_file},line={line}::{message}")

    output.extend(
        [
            f"\n{'─' * 60}",
            "\nSummary:",
            f"   Skills scanned: {total_skills}",
            f"   Skills with findings: {skills_with_findings}",
            f"   Total findings: {total_findings}",
        ]
    )

    if total_findings > 0:
        output.extend(["", "   | Severity | Count |", "   |----------|-------|"])
        for sev in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
            if severity_counts[sev] > 0:
                output.append(f"   | {sev:<8} | {severity_counts[sev]:>5} |")

    has_high_plus = severity_counts["CRITICAL"] > 0 or severity_counts["HIGH"] > 0

    if total_findings == 0:
        output.append("\n   All skills passed validation!")
    elif strict and has_high_plus:
        output.append("\n   [STRICT MODE] HIGH+ findings found — exiting with failure.")
    elif strict:
        output.append("\n   [STRICT MODE] Only MEDIUM/LOW findings — pass.")
    else:
        output.append("\n   Run with --strict to treat HIGH+ findings as errors.")

    output.append("")

    step_summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if step_summary:
        summary = "## Skill Validation\n\n"
        if total_findings > 0:
            summary += "| Skill | Rule | Severity | File | Detail |\n"
            summary += "|-------|------|----------|------|--------|\n"
            for result in results:
                rel_dir = _relpath(result["skillDir"], project_root)
                for f in result["findings"]:
                    summary += (
                        f"| {escape_table_cell(rel_dir)} | {f['rule']} | {f['severity']} | "
                        f"{escape_table_cell(f['file'])} | {escape_table_cell(f['detail'])} |\n"
                    )
            summary += "\n"
        summary += f"**{total_skills} skills scanned, {total_findings} findings**\n"
        with open(step_summary, "a", encoding="utf-8", newline="\n") as fh:
            fh.write(summary)

    return "\n".join(output), has_high_plus


def format_json(results: list[dict], project_root: str) -> tuple[str, bool]:
    all_findings: list[dict] = []
    for result in results:
        rel_dir = _relpath(result["skillDir"], project_root)
        for f in result["findings"]:
            all_findings.append(
                {
                    "skill": rel_dir,
                    "rule": f["rule"],
                    "title": f["title"],
                    "severity": f["severity"],
                    "file": f["file"],
                    "line": f.get("line") or None,
                    "detail": f["detail"],
                    "fix": f["fix"],
                }
            )

    all_findings.sort(key=lambda item: SEVERITY_ORDER[item["severity"]])
    has_high_plus = any(f["severity"] in ("CRITICAL", "HIGH") for f in all_findings)
    return json.dumps(all_findings, indent=2, ensure_ascii=False), has_high_plus


# --- Main ---


def run(
    project_root: str,
    skill_dir: str | None = None,
    strict: bool = False,
    json_output: bool = False,
) -> int:
    src_dir = os.path.join(project_root, "skills")
    github_actions = bool(os.environ.get("GITHUB_ACTIONS"))

    if skill_dir is not None:
        target = os.path.abspath(skill_dir)
        if not os.path.isdir(target):
            print(f'Error: "{skill_dir}" is not a valid directory.', file=sys.stderr)
            return 2
        skill_dirs = [target]
    else:
        skill_dirs = discover_skill_dirs([src_dir])

    if not skill_dirs:
        print("No skill directories found.", file=sys.stderr)
        return 2

    results = [{"skillDir": d, "findings": validate_skill(d)} for d in skill_dirs]
    bmad_skill_dir = os.path.abspath(os.path.join(src_dir, "core-tools", "bmad"))
    for result in results:
        if os.path.abspath(result["skillDir"]) == bmad_skill_dir:
            result["findings"].extend(validate_module_catalog(bmad_skill_dir, src_dir))

    if json_output:
        output, has_high_plus = format_json(results, project_root)
    else:
        output, has_high_plus = format_human_readable(
            results, project_root, src_dir, strict, json_output, github_actions
        )
    print(output)

    return 1 if strict and has_high_plus else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate skill directories against deterministic rules.")
    parser.add_argument("--strict", action="store_true", help="exit 1 on HIGH+ findings")
    parser.add_argument("--json", action="store_true", dest="json_output", help="JSON output")
    parser.add_argument("skill_dir", nargs="?", default=None, help="single skill directory")
    args = parser.parse_args(argv)
    return run(PROJECT_ROOT, skill_dir=args.skill_dir, strict=args.strict, json_output=args.json_output)


if __name__ == "__main__":
    reconfigure_stdio()
    sys.exit(main())
