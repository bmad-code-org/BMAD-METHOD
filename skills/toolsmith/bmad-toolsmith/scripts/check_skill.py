#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""check_skill: run Toolsmith's deterministic validation suite on a skill, module folder, or repo.

Detects old-format modules first, then checks frontmatter/layout/TODOs/memory-agent scripts, path conventions,
script hygiene, TOML syntax, and pre-pass advisories/metrics on every skill under <target>, compares module
config reads against declared [bmod] config questions and defaults, optionally runs each skill's unittest
suite (--run-tests), and validates bmod.toml manifests through the installed bmad skill's validator.

Usage:
  check_skill.py <target> [--project-root <folder>] [--root <skills-dir> ...]
                 [--any-name | --outside-bmad] [--allow RULE ...] [--run-tests]

Output, one JSON object on stdout:
  {"ok": bool, "target": str, "legacy_module": bool, "message": str|null,
   "skills": [{"skill", "path", "evals_dir", "tests_dir", "shape_hint", "bmod_kind",
               "skill_md_tokens", "description_chars", "triggers",
               "init_findings": [...], "path_findings": [...], "script_findings": [...],
               "toml_errors": [...], "customize_findings": [...], "help_findings": [...],
               "long_paragraphs": [...], "repeated_passages": [...]}],
   "config_reads": {"modules": [...], "records": [...], "unasked": [...], "unread": [...], "errors": [...]} | null,
   "bmod_validation": {"ok": bool, "roots": [...], "output": str} | null,
   "tests": [{"skill", "dir", "ok", "output"}] | null,
   "counts": {"init": int, "paths": int, "scripts": int, "toml": int, "config_reads": int, "bmod": int,
              "tests_failed": int, "total": int}}
Exit 0 when clean, 1 when any hard check reports findings or fails, 2 on a usage error.
Advisories (customize_findings, help_findings, long_paragraphs, repeated_passages) are reported without failing ok.
"""

from __future__ import annotations

import argparse
import ast
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize
import tomllib
from difflib import SequenceMatcher
from pathlib import Path, PurePosixPath, PureWindowsPath

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.
SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import frontmatter  # noqa: E402

# --- Shared constants & helpers ------------------------------------------------

DISCOVERY_SKIP_DIRS = {
    ".git",
    "__pycache__",
    "node_modules",
    ".venv",
    "venv",
    ".pytest_cache",
    "evals",
    "tests",
    "assets",
}
TODO_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache"}
PATH_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
CONFIG_SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache", "tests", ".eval-results"}

ALLOWED_FRONTMATTER_KEYS = {"name", "description", "disable-model-invocation"}
KEBAB_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
BMAD_NAME_RE = re.compile(r"^(?:bmad|bmad-[a-z0-9]+(?:-[a-z0-9]+)*)$")
RECORD_NAME_RE = re.compile(r"^bmod-[a-z0-9]+(?:-[a-z0-9]+)*$")
RECORD_DESCRIPTION = "Required bmod metadata. Never invoke this skill."
USE_WHEN_RE = re.compile(r"\buse\s+(?:when|if)\b", re.IGNORECASE)
TODO_RE = re.compile(r"\[TODO:")
TEXT_SUFFIXES = {".md", ".toml", ".py", ".json", ".yaml", ".yml", ".txt", ".html", ".csv"}
FENCE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
CODE_SPAN_RE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
SHAPE_ASSETS = SKILL_ROOT / "shapes" / "memory-agent" / "assets"
# The memory-agent shape copies these templates byte for byte; a built agent's copy that differs is stale
# (line endings aside: a CRLF checkout holds the same script).
MEMORY_SCRIPTS = {
    "wake.py": "wake-template.py",
    "init-sanctum.py": "init-sanctum-template.py",
    "frontmatter.py": "frontmatter-template.py",
}
COPIED_SCRIPTS = (
    "shapes/memory-agent/assets/wake-template.py",
    "shapes/memory-agent/assets/init-sanctum-template.py",
    "shapes/memory-agent/assets/frontmatter-template.py",
)

EXAMPLE_DIR = "assets"
EXAMPLE_PREFIX = "sample-"
BARE_SCRIPT_PROSE_RE = re.compile(
    r"""\b(?:run|execute|invoke)[ \t]+["'`]?(?:\./)?scripts/[^\s`"'()\[\]]+\.py\b""",
    re.IGNORECASE,
)
BARE_SCRIPT_TARGET_RE = re.compile(r"^(?:\./)?scripts/\S+")
UV_RUN_RE = re.compile(r"\buv[ \t]+run\b")
UV_VALUE_OPTS = {
    "-p",
    "--python",
    "--with",
    "--with-requirements",
    "--with-editable",
    "--directory",
    "--project",
    "--env-file",
    "--index-url",
    "--extra-index-url",
    "--find-links",
    "-f",
    "--config-file",
    "--cache-dir",
    "--python-preference",
    "--resolution",
    "--prerelease",
    "--exclude-newer",
    "-C",
    "--group",
    "--extra",
    "--package",
    "--only-group",
    "--no-group",
    "--index",
    "--default-index",
}
ROOT_ANCHOR_RE = re.compile(r"\{(?:project-root|skill-root)\}")
FENCE_OPEN_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})([^\r\n]*)$")
INLINE_CODE_RE = re.compile(r"`([^`\r\n]+)`")
SHELL_FENCE_LANGS = {"", "bash", "sh", "zsh", "shell", "console", "pwsh", "powershell", "cmd"}
INSTALLED_PATH_RE = re.compile(r"\{installed_path\}|\binstalled_path\s*[:=]")
ABS_PATH_RE = re.compile(r"(?:(?<![\w:/.-])(?:/Users/|/home/)|\b[A-Za-z]:[\\/])\S*")
OLD_FORMAT_RE = re.compile(r"(?<![\w-])(?:module\.yaml|module-help\.csv)(?![\w-])(?!\.[A-Za-z0-9_])")
SKILL_ROOT_PATH_RE = re.compile(r"\{skill-root\}/([^\s`'\"(),;|#\]>\\]*)")
PLACEHOLDER_CHARS = "<*{["
PYTHON_CALL_RE = re.compile(
    r"""(?<![\w/.-])(?:python(?:3(?:\.\d+)?)?[ \t]+(?:-(?!m\b)[a-zA-Z]+[ \t]+)*(?:-m[ \t]+\S+|["']?[^\s"'`]+\.py["']?(?![\w.-]))|pip3?[ \t]+install\b)"""
)
BACKTICK_REF_RE = re.compile(r"`([^`\s]+/[^`\s]+\.(?:md|yaml|yml|toml|json|csv|txt|xml|py|html))`")
SKILL_DIR_RE = re.compile(
    r"(?:^|/)(skills|\.claude/skills|\.agents/skills|_bmad)/([a-z0-9][a-z0-9-]*)/(?:([a-z0-9][a-z0-9-]*)/)?"
)
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
BMAD_RUNTIME_DIRS = {"scripts", "config", "custom", "memory", "render", "_config", "knowledge"}
PATH_RULES = {
    "bare-script-call",
    "unquoted-root-path",
    "installed-path",
    "absolute-path",
    "cross-skill-ref",
    "missing-file",
    "old-module-format",
    "python-call",
    "retired-skill",
    "eval-json-invalid",
    "manifest-invalid",
    "file-unreadable",
}

FLOOR = (3, 11)
PEP723_RE = re.compile(r"^# /// script[ \t]*\n(?P<body>(?:^#(?: .*|[ \t]*)\n)*?)^# ///[ \t]*$", re.MULTILINE)
SPEC_CLAUSE_RE = re.compile(r"^\s*(>=|~=|>|==)\s*(\d+)\.(\d+)(?:\.(?:\d+|\*))?\s*$")
# Pieces are joined so this file's own literals do not match the rule.
CUSTOM_IO_RE = re.compile("|".join([r"_bmad/" + "custom", r"\.user\." + "toml"]))
NETWORK_MODULES = {"urllib.request", "requests", "httpx", "socket", "http.client", "aiohttp"}
# The skills that read and write customization overrides, so custom-io is their job, not a finding.
CUSTOMIZATION_OWNERS = {"bmad", "bmad-customize"}
# A model id carries a version digit; "claude-code" is a product name, not a model.
MODEL_ID_RE = re.compile(r"\b(?:claude|gpt|gemini)-(?:[a-z]+-)*\d[a-z0-9.-]*\b", re.IGNORECASE)

SCANNED_CONFIG_SUFFIXES = {".md", ".toml", ".yaml", ".yml", ".py"}
# The separator spans newlines, quotes and commas so a key split across an argv list still matches.
CONFIG_READ_RE = re.compile(
    r"(?<![\w-])(?:--key|-k)[\s=,\"']+modules\.([a-z0-9][a-z0-9-]*)(?:\.([A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)*))?(?![\w.-])"
)
LEGACY_MERGE_SCRIPTS = ("merge-config.py", "merge-help-csv.py", "cleanup-legacy.py")


def finding(path: str, line: int, rule: str, text: str, fix: str) -> dict:
    return {"path": path, "line": line, "rule": rule, "text": text.strip()[:200], "fix": fix}


def _toml_error_line(err: Exception) -> int:
    match = re.search(r"at line (\d+)", str(err))
    return int(match.group(1)) if match else 1


def lf_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def project_mirror(skill_root: Path) -> tuple[Path, Path] | None:
    """The first folder above the skill holding `.git` or `_bmad/`, and the skill's path below the nearest
    `skills/` folder in it (its name when none holds it): `evals/` and `tests/` there mirror that path."""
    skill = skill_root.resolve()
    for root in skill.parents:
        if (root / ".git").exists() or (root / "_bmad").is_dir():
            parts = skill.relative_to(root).parts
            below = next((parts[i + 1 :] for i in range(len(parts) - 2, -1, -1) if parts[i] == "skills"), parts[-1:])
            return root, Path(*below)
    return None


def mirror_paths(skill_root: Path) -> dict[str, str | None]:
    """Return absolute `evals_dir`/`tests_dir` and project-relative `skill_path`, or nulls outside a repo/_bmad root."""
    mirror = project_mirror(skill_root)
    if not mirror:
        return {"evals_dir": None, "tests_dir": None, "skill_path": None}
    root, below = mirror
    return {
        "evals_dir": (root / "evals" / below).as_posix(),
        "tests_dir": (root / "tests" / below).as_posix(),
        "skill_path": skill_root.resolve().relative_to(root).as_posix(),
    }


# --- Frontmatter & skill structure checks --------------------------------------


def is_model_invocation_disabled(meta: dict) -> bool:
    value = meta.get("disable-model-invocation")
    return value is True or value == "true"


def bad_frontmatter_keys(meta: dict) -> list[str]:
    bad = set(meta) - ALLOWED_FRONTMATTER_KEYS
    if "disable-model-invocation" in meta and not is_model_invocation_disabled(meta):
        bad.add("disable-model-invocation")
    return sorted(bad)


def parse_frontmatter(content: str) -> tuple[dict | None, str]:
    """Return (frontmatter as a dict, or None when missing, not a YAML mapping, or name/description not text; body)."""
    try:
        block, body = frontmatter.split(content)
    except ValueError:
        return None, content  # with no frontmatter the whole file is the body
    try:
        meta = frontmatter.load(block, typed=True)
    except ValueError:
        meta = None
    if meta is not None:  # typed, so `name: 123` is not text; an absent value is empty text
        meta = {key: "" if value is None else value for key, value in meta.items()}
    ok = isinstance(meta, dict) and all(isinstance(meta.get(k, ""), str) for k in ("name", "description"))
    if ok and "description" in meta:
        meta["description"] = meta["description"].rstrip("\n")  # a block scalar's final newline is not part of it
    return (meta if ok else None), body


def read_bmod(skill_dir: Path, findings: list[dict]) -> tuple[dict | None, str]:
    """Return (parsed bmod.toml or None, status): status is absent, ok or invalid."""
    path = skill_dir / "bmod.toml"
    if not path.is_file():
        return None, "absent"
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as err:
        findings.append(finding("bmod.toml", _toml_error_line(err), "bmod-invalid", str(err), "fix the TOML"))
        return None, "invalid"
    if not isinstance(data.get("skill"), dict) and not isinstance(data.get("bmod"), dict):
        findings.append(finding("bmod.toml", 1, "bmod-tables", "neither [skill] nor [bmod]", "add a [skill] table"))
        return data, "invalid"
    return data, "ok"


def markdown_marker_lines(text: str) -> list[int]:
    """Lines with a marker outside fences and code spans."""
    found = []
    fence = ""
    for number, line in enumerate(text.splitlines(), 1):
        marker = FENCE_RE.match(line)
        if fence:
            if (
                marker
                and marker[1][0] == fence[0]
                and len(marker[1]) >= len(fence)
                and not line.strip()[len(marker[1]) :]
            ):
                fence = ""
            continue
        if marker:
            rest = line[marker.end() :]
            if marker[1][0] == "`" and "`" in rest:
                pass
            else:
                fence = marker[1]
                continue
        if TODO_RE.search(CODE_SPAN_RE.sub("", line)):
            found.append(number)
    return found


