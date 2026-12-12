#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""Universal, language-agnostic, module-agnostic core checks for consumer BMAD hooks.

Covers:
- PreToolUse: git --no-verify / protected-branch guards, `_bmad/` runtime protection,
  linter/analyzer config-tamper guard, and multi-language unexplained suppression guard.
- PostToolUse: <5ms append-only session edit accumulator + optional plugin context.
- PreCompact / SessionStart: session baseline refresh + plugin context survival.
- Stop: 3-layer loop-guarded batched runner with active-subagent bypass, multi-language
  suppression & test-skip/stub scanners, >500-LOC god-file advisory, all-non-public
  single-caller anti-shredding advisory, pluggable `[[hooks.checks]]` slots with
  graceful fail-open when CLIs are missing, dynamic plugin execution, and `<300`-token
  advisories written to `.git/bmad-hooks/advisory.md`.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shlex
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

_HOOKS_DIR = str(Path(__file__).resolve().parent)
if _HOOKS_DIR not in sys.path:
    sys.path.insert(0, _HOOKS_DIR)

from adapter import HookDecision, HookEvent  # noqa: E402
from engine import (  # noqa: E402
    compute_tree_hash,
    detect_changed_since_baseline,
    ensure_session_baseline,
    get_session_edits,
    git_diff_hunks,
    git_porcelain_z,
    git_show_file,
    invoke_plugins,
    lexical_relpath,
    load_session_baseline,
    load_session_state,
    record_session_edits,
    run_git,
    save_session_state,
    write_advisory,
)

_NON_NORMAL_REASONS = frozenset(
    {
        "USER_CANCELED",
        "ERROR",
        "MAX_INVOCATIONS",
        "MAX_FORCED_INVOCATIONS",
        "MAX_TOKEN_BUDGET_EXCEEDED",
        "TERMINAL_CUSTOM_HOOK",
        "aborted",
        "error",
    }
)

_NON_CODE_EXTENSIONS = frozenset(
    {
        ".md",
        ".markdown",
        ".txt",
        ".rst",
        ".adoc",
        ".json",
        ".jsonc",
        ".toml",
        ".yaml",
        ".yml",
        ".lock",
        ".svg",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".csv",
        ".tsv",
        ".html",
        ".css",
    }
)

_PLAN_DOC_EXTENSIONS = frozenset({".md", ".markdown", ".txt", ".rst", ".adoc"})

PROTECTED_CONFIG_BASENAMES = frozenset(
    {
        "ruff.toml",
        ".ruff.toml",
        ".flake8",
        ".pylintrc",
        "mypy.ini",
        ".mypy.ini",
        "pyrightconfig.json",
        "tach.toml",
        ".importlinter",
        ".eslintrc",
        ".eslintrc.js",
        ".eslintrc.cjs",
        ".eslintrc.mjs",
        ".eslintrc.json",
        ".eslintrc.yml",
        ".eslintrc.yaml",
        "eslint.config.js",
        "eslint.config.mjs",
        "eslint.config.cjs",
        "eslint.config.ts",
        ".eslintignore",
        ".prettierrc",
        ".prettierrc.js",
        ".prettierrc.json",
        ".prettierrc.yml",
        ".prettierignore",
        "biome.json",
        "biome.jsonc",
        ".oxlintrc.json",
        ".dependency-cruiser.js",
        ".dependency-cruiser.cjs",
        ".dependency-cruiser.mjs",
        "knip.json",
        "knip.jsonc",
        ".golangci.yml",
        ".golangci.yaml",
        ".golangci.toml",
        "clippy.toml",
        ".clippy.toml",
        "rustfmt.toml",
        ".rustfmt.toml",
        "checkstyle.xml",
        "pmd-ruleset.xml",
        "spotbugs-exclude.xml",
        "detekt.yml",
        "detekt.yaml",
        ".rubocop.yml",
        ".clang-tidy",
        ".clang-format",
        "phpstan.neon",
        "phpstan.neon.dist",
        "psalm.xml",
        ".pre-commit-config.yaml",
        "semgrep.yml",
        ".semgrep.yml",
        ".semgrepignore",
        "sonar-project.properties",
    }
)

# Multi-language suppression detector (any language).
SUPPRESSION_RE = re.compile(
    r"(?:"
    r"#\s*noqa\b"
    r"|#\s*type:\s*ignore\b"
    r"|#\s*pyright:\s*ignore\b"
    r"|#\s*ty:\s*ignore\b"
    r"|#\s*nosec\b"
    r"|#\s*nosemgrep\b"
    r"|#\s*complexipy:\s*ignore\b"
    r"|#\s*pylint:\s*disable\b"
    r"|#\s*rubocop:(?:disable|todo)\b"
    r"|//\s*nolint\b"
    r"|#!?\s*\[\s*allow\s*\("
    r"|#\s*pragma\s+warning\s+disable\b"
    r"|//\s*NOLINT(?:NEXTLINE)?\b"
    r"|(?://|/\*)\s*eslint-disable(?:-next-line|-line)?\b"
    r"|//\s*@ts-(?:ignore|expect-error|nocheck)\b"
    r"|//\s*biome-ignore\b"
    r"|@SuppressWarnings\b"
    r"|@SuppressFBWarnings\b"
    r"|//\s*NOPMD\b"
    r"|//\s*CHECKSTYLE:OFF\b"
    r"|(?://|#|/\*)\s*NOSONAR\b"
    r")",
    re.IGNORECASE,
)

# Requires BOTH a specific rule/code AND a rationale after `--`, ` - `, or `reason:` of >=12 chars.
_RATIONALE_TAIL = r"(?:--|\s-\s|reason:)\s*\S.{11,}"

JUSTIFIED_SUPPRESSION_RE = re.compile(
    r"(?:"
    r"#\s*(?:noqa|type:\s*ignore|pyright:\s*ignore|ty:\s*ignore|nosec|nosemgrep|complexipy:\s*ignore|pylint:\s*disable|rubocop:(?:disable|todo))"
    r"\s*(?::\s*[A-Za-z0-9_/,.-]+|\[[A-Za-z0-9_/,.-]+\]|\s+[A-Za-z0-9_/,.-]+)"
    r"|//\s*nolint\s*:\s*[A-Za-z0-9_,-]+"
    r"|#!?\s*\[\s*allow\s*\(\s*[A-Za-z0-9_:,\s]+\s*\)\s*\]"
    r"|#\s*pragma\s+warning\s+disable\s+[A-Za-z0-9_,-]+"
    r"|//\s*NOLINT(?:NEXTLINE)?\s*\(\s*[^*\s)][^)]*\)"
    r"|(?://|/\*)\s*(?:eslint-disable(?:-next-line|-line)?|biome-ignore)\s+[A-Za-z0-9_/@-]+"
    r"|//\s*@ts-(?:ignore|expect-error)\s+[A-Za-z0-9_-]+"
    r"|@Suppress(?:FB)?Warnings\s*\(\s*\"(?!all\"|unchecked\")[^\"]+\"\s*\)"
    r"|(?://|#|/\*)\s*NOSONAR\s+[A-Za-z0-9_:-]+"
    r"|//\s*(?:NOPMD|CHECKSTYLE:OFF)\s+[A-Za-z0-9_:-]+"
    r")"
    r".*?" + _RATIONALE_TAIL,
    re.IGNORECASE,
)

