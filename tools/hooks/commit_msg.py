#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Validate commit messages against Conventional Commits and zero AI/tool attribution.

Used both as a `pre-commit` `commit-msg` stage hook and imported by `PreToolUse` shell checks.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

_SCISSOR_RE = re.compile(r"^# -+ >8 -+$", re.MULTILINE)
_EXEMPT_SUBJECT_RE = re.compile(r"^(?:Merge |Revert |fixup! |squash! |amend! )")
_CONVENTIONAL_RE = re.compile(
    r"^(?:feat|fix|docs|style|refactor|perf|test|build|ci|chore|revert)"
    r"(?:\([a-zA-Z0-9._/, -]+\))?!?: \S.*$"
)

# Strictly match AI-attribution trailer lines without blocking human co-authors (e.g. "Devin Smith").
_AI_TRAILER_RE = re.compile(
    r"^\s*(?:Co-Authored-By|Signed-off-by|Authored-by)\s*:\s*"
    r"(?:"
    r"(?:Claude(?:\s+(?:Code|Opus|Sonnet|Haiku|[\d.]+))?|"
    r"(?:OpenAI\s+)?Codex|ChatGPT|(?:GitHub\s+)?Copilot|Cursor(?:\s+Agent)?|"
    r"(?:Google\s+)?Gemini|Antigravity|Windsurf|Aider|Devin\s+AI)\s*(?:<|$)"
    r"|[^<\n]*<"
    r"(?:noreply@anthropic\.com|[^>\n]*@anthropic\.com|[^>\n]*@openai\.com|"
    r"[^>\n]*@cursor\.(?:sh|com)|[^>\n]*@aider\.chat|[^>\n]*@cognition\.ai|"
    r"[^>\n]*\[bot\]@[^>\n]*|copilot@github\.com|claude@[^>\n]*|codex@[^>\n]*)"
    r">)",
    re.IGNORECASE | re.MULTILINE,
)

# Strictly match explicit AI-generation badges/phrases (preserving legitimate subjects mentioning tool names).
_AI_GENERATED_PHRASE_RE = re.compile(
    r"(?:🤖\s*Generated\s+(?:with|by)\b|"
    r"\bGenerated\s+(?:with|by)\s+(?:\[)?(?:Claude|Anthropic|Codex|ChatGPT|OpenAI|Copilot|Cursor|Gemini|Antigravity|Windsurf|Aider|AI\b))",
    re.IGNORECASE,
)


def strip_git_metadata(text: str) -> str:
    """Normalize CRLF, truncate at the git commit -v scissor line, and remove column-0 `#` comments."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    scissor = _SCISSOR_RE.search(normalized)
    if scissor:
        normalized = normalized[: scissor.start()]
    lines = [line for line in normalized.splitlines() if not line.startswith("#")]
    return "\n".join(lines).strip()


def find_attribution_violations(text: str, *, strip_comments: bool = True) -> list[str]:
    """Return concrete attribution violations found in a commit message or PR body."""
    cleaned = strip_git_metadata(text) if strip_comments else text.replace("\r\n", "\n").replace("\r", "\n")
    violations: list[str] = []
    for match in _AI_TRAILER_RE.finditer(cleaned):
        violations.append(f"AI/tool attribution trailer not allowed: {match.group(0).strip()!r}")
    for match in _AI_GENERATED_PHRASE_RE.finditer(cleaned):
        violations.append(f"AI/tool generation attribution not allowed: {match.group(0).strip()!r}")
    return violations


def validate_commit_message(text: str) -> list[str]:
    """Return a list of validation errors for a commit message (empty list means valid)."""
    cleaned = strip_git_metadata(text)
    if not cleaned:
        return ["commit message is empty"]

    errors: list[str] = []
    subject = cleaned.splitlines()[0].strip()
    if not _EXEMPT_SUBJECT_RE.match(subject) and not _CONVENTIONAL_RE.match(subject):
        errors.append(f"commit subject must follow Conventional Commits (`type(scope): description`), got: {subject!r}")
    errors.extend(find_attribution_violations(cleaned))
    return errors


def _reconfigure_stdio() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors=getattr(stream, "errors", None) or "strict")


def main(argv: list[str] | None = None) -> int:
    _reconfigure_stdio()
    args = sys.argv[1:] if argv is None else argv
    if not args:
        print("usage: commit_msg.py <commit-msg-file>", file=sys.stderr)
        return 2
    msg_path = Path(args[0])
    try:
        content = msg_path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        print(f"commit-msg: could not read {msg_path}: {exc}", file=sys.stderr)
        return 1

    errors = validate_commit_message(content)
    if errors:
        print("commit-msg policy violation (AGENTS.md):", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