def python_marker_lines(text: str) -> list[int]:
    """Lines with a marker in a comment; a string holding one is code that writes or matches it."""
    try:
        tokens = list(tokenize.generate_tokens(io.StringIO(text).readline))
    except (tokenize.TokenError, SyntaxError):
        return [n for n, line in enumerate(text.splitlines(), 1) if TODO_RE.search(line)]
    return sorted({t.start[0] for t in tokens if t.type == tokenize.COMMENT and TODO_RE.search(t.string)})


def marker_lines(path: Path, text: str) -> list[int]:
    suffix = path.suffix.lower()
    if suffix == ".md":
        return markdown_marker_lines(text)
    if suffix == ".py":
        return python_marker_lines(text)
    return [n for n, line in enumerate(text.splitlines(), 1) if TODO_RE.search(line)]


def check_customize(skill_dir: Path, findings: list[dict]) -> None:
    path = skill_dir / "customize.toml"
    if not path.is_file():
        return
    try:
        tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as err:
        findings.append(finding("customize.toml", _toml_error_line(err), "customize-invalid", str(err), "fix the TOML"))


def check_memory_scripts(skill_dir: Path, findings: list[dict]) -> None:
    """Only a memory agent, whose SKILL.md wakes from `_bmad/memory/`, carries the shape's scripts."""
    skill_md_path = skill_dir / "SKILL.md"
    if not skill_md_path.is_file():
        return
    try:
        text = skill_md_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    is_memory_agent = (
        f"_bmad/memory/{skill_dir.name}" in text
        or (skill_dir / "scripts" / "init-sanctum.py").is_file()
        or ("_bmad/memory/" in text and (skill_dir / "scripts" / "wake.py").is_file())
    )
    if not is_memory_agent:
        return
    for name, template in MEMORY_SCRIPTS.items():
        copy, source = skill_dir / "scripts" / name, SHAPE_ASSETS / template
        if not source.is_file():
            continue
        if not copy.is_file():
            findings.append(
                finding(
                    f"scripts/{name}",
                    1,
                    "memory-script-missing",
                    f"missing shapes/memory-agent/assets/{template}",
                    f"copy shapes/memory-agent/assets/{template} to scripts/{name} unchanged",
                )
            )
            continue
        try:
            stale = lf_bytes(copy) != lf_bytes(source)
        except OSError as err:
            findings.append(finding(f"scripts/{name}", 1, "memory-script-stale", str(err), "fix file readability"))
            continue
        if stale:
            findings.append(
                finding(
                    f"scripts/{name}",
                    1,
                    "memory-script-stale",
                    f"differs from shapes/memory-agent/assets/{template}",
                    f"compare with shapes/memory-agent/assets/{template} and review local changes before replacing",
                )
            )


def check_init(skill_dir: Path, any_name: bool = False, outside_bmad: bool = False) -> dict:
    """Validate SKILL.md frontmatter, name, description, body, bmod.toml, customize.toml, memory scripts, and TODOs."""
    skill_dir = skill_dir.resolve()
    findings: list[dict] = []
    bmod, bmod_status = read_bmod(skill_dir, findings)
    has_bmod = bool(bmod) and isinstance(bmod.get("bmod"), dict)
    has_skill = bool(bmod) and isinstance(bmod.get("skill"), dict)
    is_record = has_bmod and not has_skill
    is_member = has_skill and not has_bmod

    skill_path = skill_dir / "SKILL.md"
    if not skill_path.is_file():
        findings.append(finding("SKILL.md", 1, "skill-md-missing", "no SKILL.md", "create SKILL.md"))
    else:
        read_error = False
        try:
            content = skill_path.read_text(encoding="utf-8", errors="replace")
        except OSError as err:
            findings.append(finding("SKILL.md", 1, "skill-md-missing", str(err), "ensure SKILL.md is readable"))
            read_error = True
            content = ""
        meta, body = (None, "") if read_error else parse_frontmatter(content)
        if meta is None:
            if not read_error:
                findings.append(
                    finding("SKILL.md", 1, "frontmatter-missing", content[:80], "open with --- name/description ---")
                )
        else:
            extra = bad_frontmatter_keys(meta)
            if extra:
                findings.append(
                    finding(
                        "SKILL.md",
                        1,
                        "frontmatter-keys",
                        ", ".join(extra),
                        "keep only name, description, and optional disable-model-invocation: true",
                    )
                )
            name = meta.get("name", "")
            if not name:
                findings.append(finding("SKILL.md", 1, "name-missing", "", "add name: <folder name>"))
            else:
                if name != skill_dir.name:
                    findings.append(
                        finding("SKILL.md", 2, "name-folder-mismatch", name, f"name must equal {skill_dir.name}")
                    )
                regex = RECORD_NAME_RE if is_record else (KEBAB_RE if (any_name or outside_bmad) else BMAD_NAME_RE)
                if len(name) > 64 or not regex.match(name):
                    findings.append(
                        finding("SKILL.md", 2, "name-format", name, f"name must match {regex.pattern} (max 64 chars)")
                    )
                if outside_bmad and not is_record:
                    if name == "bmad" or name.startswith("bmad-"):
                        findings.append(
                            finding(
                                "SKILL.md",
                                2,
                                "reserved-bmad-prefix",
                                name,
                                "use your own org or module prefix; bmad- is reserved for bmad-code-org modules",
                            )
                        )
                    elif is_member and isinstance(bmod.get("skill"), dict):
                        record_name = str(bmod["skill"].get("bmod") or "")
                        if record_name.startswith("bmod-"):
                            code = record_name.removeprefix("bmod-")
                            if code and code != "core-tools" and name != code and not name.startswith(f"{code}-"):
                                findings.append(
                                    finding(
                                        "SKILL.md",
                                        2,
                                        "member-prefix-mismatch",
                                        name,
                                        f"prefix module member names with `{code}-` to match {record_name}",
                                    )
                                )
            desc = meta.get("description", "")
            if not desc:
                findings.append(
                    finding("SKILL.md", 1, "description-missing", "", "add a description with a Use when clause")
                )
            else:
                if len(desc) > 1024:
                    findings.append(
                        finding("SKILL.md", 3, "description-length", f"{len(desc)} chars", "cut to 1024 or fewer")
                    )
                if is_record:
                    if desc != RECORD_DESCRIPTION:
                        findings.append(
                            finding(
                                "SKILL.md",
                                3,
                                "description-trigger",
                                desc,
                                f"a record's description is {RECORD_DESCRIPTION!r}",
                            )
                        )
                elif not is_model_invocation_disabled(meta) and not USE_WHEN_RE.search(desc):
                    findings.append(finding("SKILL.md", 3, "description-trigger", desc, 'add a "Use when ..." clause'))
            if not body.strip():
                findings.append(finding("SKILL.md", 1, "body-empty", "", "write the skill body after the frontmatter"))

    check_customize(skill_dir, findings)
    check_memory_scripts(skill_dir, findings)

    for path in sorted(skill_dir.rglob("*"), key=lambda p: p.as_posix()):
        rel = path.relative_to(skill_dir)
        if (
            not path.is_file()
            or path.suffix.lower() not in TEXT_SUFFIXES
            or any(p in TODO_SKIP_DIRS or p.startswith(".") for p in rel.parts)
            or "assets" in rel.parts[:-1]
        ):
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="replace")
        except OSError as err:
            findings.append(finding(rel.as_posix(), 1, "todo-left", str(err), "ensure file is readable"))
            continue
        lines = text.splitlines()
        for number in marker_lines(path, text):
            findings.append(
                finding(
                    rel.as_posix(), number, "todo-left", lines[number - 1].strip(), "fill in or remove the placeholder"
                )
            )

    return {
        "ok": not findings,
        "skill": skill_dir.name,
        "bmod": bmod_status,
        **mirror_paths(skill_dir),
        "findings": findings,
    }


# --- Path & reference checks ---------------------------------------------------


def _iter_code_fences(content: str) -> list[tuple[int, int, int, int, str]]:
    """Return CommonMark fenced code blocks as (fence_start, body_start, body_end, fence_end, info)."""
    fences: list[tuple[int, int, int, int, str]] = []
    pos = 0
    open_char = ""
    open_len = 0
    fence_start = 0
    body_start = 0
    open_info = ""
    for line in content.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        line_end = pos + len(line)
        if not open_char:
            match = FENCE_OPEN_RE.match(stripped)
            if match:
                marker, info = match.group(1), match.group(2)
                # CommonMark: info string of a backtick fence cannot contain backticks.
                if marker[0] != "`" or "`" not in info:
                    open_char = marker[0]
                    open_len = len(marker)
                    fence_start = pos
                    body_start = line_end
                    open_info = info
        else:
            close = stripped.strip(" \t")
            if len(close) >= open_len and set(close) == {open_char}:
                fences.append((fence_start, body_start, pos, line_end, open_info))
                open_char = ""
        pos = line_end
    if open_char:
        fences.append((fence_start, body_start, len(content), len(content), open_info))
    return fences


def blank_fences(content: str) -> str:
    """Blank fenced code blocks while preserving newlines and character offsets."""
    fences = _iter_code_fences(content)
    if not fences:
        return content
    parts: list[str] = []
    pos = 0
    for fence_start, _body_start, _body_end, fence_end, _info in fences:
        parts.append(content[pos:fence_start])
        parts.append(re.sub(r"[^\r\n]", " ", content[fence_start:fence_end]))
        pos = fence_end
    parts.append(content[pos:])
    return "".join(parts)


def line_of(content: str, offset: int) -> int:
    return content.count("\n", 0, offset) + 1


def _decode_toml_string(literal: str) -> str:
    try:
        val = tomllib.loads(f"v = {literal}").get("v")
        if isinstance(val, str):
            return val
    except tomllib.TOMLDecodeError:
        pass
    for delim in ('"""', "'''", '"', "'"):
        if literal.startswith(delim) and literal.endswith(delim) and len(literal) >= 2 * len(delim):
            inner = literal[len(delim) : -len(delim)]
            return inner.replace('\\"', '"') if delim.startswith('"') else inner
    return literal