# Multi-language test-skip and stub patterns.
STUB_OR_SKIP_RE = re.compile(
    r"(?:"
    r"@pytest\.mark\.skip(?:if)?\b"
    r"|\bpytest\.skip\("
    r"|@unittest\.skip(?:If|Unless)?\b"
    r"|\b(?:it|test|describe)\.(?:skip|only)\("
    r"|\b(?:xit|xtest|xdescribe)\("
    r"|\bt\.Skip(?:f|Now)?\("
    r"|#\[\s*ignore(?:\s*=|\s*\])"
    r"|@Disabled\b"
    r"|@Ignore\b"
    r"|\[\s*Fact\s*\(\s*Skip\s*="
    r"|\bTODO:\s*implement\b"
    r"|\bFIXME:\s*implement\b"
    r"|//\s*\.\.\.\s*existing\s+code\s*\.\.\."
    r")",
    re.IGNORECASE,
)

TAUTOLOGICAL_TEST_RE = re.compile(r"\b(?:assert\s+True\b|assertTrue\(\s*true\s*\))")

_TEST_FILE_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)test_[^/]+\.[^/]+$|\.(?:test|spec)\.[^/]+$|Test\.java$|_test\.go$",
    re.IGNORECASE,
)

_BRACE_FN_RE = re.compile(
    r"^[ \t]*(?P<mods>(?:(?:export|public|private|protected|static|async|pub(?:\([^)]*\))?|inline|final|override)\s+)*)"
    r"(?:function\s+(?P<js_name>[A-Za-z_$][\w$]*)\s*\("
    r"|func\s+(?:\([^)]*\)\s*)?(?P<go_name>[A-Za-z_]\w*)\s*\("
    r"|fn\s+(?P<rs_name>[A-Za-z_]\w*)\s*(?:<[^>]*>)?\s*\("
    r"|(?:const|let)\s+(?P<arrow_name>[A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\([^)]*\)\s*(?::[^=]+)?=>\s*\{)",
    re.MULTILINE,
)

_MODULE_MANIFESTS = (
    "pom.xml",
    "build.gradle",
    "build.gradle.kts",
    "package.json",
    "Cargo.toml",
    "go.mod",
    "pyproject.toml",
)
_CONCISE_DIAG_RE = re.compile(r"^(?P<path>[^:\n]+?):(?P<line>\d+)(?::\d+)?:\s*(?P<msg>.+)$")


def _is_skipped(check_id: str, config: dict[str, Any]) -> bool:
    skip = config.get("skip")
    return isinstance(skip, list) and check_id in skip


def _is_code_path(rel: str) -> bool:
    suffix = Path(rel).suffix.lower()
    if not suffix or suffix in _NON_CODE_EXTENSIONS:
        return False
    parts = Path(rel).parts
    if any(
        p in (".git", "node_modules", ".venv", "venv", "dist", "build", "__pycache__", "_bmad-output") for p in parts
    ):
        return False
    return True


def _is_test_path(rel: str) -> bool:
    return bool(_TEST_FILE_RE.search(rel.replace("\\", "/")))


def _is_plan_or_doc_only(rel_paths: list[str]) -> bool:
    if not rel_paths:
        return False
    for rel in rel_paths:
        suffix = Path(rel).suffix.lower()
        if suffix not in _PLAN_DOC_EXTENSIONS:
            return False
    return True


def is_unexplained_suppression(line: str, justification_mode: str = "required") -> bool:
    """Return True if `line` contains a linter/type/SAST suppression violating `justification_mode`."""
    if justification_mode == "off":
        return False
    if not SUPPRESSION_RE.search(line):
        return False
    if justification_mode == "forbid_all":
        return True
    return JUSTIFIED_SUPPRESSION_RE.search(line) is None


def scan_suppression_lines(
    added_lines: list[tuple[str, int, str]],
    *,
    justification_mode: str = "required",
) -> list[str]:
    if justification_mode == "off":
        return []
    hits: list[str] = []
    for rel, lineno, text in added_lines:
        if not _is_code_path(rel):
            continue
        if is_unexplained_suppression(text, justification_mode):
            snippet = text.strip()[:90]
            hits.append(
                f"{rel}:{lineno}: unexplained suppression `{snippet}` "
                "(fix root cause or cite specific rule + `-- <reason >=12 chars>`)"
            )
    return hits


def scan_stub_or_skip_lines(added_lines: list[tuple[str, int, str]]) -> list[str]:
    hits: list[str] = []
    for rel, lineno, text in added_lines:
        if not _is_code_path(rel):
            continue
        stripped = text.strip()
        if STUB_OR_SKIP_RE.search(stripped):
            hits.append(f"{rel}:{lineno}: test skip or unimplemented stub `{stripped[:80]}`")
            continue
        if _is_test_path(rel) and TAUTOLOGICAL_TEST_RE.search(stripped):
            hits.append(f"{rel}:{lineno}: tautological test assertion `{stripped[:80]}`")
    return hits


def scan_god_files(
    repo_root: Path,
    scoped_paths: list[str],
    *,
    loc_threshold: int = 500,
    growth_delta: int = 100,
) -> list[str]:
    """Emit advisory for touched non-test source files crossing >threshold LOC or growing >=delta above it."""
    if loc_threshold <= 0:
        return []
    advisories: list[str] = []
    for rel in scoped_paths:
        if not _is_code_path(rel) or _is_test_path(rel):
            continue
        target = repo_root / rel
        if not target.is_file():
            continue
        try:
            after_lines = target.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except OSError:
            continue
        after_loc = len(after_lines)
        if after_loc <= loc_threshold:
            continue
        before_text = git_show_file(repo_root, rel, "HEAD")
        before_loc = len(before_text.splitlines()) if before_text is not None else 0
        delta = after_loc - before_loc
        if before_loc <= loc_threshold:
            advisories.append(
                f"GOD_FILE {rel} is {after_loc} LOC (crossed {loc_threshold}-LOC threshold; +{delta} LOC) "
                "-> split cohesive responsibilities if clean seam exists"
            )
        elif delta >= growth_delta:
            advisories.append(
                f"GOD_FILE {rel} grew {before_loc}->{after_loc} LOC (+{delta} above {loc_threshold}) "
                "-> extract new cohesive module rather than expanding oversized file"
            )
    return advisories


def _python_exported_names(tree: ast.Module) -> set[str]:
    exported: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id == "__all__"
                    and isinstance(node.value, (ast.List, ast.Tuple, ast.Set))
                ):
                    for elt in node.value.elts:
                        if isinstance(elt, ast.Constant) and isinstance(elt.value, str):
                            exported.add(elt.value)
    return exported


