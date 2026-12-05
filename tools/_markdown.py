"""Shared Markdown parsing and code-stripping helpers backed by `markdown-it-py`."""

from __future__ import annotations

import re
from dataclasses import dataclass

from markdown_it import MarkdownIt
from markdown_it.rules_inline import backticks as _backticks
from markdown_it.rules_inline.state_inline import StateInline


@dataclass(frozen=True)
class FencedCodeBlock:
    """A CommonMark fenced code block (backticks or tildes, any fence length >= 3)."""

    lang: str
    body: str
    start_line: int  # 1-based line number of opening fence
    body_start_line: int  # 1-based line number of first body line
    end_line: int  # 1-based inclusive line number of closing fence (or EOF)


@dataclass(frozen=True)
class InlineCodeSpan:
    """A CommonMark inline code span outside fenced code blocks."""

    line: int  # 1-based line number where the span starts
    content: str


def _build_parser() -> MarkdownIt:
    # Disable 4-space indented code blocks so indented prose and YAML files are not treated as code fences.
    md = MarkdownIt("commonmark").disable("code")

    def _tracked_backtick(state: StateInline, silent: bool) -> bool:
        start = state.pos
        before = len(state.tokens)
        matched = _backticks.backtick(state, silent)
        if matched and not silent and len(state.tokens) > before:
            tok = state.tokens[-1]
            if tok.type == "code_inline":
                tok.meta["span"] = (start, state.pos)
        return matched

    md.inline.ruler.at("backticks", _tracked_backtick)
    return md


_MD = _build_parser()


_COMMONMARK_EOL_RE = re.compile(r"(\r\n|\r|\n)")


def _split_commonmark_lines(text: str, *, keepends: bool = False) -> list[str]:
    """Split text strictly on CommonMark line endings (`\\r\\n`, `\\r`, `\\n`).

    Matches `markdown-it-py`'s line indexing without splitting on Unicode line
    separators such as U+0085, U+2028, or U+2029.
    """
    if not text:
        return []
    parts = _COMMONMARK_EOL_RE.split(text)
    lines: list[str] = []
    for idx in range(0, len(parts) - 1, 2):
        line, ending = parts[idx], parts[idx + 1]
        lines.append(line + ending if keepends else line)
    if parts[-1]:
        lines.append(parts[-1])
    return lines


def _line_ending(line: str) -> str:
    if line.endswith("\r\n"):
        return "\r\n"
    if line.endswith("\n"):
        return "\n"
    if line.endswith("\r"):
        return "\r"
    return ""


def _blank_spans(text: str, spans: list[tuple[int, int]]) -> str:
    """Replace character ranges `spans` with spaces while preserving line breaks."""
    if not spans:
        return text
    parts: list[str] = []
    pos = 0
    for start, end in spans:
        if start > pos:
            parts.append(text[pos:start])
        chunk = text[start:end]
        parts.append("".join(ch if ch in "\r\n" else " " for ch in chunk))
        pos = end
    if pos < len(text):
        parts.append(text[pos:])
    return "".join(parts)


def iter_fenced_blocks(content: str) -> list[FencedCodeBlock]:
    """Return every fenced code block in `content` with exact 1-based line numbers."""
    blocks: list[FencedCodeBlock] = []
    for tok in _MD.parse(content):
        if tok.type != "fence" or tok.map is None:
            continue
        start_0, end_0 = tok.map
        info_tokens = tok.info.strip().split()
        lang = info_tokens[0].lower() if info_tokens else ""
        blocks.append(
            FencedCodeBlock(
                lang=lang,
                body=tok.content,
                start_line=start_0 + 1,
                body_start_line=start_0 + 2,
                end_line=end_0,
            )
        )
    return blocks


def strip_fenced_code_blocks(content: str) -> str:
    """Blank all CommonMark fenced code blocks while preserving line numbers and line endings."""
    fence_ranges = [tok.map for tok in _MD.parse(content) if tok.type == "fence" and tok.map is not None]
    if not fence_ranges:
        return content
    lines = _split_commonmark_lines(content, keepends=True)
    for start_0, end_0 in fence_ranges:
        for idx in range(start_0, min(end_0, len(lines))):
            lines[idx] = _line_ending(lines[idx])
    return "".join(lines)


def _extract_inline_children(
    src: str, children: list, base_line: int
) -> tuple[list[InlineCodeSpan], list[tuple[int, str]]]:
    """Extract inline code spans and inline-code-blanked lines from parsed inline children."""
    inline_spans: list[InlineCodeSpan] = []
    blank_ranges: list[tuple[int, int]] = []
    for child in children:
        if child.type == "code_inline" and "span" in child.meta:
            start, end = child.meta["span"]
            line = base_line + len(_COMMONMARK_EOL_RE.findall(src[:start]))
            inline_spans.append(InlineCodeSpan(line=line, content=child.content))
            blank_ranges.append((start, end))
    blanked = _blank_spans(src, blank_ranges)
    prose_lines = [(base_line + offset, line) for offset, line in enumerate(_split_commonmark_lines(blanked))]
    return inline_spans, prose_lines


def extract_non_fenced_code(content: str) -> tuple[list[InlineCodeSpan], list[tuple[int, str]]]:
    """Return `(inline_code_spans, prose_lines)` outside fenced code blocks with 1-based line numbers.

    `prose_lines` has inline code spans blanked out so callers scanning non-code prose do not
    double-scan inline code.
    """
    inline_spans: list[InlineCodeSpan] = []
    prose_lines: list[tuple[int, str]] = []
    for tok in _MD.parse(content):
        if tok.type == "inline" and tok.map is not None:
            spans, lines = _extract_inline_children(tok.content, tok.children or [], tok.map[0] + 1)
            inline_spans.extend(spans)
            prose_lines.extend(lines)
        elif tok.type == "html_block" and tok.map is not None:
            parsed = _MD.parseInline(tok.content, {})
            children = parsed[0].children if parsed and parsed[0].children else []
            spans, lines = _extract_inline_children(tok.content, children, tok.map[0] + 1)
            inline_spans.extend(spans)
            prose_lines.extend(lines)
    return inline_spans, prose_lines