def _iter_toml_strings(content: str) -> list[tuple[int, str]]:
    """Extract (start_line, decoded_value) for every TOML string literal, skipping real # comments."""
    spans: list[tuple[int, str]] = []
    n = len(content)
    i = 0
    while i < n:
        ch = content[i]
        if ch == "#":
            while i < n and content[i] != "\n":
                i += 1
            continue
        if ch in ('"', "'"):
            start = i
            start_line = line_of(content, start)
            triple = content[i : i + 3] == ch * 3
            delim = ch * 3 if triple else ch
            i += len(delim)
            if triple:
                # Per TOML spec, a newline immediately following the opening triple quote is trimmed.
                if i < n and content[i] == "\n":
                    start_line += 1
                elif i + 1 < n and content[i : i + 2] == "\r\n":
                    start_line += 1
                while i < n:
                    if ch == '"' and content[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if content[i : i + 3] == delim:
                        # TOML allows up to 2 extra quote chars inside a multiline string right before the closing triple.
                        j = i + 3
                        while j < n and content[j] == ch and j - i < 5:
                            j += 1
                        i = j
                        break
                    i += 1
            else:
                while i < n and content[i] not in "\r\n":
                    if ch == '"' and content[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if content[i] == ch:
                        i += 1
                        break
                    i += 1
            spans.append((start_line, _decode_toml_string(content[start:i])))
            continue
        i += 1
    return spans


def iter_md_files(skill_root: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(skill_root):
        dirnames[:] = sorted(d for d in dirnames if d not in PATH_SKIP_DIRS and not d.startswith("."))
        for fname in sorted(filenames):
            if fname.startswith(".") or not fname.lower().endswith(".md"):
                continue
            path = Path(dirpath) / fname
            if path.is_file():
                found.append(path)
    return sorted(found, key=lambda p: p.as_posix())


def is_example(rel: Path) -> bool:
    return EXAMPLE_DIR in rel.parts[:-1] or rel.name.startswith(EXAMPLE_PREFIX)


def _tokenize_command(cmd: str, start: int = 0) -> list[tuple[int, int, str]]:
    """Tokenize a shell command slice into (start, end, token) tuples until a shell separator or backtick."""
    tokens: list[tuple[int, int, str]] = []
    n = len(cmd)
    i = start
    while i < n:
        ch = cmd[i]
        if ch in " \t":
            i += 1
            continue
        if ch == "\\" and i + 1 < n and cmd[i + 1] in "\r\n":
            i += 2
            if i < n and cmd[i - 1] == "\r" and cmd[i] == "\n":
                i += 1
            continue
        if ch in "\r\n|;&()<>`#":
            break
        tok_start = i
        in_double = False
        in_single = False
        while i < n:
            c = cmd[i]
            if in_double:
                if c == "\\" and i + 1 < n:
                    i += 2
                elif c == '"':
                    in_double = False
                    i += 1
                else:
                    i += 1
            elif in_single:
                if c == "'":
                    in_single = False
                i += 1
            else:
                if c == '"':
                    in_double = True
                    i += 1
                elif c == "'":
                    in_single = True
                    i += 1
                elif c == "\\" and i + 1 < n:
                    if cmd[i + 1] in "\r\n":
                        break
                    i += 2
                elif c in " \t\r\n|;&()<>`#":
                    break
                else:
                    i += 1
        tokens.append((tok_start, i, cmd[tok_start:i]))
    return tokens


def _unquote_shell_token(token: str) -> str:
    if len(token) >= 2 and token[0] == token[-1] and token[0] in ('"', "'"):
        return token[1:-1]
    return token


def scan_bare_script_calls(content: str, rel: str) -> list[dict]:
    """Flag bare `scripts/...` execution in `uv run` targets and prose run/execute/invoke calls."""
    findings: list[dict] = []
    fix = 'write `uv run "{skill-root}/scripts/<name>.py"`'
    for match in UV_RUN_RE.finditer(content):
        tokens = _tokenize_command(content, match.end())
        idx = 0
        end_opts = False
        while idx < len(tokens):
            _t_start, t_end, tok = tokens[idx]
            unquoted = _unquote_shell_token(tok)
            if not end_opts and unquoted == "--":
                end_opts = True
                idx += 1
                continue
            if not end_opts and unquoted.startswith("-"):
                if unquoted in UV_VALUE_OPTS and idx + 1 < len(tokens):
                    idx += 2
                else:
                    idx += 1
                continue
            if BARE_SCRIPT_TARGET_RE.match(unquoted):
                snippet = re.sub(r"\\\r?\n\s*", " ", content[match.start() : t_end])
                findings.append(finding(rel, line_of(content, match.start()), "bare-script-call", snippet, fix))
            break
    for match in BARE_SCRIPT_PROSE_RE.finditer(content):
        if re.search(r"\buv[ \t]+$", content[: match.start()], re.IGNORECASE):
            continue
        findings.append(finding(rel, line_of(content, match.start()), "bare-script-call", match.group(0), fix))
    return findings


def scan_regex_rules(content: str, rel: str) -> list[dict]:
    findings = scan_bare_script_calls(content, rel)
    for regex, rule, fix in (
        (INSTALLED_PATH_RE, "installed-path", "remove installed_path; use a path relative to this file"),
        (ABS_PATH_RE, "absolute-path", "use {project-root}, {skill-root} or a config value"),
        (OLD_FORMAT_RE, "old-module-format", "describe the module in bmod.toml; see the migrate mode"),
        (
            PYTHON_CALL_RE,
            "python-call",
            "run it as `uv run <path>`; dependencies come from the script's PEP 723 header",
        ),
    ):
        for match in regex.finditer(content):
            findings.append(finding(rel, line_of(content, match.start()), rule, match.group(0), fix))
    return findings


def _is_double_quoted(text: str) -> bool:
    if len(text) < 2 or not (text.startswith('"') and text.endswith('"')):
        return False
    i = 1
    end = len(text) - 1
    while i < end:
        if text[i] == "\\" and i + 1 < end:
            i += 2
            continue
        if text[i] == '"':
            return False
        i += 1
    return True


def _is_quoted_root_arg(token: str) -> bool:
    if _is_double_quoted(token):
        return True
    if "=" in token:
        key, val = token.split("=", 1)
        if not ROOT_ANCHOR_RE.search(key) and _is_double_quoted(val):
            return True
    return False


def _unquoted_root_tokens(cmd: str) -> list[tuple[int, str]]:
    bad: list[tuple[int, str]] = []
    n = len(cmd)
    i = 0
    while i < n:
        ch = cmd[i]
        if ch in " \t\r\n|;&()[]<>":
            i += 1
            continue
        if ch == "\\" and i + 1 < n and cmd[i + 1] in "\r\n":
            i += 2
            if i < n and cmd[i - 1] == "\r" and cmd[i] == "\n":
                i += 1
            continue
        if ch == "#":
            while i < n and cmd[i] != "\n":
                i += 1
            continue
        start = i
        in_double = False
        in_single = False
        while i < n:
            c = cmd[i]
            if in_double:
                if c == "\\" and i + 1 < n:
                    i += 2
                elif c == '"':
                    in_double = False
                    i += 1
                else:
                    i += 1
            elif in_single:
                if c == "'":
                    in_single = False
                i += 1
            else:
                if c == '"':
                    in_double = True
                    i += 1
                elif c == "'":
                    in_single = True
                    i += 1
                elif c == "\\" and i + 1 < n:
                    if cmd[i + 1] in "\r\n":
                        break
                    i += 2
                elif c in " \t\r\n|;&()[]<>":
                    break
                else:
                    i += 1
        tok = cmd[start:i]
        if ROOT_ANCHOR_RE.search(tok) and not _is_quoted_root_arg(tok):
            bad.append((start, tok))
    return bad


def scan_unquoted_root_paths(content: str, rel: str) -> list[dict]:
    """Flag unquoted {project-root} or {skill-root} arguments in uv run commands."""
    findings: list[dict] = []
    fix = 'wrap the complete `{project-root}` or `{skill-root}` argument in double quotes, e.g. `"{skill-root}/scripts/..."`'

    def check_span(span: str, base_offset: int) -> None:
        if not UV_RUN_RE.search(span) or not ROOT_ANCHOR_RE.search(span):
            return
        for local_offset, tok in _unquoted_root_tokens(span):
            findings.append(finding(rel, line_of(content, base_offset + local_offset), "unquoted-root-path", tok, fix))

    def scan_non_fenced(segment: str, base_offset: int) -> None:
        for im in INLINE_CODE_RE.finditer(segment):
            check_span(im.group(1), base_offset + im.start(1))
        blanked = INLINE_CODE_RE.sub(lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), segment)
        pos = 0
        for line in blanked.splitlines(keepends=True):
            if UV_RUN_RE.search(line):
                check_span(line, base_offset + pos)
            pos += len(line)

    pos = 0
    for fence_start, body_start, body_end, fence_end, info in _iter_code_fences(content):
        scan_non_fenced(content[pos:fence_start], pos)
        info_tokens = info.strip().split()
        lang = info_tokens[0].lower() if info_tokens else ""
        if lang in SHELL_FENCE_LANGS:
            body = content[body_start:body_end]
            lines = body.splitlines(keepends=True)
            idx = 0
            line_pos = 0
            while idx < len(lines):
                group_start = line_pos
                parts = [lines[idx]]
                line_pos += len(lines[idx])
                while parts[-1].rstrip("\r\n").endswith("\\") and idx + 1 < len(lines):
                    idx += 1
                    parts.append(lines[idx])
                    line_pos += len(lines[idx])
                check_span("".join(parts), body_start + group_start)
                idx += 1
        pos = fence_end
    scan_non_fenced(content[pos:], pos)
    return findings


def scan_skill_root_paths(content: str, rel: Path, skill_root: Path) -> list[dict]:
    """`{skill-root}/...` paths anywhere, fences and command lines included, resolved against the skill root."""
    findings = []
    if is_example(rel):
        return findings
    root = skill_root.resolve()
    for match in SKILL_ROOT_PATH_RE.finditer(content):
        raw = match.group(1).rstrip(".:?!")
        if not raw or any(ch in raw for ch in PLACEHOLDER_CHARS):
            continue
        line = line_of(content, match.start())
        try:
            target = (root / raw).resolve()
            exists = target.exists()
        except OSError:
            findings.append(
                finding(
                    rel.as_posix(), line, "missing-file", match.group(0), "fix the path or remove the dead reference"
                )
            )
            continue
        if root not in target.parents and target != root:
            findings.append(
                finding(rel.as_posix(), line, "cross-skill-ref", match.group(0), "a skill's files stay inside it")
            )
        elif not exists:
            findings.append(
                finding(
                    rel.as_posix(), line, "missing-file", match.group(0), "fix the path or remove the dead reference"
                )
            )
    return findings


def scan_references(content: str, rel: Path, skill_root: Path) -> list[dict]:
    findings = []
    stripped = blank_fences(content)
    root = skill_root.resolve()
    skill_name = root.name
    parent_module = root.parent.name if root.parent.parent.name == "skills" else ""
    file_dir = (root / rel).parent
    for match in BACKTICK_REF_RE.finditer(stripped):
        raw = match.group(1)
        if "://" in raw:
            continue
        line = line_of(stripped, match.start())
        other = SKILL_DIR_RE.search(raw)
        if other:
            prefix, seg1, seg2 = other.group(1), other.group(2), other.group(3)
            target_skill: str | None = None
            if prefix == "skills" and parent_module and seg1 == parent_module and seg2:
                if seg2 != skill_name:
                    target_skill = seg2
            elif seg1 != skill_name and seg1 not in BMAD_RUNTIME_DIRS:
                target_skill = seg1
            if target_skill:
                findings.append(
                    finding(
                        rel.as_posix(),
                        line,
                        "cross-skill-ref",
                        raw,
                        f'do not reach into `{target_skill}`; write "invoke the `{target_skill}` skill"',
                    )
                )
                continue
        if any(ch in raw for ch in PLACEHOLDER_CHARS):
            continue
        if raw.startswith("../"):
            try:
                target = (file_dir / raw).resolve()
                exists = target.exists()
            except OSError:
                target, exists = None, False
            if target is None or (root not in target.parents and target != root):
                findings.append(finding(rel.as_posix(), line, "cross-skill-ref", raw, "a skill's files stay inside it"))
            elif not is_example(rel) and not exists:
                findings.append(
                    finding(rel.as_posix(), line, "missing-file", raw, "fix the path or remove the dead reference")
                )
            continue
        if ".." in PurePosixPath(raw).parts and not raw.startswith(("/", "_bmad/", "@")):
            base = file_dir if raw.startswith("./") else root
            try:
                target = (base / raw).resolve()
            except OSError:
                target = None
            if target is None or (root not in target.parents and target != root):
                findings.append(finding(rel.as_posix(), line, "cross-skill-ref", raw, "a skill's files stay inside it"))
                continue
        if raw.startswith(("/", "./", "_bmad/", "@")) or is_example(rel):
            continue
        try:
            if (root / raw).exists():
                continue
            if (file_dir / raw).exists():
                # Lexical, not resolved: a symlinked folder may point outside the skill.
                from_root = Path(os.path.relpath(os.path.normpath(file_dir / raw), os.path.normpath(root))).as_posix()
                findings.append(
                    finding(
                        rel.as_posix(),
                        line,
                        "missing-file",
                        raw,
                        f"bare paths resolve from the skill root: `{from_root}`",
                    )
                )
                continue
        except OSError:
            pass
        roots = [file_dir, root]
        first_dir = raw.split("/")[0]
        if first_dir == "references" or any((r / first_dir).is_dir() for r in roots):
            findings.append(
                finding(rel.as_posix(), line, "missing-file", raw, "fix the path or remove the dead reference")
            )
    return findings


def _display_path(path: Path, skill_root: Path) -> str:
    try:
        return path.resolve().relative_to(skill_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def own_module_skills(skill_root: Path, errors: list[dict] | None = None) -> set[str]:
    """The skills the target's own module ships, from its record's [bmod] skills list."""

    def load(path: Path) -> dict:
        if not path.is_file():
            return {}
        try:
            return tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError) as err:
            if errors is not None:
                errors.append(
                    finding(
                        _display_path(path, skill_root),
                        _toml_error_line(err),
                        "manifest-invalid",
                        str(err),
                        "fix or make readable the TOML manifest",
                    )
                )
            return {}

    data = load(skill_root / "bmod.toml")
    bmod, skill = data.get("bmod"), data.get("skill")
    if not (isinstance(bmod, dict) and bmod.get("skills")) and isinstance(skill, dict) and skill.get("bmod"):
        for folder in (skill_root.parent, skill_root.parent.parent):
            record = load(folder / str(skill["bmod"]) / "bmod.toml").get("bmod")
            if isinstance(record, dict):
                bmod = record
                break
    listed = bmod.get("skills") if isinstance(bmod, dict) else None
    return {str(n) for n in listed if isinstance(n, str)} if isinstance(listed, list) else set()


def retired_names(skill_root: Path, errors: list[dict] | None = None) -> dict[str, str]:
    """Retired skill name -> fix, from retired.toml files in the skills folders holding the target and this script."""
    script_parents = Path(__file__).resolve().parents
    script_skill_root = script_parents[1] if len(script_parents) > 1 else script_parents[0]
    roots = set()
    for base in (skill_root.resolve(), script_skill_root):
        roots.add(base.parent)
        if base.parent.parent.name == "skills":
            roots.add(base.parent.parent)
    names: dict[str, str] = {}
    seen_records: set[Path] = set()
    for root in sorted(roots, key=lambda p: p.as_posix()):
        globs = [*root.glob("*/retired.toml")]
        if root.name == "skills":
            globs.extend(root.glob("*/*/retired.toml"))
        for record in sorted(globs, key=lambda p: p.as_posix()):
            if not record.is_file():
                continue
            resolved_record = record.resolve()
            if resolved_record in seen_records:
                continue
            seen_records.add(resolved_record)
            try:
                data = tomllib.loads(record.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError) as err:
                if errors is not None:
                    errors.append(
                        finding(
                            _display_path(record, skill_root),
                            _toml_error_line(err),
                            "manifest-invalid",
                            str(err),
                            "fix or make readable retired.toml",
                        )
                    )
                continue
            renamed = data.get("renamed")
            if isinstance(renamed, list):
                for entry in renamed:
                    if (
                        isinstance(entry, dict)
                        and isinstance(entry.get("from"), str)
                        and entry["from"]
                        and isinstance(entry.get("to"), str)
                        and entry["to"]
                    ):
                        names.setdefault(entry["from"], f"renamed: use `{entry['to']}`")
            removed = data.get("removed")
            if isinstance(removed, list):
                for name in removed:
                    if isinstance(name, str) and name:
                        names.setdefault(name, "retired with no successor: remove the reference")
    # A module never flags a skill it still ships, even when a newer module retired that name.
    for name in {skill_root.name, *own_module_skills(skill_root, errors)}:
        names.pop(name, None)
    return names


def scan_retired(content: str, rel: str, retired: dict[str, str]) -> list[dict]:
    if not retired:
        return []
    alternatives = "|".join(map(re.escape, sorted(retired, key=len, reverse=True)))
    pattern = re.compile(rf"(?<![\w-])({alternatives})(?![\w-])")
    findings = []
    for match in pattern.finditer(content):
        name = match.group(1)
        findings.append(finding(rel, line_of(content, match.start()), "retired-skill", name, retired[name]))
    return findings


def eval_files(skill_root: Path) -> list[tuple[Path, str]]:
    """The skill's eval JSON in its `evals/` folder at the root holding it, and in its own `evals/`."""
    found: list[tuple[Path, str]] = []
    seen: set[Path] = set()
    for p in sorted((skill_root / "evals").glob("*.json"), key=lambda x: x.as_posix()):
        if p.is_file():
            resolved = p.resolve()
            if resolved not in seen:
                seen.add(resolved)
                found.append((p, p.relative_to(skill_root).as_posix()))
    mirror = project_mirror(skill_root)
    if mirror:
        root, below = mirror
        for p in sorted((root / "evals" / below).glob("*.json"), key=lambda x: x.as_posix()):
            if p.is_file():
                resolved = p.resolve()
                if resolved not in seen:
                    seen.add(resolved)
                    found.append((p, p.relative_to(root).as_posix()))
    return sorted(found, key=lambda item: item[1])


def _extract_eval_fixture_paths(cases: list) -> list[str]:
    entries: list[str] = []
    for case in cases:
        if not isinstance(case, dict):
            continue
        for field in ("files", "skills"):
            items = case.get(field)
            if not isinstance(items, list):
                continue
            for item in items:
                if isinstance(item, str):
                    entries.append(item)
                elif isinstance(item, dict):
                    for key in ("from", "to", "path"):
                        val = item.get(key)
                        if isinstance(val, str):
                            entries.append(val)
    return entries


def _is_disallowed_eval_path(entry: str) -> bool:
    if not entry or "://" in entry:
        return False
    return bool(
        entry.startswith(("~", "\\"))
        or WINDOWS_DRIVE_RE.match(entry)
        or PurePosixPath(entry).is_absolute()
        or PureWindowsPath(entry).is_absolute()
    )


def _find_json_string_offset(content: str, value: str) -> int:
    for ensure_ascii in (True, False):
        idx = content.find(json.dumps(value, ensure_ascii=ensure_ascii))
        if idx != -1:
            return idx
    return 0


def _scan_text(content: str, rel: Path, skill_root: Path, retired: dict[str, str], line_offset: int = 0) -> list[dict]:
    rel_posix = rel.as_posix()
    found = [
        *scan_regex_rules(content, rel_posix),
        *scan_unquoted_root_paths(content, rel_posix),
        *scan_references(content, rel, skill_root),
        *scan_skill_root_paths(content, rel, skill_root),
        *scan_retired(content, rel_posix, retired),
    ]
    if line_offset:
        for item in found:
            item["line"] += line_offset
    return found


def scan_paths(skill_root: Path, allow: tuple[str, ...] = ()) -> dict:
    """Lint a skill's Markdown files, customize.toml, and eval JSON for path conventions."""
    skill_root = skill_root.resolve()
    findings: list[dict] = []
    count = 0
    retired = retired_names(skill_root, findings)
    for path in iter_md_files(skill_root):
        count += 1
        rel = path.relative_to(skill_root)
        try:
            content = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as err:
            findings.append(finding(rel.as_posix(), 1, "file-unreadable", str(err), "make the file readable"))
            continue
        for issue in _scan_text(content, rel, skill_root, retired):
            if issue["rule"] == "old-module-format" and content.splitlines()[issue["line"] - 1].endswith(
                "<!-- legacy migration input -->"
            ):
                continue
            findings.append(issue)
    customize = skill_root / "customize.toml"
    if customize.is_file():
        count += 1
        rel = Path("customize.toml")
        try:
            raw_customize = customize.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as err:
            findings.append(finding("customize.toml", 1, "file-unreadable", str(err), "make customize.toml readable"))
            raw_customize = ""
        for start_line, value in _iter_toml_strings(raw_customize):
            findings.extend(_scan_text(value, rel, skill_root, retired, line_offset=start_line - 1))
    # Eval cases name fixtures; an absolute path there breaks the run for everyone else.
    for path, rel in eval_files(skill_root):
        count += 1
        try:
            content = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as err:
            findings.append(finding(rel, 1, "eval-json-invalid", str(err), "make the JSON file readable"))
            continue
        try:
            data = json.loads(content)
        except json.JSONDecodeError as err:
            findings.append(finding(rel, err.lineno or 1, "eval-json-invalid", str(err), "fix the JSON syntax"))
            continue
        cases = data.get("cases", []) if isinstance(data, dict) else data
        if not isinstance(cases, list):
            continue
        for entry in _extract_eval_fixture_paths(cases):
            if not _is_disallowed_eval_path(entry):
                continue
            findings.append(
                finding(
                    rel,
                    line_of(content, _find_json_string_offset(content, entry)),
                    "absolute-path",
                    entry,
                    "use a path relative to the cases file or the project root, or a GitHub file URL pinned to a commit",
                )
            )
    findings = [f for f in findings if f["rule"] not in allow]
    findings.sort(key=lambda f: (f["path"], f["line"], f["rule"]))
    return {"skill": skill_root.name, "files_scanned": count, "findings": findings}


# --- Script hygiene checks -----------------------------------------------------


def _parse_pep723(content: str) -> tuple[bool, dict | None]:
    """Return (has_block, parsed_toml_or_None) for a PEP 723 `# /// script` block."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    match = PEP723_RE.search(normalized)
    if not match:
        return False, None
    body_lines = [line[2:] if line.startswith("# ") else line[1:] for line in match.group("body").splitlines()]
    try:
        return True, tomllib.loads("\n".join(body_lines))
    except tomllib.TOMLDecodeError:
        return True, None


def pep723_floor(content: str) -> tuple[bool, str | None]:
    """Return (has_block, requires-python value or None), parsing the PEP 723 TOML block."""
    has_block, meta = _parse_pep723(content)
    if not has_block or not isinstance(meta, dict):
        return has_block, None
    req = meta.get("requires-python")
    return True, req if isinstance(req, str) else None


def floor_ok(requires: str) -> bool:
    for clause in requires.split(","):
        match = SPEC_CLAUSE_RE.match(clause)
        if not match:
            continue
        op, major, minor = match.group(1), int(match.group(2)), int(match.group(3))
        if op in (">=", "~=", "==", ">") and (major, minor) >= FLOOR:
            return True
    return False


def scan_ast(tree: ast.AST, rel: str, custom_io: bool = True) -> list[dict]:
    findings = []
    docstring = tree.body[0].value if tree.body and isinstance(tree.body[0], ast.Expr) else None
    for node in ast.walk(tree):
        if node is docstring:
            continue
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
        for name in names:
            if name in NETWORK_MODULES or name.split(".")[0] in {"requests", "httpx", "socket", "aiohttp"}:
                findings.append(
                    finding(rel, node.lineno, "network-call", name, "work offline, or say in the docstring why not")
                )
                break
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if custom_io and CUSTOM_IO_RE.search(node.value) and not any(c.isspace() for c in node.value):
                findings.append(
                    finding(
                        rel,
                        node.lineno,
                        "custom-io",
                        node.value,
                        "drop it: resolve_customization.py reads overrides and the bmad-customize skill writes them",
                    )
                )
            match = MODEL_ID_RE.search(node.value)
            if match:
                findings.append(
                    finding(
                        rel, node.lineno, "model-id", match.group(0), "take the model from the caller, never a list"
                    )
                )
    return findings


def imports_any(tree: ast.AST, modules: set[str]) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(alias.name.split(".")[0] in modules for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in modules:
            return True
    return False


def _is_win32_reconfigure_guard(stmt: ast.stmt) -> bool:
    """Standard `if sys.platform == "win32": sys.std*.reconfigure(...)` boilerplate inside __main__."""
    if not isinstance(stmt, ast.If) or stmt.orelse or not isinstance(stmt.test, ast.Compare):
        return False
    if len(stmt.test.ops) != 1 or not isinstance(stmt.test.ops[0], ast.Eq) or len(stmt.test.comparators) != 1:
        return False
    left, right = stmt.test.left, stmt.test.comparators[0]
    is_platform = (
        isinstance(left, ast.Attribute)
        and isinstance(left.value, ast.Name)
        and left.value.id == "sys"
        and left.attr == "platform"
        and isinstance(right, ast.Constant)
        and right.value == "win32"
    )
    if not is_platform or not stmt.body:
        return False
    for inner in stmt.body:
        if not (isinstance(inner, ast.Expr) and isinstance(inner.value, ast.Call)):
            return False
        func = inner.value.func
        if not (isinstance(func, ast.Attribute) and func.attr == "reconfigure"):
            return False
    return True


def is_refusal(stmt: ast.stmt) -> bool:
    """`sys.exit("...")`, `exit("...")` or `raise SystemExit("...")`: a library that will not run on its own."""
    call = stmt.exc if isinstance(stmt, ast.Raise) else stmt.value if isinstance(stmt, ast.Expr) else None
    if not isinstance(call, ast.Call) or call.keywords or len(call.args) != 1:
        return False
    func = call.func
    if isinstance(stmt, ast.Raise):
        ok_func = isinstance(func, ast.Name) and func.id == "SystemExit"
    else:
        ok_func = (isinstance(func, ast.Name) and func.id == "exit") or (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "sys"
            and func.attr == "exit"
        )
    arg = call.args[0]
    return ok_func and isinstance(arg, ast.Constant) and isinstance(arg.value, str)


def has_entry_point(tree: ast.Module) -> bool:
    for node in tree.body:
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and len(node.test.ops) == 1
            and isinstance(node.test.ops[0], ast.Eq)
            and len(node.test.comparators) == 1
        ):
            sides = (node.test.left, node.test.comparators[0])
            has_name = any(isinstance(s, ast.Name) and s.id == "__name__" for s in sides)
            has_main = any(isinstance(s, ast.Constant) and s.value == "__main__" for s in sides)
            if has_name and has_main:
                is_refusal_only = any(is_refusal(s) for s in node.body) and all(
                    is_refusal(s) or _is_win32_reconfigure_guard(s) for s in node.body
                )
                if not is_refusal_only:
                    return True
    return False


def shape_scripts() -> dict[bytes, str]:
    """The copied scripts by content, line endings normalized."""
    out: dict[bytes, str] = {}
    for rel in COPIED_SCRIPTS:
        p = SKILL_ROOT / rel
        if p.is_file():
            try:
                out[lf_bytes(p)] = rel
            except OSError:
                continue
    return out


def scan_script(
    path: Path,
    scripts_dir: Path,
    copies: dict[bytes, str],
    tests_dir: Path | None,
    tests_rel: str = "",
    custom_io: bool = True,
) -> tuple[dict, list[dict]]:
    rel = f"scripts/{path.name}"
    name = f"test_{path.stem.replace('-', '_')}.py"
    has_test = any(d is not None and (d / name).is_file() for d in (tests_dir, scripts_dir / "tests"))
    try:
        content = path.read_text(encoding="utf-8-sig", errors="replace")
        raw_bytes = lf_bytes(path)
    except OSError as err:
        info = {"path": rel, "has_pep723": False, "floor": None, "has_test": has_test, "has_argparse": False}
        return info, [finding(rel, 1, "syntax-error", str(err), "make the script readable")]
    has_block, requires = pep723_floor(content)
    info = {
        "path": rel,
        "has_pep723": has_block,
        "floor": requires,
        "has_test": has_test,
        "has_argparse": False,
    }
    copy_of = copies.get(raw_bytes)
    if copy_of:
        info["copy_of"] = copy_of
    findings = []
    if not has_block:
        findings.append(
            finding(rel, 1, "pep723-missing", path.name, 'add `# /// script` with requires-python = ">=3.11"')
        )
    elif requires is None or not floor_ok(requires):
        findings.append(finding(rel, 1, "pep723-floor", requires or "(none)", 'set requires-python = ">=3.11"'))
    if not info["has_test"] and not copy_of:
        where = tests_rel or "scripts/tests"
        findings.append(finding(rel, 1, "test-missing", path.name, f"add {where}/{name} (unittest)"))
    try:
        tree = ast.parse(content)
    except SyntaxError as err:
        findings.append(finding(rel, err.lineno or 1, "syntax-error", str(err.msg), "fix the syntax"))
        return info, findings
    info["has_argparse"] = imports_any(tree, {"argparse"})
    if not imports_any(tree, {"argparse", "click", "typer"}) and has_entry_point(tree):
        findings.append(finding(rel, 1, "argparse-missing", path.name, "parse arguments with argparse"))
    findings.extend(scan_ast(tree, rel, custom_io))
    return info, findings


def scan_scripts(skill_root: Path) -> dict:
    """Lint a skill's scripts/*.py for PEP 723, test presence, argparse, offline, and override-I/O rules."""
    skill_root = skill_root.resolve()
    scripts_dir = skill_root / "scripts"
    scripts: list[dict] = []
    findings: list[dict] = []
    mirror = project_mirror(skill_root)
    tests_dir = mirror[0] / "tests" / mirror[1] if mirror else None
    tests_rel = (Path("tests") / mirror[1]).as_posix() if mirror else ""
    if scripts_dir.is_dir():
        copies = shape_scripts()
        for path in sorted((p for p in scripts_dir.glob("*.py") if p.is_file()), key=lambda p: p.as_posix()):
            info, found = scan_script(
                path,
                scripts_dir,
                copies,
                tests_dir,
                tests_rel,
                skill_root.name not in CUSTOMIZATION_OWNERS
                and not (skill_root.name == "bmad-eval" and path.name in ("customization.py", "grade_evals.py")),
            )
            scripts.append(info)
            findings.extend(found)
    findings.sort(key=lambda f: (f["path"], f["line"], f["rule"]))
    return {"skill": skill_root.name, "scripts": scripts, "findings": findings}


# --- Module config-read checks -------------------------------------------------


def _config_files_under(folder: Path):
    for path in sorted(folder.rglob("*"), key=lambda p: p.as_posix()):
        if path.is_file() and not any(part in CONFIG_SKIP_DIRS for part in path.relative_to(folder).parts):
            yield path


def _module_skill_folders(root: Path) -> list[Path]:
    """The folder itself when it is a skill, else its child folders that are."""
    if (root / "SKILL.md").is_file():
        return [root]
    return sorted((p for p in root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file()), key=lambda p: p.as_posix())


def _load_config_manifest(path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise ValueError(f"{path} does not parse: {error}") from None


def flatten_default_keys(value: object, prefix: tuple[str, ...] = ()) -> list[str]:
    if not isinstance(value, dict):
        return []
    keys: list[str] = []
    for part, entry in value.items():
        if not isinstance(part, str) or not part:
            continue
        if isinstance(entry, dict):
            keys.extend(flatten_default_keys(entry, (*prefix, part)))
        else:
            keys.append(".".join((*prefix, part)))
    return keys


def scan_config_reads(root: Path, only_codes: set[str] | None = None, *, installed: bool = False) -> dict | None:
    """Compare a module's `resolve_config.py --key` reads with its record's config_questions and config_defaults."""
    records: dict[str, dict] = {}
    members: list[Path] = []
    folders = _module_skill_folders(root)
    present = {folder.name for folder in folders}
    for folder in folders:
        manifest = folder / "bmod.toml"
        data = _load_config_manifest(manifest) if manifest.is_file() else {}
        bmod = data.get("bmod")
        if isinstance(bmod, dict) and bmod.get("code"):
            code = str(bmod["code"])
            if only_codes is None or code in only_codes:
                questions = bmod.get("config_questions") if isinstance(bmod.get("config_questions"), list) else []
                defaults = flatten_default_keys(bmod.get("config_defaults"))
                entry = {
                    "code": code,
                    "path": manifest.relative_to(root).as_posix(),
                    "questions": [str(q["key"]) for q in questions if isinstance(q, dict) and q.get("key")],
                }
                if defaults:
                    entry["defaults"] = defaults
                if installed and isinstance(bmod.get("skills"), list):
                    absent = [name for name in bmod["skills"] if isinstance(name, str) and name not in present]
                    if absent:
                        entry["absent_skills"] = absent
                records[code] = entry
            if not isinstance(data.get("skill"), dict):
                continue  # a multi-skill record folder holds no member reads
        members.append(folder)
    if not records:
        return None

    declared_by_code = {code: [*record["questions"], *record.get("defaults", [])] for code, record in records.items()}
    unasked = []
    read_keys: set[str] = set()
    for folder in members:
        for path in _config_files_under(folder):
            if path.suffix not in SCANNED_CONFIG_SUFFIXES:
                continue
            text = path.read_text(encoding="utf-8", errors="replace")
            for match in CONFIG_READ_RE.finditer(text):
                code, key = match.groups()
                if code not in records:
                    continue
                declared = declared_by_code[code]
                if key is None:
                    read_keys.update(f"modules.{code}.{q}" for q in declared)
                    continue
                full = f"modules.{code}.{key}"
                read_keys.add(full)
                # A read of a dotted prefix reads every question or default under it.
                under = [q for q in declared if q.startswith(key + ".")]
                read_keys.update(f"modules.{code}.{q}" for q in under)
                if key not in declared and not under:
                    unasked.append(
                        {
                            "skill": folder.name,
                            "file": path.relative_to(root).as_posix(),
                            "line": text.count("\n", 0, match.start()) + 1,
                            "key": full,
                        }
                    )

    unread = [
        {"key": f"modules.{code}.{key}"}
        for code, declared in sorted(declared_by_code.items())
        if not records[code].get("absent_skills")  # Absent members may consume any declared key.
        for key in declared
        if f"modules.{code}.{key}" not in read_keys
    ]
    return {"records": list(records.values()), "unasked": unasked, "unread": unread}


# --- Manifest validation via installed bmad skill ------------------------------


def candidate_bmad_dirs(roots: list[Path]) -> list[Path]:
    candidates: list[Path] = []
    for root in roots:
        candidates.append(root / "bmad")
        candidates.append(root / "core-tools" / "bmad")
    candidates.append(SKILL_ROOT.parent / "bmad")
    if len(SKILL_ROOT.parents) > 1:
        candidates.append(SKILL_ROOT.parents[1] / "core-tools" / "bmad")
    try:
        home = Path.home()
    except RuntimeError:
        home = None
    if home is not None:
        candidates.extend(
            [
                home / ".agents" / "skills" / "bmad",
                home / ".claude" / "skills" / "bmad",
            ]
        )
    return candidates


def find_validator(roots: list[Path]) -> Path | None:
    for folder in candidate_bmad_dirs(roots):
        candidate = folder / "scripts" / "validate_manifests.py"
        if candidate.is_file():
            return candidate
    return None


def _run_manifest_validator(validator_path: Path, skills_dir: Path) -> subprocess.CompletedProcess[str]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    is_single_skill = (skills_dir / "SKILL.md").is_file() or (skills_dir / "bmod.toml").is_file()
    if skills_dir.name == "skills" and not is_single_skill:
        return subprocess.run(
            [sys.executable, "-B", str(validator_path), "--project-root", str(skills_dir.parent)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
    with tempfile.TemporaryDirectory() as tmp:
        staged_skills = Path(tmp) / "skills"
        if is_single_skill:
            staged_skills.mkdir()
            target_link = staged_skills / skills_dir.name
        else:
            target_link = staged_skills
        try:
            target_link.symlink_to(skills_dir, target_is_directory=True)
        except OSError:
            shutil.copytree(skills_dir, target_link, symlinks=True)
        return subprocess.run(
            [sys.executable, "-B", str(validator_path), "--project-root", tmp],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
        )


def validate_bmod_roots(skills_dirs: list[Path], trusted_roots: list[Path]) -> dict:
    validator_path = find_validator(trusted_roots)
    if validator_path is None:
        return {
            "ok": False,
            "roots": [d.as_posix() for d in skills_dirs],
            "output": (
                "error: bmad skill not found; install it with `npx skills add bmad-code-org/BMAD-METHOD --skill bmad`"
            ),
        }
    outputs: list[str] = []
    all_ok = True
    for skills_dir in skills_dirs:
        res = _run_manifest_validator(validator_path, skills_dir)
        out = (res.stdout + res.stderr).strip()
        if out:
            outputs.append(f"[{skills_dir.as_posix()}] {out}" if len(skills_dirs) > 1 else out)
        if res.returncode != 0:
            all_ok = False
    return {"ok": all_ok, "roots": [d.as_posix() for d in skills_dirs], "output": "\n".join(outputs)}


# --- Pre-pass analysis (shared with prepass.py) --------------------------------

PREPASS_TEXT_SUFFIXES = {
    ".md",
    ".py",
    ".toml",
    ".yaml",
    ".yml",
    ".json",
    ".txt",
    ".csv",
    ".html",
    ".sh",
    ".cfg",
    ".ini",
}
MEMORY_RE = re.compile(r"_bmad/memory")
LONG_PARAGRAPH_WORDS = 120
LONG_SENTENCE_WORDS = 60
DENSE_WORDS = 80
DENSE_SENTENCES = 6
SENTENCE_END_RE = re.compile(r"(?<=[.?!])\s+")
CLAUSE_END_RE = re.compile(r"(?<=[.?!;])\s+")
LIST_MARKER_RE = re.compile(r"^(?:[-*+]|\d+[.)])\s+")
TOKEN_RE = re.compile(r"(?<!\{)\{(workflow|agent)\.([A-Za-z_][\w-]*)")
JINJA_STRING_RE = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'')
JINJA_RAW_RE = re.compile(r"\{%-?\s*raw\s*-?%\}.*?\{%-?\s*endraw\s*-?%\}", re.DOTALL)
JINJA_COMMENT_RE = re.compile(r"\{#.*?#\}", re.DOTALL)
JINJA_REF_RE = re.compile(r"(?<![\w.])(workflow|agent)\.([A-Za-z_]\w*)")
TEMPLATE_VAR_RE = re.compile(r"(?<![\w.])(config|workflow|agent)\.([A-Za-z_]\w*)")
JINJA_BIND_RE = re.compile(r"\{%-?\s*(?:for\s+([\w\s,()]+?)\s+in\b|set\s+(\w+)\s*(?:=|-?%\}))")
JINJA_FOR_RE = re.compile(r"^\{%-?\s*for\s+([\w\s,()]+?)\s+in\s+(.*?)\s*-?%\}$", re.DOTALL)
JINJA_ENDFOR_RE = re.compile(r"^\{%-?\s*endfor\b")
JINJA_SET_RE = re.compile(r"^\{%-?\s*set\s+(\w+)\s*(?:=(.*?))?\s*-?%\}$", re.DOTALL)
PERSONA_KEYS = {"identity", "communication_style", "principles"}
ALLOWED_WORKFLOW_BOOLEANS = {"interactive", "orchestrator", "dry_run"}
ALLOWED_AGENT_KEYS = {
    "name",
    "title",
    "icon",
    "role",
    "identity",
    "communication_style",
    "principles",
    "activation_steps_prepend",
    "activation_steps_append",
    "persistent_facts",
    "menu",
    "dominion",
}
# `[ \t]*`, not `\s*`: under MULTILINE, `^\s*` starts the match on a blank line above.
TOML_HEADER_RE = re.compile(r"^[ \t]*\[\[?([^\[\]#\r\n]+)\]\]?[ \t]*(?:#[^\r\n]*)?\r?$", re.MULTILINE)
REPEAT_MIN_WORDS = 8
REPEAT_SIMILARITY = 0.85
WORD_RE = re.compile(r"[a-z0-9_]+(?:['-][a-z0-9_]+)*")


def estimate_tokens(text: str) -> int:
    return len(text) // 4


def iter_text_files(root: Path):
    """Yield text files under root, skipping noise directories and hidden files."""
    for path in sorted(root.rglob("*"), key=lambda p: p.relative_to(root).as_posix()):
        if not path.is_file():
            continue
        parts = path.relative_to(root).parts
        if any(part in TODO_SKIP_DIRS or part.startswith(".") for part in parts):
            continue
        if path.suffix.lower() in PREPASS_TEXT_SUFFIXES:
            yield path


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


def kind_of(rel: Path) -> str:
    parts = rel.parts
    if "assets" in parts[:-1]:
        return "asset"
    if parts[0] == "scripts":
        return "test" if "tests" in parts[1:-1] else "script"
    if rel.suffix == ".md":
        return "entry" if rel.name == "SKILL.md" and len(parts) == 1 else "prompt"
    if rel.suffix == ".toml":
        return "config"
    return "other"


def load_toml(path: Path) -> dict:
    # utf-8-sig, as BMAD's own config reader: a Windows editor can save a byte-order mark, which tomllib rejects.
    try:
        return tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
        return {}


def toml_errors(root: Path) -> list[dict]:
    """Manifests that exist but do not parse; a lens reading an empty table would misjudge the shape."""
    errors = []
    for name in ("customize.toml", "bmod.toml", "help/routing.toml"):
        path = root / name
        if not path.is_file():
            continue
        try:
            tomllib.loads(path.read_text(encoding="utf-8-sig"))
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
            errors.append({"path": name, "error": str(error)})
    return errors


def help_findings(root: Path, kind: str) -> list[dict]:
    """Deterministic checks on module help/routing.toml presence and help/*.md YAML frontmatter."""
    found: list[dict] = []
    if kind in ("record", "record+skill") and not (root / "help" / "routing.toml").is_file():
        found.append(
            {
                "rule": "missing-routing-toml",
                "location": "help/routing.toml:1",
                "detail": "module record has no help/routing.toml",
            }
        )
    help_dir = root / "help"
    if not help_dir.is_dir():
        return found
    for path in sorted((p for p in help_dir.glob("*.md") if p.is_file()), key=lambda p: p.as_posix()):
        rel = f"help/{path.name}"
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError as exc:
            found.append({"rule": "help-frontmatter-invalid", "location": f"{rel}:1", "detail": f"{rel}: {exc}"})
            continue
        try:
            block, _ = frontmatter.split(text)
            meta = frontmatter.load(block, typed=True)
        except ValueError:
            has_fence = bool(frontmatter._FENCE.match(text.removeprefix("\ufeff")))
            rule = "help-frontmatter-invalid" if has_fence else "help-frontmatter-missing"
            detail = (
                f"{rel} frontmatter failed to parse"
                if rule == "help-frontmatter-invalid"
                else f"{rel} has no YAML frontmatter"
            )
            found.append({"rule": rule, "location": f"{rel}:1", "detail": detail})
            continue
        missing: list[str] = []
        for k in ("title", "when"):
            val = meta.get(k)
            if not (isinstance(val, str) and val.strip()):
                missing.append(k)
        tags = meta.get("tags")
        if not (isinstance(tags, list) and any(isinstance(t, str) and t.strip() for t in tags)):
            missing.append("tags")
        if missing:
            found.append(
                {
                    "rule": "help-frontmatter-keys",
                    "location": f"{rel}:1",
                    "detail": f"{rel} missing required frontmatter keys: {', '.join(missing)}",
                }
            )
    return found


def shape_hint(root: Path, skill_text: str | None, *, errors: list[dict] | None = None) -> str:
    if skill_text is None:
        return "unknown"
    scripts = root / "scripts"
    if MEMORY_RE.search(skill_text) or (scripts / "wake.py").is_file() or (scripts / "init-sanctum.py").is_file():
        return "memory-agent"
    toml_errs = toml_errors(root) if errors is None else errors
    if any(e["path"] == "customize.toml" for e in toml_errs):
        return "unknown"
    if "render_skill.py" in skill_text:
        return "rendered"
    if isinstance(load_toml(root / "customize.toml").get("agent"), dict):
        return "agent"
    bmod = load_toml(root / "bmod.toml")
    if isinstance(bmod.get("bmod"), dict):
        return "single-skill-module" if isinstance(bmod.get("skill"), dict) else "multi-skill-module"
    return "plain-skill"


def bmod_kind(root: Path) -> str:
    manifest = root / "bmod.toml"
    if not manifest.is_file():
        return "none"
    data = load_toml(manifest)
    has_record = isinstance(data.get("bmod"), dict)
    has_skill = isinstance(data.get("skill"), dict)
    if has_record and has_skill:
        return "record+skill"
    if has_record:
        return "record"
    if has_skill:
        return "skill"
    return "invalid"


def prose_lines(text: str):
    """(line number, stripped line) for each prose line: frontmatter, fences, headings and tables skipped."""
    text = text.removeprefix("\ufeff")
    _, body = parse_frontmatter(text)
    start = len(text[: len(text) - len(body)].splitlines())
    fence = ""
    for number, line in enumerate(body.splitlines(), start + 1):
        stripped = line.strip()
        marker = FENCE_RE.match(stripped)
        if fence:
            if marker and stripped == marker[1] and stripped[0] == fence[0] and len(stripped) >= len(fence):
                fence = ""
            continue
        if marker and not (marker[1][0] == "`" and "`" in stripped[marker.end() :]):
            fence = marker[1]
            continue
        if stripped and not stripped.startswith(("#", "|")):
            yield number, stripped


def long_paragraphs(text: str) -> list[dict]:
    found = []
    for number, stripped in prose_lines(text):
        words = len(stripped.split())
        longest = max(len(s.split()) for s in SENTENCE_END_RE.split(stripped))
        sentences = len([c for c in CLAUSE_END_RE.split(stripped) if c.strip()])
        dense = words >= DENSE_WORDS and sentences >= DENSE_SENTENCES
        if words > LONG_PARAGRAPH_WORDS or longest > LONG_SENTENCE_WORDS or dense:
            found.append({"line": number, "words": words, "sentences": sentences, "longest_sentence": longest})
    return found


def repeated_passages(texts: dict[str, str]) -> list[dict]:
    """Near-identical sentences in two or more files, by word-sequence similarity."""
    items = []  # (path, line, original sentence, words)
    for path, text in texts.items():
        for number, stripped in prose_lines(text):
            for sentence in SENTENCE_END_RE.split(LIST_MARKER_RE.sub("", stripped)):
                words = WORD_RE.findall(re.sub(r"`[^`]*`", " code ", sentence.lower()))
                if len(words) >= REPEAT_MIN_WORDS:
                    items.append((path, number, sentence.strip(), words))
    index: dict[tuple[str, ...], list[int]] = {}
    for i, (_, _, _, words) in enumerate(items):
        for gram in {tuple(words[k : k + 3]) for k in range(len(words) - 2)}:
            index.setdefault(gram, []).append(i)
    parent = list(range(len(items)))

    def root(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    checked = set()
    for members in index.values():
        if len(members) > 50:  # a stock phrase; real repeats share rarer three-word runs too
            continue
        for a_pos, a in enumerate(members):
            for b in members[a_pos + 1 :]:
                if (a, b) in checked or items[a][0] == items[b][0]:
                    continue
                checked.add((a, b))
                wa, wb = items[a][3], items[b][3]
                if min(len(wa), len(wb)) / max(len(wa), len(wb)) < REPEAT_SIMILARITY:
                    continue
                if SequenceMatcher(None, wa, wb, autojunk=False).ratio() >= REPEAT_SIMILARITY:
                    parent[root(a)] = root(b)
    groups: dict[int, list[int]] = {}
    for i in range(len(items)):
        groups.setdefault(root(i), []).append(i)
    # Sentences repeated at the same places are one passage: a copied paragraph is reported once.
    passages: dict[tuple, list[str]] = {}
    for members in sorted(groups.values(), key=min):
        if len({items[i][0] for i in members}) < 2:
            continue
        members.sort(key=lambda i: (items[i][0], items[i][1]))
        places = tuple(dict.fromkeys((items[i][0], items[i][1]) for i in members))
        passages.setdefault(places, []).append(items[members[0]][2])
    out = [
        {"text": " ".join(texts)[:200], "locations": [{"path": path, "line": line} for path, line in places]}
        for places, texts in passages.items()
    ]
    out.sort(key=lambda g: (g["locations"][0]["path"], g["locations"][0]["line"]))
    return out


def pattern_line_of(text: str, pattern: str, nth: int = 0) -> int:
    """Line of the nth match of pattern in text, 1 when absent."""
    for i, match in enumerate(re.finditer(pattern, text, re.MULTILINE)):
        if i == nth:
            return text.count("\n", 0, match.start()) + 1
    return 1


def key_line(raw: str, table: str, key: str, value: str = "") -> int:
    """Line of `key =` inside [table] (top level when table is ""), from its header to the next one.

    Falls back to the first such line anywhere, for a key set by a dotted key or an inline table.
    """
    pattern = re.compile(rf"^[ \t]*{re.escape(key)}[ \t]*={value}", re.MULTILINE)
    headers = list(TOML_HEADER_RE.finditer(raw))
    starts = [0] if not table else [h.end() for h in headers if re.sub(r"\s+", "", h.group(1)) == table]
    for start in starts:
        end = next((h.start() for h in headers if h.start() >= start), len(raw))
        match = pattern.search(raw, start, end)
        if match:
            return raw.count("\n", 0, match.start()) + 1
    return pattern_line_of(raw, pattern.pattern)


def _mask_match(match: re.Match) -> str:
    return re.sub(r"[^\r\n]", " ", match.group(0))


def _blank_jinja_raw_and_comments(text: str) -> str:
    """Replace Jinja {% raw %} blocks and {# ... #} comments with spaces preserving offsets and newlines."""
    cleaned = JINJA_RAW_RE.sub(_mask_match, text)
    return JINJA_COMMENT_RE.sub(_mask_match, cleaned)


def _strip_toml_comments(raw: str) -> str:
    """Replace TOML `#` comments outside string literals with spaces, preserving offsets and newlines."""
    out: list[str] = []
    n = len(raw)
    i = 0
    while i < n:
        ch = raw[i]
        if ch == "#":
            start = i
            while i < n and raw[i] not in "\r\n":
                i += 1
            out.append(" " * (i - start))
            continue
        if ch in ('"', "'"):
            start = i
            triple = raw[i : i + 3] == ch * 3
            delim = ch * 3 if triple else ch
            i += len(delim)
            if triple:
                while i < n:
                    if ch == '"' and raw[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if raw[i : i + 3] == delim:
                        j = i + 3
                        while j < n and raw[j] == ch and j - i < 5:
                            j += 1
                        i = j
                        break
                    i += 1
            else:
                while i < n and raw[i] not in "\r\n":
                    if ch == '"' and raw[i] == "\\" and i + 1 < n:
                        i += 2
                        continue
                    if raw[i] == ch:
                        i += 1
                        break
                    i += 1
            out.append(raw[start:i])
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _iter_jinja_constructs(text: str) -> list[tuple[int, int, str]]:
    """Linear-time scan for Jinja `{{ ... }}` and `{% ... %}` constructs, skipping quoted string literals."""
    constructs: list[tuple[int, int, str]] = []
    n = len(text)
    i = 0
    exhausted: set[str] = set()
    while i < n - 1:
        if text[i] == "{" and text[i + 1] in ("{", "%"):
            close = "}}" if text[i + 1] == "{" else "%}"
            if close in exhausted:
                i += 2
                continue
            if text.find(close, i + 2) == -1:
                exhausted.add(close)
                i += 2
                continue
            start = i
            j = i + 2
            in_quote = ""
            closed = False
            while j < n:
                ch = text[j]
                if in_quote:
                    if ch in "\r\n":
                        in_quote = ""
                        j += 1
                        continue
                    if ch == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if ch == in_quote:
                        in_quote = ""
                    j += 1
                    continue
                if ch in ('"', "'"):
                    line_end = text.find("\n", j + 1)
                    if text.find(ch, j + 1, n if line_end == -1 else line_end) != -1:
                        in_quote = ch
                        j += 1
                        continue
                if text[j : j + 2] == close:
                    j += 2
                    constructs.append((start, j, text[start:j]))
                    i = j
                    closed = True
                    break
                j += 1
            if not closed:
                exhausted.add(close)
                i = start + 2
            continue
        i += 1
    return constructs


def jinja_tokens(text: str):
    """(offset, table, key) for each workflow.<key> or agent.<key> inside a Jinja construct, bound names skipped."""
    cleaned = _blank_jinja_raw_and_comments(text)
    bound = {name for m in JINJA_BIND_RE.finditer(cleaned) for name in re.findall(r"\w+", m.group(1) or m.group(2))}
    for start, _end, raw_construct in _iter_jinja_constructs(cleaned):
        # String literals name files, not keys: `rendered("workflow.md")`.
        code = JINJA_STRING_RE.sub(lambda m: " " * len(m.group(0)), raw_construct)
        for ref in JINJA_REF_RE.finditer(code):
            if ref.group(1) not in bound:
                yield start + ref.start(), ref.group(1), ref.group(2)


def _blank_non_executable_jinja(text: str) -> str:
    """Replace fenced code blocks, inline code spans, and Jinja raw/comment blocks with spaces preserving newlines."""
    cleaned = blank_fences(text)
    cleaned = CODE_SPAN_RE.sub(_mask_match, cleaned)
    return _blank_jinja_raw_and_comments(cleaned)


def trigger_stats(root: Path, evals_dir: str | None) -> dict:
    """Locate triggers.json (mirror evals dir first, else skill/evals/) and count positive and negative cases."""
    candidates: list[Path] = []
    if evals_dir:
        candidates.append(Path(evals_dir) / "triggers.json")
    candidates.append(root / "evals" / "triggers.json")
    chosen = next((p for p in candidates if p.is_file()), candidates[0])
    if not chosen.is_file():
        return {"path": chosen.as_posix(), "exists": False, "positive": 0, "negative": 0}
    try:
        raw = json.loads(chosen.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        return {"path": chosen.as_posix(), "exists": True, "positive": 0, "negative": 0, "error": str(exc)}
    if not isinstance(raw, list):
        return {
            "path": chosen.as_posix(),
            "exists": True,
            "positive": 0,
            "negative": 0,
            "error": "triggers.json must be a JSON list",
        }
    positive = sum(1 for q in raw if isinstance(q, dict) and q.get("should_trigger") is True)
    negative = sum(1 for q in raw if isinstance(q, dict) and q.get("should_trigger") is False)
    return {"path": chosen.as_posix(), "exists": True, "positive": positive, "negative": negative}


def _template_runtime_var_findings(where: str, text: str) -> list[dict]:
    """Find `config.*`, `workflow.*`, or `agent.*` in a rendered template, respecting loop/set scope."""
    # Jinja renders inside Markdown code fences and inline code spans too; only {% raw %} and {# #} suppress it.
    masked = _blank_jinja_raw_and_comments(text)
    found: list[dict] = []
    set_vars: set[str] = set()
    loop_stack: list[set[str]] = []

    def check_expr(expr: str, base_offset: int) -> None:
        code = JINJA_STRING_RE.sub(lambda m: " " * len(m.group(0)), expr)
        for ref in TEMPLATE_VAR_RE.finditer(code):
            name = ref.group(1)
            if name in set_vars or any(name in frame for frame in loop_stack):
                continue
            offset = base_offset + ref.start()
            found.append(
                {
                    "rule": "template-has-runtime-vars",
                    "location": f"{where}:{text.count(chr(10), 0, offset) + 1}",
                    "detail": f"{name}.{ref.group(2)} inside a file named template",
                }
            )

    for start, _end, raw_construct in _iter_jinja_constructs(masked):
        for_match = JINJA_FOR_RE.match(raw_construct)
        if for_match:
            check_expr(for_match.group(2), start + for_match.start(2))
            loop_stack.append(set(re.findall(r"\w+", for_match.group(1))))
            continue
        if JINJA_ENDFOR_RE.match(raw_construct):
            if loop_stack:
                loop_stack.pop()
            continue
        set_match = JINJA_SET_RE.match(raw_construct)
        if set_match:
            if set_match.group(2) is not None:
                check_expr(set_match.group(2), start + set_match.start(2))
            target_scope = loop_stack[-1] if loop_stack else set_vars
            target_scope.add(set_match.group(1))
            continue
        check_expr(raw_construct, start)
    return found


def customize_findings(
    root: Path, prompt_texts: dict[str, str], all_texts: dict[str, str], rendered: bool
) -> list[dict]:
    path = root / "customize.toml"
    raw = ""
    if path.is_file():
        try:
            raw = path.read_text(encoding="utf-8-sig")
            data = tomllib.loads(raw)
        except (OSError, tomllib.TOMLDecodeError, UnicodeDecodeError):
            return []
    else:
        data = {}
    found = []

    def add(rule: str, line: int, detail: str, where: str = "customize.toml") -> None:
        found.append({"rule": rule, "location": f"{where}:{line}", "detail": detail})

    uncommented = _strip_toml_comments(raw) if raw else ""
    # Jinja reaches the model verbatim in a skill that is not rendered, so there it names nothing.
    # customize.toml is never rendered by Jinja, so only {table.key} tokens apply there.
    for where, text in {**prompt_texts, "customize.toml": uncommented}.items():
        scan_text = text if where == "customize.toml" else _blank_jinja_raw_and_comments(blank_fences(text))
        hits = [(m.start(), m.group(1), m.group(2)) for m in TOKEN_RE.finditer(scan_text)]
        if rendered and where != "customize.toml":
            hits.extend(jinja_tokens(text))
        for offset, table, key in hits:
            declared = data.get(table)
            if not isinstance(declared, dict) or key not in declared:
                add("unknown-token", text.count("\n", 0, offset) + 1, f"{table}.{key} is not declared", where)

    if not rendered:
        if path.is_file() and not any("resolve_customization.py" in t for t in prompt_texts.values()):
            add("missing-resolver-call", 1, "customize.toml exists but no prompt file calls resolve_customization.py")
        for where, text in prompt_texts.items():
            masked = _blank_non_executable_jinja(text)
            for start, _end, raw_construct in _iter_jinja_constructs(masked):
                add(
                    "jinja-without-renderer",
                    text.count("\n", 0, start) + 1,
                    f"Jinja construct `{raw_construct[:60]}` in a skill that does not call render_skill.py",
                    where,
                )
    else:
        for where, text in all_texts.items():
            rel_path = Path(where)
            if rel_path.suffix.lower() != ".md" or where == "SKILL.md" or "template" not in rel_path.name.lower():
                continue
            found.extend(_template_runtime_var_findings(where, text))

    workflow = data.get("workflow")
    if isinstance(workflow, dict):
        others = "\n".join(text for rel, text in all_texts.items() if rel != "customize.toml")
        for key in workflow:
            if key in PERSONA_KEYS:
                add("persona-in-workflow", key_line(raw, "workflow", key), f"workflow.{key} belongs in [agent]")
            if not re.search(rf"""(?:\bworkflow\.|["']){re.escape(key)}(?![\w-])""", others):
                add("unread-key", key_line(raw, "workflow", key), f"workflow.{key} is read nowhere")

    def walk(node: dict, dotted: str) -> None:
        for key, value in node.items():
            name = f"{dotted}.{key}" if dotted else key
            if isinstance(value, bool):
                if dotted == "workflow" and key in ALLOWED_WORKFLOW_BOOLEANS:
                    continue
                line = key_line(raw, dotted, key, r"\s*(?:true|false)\b")
                add("boolean-toggle", line, f"{name} = {str(value).lower()}")
            elif isinstance(value, dict):
                walk(value, name)
            elif isinstance(value, list) and value and all(isinstance(v, dict) for v in value):
                id_kinds = set()
                for n, entry in enumerate(value):
                    has_code = isinstance(entry.get("code"), str) and bool(entry["code"].strip())
                    has_id = isinstance(entry.get("id"), str) and bool(entry["id"].strip())
                    if has_code:
                        id_kinds.add("code")
                    if has_id:
                        id_kinds.add("id")
                    if not has_code and not has_id:
                        line = pattern_line_of(raw, rf"^[ \t]*\[\[\s*{re.escape(name)}\s*\]\]", n)
                        add("entry-without-id", line, f"{name} entry {n + 1} has neither code nor id")
                if id_kinds == {"code", "id"}:
                    line = pattern_line_of(raw, rf"^[ \t]*\[\[\s*{re.escape(name)}\s*\]\]")
                    add("mixed-id-keys", line, f"{name} mixes `code` and `id` across entries")

    walk(data, "")

    agent = data.get("agent")
    if isinstance(agent, dict):
        for key in agent:
            if key not in ALLOWED_AGENT_KEYS:
                add("unknown-agent-key", key_line(raw, "agent", key), f"agent.{key} is not a standard [agent] key")
        missing = [k for k in ("name", "title", "icon") if k not in agent]
        if missing:
            add(
                "agent-missing-field",
                pattern_line_of(raw, r"^[ \t]*\[agent\]"),
                "[agent] has no " + ", ".join(missing),
            )
        menu = agent.get("menu")
        for n, item in enumerate(menu if isinstance(menu, list) else []):
            if not isinstance(item, dict):
                continue
            has_skill = isinstance(item.get("skill"), str) and bool(item["skill"].strip())
            has_prompt = isinstance(item.get("prompt"), str) and bool(item["prompt"].strip())
            if has_skill == has_prompt:
                which = "both skill and prompt" if has_skill else "neither skill nor prompt"
                line = pattern_line_of(raw, r"^[ \t]*\[\[\s*agent\.menu\s*\]\]", n)
                add("menu-item-target", line, f"menu item {item.get('code', n + 1)} has {which}")
    found.sort(key=lambda f: (f["location"].rsplit(":", 1)[0], int(f["location"].rsplit(":", 1)[1]), f["rule"]))
    return found


def scan_prepass(root: Path, *, mirror: dict[str, str | None] | None = None, strict_read: bool = False) -> dict:
    """Compute deterministic pre-pass metrics and advisories without running scan_paths or scan_scripts."""
    root = root.resolve()
    skill_path = root / "SKILL.md"
    skill_text: str | None = None
    if skill_path.is_file():
        try:
            skill_text = read_text(skill_path)
        except OSError:
            if strict_read:
                raise
            skill_text = None

    files = []
    long_lines = []
    skill_md_tokens = 0
    prompt_texts: dict[str, str] = {}
    all_texts: dict[str, str] = {}
    for path in iter_text_files(root):
        rel = path.relative_to(root)
        try:
            text = read_text(path)
        except OSError:
            if strict_read:
                raise
            continue
        tokens = estimate_tokens(text)
        kind = kind_of(rel)
        files.append({"path": rel.as_posix(), "tokens": tokens, "kind": kind})
        if kind != "test":
            all_texts[rel.as_posix()] = text
        if kind in ("entry", "prompt"):
            prompt_texts[rel.as_posix()] = text
        if kind in ("entry", "prompt") or (kind == "asset" and rel.suffix == ".md"):
            long_lines.extend({"path": rel.as_posix(), **found} for found in long_paragraphs(text))
        if path == skill_path:
            skill_md_tokens = tokens

    meta = parse_frontmatter(skill_text)[0] if skill_text is not None else None
    description = (meta or {}).get("description", "")
    frontmatter_ok = bool(meta and meta.get("name") == root.name and description and not bad_frontmatter_keys(meta))

    resolved_mirror = mirror if mirror is not None else mirror_paths(root)
    kind = bmod_kind(root)
    errors = toml_errors(root)
    return {
        "skill": root.name,
        "shape_hint": shape_hint(root, skill_text, errors=errors),
        "files": files,
        "skill_md_tokens": skill_md_tokens,
        "total_tokens": sum(f["tokens"] for f in files),
        "token_method": "chars/4",
        **resolved_mirror,
        "triggers": trigger_stats(root, resolved_mirror["evals_dir"]),
        "has_customize": (root / "customize.toml").is_file(),
        "has_scripts": (root / "scripts").is_dir(),
        "description_chars": len(description),
        "has_use_when": bool(USE_WHEN_RE.search(description)),
        "frontmatter_ok": frontmatter_ok,
        "bmod_kind": kind,
        "toml_errors": errors,
        "help_findings": help_findings(root, kind),
        "long_paragraphs": long_lines,
        "customize_findings": customize_findings(
            root, prompt_texts, all_texts, skill_text is not None and "render_skill.py" in skill_text
        ),
        "repeated_passages": repeated_passages(prompt_texts),
    }


# --- Discovery, test runner, and top-level orchestration -----------------------


def _search_root(target: Path) -> Path:
    return (
        target / "skills"
        if (target / "skills").is_dir() and ((target / ".git").exists() or (target / "_bmad").is_dir())
        else target
    )


def is_legacy_module(target: Path) -> bool:
    """Detect old-format modules at target or at any module/skill depth discovered under target."""
    if (
        (target / "module.yaml").is_file()
        or (target / "module-help.csv").is_file()
        or (target / "assets" / "module.yaml").is_file()
        or (target / "assets" / "module-help.csv").is_file()
        or (target / "assets" / "module-setup.md").is_file()
        or any((target / "scripts" / name).is_file() for name in LEGACY_MERGE_SCRIPTS)
    ):
        return True
    if (target / "SKILL.md").is_file():
        return False
    search_root = _search_root(target)
    seen_dirs: set[Path] = set()
    for root_str, dirs, files in os.walk(search_root, followlinks=True):
        current = Path(root_str)
        try:
            real = current.resolve()
        except (OSError, RuntimeError):
            dirs[:] = []
            continue
        if real in seen_dirs:
            dirs[:] = []
            continue
        seen_dirs.add(real)
        if (
            "module.yaml" in files
            or "module-help.csv" in files
            or (current / "assets" / "module.yaml").is_file()
            or (current / "assets" / "module-help.csv").is_file()
            or (current / "assets" / "module-setup.md").is_file()
        ):
            return True
        if "SKILL.md" in files and (current / "SKILL.md").is_file():
            if any((current / "scripts" / name).is_file() for name in LEGACY_MERGE_SCRIPTS):
                return True
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in DISCOVERY_SKIP_DIRS and not d.startswith("."))
    return False


def discover_skills(target: Path) -> list[Path]:
    """Find shipped skill folders under target, stopping descent at each skill root and following skill symlinks."""
    if (target / "SKILL.md").is_file():
        return [target]
    search_root = _search_root(target)
    found: list[Path] = []
    seen_dirs: set[Path] = set()
    for root_str, dirs, files in os.walk(search_root, followlinks=True):
        current = Path(root_str)
        try:
            real = current.resolve()
        except (OSError, RuntimeError):
            dirs[:] = []
            continue
        if real in seen_dirs:
            dirs[:] = []
            continue
        seen_dirs.add(real)
        if "SKILL.md" in files and (current / "SKILL.md").is_file():
            found.append(current)
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d not in DISCOVERY_SKIP_DIRS and not d.startswith("."))
    return sorted(found, key=lambda p: p.as_posix())


def _read_bmod_dict(folder: Path) -> dict | None:
    manifest = folder / "bmod.toml"
    if not manifest.is_file():
        return None
    try:
        data = tomllib.loads(manifest.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return None
    return data if isinstance(data, dict) else None


def module_roots_and_codes(skills: list[Path]) -> list[tuple[Path, set[str]]]:
    """Derive each unique module root and its discovered [bmod] codes without double-scanning nested single-skill roots."""
    by_root: dict[Path, set[str]] = {}
    single_roots: set[Path] = set()
    for folder in skills:
        data = _read_bmod_dict(folder)
        if not data or not isinstance(data.get("bmod"), dict):
            continue
        code = data["bmod"].get("code")
        if not code:
            continue
        is_single = isinstance(data.get("skill"), dict)
        root = (folder if is_single else folder.parent).resolve()
        by_root.setdefault(root, set()).add(str(code))
        if is_single:
            single_roots.add(root)
    # If a parent multi-skill root is already scanned, merge any single-skill child root into it to avoid duplicates.
    for sroot in list(single_roots):
        parent = sroot.parent.resolve()
        if parent in by_root and parent != sroot:
            by_root[parent].update(by_root.pop(sroot))
    return sorted(by_root.items(), key=lambda item: item[0].as_posix())


def _find_bmod_skills_roots(target: Path, skills: list[Path], project_root: Path | None) -> list[Path]:
    """Identify skills directories containing [bmod] records relevant to target (never sweeping unrelated home records)."""
    has_bmod = any(_read_bmod_dict(s) is not None for s in skills)
    if not has_bmod:
        return []
    candidates: list[Path] = []
    if (target / "skills").is_dir() and ((target / ".git").exists() or (target / "_bmad").is_dir()):
        candidates.append((target / "skills").resolve())
    for folder in skills:
        for anc in (folder.parent, folder.parent.parent):
            if anc.name == "skills" and anc.is_dir():
                candidates.append(anc.resolve())
                break
    if not candidates and project_root is not None:
        for rel in (Path("skills"), Path(".agents/skills"), Path(".claude/skills")):
            cand = (project_root / rel).resolve()
            if cand.is_dir() and any(s.resolve().is_relative_to(cand) for s in skills):
                candidates.append(cand)
    if not candidates:
        for mod_root, _ in module_roots_and_codes(skills):
            candidates.append(mod_root)
    unique: list[Path] = []
    seen: set[Path] = set()
    for cand in candidates:
        if cand in seen or not cand.is_dir():
            continue
        if any(
            _read_bmod_dict(p) is not None and isinstance((_read_bmod_dict(p) or {}).get("bmod"), dict)
            for p in discover_skills(cand)
        ):
            seen.add(cand)
            unique.append(cand)
    return sorted(unique, key=lambda p: p.as_posix())


def _script_pep723_deps(skill_dir: Path) -> list[str]:
    deps: list[str] = []
    scripts_dir = skill_dir / "scripts"
    if not scripts_dir.is_dir():
        return deps
    for path in sorted(scripts_dir.glob("*.py"), key=lambda p: p.as_posix()):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        _has_block, meta = _parse_pep723(text)
        raw_deps = meta.get("dependencies") if isinstance(meta, dict) else None
        if isinstance(raw_deps, list):
            for dep in raw_deps:
                if isinstance(dep, str) and dep not in deps:
                    deps.append(dep)
    return deps


def _test_python_cmd(skill_dir: Path, test_root: Path) -> list[str]:
    deps = _script_pep723_deps(skill_dir)
    if deps:
        uv = shutil.which("uv")
        if uv:
            cmd = [uv, "run", "--no-project"]
            for dep in deps:
                cmd.extend(["--with", dep])
            return [*cmd, "python", "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]
        mirror = project_mirror(skill_dir)
        stop_root = mirror[0] if mirror is not None else skill_dir.resolve()
        for parent in (skill_dir.resolve(), *skill_dir.resolve().parents):
            venv_py = parent / ".venv" / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
            if venv_py.is_file():
                return [str(venv_py), "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]
            if parent == stop_root:
                break
    return [sys.executable, "-B", "-m", "unittest", "discover", "-s", str(test_root), "-p", "test_*.py"]


def _pyproject_pythonpaths(test_root: Path) -> list[str]:
    """Read tool.pytest.ini_options.pythonpath from the nearest pyproject.toml above test_root."""
    for parent in test_root.resolve().parents:
        pyproject = parent / "pyproject.toml"
        if not pyproject.is_file():
            continue
        try:
            data = tomllib.loads(pyproject.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError):
            return []
        raw = data.get("tool", {}).get("pytest", {}).get("ini_options", {}).get("pythonpath")
        entries = [raw] if isinstance(raw, str) else raw if isinstance(raw, list) else []
        paths: list[str] = []
        for entry in entries:
            if not isinstance(entry, str) or not entry.strip():
                continue
            candidate = (parent / entry).resolve()
            if candidate.is_dir():
                paths.append(str(candidate))
        return paths
    return []


def run_skill_tests(skill_dir: Path, tests_dir: str | None) -> dict | None:
    if not (skill_dir / "scripts").is_dir():
        return None
    candidates = [Path(tests_dir)] if tests_dir else []
    candidates.append(skill_dir / "scripts" / "tests")
    test_root = next((c for c in candidates if c.is_dir() and any(p.is_file() for p in c.glob("test_*.py"))), None)
    if test_root is None:
        return None
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    extra_paths = _pyproject_pythonpaths(test_root)
    if extra_paths:
        existing = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = os.pathsep.join([*extra_paths, existing] if existing else extra_paths)
    res = subprocess.run(
        _test_python_cmd(skill_dir, test_root),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
    )
    output = (res.stdout + res.stderr).strip()
    count = re.search(r"^Ran (\d+) tests? in ", output, re.MULTILINE)
    count_all = int(count[1]) if count else 0
    skipped_match = re.search(r"^(?:OK|FAILED) \(.*?skipped=(\d+)", output, re.MULTILINE)
    skipped = int(skipped_match[1]) if skipped_match else 0
    executed = count_all - skipped
    return {
        "skill": skill_dir.name,
        "dir": test_root.as_posix(),
        "ok": res.returncode == 0 and executed > 0,
        "executed": executed,
        "skipped": skipped,
        "output": output,
    }


def run_checks(
    target: Path,
    *,
    project_root: Path | None = None,
    roots: list[Path] | None = None,
    any_name: bool = False,
    outside_bmad: bool = False,
    allow: tuple[str, ...] = (),
    run_tests: bool = False,
    draft: bool = False,
    installed: bool = False,
) -> dict:
    if is_legacy_module(target):
        return {
            "ok": False,
            "target": target.as_posix(),
            "legacy_module": True,
            "message": "old-format module: convert it with the migrate mode",
            "skills": [],
            "config_reads": None,
            "bmod_validation": None,
            "tests": None,
            "counts": {
                "init": 0,
                "paths": 0,
                "scripts": 0,
                "toml": 0,
                "config_reads": 0,
                "bmod": 0,
                "tests_failed": 0,
                "total": 1,
            },
        }

    skills = discover_skills(target)
    if not skills:
        raise ValueError(f"no SKILL.md found under {target}")

    skill_reports: list[dict] = []
    test_reports: list[dict] = []
    ok = True
    init_count = path_count = script_count = toml_count = customize_count = 0

    for skill_dir in skills:
        # Runtime installation can mix first-party dependencies and third-party skills.
        # Repository-only policies and mirrored tests apply to source, not shipped folders.
        init_res = check_init(skill_dir, any_name or installed, outside_bmad=outside_bmad and not installed)
        path_res = {"findings": []} if installed else scan_paths(skill_dir, allow=allow)
        script_res = {"findings": []} if installed else scan_scripts(skill_dir)
        pre_res = scan_prepass(
            skill_dir,
            mirror={
                "evals_dir": init_res["evals_dir"],
                "tests_dir": init_res["tests_dir"],
                "skill_path": init_res["skill_path"],
            },
        )
        if draft:
            init_res["findings"] = [
                i
                for i in init_res["findings"]
                if i["rule"] != "todo-left" and not (i["rule"] == "description-trigger" and "[TODO:" in str(i))
            ]
        invalid = [
            i
            for i in pre_res["customize_findings"]
            if i["rule"] in ("unknown-token", "menu-item-target", "mixed-id-keys")
        ]
        if invalid:
            customize_count += len(invalid)
            ok = False
        init_count += len(init_res["findings"])
        path_count += len(path_res["findings"])
        script_count += len(script_res["findings"])
        toml_count += len(pre_res["toml_errors"])
        if init_res["findings"] or path_res["findings"] or script_res["findings"] or pre_res["toml_errors"]:
            ok = False
        skill_reports.append(
            {
                "skill": skill_dir.name,
                "path": skill_dir.as_posix(),
                "evals_dir": init_res["evals_dir"],
                "tests_dir": init_res["tests_dir"],
                "shape_hint": pre_res["shape_hint"],
                "bmod_kind": pre_res["bmod_kind"],
                "skill_md_tokens": pre_res["skill_md_tokens"],
                "description_chars": pre_res["description_chars"],
                "triggers": pre_res["triggers"],
                "init_findings": init_res["findings"],
                "path_findings": path_res["findings"],
                "script_findings": script_res["findings"],
                "toml_errors": pre_res["toml_errors"],
                "customize_findings": pre_res["customize_findings"],
                "help_findings": pre_res["help_findings"],
                "long_paragraphs": pre_res["long_paragraphs"],
                "repeated_passages": pre_res["repeated_passages"],
            }
        )
        if run_tests:
            test_res = run_skill_tests(skill_dir, init_res["tests_dir"])
            if test_res is not None:
                test_reports.append(test_res)
                if not test_res["ok"]:
                    ok = False

    config_reads = None
    cfg_count = 0
    mod_entries = module_roots_and_codes(skills)
    if mod_entries:
        records: list[dict] = []
        unasked: list[dict] = []
        unread: list[dict] = []
        errors: list[dict] = []
        for mod_root, codes in mod_entries:
            try:
                cfg = scan_config_reads(mod_root, only_codes=codes, installed=installed)
            except (OSError, ValueError, SystemExit) as exc:
                errors.append({"root": mod_root.as_posix(), "error": str(exc)})
                ok = False
                continue
            if cfg is None:
                errors.append({"root": mod_root.as_posix(), "error": "no module record parsed at module root"})
                ok = False
                continue
            records.extend(cfg["records"])
            unasked.extend(cfg["unasked"])
            unread.extend(cfg["unread"])
        cfg_count = len(unasked) + len(unread) + len(errors)
        if cfg_count:
            ok = False
        config_reads = {
            "modules": [r.as_posix() for r, _ in mod_entries],
            "records": records,
            "unasked": unasked,
            "unread": unread,
            "errors": errors,
        }

    bmod_validation = None
    bmod_failed = 0
    bmod_roots = _find_bmod_skills_roots(target, skills, project_root)
    registered = any(_read_bmod_dict(folder) is not None for folder in skills)
    if installed:
        bmod_roots = [target.parent if (target / "SKILL.md").is_file() else target]
    if bmod_roots:
        # Never forward default project roots as trusted validator sources (guards against untrusted repos).
        trusted_roots = roots or []
        validator = find_validator(trusted_roots) if installed else None
        if installed and not validator:
            bmod_validation = {
                "ok": False,
                "roots": [str(bmod_roots[0])],
                "output": "Installed discovery needs a trusted BMad validator.",
            }
        elif installed:
            proc = subprocess.run(
                [sys.executable, "-B", str(validator), "--installed", str(bmod_roots[0])],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            output = (proc.stdout + proc.stderr).strip()
            if proc.returncode == 2 and "--installed" in proc.stderr:
                output += "\nIf the validator lacks --installed, update BMad core alongside Toolsmith and retry."
            bmod_validation = {
                "ok": proc.returncode == 0,
                "roots": [str(bmod_roots[0])],
                "output": output,
            }
        else:
            bmod_validation = validate_bmod_roots(bmod_roots, trusted_roots)
        if not bmod_validation["ok"]:
            ok = False
            bmod_failed = 1

    elif registered:
        bmod_validation = {
            "ok": False,
            "roots": [],
            "output": "Module record unavailable. Check the member alongside its record.",
        }
        ok = False
        bmod_failed = 1
    tests_failed = sum(1 for t in test_reports if not t["ok"])
    return {
        "ok": ok,
        "scope": "draft" if draft else "installed" if installed else "source",
        "ready": ok and not draft,
        "unchecked": (["source policies", "mirrored tests"] if installed else ["installed discovery"])
        + ["activation", "behavior"],
        "target": target.as_posix(),
        "legacy_module": False,
        "message": None,
        "skills": skill_reports,
        "config_reads": config_reads,
        "bmod_validation": bmod_validation,
        "tests": test_reports if run_tests else None,
        "counts": {
            "init": init_count,
            "paths": path_count,
            "scripts": script_count,
            "toml": toml_count,
            "config_reads": cfg_count,
            "bmod": bmod_failed,
            "tests_failed": tests_failed,
            "invalid_customization": customize_count,
            "total": customize_count
            + init_count
            + path_count
            + script_count
            + toml_count
            + cfg_count
            + bmod_failed
            + tests_failed,
        },
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("target", type=Path, help="skill folder, module folder, or repository")
    p.add_argument("--project-root", type=Path, help="project root holding _bmad/ or skills/ (for manifest checks)")
    p.add_argument(
        "--root",
        type=Path,
        action="append",
        help="trusted skills folder to locate bmad for manifest validation (repeatable)",
    )
    name_mode = p.add_mutually_exclusive_group()
    name_mode.add_argument("--any-name", action="store_true", help="accept any kebab-case skill name")
    name_mode.add_argument(
        "--outside-bmad",
        action="store_true",
        help="reject bmad- names and require multi-skill module members to carry their module code prefix",
    )
    p.add_argument(
        "--allow", action="append", default=[], metavar="RULE", help="suppress a path-check rule (repeatable)"
    )
    scope = p.add_mutually_exclusive_group()
    scope.add_argument("--draft", action="store_true", help="permit unfinished TODOs, never report ready")
    scope.add_argument("--installed", action="store_true", help="validate a flat install with the core runtime")
    p.add_argument("--run-tests", action="store_true", help="discover and run each skill's unittest suite")
    args = p.parse_args(argv)
    if not args.target.is_dir():
        p.error(f"not a directory: {args.target}")
    if args.project_root is not None and not args.project_root.is_dir():
        p.error(f"not a directory: {args.project_root}")
    unknown = sorted(set(args.allow) - PATH_RULES)
    if unknown:
        p.error(f"unknown rule(s): {', '.join(unknown)}; rules: {', '.join(sorted(PATH_RULES))}")
    try:
        result = run_checks(
            args.target.resolve(),
            project_root=args.project_root.resolve() if args.project_root else None,
            roots=[r.resolve() for r in args.root] if args.root else None,
            any_name=args.any_name,
            outside_bmad=args.outside_bmad,
            allow=tuple(args.allow),
            run_tests=args.run_tests,
            draft=args.draft,
            installed=args.installed,
        )
    except ValueError as exc:
        print(f"check_skill: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