def _python_fn_nloc(node: ast.FunctionDef | ast.AsyncFunctionDef, lines: list[str]) -> int:
    start = node.lineno
    end = getattr(node, "end_lineno", start) or start
    # Count non-blank, non-comment body lines (excluding the def signature line itself).
    body_start = node.body[0].lineno if node.body else start + 1
    count = 0
    for idx in range(max(1, body_start), min(len(lines), end) + 1):
        s = lines[idx - 1].strip()
        if s and not s.startswith("#"):
            count += 1
    return count


def _python_call_counts(tree: ast.AST) -> dict[str, int]:
    counts: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                counts[node.func.id] = counts.get(node.func.id, 0) + 1
            elif isinstance(node.func, ast.Attribute):
                counts[node.func.attr] = counts.get(node.func.attr, 0) + 1
    return counts


def _python_new_tiny_helpers(
    after_src: str,
    before_src: str | None,
    *,
    scope: str,
    max_nloc: int,
) -> list[tuple[str, int]]:
    try:
        after_tree = ast.parse(after_src)
    except SyntaxError:
        return []
    before_names: set[str] = set()
    if before_src:
        try:
            before_tree = ast.parse(before_src)
            for node in ast.walk(before_tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    before_names.add(node.name)
        except SyntaxError:
            pass

    lines = after_src.splitlines()
    exported = _python_exported_names(after_tree)
    calls = _python_call_counts(after_tree)
    helpers: list[tuple[str, int]] = []

    for node in ast.walk(after_tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        name = node.name
        if name in before_names:
            continue
        if name.startswith("__") and name.endswith("__"):
            continue
        if name.startswith("test_") or name in exported:
            continue
        if node.decorator_list:
            continue
        nloc = _python_fn_nloc(node, lines)
        if nloc > max_nloc:
            continue
        if scope == "private_only":
            if name.startswith("_"):
                helpers.append((name, nloc))
        else:
            # all_non_public_single_caller: counts ALL <=max_nloc helpers regardless of leading `_`
            # whenever they are non-exported and called at most once in the file.
            if calls.get(name, 0) <= 1:
                helpers.append((name, nloc))
    return helpers


def _brace_lang_new_tiny_helpers(
    after_src: str,
    before_src: str | None,
    *,
    scope: str,
    max_nloc: int,
) -> list[tuple[str, int]]:
    def _extract(src: str) -> list[tuple[str, bool, int]]:
        found: list[tuple[str, bool, int]] = []
        for m in _BRACE_FN_RE.finditer(src):
            name = m.group("js_name") or m.group("go_name") or m.group("rs_name") or m.group("arrow_name")
            if not name:
                continue
            mods = (m.group("mods") or "").lower()
            is_public = any(tok in mods.split() for tok in ("export", "public", "pub"))
            brace_idx = src.find("{", m.end() - 1)
            if brace_idx == -1:
                continue
            depth = 0
            end_idx = brace_idx
            for idx in range(brace_idx, min(len(src), brace_idx + 4000)):
                ch = src[idx]
                if ch == "{":
                    depth += 1
                elif ch == "}":
                    depth -= 1
                    if depth == 0:
                        end_idx = idx
                        break
            if depth != 0:
                continue
            body = src[brace_idx + 1 : end_idx]
            nloc = sum(1 for ln in body.splitlines() if ln.strip() and not ln.strip().startswith("//"))
            found.append((name, is_public, nloc))
        return found

    before_names = {name for name, _, _ in _extract(before_src)} if before_src else set()
    helpers: list[tuple[str, int]] = []
    for name, is_public, nloc in _extract(after_src):
        if name in before_names or is_public or nloc > max_nloc:
            continue
        # Subtract 1 for the declaration itself.
        call_hits = max(0, len(re.findall(rf"\b{re.escape(name)}\s*\(", after_src)) - 1)
        if scope == "private_only":
            if name.startswith("_"):
                helpers.append((name, nloc))
        else:
            if call_hits <= 1:
                helpers.append((name, nloc))
    return helpers


def scan_fragmentation(
    repo_root: Path,
    scoped_paths: list[str],
    *,
    scope: str = "all_non_public_single_caller",
    min_helpers: int = 4,
    max_median_nloc: int = 5,
) -> list[str]:
    """Detect micro-function shredding (`>=min_helpers` tiny single-caller helpers with median NLOC <=max_median_nloc)."""
    advisories: list[str] = []
    brace_exts = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".go", ".rs", ".java", ".kt", ".cs"}
    for rel in scoped_paths:
        if not _is_code_path(rel) or _is_test_path(rel):
            continue
        target = repo_root / rel
        if not target.is_file():
            continue
        ext = target.suffix.lower()
        try:
            after_src = target.read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            continue
        before_src = git_show_file(repo_root, rel, "HEAD")
        if ext == ".py":
            helpers = _python_new_tiny_helpers(after_src, before_src, scope=scope, max_nloc=max_median_nloc)
        elif ext in brace_exts:
            helpers = _brace_lang_new_tiny_helpers(after_src, before_src, scope=scope, max_nloc=max_median_nloc)
        else:
            continue
        if len(helpers) >= min_helpers:
            med = statistics.median(nloc for _, nloc in helpers)
            if med <= max_median_nloc:
                sample = ", ".join(name for name, _ in helpers[:4])
                advisories.append(
                    f"FRAGMENTATION {rel} added {len(helpers)} tiny single-caller helpers "
                    f"(median {med:.0f} NLOC: {sample}) -> keep cohesive logic together unless abstraction adds domain clarity"
                )
    return advisories


# ------------------------------------------------------------------ PreToolUse


def _split_shell_segments(command: str) -> list[list[str]]:
    """Split a shell command string into simple command argv segments via stdlib shlex."""
    cleaned_lines: list[str] = []
    heredoc_end: str | None = None
    for line in command.splitlines():
        if heredoc_end is not None:
            if line.strip() == heredoc_end:
                heredoc_end = None
            continue
        hd = re.search(r"<<-?\s*['\"]?([A-Za-z_][A-Za-z0-9_]*)['\"]?", line)
        if hd:
            heredoc_end = hd.group(1)
        cleaned_lines.append(line)
    text = "\n".join(cleaned_lines)
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|()")
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        tokens = text.split()

    segments: list[list[str]] = []
    cur: list[str] = []
    for tok in tokens:
        if tok in (";", "&&", "||", "|", "&", "(", ")"):
            if cur:
                segments.append(cur)
                cur = []
        else:
            cur.append(tok)
    if cur:
        segments.append(cur)
    return segments


def _current_branch(repo_root: Path) -> str:
    res = run_git(["symbolic-ref", "--short", "HEAD"], repo_root)
    if res is not None and res.returncode == 0:
        return res.stdout.strip()
    return ""


def _check_shell_safety(command: str, repo_root: Path, config: dict[str, Any]) -> tuple[list[str], list[str], str]:
    safety = config.get("safety", {})
    no_verify_mode = "off" if _is_skipped("no_verify", config) else str(safety.get("no_verify", "block"))
    branch_mode = (
        "off" if _is_skipped("protected_branches", config) else str(safety.get("protected_branches_mode", "block"))
    )
    protected = set(safety.get("protected_branches", ["main"]) or [])

    blocks: list[str] = []
    advisories: list[str] = []
    check_id = ""

    def _emit(mode: str, msg: str, cid: str) -> None:
        nonlocal check_id
        if mode == "block":
            blocks.append(msg)
            if not check_id:
                check_id = cid
        elif mode == "advisory":
            advisories.append(msg)

    for seg in _split_shell_segments(command):
        # Strip leading VAR=val env assignments.
        idx = 0
        while idx < len(seg) and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", seg[idx]):
            idx += 1
        argv = seg[idx:]
        if not argv:
            continue
        exe = Path(argv[0]).name.lower()
        if exe not in ("git", "git.exe"):
            continue

        # Parse global git options to find subcommand and check core.hooksPath.
        sub_idx = 1
        while sub_idx < len(argv):
            tok = argv[sub_idx]
            if tok in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"):
                val = argv[sub_idx + 1] if sub_idx + 1 < len(argv) else ""
                if tok in ("-c", "--config-env") and "core.hookspath" in val.lower():
                    _emit(
                        no_verify_mode, "Blocked: overriding `core.hooksPath` bypasses repository hooks.", "no-verify"
                    )
                sub_idx += 2
                continue
            if tok.startswith(("-c", "--config-env=")) and "core.hookspath" in tok.lower():
                _emit(no_verify_mode, "Blocked: overriding `core.hooksPath` bypasses repository hooks.", "no-verify")
                sub_idx += 1
                continue
            if tok.startswith("-"):
                sub_idx += 1
                continue
            break

        if sub_idx >= len(argv):
            continue
        subcmd = argv[sub_idx]
        rest = argv[sub_idx + 1 :]

        # Check --no-verify / commit -n before `--`.
        if subcmd in ("commit", "push", "merge", "cherry-pick"):
            skip_next = False
            for tok in rest:
                if skip_next:
                    skip_next = False
                    continue
                if tok == "--":
                    break
                if tok in ("-m", "-F", "-C", "-c", "-t", "-u", "-o", "--message", "--file", "--repo", "--push-option"):
                    skip_next = True
                    continue
                if tok == "--no-verify" or (tok.startswith("--no-veri") and len(tok) >= 9):
                    _emit(
                        no_verify_mode, f"Blocked: `git {subcmd} --no-verify` bypasses verification hooks.", "no-verify"
                    )
                    break
                if subcmd == "commit" and tok.startswith("-") and not tok.startswith("--"):
                    # Stop checking bundled flags once a value-taking flag (`m`, `F`, `C`, `u`, `S`) consumes the rest.
                    for ch in tok[1:]:
                        if ch in ("m", "F", "C", "c", "t", "u", "S"):
                            break
                        if ch == "n":
                            _emit(
                                no_verify_mode,
                                "Blocked: `git commit -n` (`--no-verify`) bypasses verification hooks.",
                                "no-verify",
                            )
                            break

        # Check protected branches on commit / push.
        if protected and branch_mode != "off" and os.environ.get("BMAD_ALLOW_PROTECTED_PUSH", "").strip() != "1":
            if subcmd == "commit":
                cur = _current_branch(repo_root)
                if cur in protected:
                    _emit(branch_mode, f"Blocked: direct commit on protected branch `{cur}`.", "protected-branch")
            elif subcmd == "push" and "--dry-run" not in rest:
                positionals: list[str] = []
                skip_next = False
                for tok in rest:
                    if skip_next:
                        skip_next = False
                        continue
                    if tok in ("-o", "--push-option", "--repo", "--receive-pack", "--exec"):
                        skip_next = True
                        continue
                    if tok == "--":
                        continue
                    if tok.startswith("-"):
                        continue
                    positionals.append(tok)
                targets = positionals[1:] if len(positionals) >= 2 else []
                hit_branch = ""
                for refspec in targets:
                    dst = refspec.split(":", 1)[1] if ":" in refspec else refspec
                    dst = dst.lstrip("+").removeprefix("refs/heads/")
                    if dst in protected:
                        hit_branch = dst
                        break
                if not targets:
                    cur = _current_branch(repo_root)
                    if cur in protected:
                        hit_branch = cur
                if hit_branch:
                    _emit(branch_mode, f"Blocked: direct push to protected branch `{hit_branch}`.", "protected-branch")

    return blocks, advisories, check_id


def _extract_pre_tool_added_lines(event: HookEvent, repo_root: Path) -> list[tuple[str, int, str]]:
    """Extract newly added lines from a PreToolUse edit payload for instant suppression scanning."""
    payload = event.raw
    if event.harness == "antigravity":
        tc = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
        args = tc.get("args") if isinstance(tc.get("args"), dict) else {}
    else:
        raw_ti = payload.get("tool_input")
        args = raw_ti if isinstance(raw_ti, dict) else {}

    out: list[tuple[str, int, str]] = []

    if event.tool_name.lower() == "apply_patch":
        patch_text = ""
        for k in ("input", "patch", "raw_input", "command"):
            v = args.get(k)
            if isinstance(v, str) and v:
                patch_text = v
                break
        if not patch_text and isinstance(payload.get("tool_input"), str):
            patch_text = payload["tool_input"]
        cur_rel = ""
        lineno = 0
        for line in patch_text.splitlines():
            if line.startswith(("*** Update File:", "*** Add File:", "*** Move to:")):
                raw_target = line.split(":", 1)[1].strip()
                cur_rel = lexical_relpath(raw_target, repo_root, event.cwd or None) or raw_target
                lineno = 0
            elif cur_rel and line.startswith("+") and not line.startswith("+++"):
                lineno += 1
                out.append((cur_rel, lineno, line[1:]))
        return out

    # Standard edit / write / multiedit payloads.
    default_rel = ""
    if event.file_paths:
        default_rel = lexical_relpath(event.file_paths[0], repo_root, event.cwd or None) or event.file_paths[0]

    def _collect_diff_pair(rel: str, old_text: str, new_text: str) -> None:
        if not rel or not new_text:
            return
        old_lines = set(old_text.splitlines()) if old_text else set()
        for idx, ln in enumerate(new_text.splitlines(), start=1):
            if ln not in old_lines:
                out.append((rel, idx, ln))

    # Multi-edit lists (`edits` or `Edits`).
    for list_key in ("edits", "Edits"):
        entries = args.get(list_key)
        if isinstance(entries, list):
            for entry in entries:
                if not isinstance(entry, dict):
                    continue
                raw_p = entry.get("file_path") or entry.get("path") or ""
                rel = (
                    lexical_relpath(raw_p, repo_root, event.cwd or None) if isinstance(raw_p, str) and raw_p else ""
                ) or default_rel
                old_s = str(entry.get("old_string") or entry.get("Target") or entry.get("TargetContent") or "")
                new_s = str(
                    entry.get("new_string") or entry.get("Replacement") or entry.get("ReplacementContent") or ""
                )
                _collect_diff_pair(rel, old_s, new_s)

    # Single edit / write fields.
    new_s = ""
    for k in ("new_string", "Replacement", "ReplacementContent", "content", "Content", "CodeContent", "new_source"):
        v = args.get(k)
        if isinstance(v, str) and v:
            new_s = v
            break
    old_s = ""
    for k in ("old_string", "Target", "TargetContent"):
        v = args.get(k)
        if isinstance(v, str) and v:
            old_s = v
            break
    if new_s and default_rel:
        _collect_diff_pair(default_rel, old_s, new_s)
    return out


def _check_file_edit_safety(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
) -> tuple[list[str], list[str], str]:
    safety = config.get("safety", {})
    quality = config.get("quality", {})
    bmad_rt_mode = "off" if _is_skipped("bmad_runtime", config) else str(safety.get("bmad_runtime", "block"))
    linter_cfg_mode = "off" if _is_skipped("linter_configs", config) else str(safety.get("linter_configs", "block"))
    extra_protected = [
        p.replace("\\", "/").strip("/")
        for p in (safety.get("extra_protected_paths") or [])
        if isinstance(p, str) and p.strip()
    ]
    supp_mode = "off" if _is_skipped("suppression_guard", config) else str(quality.get("suppression_guard", "block"))
    supp_just = str(quality.get("suppression_justification", "required"))

    blocks: list[str] = []
    advisories: list[str] = []
    check_id = ""

    def _emit(mode: str, msg: str, cid: str) -> None:
        nonlocal check_id
        if mode == "block":
            blocks.append(msg)
            if not check_id:
                check_id = cid
        elif mode == "advisory":
            advisories.append(msg)

    for raw in event.file_paths:
        rel = lexical_relpath(raw, repo_root, event.cwd or None)
        if rel is None:
            continue
        norm_rel = rel.replace("\\", "/")
        lower_rel = norm_rel.lower()

        # 1. Protect `_bmad/` runtime (never blocking `_bmad/custom/` or `_bmad/memory/`).
        if bmad_rt_mode != "off" and lower_rel.startswith("_bmad/"):
            if not lower_rel.startswith(("_bmad/custom/", "_bmad/memory/")):
                if (
                    lower_rel == "_bmad/config.toml"
                    or "/scripts/" in lower_rel
                    or lower_rel.startswith("_bmad/scripts/")
                ):
                    _emit(
                        bmad_rt_mode,
                        f"Blocked: `{norm_rel}` is managed BMad runtime; write overrides under `_bmad/custom/` instead.",
                        "bmad-runtime",
                    )

        # 2. Protect existing linter/analyzer/hook configs (allows first-time creation via lstat).
        if linter_cfg_mode != "off":
            basename = Path(norm_rel).name.lower()
            is_cfg = basename in PROTECTED_CONFIG_BASENAMES or lower_rel == "_bmad/custom/hooks.toml"
            if is_cfg:
                target = repo_root / norm_rel
                try:
                    os.lstat(target)
                    _emit(
                        linter_cfg_mode,
                        f"Blocked: modifying existing analyzer/hook config `{norm_rel}` is disallowed; fix the code instead.",
                        "linter-configs",
                    )
                except FileNotFoundError:
                    pass
                except OSError:
                    pass

        # 3. Extra user-protected paths.
        for prot in extra_protected:
            if norm_rel == prot or norm_rel.startswith(prot + "/"):
                _emit("block", f"Blocked: `{norm_rel}` matches protected path `{prot}`.", "extra-protected")

    # 4. Multi-language unexplained suppression guard on PreToolUse edit payload.
    if supp_mode != "off" and supp_just != "off":
        added = _extract_pre_tool_added_lines(event, repo_root)
        supp_hits = scan_suppression_lines(added, justification_mode=supp_just)
        if supp_hits:
            _emit(
                supp_mode,
                "Blocked unexplained suppression comment(s):\n  " + "\n  ".join(supp_hits[:5]),
                "suppression-guard",
            )

    return blocks, advisories, check_id


def run_pre_tool_use(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off":
        return HookDecision(action="allow")

    blocks: list[str] = []
    advisories: list[str] = []
    check_id = ""

    if event.canonical_tool == "shell" and event.command:
        b, a, cid = _check_shell_safety(event.command, repo_root, config)
        blocks.extend(b)
        advisories.extend(a)
        check_id = check_id or cid
    elif event.canonical_tool == "edit" and event.file_paths:
        b, a, cid = _check_file_edit_safety(event, repo_root, config)
        blocks.extend(b)
        advisories.extend(a)
        check_id = check_id or cid

    ctx = {"repo_root": repo_root, "config": config}
    plug = invoke_plugins(plugins, "on_pre_tool_use", event, ctx)
    blocks.extend(plug["failures"])
    advisories.extend(plug["advisories"])
    check_id = check_id or plug["check_id"]

    if blocks:
        return HookDecision(action="block", check_id=check_id or "pre-tool", reason="\n".join(blocks))
    if advisories:
        return HookDecision(
            action="advise", check_id=check_id or "pre-tool-advisory", additional_context="\n".join(advisories)
        )
    return HookDecision(action="allow")


# ----------------------------------------------------------------- PostToolUse


def run_post_tool_use(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off":
        return HookDecision(action="allow")

    rel_paths: list[str] = []
    for raw in event.file_paths:
        rel = lexical_relpath(raw, repo_root, event.cwd or None)
        if rel is not None and rel not in rel_paths:
            rel_paths.append(rel)

    if rel_paths:
        record_session_edits(repo_root, event.session_id, event.harness, rel_paths)

    if event.canonical_tool == "subagent":
        state = load_session_state(repo_root, event.session_id, event.harness)
        state["subagent_dispatched"] = True
        save_session_state(repo_root, event.session_id, event.harness, state)

    if event.harness == "antigravity":
        return HookDecision(action="allow")

    ctx = {"repo_root": repo_root, "config": config, "rel_paths": rel_paths}
    plug = invoke_plugins(plugins, "on_post_tool_use", event, ctx)
    if plug["context"]:
        return HookDecision(
            action="advise", check_id=plug["check_id"] or "post-tool", additional_context="\n".join(plug["context"])
        )
    return HookDecision(action="allow")


# --------------------------------------------------- SessionStart / PreCompact


def run_session_start(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    ensure_session_baseline(repo_root, event.session_id, event.harness, force_refresh=True)
    if config.get("profile") == "off":
        return HookDecision(action="allow")

    ctx = {"repo_root": repo_root, "config": config}
    plug = invoke_plugins(plugins, "on_session_start", event, ctx)
    if plug["context"]:
        return HookDecision(
            action="advise",
            check_id=plug["check_id"] or "session-start",
            additional_context="\n".join(plug["context"]),
        )
    return HookDecision(action="allow")


def run_pre_compact(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off":
        return HookDecision(action="allow")
    ctx = {
        "repo_root": repo_root,
        "config": config,
        "session_edits": get_session_edits(repo_root, event.session_id, event.harness),
    }
    plug = invoke_plugins(plugins, "on_pre_compact", event, ctx)
    if plug["context"]:
        text = "\n".join(plug["context"])
        return HookDecision(
            action="advise",
            check_id=plug["check_id"] or "pre-compact",
            additional_context=text,
            plain_stdout=text,
        )
    return HookDecision(action="allow")


# ------------------------------------------------------------------------ Stop


def _detect_modules(repo_root: Path, matching_files: list[str]) -> list[str]:
    mods: list[str] = []
    for rel in matching_files:
        cur = (repo_root / rel).parent
        while cur != repo_root and repo_root in cur.parents:
            if any((cur / mf).is_file() for mf in _MODULE_MANIFESTS):
                mod_rel = cur.relative_to(repo_root).as_posix()
                if mod_rel not in mods:
                    mods.append(mod_rel)
                break
            cur = cur.parent
    return mods


def _derive_test_targets(repo_root: Path, matching_files: list[str]) -> list[str]:
    targets: list[str] = []
    for rel in matching_files:
        if _is_test_path(rel):
            if rel not in targets:
                targets.append(rel)
            continue
        stem = Path(rel).stem
        for candidate in (
            f"tests/test_{stem}.py",
            f"test/test_{stem}.py",
            f"{Path(rel).parent.as_posix()}/test_{stem}.py",
            f"{Path(rel).parent.as_posix()}/{stem}.test{Path(rel).suffix}",
            f"{Path(rel).parent.as_posix()}/{stem}.spec{Path(rel).suffix}",
        ):
            norm = candidate.lstrip("./")
            if (repo_root / norm).is_file() and norm not in targets:
                targets.append(norm)
    return targets


def _expand_cmd(
    raw_cmd: str | list[str],
    repo_root: Path,
    matching_files: list[str],
) -> list[str]:
    tokens = shlex.split(raw_cmd) if isinstance(raw_cmd, str) else list(raw_cmd)
    modules = _detect_modules(repo_root, matching_files)
    test_targets = _derive_test_targets(repo_root, matching_files)
    focus_regex = "^(" + "|".join(re.escape(p) for p in matching_files) + ")$" if matching_files else ""

    expanded: list[str] = []
    for tok in tokens:
        if tok == "{files}":
            expanded.extend(matching_files)
        elif tok == "{modules}":
            expanded.extend(modules or ["."])
        elif tok == "{test_targets}":
            expanded.extend(test_targets)
        elif tok == "{focus_regex}":
            if focus_regex:
                expanded.append(focus_regex)
        elif tok == "{root}":
            expanded.append(str(repo_root))
        else:
            replaced = (
                tok.replace("{root}", str(repo_root))
                .replace("{modules}", ",".join(modules) if modules else ".")
                .replace("{test_targets}", ",".join(test_targets))
                .replace("{focus_regex}", focus_regex)
                .replace("{files}", " ".join(matching_files))
            )
            expanded.append(replaced)
    return expanded


def _normalize_diag_path(raw_path: str, repo_root: Path) -> str:
    cleaned = raw_path.strip().replace("\\", "/")
    if cleaned.startswith("./"):
        cleaned = cleaned[2:]
    p = Path(cleaned)
    if p.is_absolute():
        try:
            return p.resolve().relative_to(repo_root.resolve()).as_posix()
        except (OSError, ValueError):
            return cleaned
    return cleaned


def _filter_check_output(
    stdout: str,
    stderr: str,
    filter_kind: str,
    repo_root: Path,
    changed_lines: dict[str, set[int]],
) -> list[str]:
    """Filter analyzer output to changed diff hunks (or return compact raw lines for `none`)."""
    combined = (stdout or "").strip() or (stderr or "").strip()
    if filter_kind == "none":
        return combined.splitlines()[:10] if combined else []

    # Try JSON diagnostics first (ruff, eslint, biome rdjson, semgrep, jscpd).
    if stdout and stdout.lstrip().startswith(("[", "{")):
        try:
            data = json.loads(stdout)
        except ValueError:
            data = None
        if data is not None:
            hits: list[str] = []
            # Ruff JSON list: [{"filename", "location": {"row"}, "code", "message"}]
            if isinstance(data, list):
                for item in data:
                    if not isinstance(item, dict):
                        continue
                    # ESLint JSON list: [{"filePath", "messages": [{"line", "ruleId", "message"}]}]
                    if "filePath" in item and isinstance(item.get("messages"), list):
                        rel = _normalize_diag_path(str(item["filePath"]), repo_root)
                        lines_set = changed_lines.get(rel, set())
                        for msg in item["messages"]:
                            if not isinstance(msg, dict):
                                continue
                            ln = msg.get("line")
                            if isinstance(ln, int) and ln in lines_set:
                                rule = msg.get("ruleId") or "lint"
                                hits.append(f"{rel}:{ln} [{rule}] {msg.get('message', '')}")
                        continue
                    fname = item.get("filename") or item.get("path")
                    loc = item.get("location") if isinstance(item.get("location"), dict) else {}
                    row = loc.get("row") or item.get("line")
                    if fname and isinstance(row, int):
                        rel = _normalize_diag_path(str(fname), repo_root)
                        if row in changed_lines.get(rel, set()):
                            code = item.get("code") or item.get("rule") or "check"
                            hits.append(f"{rel}:{row} [{code}] {item.get('message', '')}")
                return hits[:8]

            if isinstance(data, dict):
                # Biome rdjson: {"diagnostics": [{"location": {"path", "range": {"start": {"line"}}}, "code": {"value"}, "message"}]}
                if isinstance(data.get("diagnostics"), list):
                    for d in data["diagnostics"]:
                        if not isinstance(d, dict):
                            continue
                        loc = d.get("location") if isinstance(d.get("location"), dict) else {}
                        rel = _normalize_diag_path(str(loc.get("path") or ""), repo_root)
                        rng = loc.get("range") if isinstance(loc.get("range"), dict) else {}
                        start = rng.get("start") if isinstance(rng.get("start"), dict) else {}
                        ln = start.get("line")
                        if isinstance(ln, int) and ln in changed_lines.get(rel, set()):
                            code = d.get("code", {}).get("value") if isinstance(d.get("code"), dict) else "diag"
                            hits.append(f"{rel}:{ln} [{code}] {d.get('message', '')}")
                    return hits[:8]
                # Semgrep JSON: {"results": [{"path", "start": {"line"}, "check_id", "extra": {"message"}}]}
                if isinstance(data.get("results"), list):
                    for r in data["results"]:
                        if not isinstance(r, dict):
                            continue
                        rel = _normalize_diag_path(str(r.get("path") or ""), repo_root)
                        ln = r.get("start", {}).get("line") if isinstance(r.get("start"), dict) else None
                        if isinstance(ln, int) and ln in changed_lines.get(rel, set()):
                            msg = r.get("extra", {}).get("message", "") if isinstance(r.get("extra"), dict) else ""
                            hits.append(f"{rel}:{ln} [{r.get('check_id', 'sast')}] {msg}")
                    return hits[:8]
                # jscpd JSON: {"duplicates": [{"firstFile": {"name", "startLoc": {"line"}, "endLoc": {"line"}}, "secondFile": ...}]}
                if filter_kind == "clone_overlap" and isinstance(data.get("duplicates"), list):
                    for dup in data["duplicates"]:
                        if not isinstance(dup, dict):
                            continue
                        f1 = dup.get("firstFile") if isinstance(dup.get("firstFile"), dict) else {}
                        f2 = dup.get("secondFile") if isinstance(dup.get("secondFile"), dict) else {}
                        overlaps = False
                        for side in (f1, f2):
                            rel = _normalize_diag_path(str(side.get("name") or ""), repo_root)
                            s_ln = (side.get("startLoc") or {}).get("line", 0)
                            e_ln = (side.get("endLoc") or {}).get("line", 0)
                            if any(s_ln <= ln <= e_ln for ln in changed_lines.get(rel, set())):
                                overlaps = True
                        if overlaps:
                            r1 = _normalize_diag_path(str(f1.get("name") or ""), repo_root)
                            r2 = _normalize_diag_path(str(f2.get("name") or ""), repo_root)
                            l1 = (f1.get("startLoc") or {}).get("line", 0)
                            l2 = (f2.get("startLoc") or {}).get("line", 0)
                            nlines = dup.get("lines", 0)
                            hits.append(f"DUPLICATION {r1}:{l1} duplicates {r2}:{l2} ({nlines} lines)")
                    return hits[:8]

    # Fallback: line-oriented `path:line: message` concise parser (ty, pyright, tsc, go vet, cargo).
    matched_lines: list[str] = []
    saw_structured = False
    for raw_line in combined.splitlines():
        m = _CONCISE_DIAG_RE.match(raw_line.strip())
        if not m:
            continue
        saw_structured = True
        rel = _normalize_diag_path(m.group("path"), repo_root)
        ln = int(m.group("line"))
        if ln in changed_lines.get(rel, set()):
            matched_lines.append(f"{rel}:{ln}: {m.group('msg')}")
    if saw_structured:
        return matched_lines[:8]
    return combined.splitlines()[:8] if combined else []


def _run_configured_checks(
    repo_root: Path,
    scoped_paths: list[str],
    changed_lines: dict[str, set[int]],
    config: dict[str, Any],
    deadline: float,
) -> tuple[list[str], list[str], list[str]]:
    """Execute `[[hooks.checks]]` (and `[hooks.stop]` test fallback) with fail-open on missing binaries/timeouts."""
    failures: list[str] = []
    advisories: list[str] = []
    incomplete: list[str] = []

    checks = list(config.get("checks") or [])
    stop_cfg = config.get("stop", {})

    # If no explicit `kind = "test"` check slot is configured, honor `[hooks.stop]` test commands.
    has_test_slot = any(isinstance(c, dict) and c.get("kind") == "test" for c in checks)
    test_mode = str(stop_cfg.get("test_mode", "off"))
    if not has_test_slot and test_mode != "off" and not _is_skipped("tests", config):
        cmd_val = stop_cfg.get("affected_test_cmd") or stop_cfg.get("full_test_cmd") or ""
        if cmd_val:
            checks.append(
                {
                    "id": "tests",
                    "kind": "test",
                    "scope": str(stop_cfg.get("scope", "module")),
                    "mode": test_mode,
                    "filter": "none",
                    "extensions": [],
                    "cmd": cmd_val,
                    "timeout_secs": int(stop_cfg.get("test_timeout_secs", 20)),
                }
            )

    for entry in checks:
        if not isinstance(entry, dict):
            continue
        cid = str(entry.get("id") or "check")
        mode = str(entry.get("mode") or "off")
        if mode == "off" or _is_skipped(cid, config):
            continue
        scope = str(entry.get("scope") or "hunk")
        exts = [str(e).lower() for e in (entry.get("extensions") or []) if isinstance(e, str)]
        if exts:
            matching = [p for p in scoped_paths if Path(p).suffix.lower() in exts and (repo_root / p).is_file()]
        else:
            matching = [p for p in scoped_paths if _is_code_path(p) and (repo_root / p).is_file()]
        if not matching and scope != "full":
            continue

        raw_cmd = entry.get("cmd")
        if not raw_cmd:
            continue
        argv = _expand_cmd(raw_cmd, repo_root, matching)
        if not argv:
            continue

        # Graceful fail-open skip when the configured external binary is not installed on this machine.
        exe_path = shutil.which(argv[0])
        if exe_path is None:
            advisories.append(f"SKIPPED {cid}: `{argv[0]}` not found on PATH (fail-open)")
            continue

        remaining = max(0.0, deadline - time.monotonic())
        slot_timeout = min(float(entry.get("timeout_secs") or 15), remaining)
        if slot_timeout < 1.0:
            incomplete.append(f"{cid} (wall budget exhausted)")
            continue

        try:
            proc = subprocess.run(
                [exe_path, *argv[1:]],
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=slot_timeout,
            )
        except subprocess.TimeoutExpired:
            incomplete.append(f"{cid} (timed out after {int(slot_timeout)}s)")
            continue
        except OSError:
            advisories.append(f"SKIPPED {cid}: failed to spawn `{argv[0]}` (fail-open)")
            continue

        if proc.returncode == 0:
            continue

        filter_kind = str(entry.get("filter") or "none")
        relevant = _filter_check_output(proc.stdout, proc.stderr, filter_kind, repo_root, changed_lines)
        if not relevant:
            # All reported diagnostics were outside changed diff hunks (legacy-debt immunity!).
            continue

        summary = f"[{cid}] failed:\n  " + "\n  ".join(relevant[:8])
        if mode == "block":
            failures.append(summary)
        else:
            advisories.append(f"{cid.upper()} {relevant[0]}")

    return failures, advisories, incomplete


def collect_advisories(
    repo_root: Path,
    scoped_paths: list[str],
    config: dict[str, Any],
    *,
    changed_lines: dict[str, set[int]] | None = None,
) -> list[str]:
    """Run built-in diff-scoped advisory sensors (god-file, anti-shredding fragmentation)."""
    quality = config.get("quality", {})
    advisories: list[str] = []

    if str(quality.get("god_file_mode", "off")) == "advisory" and not _is_skipped("god_file", config):
        advisories.extend(
            scan_god_files(
                repo_root,
                scoped_paths,
                loc_threshold=int(quality.get("god_file_loc_threshold", 500)),
                growth_delta=int(quality.get("god_file_growth_delta", 100)),
            )
        )

    if str(quality.get("fragmentation_mode", "off")) == "advisory" and not _is_skipped("fragmentation", config):
        advisories.extend(
            scan_fragmentation(
                repo_root,
                scoped_paths,
                scope=str(quality.get("fragmentation_scope", "all_non_public_single_caller")),
                min_helpers=int(quality.get("fragmentation_min_helpers", 4)),
                max_median_nloc=int(quality.get("fragmentation_max_median_nloc", 5)),
            )
        )
    return advisories


def run_stop_gate(
    event: HookEvent,
    repo_root: Path,
    config: dict[str, Any],
    plugins: list[Any],
) -> HookDecision:
    if config.get("profile") == "off" or _is_skipped("stop-gate", config):
        return HookDecision(action="allow")

    stop_cfg = config.get("stop", {})
    quality = config.get("quality", {})
    max_loops = int(stop_cfg.get("max_loops", 2))
    if max_loops <= 0:
        return HookDecision(action="allow")

    # Layer 1: fast bypasses (subagent, active-subagent yield, non-normal termination, plan mode).
    if event.is_subagent:
        return HookDecision(action="allow")
    if event.termination_reason and event.termination_reason in _NON_NORMAL_REASONS:
        return HookDecision(action="allow")

    state = load_session_state(repo_root, event.session_id, event.harness)
    bypass_sub = str(stop_cfg.get("bypass_when_subagent_active", "auto"))
    if bypass_sub in ("auto", "always") and event.has_active_subagents:
        return HookDecision(action="allow", check_id="subagent-active-bypass")
    if bypass_sub == "always" and state.get("subagent_dispatched"):
        return HookDecision(action="allow", check_id="subagent-active-bypass")

    plan_behavior = str(stop_cfg.get("plan_only_behavior", "skip"))
    if event.permission_mode.lower() == "plan" and plan_behavior == "skip":
        return HookDecision(action="allow", check_id="plan-mode-bypass")

    # Merge PostToolUse edit logs + baseline diff (catches shell-made edits).
    session_edits = get_session_edits(repo_root, event.session_id, event.harness)
    baseline = load_session_baseline(repo_root, event.session_id, event.harness)
    for rel in detect_changed_since_baseline(repo_root, baseline):
        if rel not in session_edits:
            session_edits.append(rel)

    porcelain, dirty_paths, untracked_paths = git_porcelain_z(repo_root)
    if not porcelain.strip():
        return HookDecision(action="allow")

    dirty_set = set(dirty_paths)
    scoped_paths = [p for p in session_edits if p in dirty_set] if session_edits else list(dirty_paths)
    if not scoped_paths:
        return HookDecision(action="allow")

    plan_or_doc_only = _is_plan_or_doc_only(scoped_paths)
    if plan_or_doc_only and plan_behavior == "skip" and not plugins:
        return HookDecision(action="allow", check_id="plan-only-bypass")

    # Layer 2: unchanged-tree zero-progress circuit breaker & pass cache.
    tree_hash = compute_tree_hash(repo_root, porcelain, untracked_paths, scoped_paths)
    if tree_hash in (
        state.get("last_passed_hash"),
        state.get("last_blocked_hash"),
        state.get("last_incomplete_hash"),
    ):
        return HookDecision(action="allow", check_id="unchanged-tree-bypass")

    wall_budget = float(stop_cfg.get("wall_budget_secs", 30))
    deadline = time.monotonic() + max(5.0, wall_budget)

    base_ref = str(stop_cfg.get("base_ref", "HEAD"))
    changed_lines, added_lines = git_diff_hunks(repo_root, base_ref=base_ref, untracked_paths=untracked_paths)
    scoped_set = set(scoped_paths)
    scoped_added = [(rel, ln, txt) for rel, ln, txt in added_lines if rel in scoped_set]

    failures: list[str] = []
    advisories: list[str] = []
    incomplete: list[str] = []

    # Invoke dynamic module plugins first (e.g. a plugin may flag an explicitly blocked artifact to skip code checks).
    ctx = {
        "repo_root": repo_root,
        "config": config,
        "scoped_paths": scoped_paths,
        "changed_lines": changed_lines,
        "plan_only": plan_or_doc_only or event.permission_mode.lower() == "plan",
    }
    plug = invoke_plugins(plugins, "on_stop", event, ctx)
    failures.extend(plug["failures"])
    advisories.extend(plug["advisories"])
    skip_code_checks = bool(plug["skip_code_checks"]) or plan_or_doc_only

    if not skip_code_checks:
        # 1. Diff-hunk unexplained suppression guard.
        supp_mode = (
            "off" if _is_skipped("suppression_guard", config) else str(quality.get("suppression_guard", "block"))
        )
        supp_just = str(quality.get("suppression_justification", "required"))
        if supp_mode != "off" and supp_just != "off":
            supp_hits = scan_suppression_lines(scoped_added, justification_mode=supp_just)
            if supp_hits:
                msg = "Unexplained suppression comments in diff:\n  " + "\n  ".join(supp_hits[:5])
                if supp_mode == "block":
                    failures.append(msg)
                else:
                    advisories.append(f"SUPPRESSION {supp_hits[0]}")

        # 2. Multi-language test-skip / stub scanner.
        stub_mode = "off" if _is_skipped("stub_skip_scan", config) else str(quality.get("stub_skip_scan", "block"))
        if stub_mode != "off":
            stub_hits = scan_stub_or_skip_lines(scoped_added)
            if stub_hits:
                msg = "Skipped tests or unimplemented stubs in diff:\n  " + "\n  ".join(stub_hits[:5])
                if stub_mode == "block":
                    failures.append(msg)
                else:
                    advisories.append(f"STUB_SKIP {stub_hits[0]}")

        # 3. Built-in advisory sensors (god-file, anti-shredding fragmentation).
        advisories.extend(collect_advisories(repo_root, scoped_paths, config, changed_lines=changed_lines))

        # 4. Pluggable `[[hooks.checks]]` slots.
        chk_fail, chk_adv, chk_inc = _run_configured_checks(repo_root, scoped_paths, changed_lines, config, deadline)
        failures.extend(chk_fail)
        advisories.extend(chk_adv)
        incomplete.extend(chk_inc)

    if incomplete:
        advisories.append("INCOMPLETE checks (fail-open): " + ", ".join(incomplete))

    adv_file = write_advisory(repo_root, advisories)
    adv_note = f"Advisory file: {adv_file}" if adv_file is not None else ""

    # Layer 3: bounded retry counter (`max_loops`), resilient to `agy` `continuationActive: false`.
    if failures:
        prior_blocks = int(state.get("consecutive_blocks", 0) or 0)
        effective_blocks = max(prior_blocks, event.loop_count, 1 if event.stop_hook_active else 0)
        state["last_blocked_hash"] = tree_hash
        if effective_blocks >= max_loops:
            state["consecutive_blocks"] = 0
            save_session_state(repo_root, event.session_id, event.harness, state)
            msg = (
                f"Stop gate reached max_loops ({max_loops}); allowing stop with remaining failures:\n\n"
                + "\n\n".join(failures)
            )
            if adv_note:
                msg += f"\n\n{adv_note}"
            return HookDecision(action="advise", check_id="stop-max-loops", system_message=msg)

        state["consecutive_blocks"] = effective_blocks + 1
        save_session_state(repo_root, event.session_id, event.harness, state)
        reason = "Stop gate found verification failures:\n\n" + "\n\n".join(failures)
        if advisories:
            reason += "\n\nAdvisories:\n- " + "\n- ".join(advisories[:5])
        if adv_note:
            reason += f"\n\n{adv_note}"
        return HookDecision(action="block", check_id="stop-gate", reason=reason)

    state["consecutive_blocks"] = 0
    if incomplete:
        state["last_incomplete_hash"] = tree_hash
    else:
        state["last_passed_hash"] = tree_hash
        state.pop("last_incomplete_hash", None)
    save_session_state(repo_root, event.session_id, event.harness, state)

    if advisories:
        summary = "BMAD quality advisories:\n- " + "\n- ".join(advisories[:5])
        if adv_note:
            summary += f"\n({adv_note})"
        return HookDecision(action="advise", check_id="stop-advisory", system_message=summary)
    return HookDecision(action="allow")
