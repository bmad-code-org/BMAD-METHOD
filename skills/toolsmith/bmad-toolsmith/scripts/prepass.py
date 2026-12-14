#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7", "tiktoken"]
# ///
"""prepass: the deterministic pre-pass the review lenses read before opening any file.

One skill folder in, one JSON object out. Token counts come from count_tokens, path findings from
scan_paths and script findings from scan_scripts, all imported from this folder, so the numbers match
what each script prints on its own.

shape_hint is inferred, first match wins:
  memory-agent         `_bmad/memory` in SKILL.md, or scripts/wake.py or scripts/init-sanctum.py present
  rendered-agent       SKILL.md calls render_skill.py and customize.toml has an [agent] table
  rendered-skill       SKILL.md calls render_skill.py
  agent                customize.toml has an [agent] table
  single-skill-module  bmod.toml has both [bmod] and [skill]
  multi-skill-module   bmod.toml has [bmod] only (a module record)
  script-utility       scripts/ exists and SKILL.md is under 60 lines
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
  token_method is tiktoken, or fallback (characters / 4) when any file could not be counted with tiktoken.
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
    boolean-toggle            a true or false value, outside array-of-tables entries (where it is data)
    agent-missing-field       [agent] without `name`, `title` or `icon`
    menu-item-target          an [[agent.menu]] item with both or neither of `skill` and `prompt`
  location is "<path>:<line>"; a key's line is found inside its own table. Nothing is reported when customize.toml does not parse; toml_errors has it.
  repeated_passages groups near-identical sentences (at least 8 words, outside code fences) found in two or
  more entry or prompt files; text is the first one, locations every place it appears.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from difflib import SequenceMatcher  # noqa: E402

import frontmatter  # noqa: E402
from count_tokens import count_tokens, iter_text_files, read_text  # noqa: E402
from init_skill import USE_WHEN_RE, bad_frontmatter_keys, mirror_paths, parse_frontmatter  # noqa: E402
from scan_paths import scan_skill  # noqa: E402
from scan_scripts import scan_scripts  # noqa: E402

MEMORY_RE = re.compile(r"_bmad/memory")
SCRIPT_UTILITY_MAX_LINES = 60
LONG_PARAGRAPH_WORDS = 120
LONG_SENTENCE_WORDS = 60
DENSE_WORDS = 80
DENSE_SENTENCES = 6
SENTENCE_END_RE = re.compile(r"(?<=[.?!])\s+")
CLAUSE_END_RE = re.compile(r"(?<=[.?!;])\s+")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})")
FENCE_LINE_RE = re.compile(r"^[ \t]*(`{3,}|~{3,})([^\r\n]*)$")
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
INLINE_CODE_RE = re.compile(r"(`+)(?!`).*?(?<!`)\1(?!`)")
PERSONA_KEYS = {"identity", "communication_style", "principles"}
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
        except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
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


def shape_hint(root: Path, skill_text: str | None) -> str:
    if skill_text is None:
        return "unknown"
    scripts = root / "scripts"
    if MEMORY_RE.search(skill_text) or (scripts / "wake.py").is_file() or (scripts / "init-sanctum.py").is_file():
        return "memory-agent"
    if any(e["path"] == "customize.toml" for e in toml_errors(root)):
        return "unknown"
    is_agent = isinstance(load_toml(root / "customize.toml").get("agent"), dict)
    if "render_skill.py" in skill_text:
        return "rendered-agent" if is_agent else "rendered-skill"
    if is_agent:
        return "agent"
    bmod = load_toml(root / "bmod.toml")
    if isinstance(bmod.get("bmod"), dict):
        return "single-skill-module" if isinstance(bmod.get("skill"), dict) else "multi-skill-module"
    if scripts.is_dir() and len(skill_text.splitlines()) < SCRIPT_UTILITY_MAX_LINES:
        return "script-utility"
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


def line_of(text: str, pattern: str, nth: int = 0) -> int:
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
    return line_of(raw, pattern.pattern)


def _mask_match(match: re.Match) -> str:
    return re.sub(r"[^\r\n]", " ", match.group(0))


def _blank_fences_commonmark(text: str) -> str:
    """Replace CommonMark fenced code blocks with spaces while preserving offsets and newlines."""
    out: list[str] = []
    open_char = ""
    open_len = 0
    for line in text.splitlines(keepends=True):
        body = line.rstrip("\r\n")
        eol = line[len(body) :]
        if not open_char:
            match = FENCE_LINE_RE.match(body)
            if match:
                marker, info = match.group(1), match.group(2)
                if marker[0] != "`" or "`" not in info:
                    open_char = marker[0]
                    open_len = len(marker)
                    out.append(" " * len(body) + eol)
                    continue
            out.append(line)
        else:
            out.append(" " * len(body) + eol)
            close = body.strip(" \t")
            if len(close) >= open_len and set(close) == {open_char}:
                open_char = ""
    return "".join(out)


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
    cleaned = _blank_fences_commonmark(text)
    cleaned = INLINE_CODE_RE.sub(_mask_match, cleaned)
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
        hits = [(m.start(), m.group(1), m.group(2)) for m in TOKEN_RE.finditer(text)]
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
            if not re.search(rf"(?<![\w-]){re.escape(key)}(?![\w-])", others):
                add("unread-key", key_line(raw, "workflow", key), f"workflow.{key} is read nowhere")

    def walk(node: dict, dotted: str) -> None:
        for key, value in node.items():
            name = f"{dotted}.{key}" if dotted else key
            if isinstance(value, bool):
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
                        line = line_of(raw, rf"^[ \t]*\[\[\s*{re.escape(name)}\s*\]\]", n)
                        add("entry-without-id", line, f"{name} entry {n + 1} has neither code nor id")
                if id_kinds == {"code", "id"}:
                    line = line_of(raw, rf"^[ \t]*\[\[\s*{re.escape(name)}\s*\]\]")
                    add("mixed-id-keys", line, f"{name} mixes `code` and `id` across entries")

    walk(data, "")

    agent = data.get("agent")
    if isinstance(agent, dict):
        for key in agent:
            if key not in ALLOWED_AGENT_KEYS:
                add("unknown-agent-key", key_line(raw, "agent", key), f"agent.{key} is not a standard [agent] key")
        missing = [k for k in ("name", "title", "icon") if k not in agent]
        if missing:
            add("agent-missing-field", line_of(raw, r"^[ \t]*\[agent\]"), "[agent] has no " + ", ".join(missing))
        menu = agent.get("menu")
        for n, item in enumerate(menu if isinstance(menu, list) else []):
            if not isinstance(item, dict):
                continue
            has_skill = isinstance(item.get("skill"), str) and bool(item["skill"].strip())
            has_prompt = isinstance(item.get("prompt"), str) and bool(item["prompt"].strip())
            if has_skill == has_prompt:
                which = "both skill and prompt" if has_skill else "neither skill nor prompt"
                line = line_of(raw, r"^[ \t]*\[\[\s*agent\.menu\s*\]\]", n)
                add("menu-item-target", line, f"menu item {item.get('code', n + 1)} has {which}")
    found.sort(key=lambda f: (f["location"].rsplit(":", 1)[0], int(f["location"].rsplit(":", 1)[1]), f["rule"]))
    return found


def build(root: Path) -> dict:
    skill_path = root / "SKILL.md"
    skill_text = read_text(skill_path) if skill_path.is_file() else None

    files = []
    long_lines = []
    skill_md_tokens = 0
    method = "tiktoken"
    prompt_texts: dict[str, str] = {}
    all_texts: dict[str, str] = {}
    for path in iter_text_files(root):
        rel = path.relative_to(root)
        text = read_text(path)
        tokens, used = count_tokens(text)
        if used == "fallback":
            method = "fallback"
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

    scripts_result = scan_scripts(root)
    mirror = mirror_paths(root)
    kind = bmod_kind(root)
    return {
        "skill": root.name,
        "shape_hint": shape_hint(root, skill_text),
        "files": files,
        "skill_md_tokens": skill_md_tokens,
        "total_tokens": sum(f["tokens"] for f in files),
        "token_method": method,
        **mirror,
        "triggers": trigger_stats(root, mirror["evals_dir"]),
        "has_customize": (root / "customize.toml").is_file(),
        "has_scripts": (root / "scripts").is_dir(),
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
        "description_chars": len(description),
        "has_use_when": bool(USE_WHEN_RE.search(description)),
        "frontmatter_ok": frontmatter_ok,
        "bmod_kind": kind,
        "toml_errors": toml_errors(root),
        "help_findings": help_findings(root, kind),
        "path_findings": scan_skill(root)["findings"],
        "script_findings": scripts_result["findings"],
        "long_paragraphs": long_lines,
        "customize_findings": customize_findings(
            root, prompt_texts, all_texts, skill_text is not None and "render_skill.py" in skill_text
        ),
        "repeated_passages": repeated_passages(prompt_texts),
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
