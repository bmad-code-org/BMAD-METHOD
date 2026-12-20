#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""scan_paths: lint a skill's Markdown files and customize.toml, and its eval JSON for absolute paths, for path conventions.

Rules, each a `rule` value in the findings:
  bare-script-call   `uv run scripts/x.py`, `uv run ./scripts/x.py`, or `run`/`execute`/`invoke` on a bare
                     `scripts/x.py` path; a skill's own scripts run as `uv run "{skill-root}/scripts/x.py"`
                     because the agent's working directory is the project
  unquoted-root-path a `{project-root}` or `{skill-root}` argument in a `uv run` command that is not wrapped
                     in double quotes as a complete argument (paths with spaces would split)
  installed-path     `{installed_path}` or an `installed_path` definition, a pre-skill leftover
  absolute-path      /Users/, /home/ or C:\\ paths, which do not travel between machines; a `~/` path names the
                     user's own home and is allowed (eval cases refuse it, see below)
  cross-skill-ref    a path into another skill's folder (skills/<other>/..., .claude/skills/<other>/..., or
                     a ../ path that leaves this skill); to use another skill, invoke it by name
  missing-file       a backticked bare path (`references/x.md`) that does not exist from the skill root, when its
                     first folder is `references` or exists from the skill root or the file's folder (otherwise it
                     is prose); one that exists only from the file's folder is reported with its skill-root form; or
                     a `{skill-root}/...` path, backticked or not and inside `uv run` command lines and fences too,
                     that does not exist under the skill root. Paths holding a placeholder (`<`, `*`, `{`, `[`)
                     are not resolved. Files under assets/ and files named sample-* are not checked, they
                     describe emitted output
  old-module-format  a `module.yaml` or `module-help.csv` mention; modules are described by bmod.toml now. Pass
                     `--allow old-module-format` for skills that document the old format on purpose
  python-call        `python x.py`, `python3 -m x` or `pip install`; every script runs as `uv run <path>`,
                     which reads the script's PEP 723 header for its dependencies. `uv pip install --python <path>`
                     is not flagged: it installs into a named environment, such as an external app's own venv
  retired-skill      a skill name an installed module retired, read from the `retired.toml` files beside the target and
                     beside this script (and one level up from a skills/<module>/ folder) (`renamed` gives the successor
                     as the fix). Pass `--allow retired-skill` when a skill names retired skills on purpose
  eval-json-invalid  a JSON file under the skill's evals folder that fails to parse
  manifest-invalid   a `bmod.toml` or `retired.toml` file read during scanning that cannot be read or fails to parse
  file-unreadable    a Markdown file or `customize.toml` that exists but cannot be read

Fenced code blocks are checked for bare-script-call, installed-path, absolute-path, old-module-format, python-call
and `{skill-root}/...` paths (a wrong example teaches the wrong call), and skipped for backticked bare paths.
The root customize.toml gets the same rules as a Markdown file, with its comment lines left out.

Usage:
  scan_paths.py <skill-folder> [--allow RULE ...]

--allow suppresses a rule by name, for a skill that documents the old format on purpose
(`--allow old-module-format`).

Output, one JSON object on stdout:
  {"skill": str, "files_scanned": int, "findings": [{"path", "line", "rule", "text", "fix"}, ...]}
Exit 0 when clean, 1 when there are findings, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tomllib
from pathlib import Path, PurePosixPath, PureWindowsPath

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv"}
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
# `uv pip install --python <interpreter>` installs into a named environment, such as an external app's own venv.
UV_PIP_PREFIX_RE = re.compile(r"\buv[ \t]+$")
UV_PIP_TARGET_RE = re.compile(r"(?:^|[ \t])(?:--python(?:[ \t=])|-p[ \t]+\S)")
BACKTICK_REF_RE = re.compile(r"`([^`\s]+/[^`\s]+\.(?:md|yaml|yml|toml|json|csv|txt|xml|py|html))`")
SKILL_DIR_RE = re.compile(
    r"(?:^|/)(skills|\.claude/skills|\.agents/skills|_bmad)/([a-z0-9][a-z0-9-]*)/(?:([a-z0-9][a-z0-9-]*)/)?"
)
WINDOWS_DRIVE_RE = re.compile(r"^[A-Za-z]:")
# Runtime folders under _bmad that are not skills.
RULES = {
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
BMAD_RUNTIME_DIRS = {"scripts", "config", "custom", "memory", "render", "_config", "knowledge"}


def finding(path: str, line: int, rule: str, text: str, fix: str) -> dict:
    return {"path": path, "line": line, "rule": rule, "text": text.strip()[:200], "fix": fix}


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


def iter_md_files(skill_root: Path):
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(skill_root):
        dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIRS and not d.startswith("."))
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


def _is_uv_pip_install_into_named_env(content: str, match: re.Match) -> bool:
    line_start = content.rfind("\n", 0, match.start()) + 1
    if not match.group(0).startswith("pip") or not UV_PIP_PREFIX_RE.search(content[line_start : match.start()]):
        return False
    rest = re.match(r"(?:\\\r?\n|[^\r\n`;&|])*", content[match.end() :]).group(0)
    return bool(UV_PIP_TARGET_RE.search(re.sub(r"\\\r?\n", " ", rest)))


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
            if rule == "python-call" and _is_uv_pip_install_into_named_env(content, match):
                continue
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


def _toml_error_line(err: Exception) -> int:
    match = re.search(r"at line (\d+)", str(err))
    return int(match.group(1)) if match else 1


def _display_path(path: Path, skill_root: Path) -> str:
    try:
        return path.resolve().relative_to(skill_root.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def own_module_skills(skill_root: Path, errors: list[dict] | None = None) -> set[str]:
    """The skills the target's own module ships, from its record's [bmod] skills list: the target's own
    bmod.toml for a record, else the record its [skill] names, beside it or one folder up."""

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
    """Retired skill name -> fix, from the retired.toml of every module record in the skills folders that hold
    the target skill and this script's own skill (the folders where installed modules sit side by side)."""
    # A skill's parent holds its sibling skills; the folder above counts only when it is a `skills/` folder
    # grouping modules (skills/<module>/<skill>), never a shared temp or home folder.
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


def scan_skill(skill_root: Path, allow: tuple[str, ...] = ()) -> dict:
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
        findings.extend(_scan_text(content, rel, skill_root, retired))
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
            # The same test the eval runner applies: any absolute or home path is refused there.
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


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill", type=Path, help="skill folder to scan")
    p.add_argument("--allow", action="append", default=[], metavar="RULE", help="suppress a rule by name (repeatable)")
    args = p.parse_args(argv)
    if not args.skill.is_dir():
        p.error(f"not a directory: {args.skill}")
    unknown = sorted(set(args.allow) - RULES)
    if unknown:
        p.error(f"unknown rule(s): {', '.join(unknown)}; rules: {', '.join(sorted(RULES))}")
    result = scan_skill(args.skill, tuple(args.allow))
    print(json.dumps(result, indent=2))
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
