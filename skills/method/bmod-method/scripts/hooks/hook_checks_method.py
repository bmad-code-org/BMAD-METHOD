#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""Method ticket-tree hook plugin discovered dynamically by `_bmad/scripts/hooks/engine.py`.

Validates active Method build plans and tickets (both fleshed `story-*.md` / `bug-*.md` /
`spike-*.md` files AND unfleshed `[[entry]]` rows in `tickets.toml`):
- Terminal `status` (`built` | `in-review` | `blocked` with `blocked_reason`; never stale or `done`)
- Plan invariants (`baseline_revision`, `ticket` matching `tickets.toml` entry id)
- Individual verbatim AC/REQ/CAP/INV/OKR proof (blocking range shorthand like `E01-REQ-01..05`
  and placeholder values like `TBD`, `TODO`, `pending`, unchecked boxes)
- `<300`-token compaction survival capsule on `PreCompact` and `SessionStart(compact|resume)`

Cleanly skips standalone `LIGHT` edits with no active ticket or plan.
Reads YAML frontmatter strictly through `frontmatter.py` (never hand-parsed YAML).
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from typing import Any

sys.dont_write_bytecode = True

PLUGIN_NAME = "method"

_LEAF_NAME_RE = re.compile(r"^(story|spike|bug)-(.+)\.md$")
_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
_FENCE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
_TRACED_ID_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])"
    r"(?:"
    r"(?:E\d+-)?(?:REQ|FR|NFR)-\d+"
    r"|(?:AC|CAP|INV|OKR)-\d+"
    r"|[RC]\d+[A-Za-z]?"
    r")"
    r"(?:\.\d+)?"
    r"(?![A-Za-z0-9_-]|\.[0-9A-Za-z])"
)
_RANGE_SHORTHAND_RE = re.compile(
    r"(?<![A-Za-z0-9_.-])"
    r"(?:(?:(?:E\d+-)?(?:REQ|FR|NFR)|AC|CAP|INV|OKR)-\d+(?:\.\d+)?|[RC]\d+(?:\.\d+)?)"
    r"\s*(?:\.\.|…)\s*"
    r"(?:(?:(?:E\d+-)?(?:REQ|FR|NFR)|AC|CAP|INV|OKR)-|[RC])?\d+(?:\.\d+)?"
    r"(?![A-Za-z0-9_-]|\.[0-9A-Za-z])"
)
_PLACEHOLDER_RE = re.compile(
    r"^(?:todo|tbd|pending|placeholder|n/a|pass\?|later|tba|wip|\.{3,}|…)$",
    re.IGNORECASE,
)
_PLACEHOLDER_PREFIX_RE = re.compile(r"^(?:todo|tbd)\s*[:—–-]", re.IGNORECASE)
_UNCHECKED_BOX_RE = re.compile(r"^(?:[-*+]|\d+\.)\s*\[\s\]")
_CHECKED_LIST_PREFIX_RE = re.compile(r"^(?:[-*+]|\d+\.)\s*(?:\[[xX]\]\s*)?")
_PLAN_ONLY_ALLOWED_STATUSES = frozenset({"draft", "ready-for-dev", "done", "dropped"})
_SHA_RE = re.compile(r"^[0-9a-fA-F]{7,40}$")
_SECTION_HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$", re.MULTILINE)
_CODE_EXTENSIONS = frozenset(
    {
        ".py",
        ".ts",
        ".tsx",
        ".js",
        ".jsx",
        ".mjs",
        ".cjs",
        ".java",
        ".kt",
        ".go",
        ".rs",
        ".rb",
        ".cs",
        ".cpp",
        ".c",
        ".h",
        ".hpp",
        ".php",
        ".swift",
        ".scala",
        ".sh",
    }
)

_FRONTMATTER_OPEN_RE = re.compile(r"^---[ \t]*(?:\r?\n|\Z)")
_FRONTMATTER_MOD: Any = None
_FRONTMATTER_CACHE: dict[tuple[Path, int], tuple[int, bytes, dict[str, Any], str]] = {}
_UV_YAML_UNAVAILABLE: bool = False
_CONFIG_UTILS_CACHE: dict[Path, Any] = {}
_TABLE_SEP_CELL_RE = re.compile(r"^:?-{2,}:?$")
_ESCAPED_PIPE_SPLIT_RE = re.compile(r"(?<!\\)\|")
_METHOD_MODE_KEYS = ("ticket_status", "plan_invariants", "ac_proof", "review_presence", "diff_hygiene", "lint_check")
_METHOD_MODES = ("block", "advisory", "off")
_IN_PROGRESS_STOP_MODES = ("auto", "advisory", "block", "off")
_CONTEXT_SURVIVAL_MODES = ("active", "off")
_METHOD_ALLOWED_KEYS = frozenset(
    {
        "ticket_status",
        "allowed_terminal_statuses",
        "in_progress_stop",
        "plan_invariants",
        "ac_proof",
        "review_presence",
        "diff_hygiene",
        "lint_check",
        "context_survival",
    }
)
_TEST_PATH_RE = re.compile(
    r"(?:^|/)(?:tests?|__tests__|spec)/|(?:^|/)(?:test_[^/]+|[^/]+_test\.[^/]+|[^/]+\.(?:test|spec)\.[^/]+)$",
    re.IGNORECASE,
)
_STRING_LITERAL_RE = re.compile(r"""(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`)""")
_TEST_SKIP_RE = re.compile(
    r"(?:\.(?:skip|only)\s*\(|@pytest\.mark\.skip\b(?!if)|@unittest\.skip\b(?!If|Unless)|\bt\.Skip\s*\(|#\[ignore\])"
)
_STUB_RE = re.compile(
    r"(?:\bTODO\s*:\s*implement\b|\braise\s+NotImplementedError\b|\bthrow\s+new\s+Error\s*\(\s*['\"]Not implemented|\btodo!\s*\(\s*\)|\bunimplemented!\s*\(\s*\))",
    re.IGNORECASE,
)
_SUPPRESSION_RE = re.compile(
    r"(?:#\s*(?:noqa|type:\s*ignore)(?:\[[^\]]*\])?(?::\s*[A-Z0-9,\s]+)?|//\s*@ts-(?:ignore|nocheck)|/\*\s*eslint-disable(?:-next-line)?|//\s*eslint-disable(?:-next-line)?|#\[allow\([^)]*\)\])"
)
_SUPPRESSION_REASON_RE = re.compile(r"(?:—|--|\s-\s|\bbecause\b|\breason\b|\bfor\b\s+\w+)", re.IGNORECASE)


def _find_git_common_parent(project_root: Path) -> Path | None:
    """Resolve main-checkout root via `.git` -> `commondir`, falling back to `git rev-parse --git-common-dir`."""
    counterpart = _find_worktree_counterpart(project_root)
    if counterpart is not None:
        return counterpart
    try:
        resolved = project_root.resolve()
    except OSError:
        resolved = project_root
    probe = resolved if resolved.is_dir() else resolved.parent
    if not probe.is_dir():
        return None
    git = shutil.which("git")
    if not git:
        return None
    try:
        res = subprocess.run(
            [git, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=probe,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=5.0,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if res.returncode != 0 or not res.stdout.strip():
        return None
    try:
        main_root = Path(res.stdout.strip()).resolve().parent
    except OSError:
        return None
    return None if main_root == resolved else main_root


def _locate_script(name: str, repo_root: Path | None = None) -> Path | None:
    """Locate sibling `frontmatter.py` or `tickets.py` under installed `_bmad/method/scripts/` or source tree."""
    here = Path(__file__).resolve()
    candidates = [
        here.parent.parent / name,  # _bmad/method/scripts/<name> or skills/method/bmod-method/scripts/<name>
        here.parent / name,
    ]
    if repo_root is not None:
        candidates.extend(
            [
                repo_root / "_bmad" / "method" / "scripts" / name,
                repo_root / "_bmad" / "scripts" / name,
                repo_root / "skills" / "method" / "bmod-method" / "scripts" / name,
                repo_root / "skills" / "core-tools" / "bmad" / "scripts" / name,
            ]
        )
    for cand in candidates:
        if cand.is_file():
            return cand
    if repo_root is not None:
        common_parent = _find_git_common_parent(repo_root)
        if common_parent is not None:
            for root in (common_parent, *common_parent.parents):
                for cand in (
                    root / "_bmad" / "method" / "scripts" / name,
                    root / "_bmad" / "scripts" / name,
                    root / "skills" / "method" / "bmod-method" / "scripts" / name,
                    root / "skills" / "core-tools" / "bmad" / "scripts" / name,
                ):
                    if cand.is_file():
                        return cand
    return None


def _load_frontmatter_module(repo_root: Path | None = None) -> Any | None:
    global _FRONTMATTER_MOD
    if _FRONTMATTER_MOD is not None:
        return _FRONTMATTER_MOD
    fm_path = _locate_script("frontmatter.py", repo_root)
    if fm_path is None:
        return None
    try:
        spec = importlib.util.spec_from_file_location("bmad_method_hook_frontmatter", fm_path)
        if spec is None or spec.loader is None:
            return None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        _FRONTMATTER_MOD = mod
        return mod
    except Exception:  # noqa: BLE001 — fallback to uv subprocess when PyYAML is not in-process
        return None


def _read_frontmatter_result(path: Path, repo_root: Path | None = None) -> tuple[dict[str, Any], str, bool]:
    """Parse YAML frontmatter via `frontmatter.py`, returning `(fm, body, parser_unavailable)`."""
    global _UV_YAML_UNAVAILABLE
    if not path.is_file():
        return {}, "", False
    try:
        resolved = path.resolve()
        st = resolved.stat()
        text = resolved.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return {}, "", False

    cache_key = (resolved, st.st_mtime_ns)
    digest = hashlib.blake2b(text.encode("utf-8", errors="replace"), digest_size=16).digest()
    cached = _FRONTMATTER_CACHE.get(cache_key)
    if cached is not None and cached[0] == st.st_size and cached[1] == digest:
        return dict(cached[2]), cached[3], False

    def _store(fm_val: dict[str, Any], body_val: str) -> tuple[dict[str, Any], str, bool]:
        if len(_FRONTMATTER_CACHE) >= 512:
            _FRONTMATTER_CACHE.clear()
        _FRONTMATTER_CACHE[cache_key] = (st.st_size, digest, dict(fm_val), body_val)
        return dict(fm_val), body_val, False

    if _FRONTMATTER_OPEN_RE.match(text) is None:
        return _store({}, text)

    mod = _load_frontmatter_module(repo_root)
    if mod is not None:
        try:
            fm_raw, body = mod.split(text)
            data = mod.load(fm_raw, typed=True)
            return _store({k: ("" if v is None else v) for k, v in data.items()}, body)
        except ValueError:
            return _store({}, text)

    if _UV_YAML_UNAVAILABLE:
        return {}, text, True

    # Fallback: run `frontmatter.py` inside a `uv run --with pyyaml` subprocess (never hand-parsing YAML).
    fm_path = _locate_script("frontmatter.py", repo_root)
    uv = shutil.which("uv")
    if fm_path is None or uv is None:
        _UV_YAML_UNAVAILABLE = True
        return {}, text, True
    helper = (
        "import importlib.util, json, pathlib, sys;"
        "spec = importlib.util.spec_from_file_location('fm', sys.argv[1]);"
        "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod);"
        "txt = pathlib.Path(sys.argv[2]).read_text(encoding='utf-8-sig');"
        "\ntry:\n"
        " fm, body = mod.split(txt); data = mod.load(fm, typed=True)\n"
        " print(json.dumps({'ok': True, 'fm': {k: ('' if v is None else v) for k, v in data.items()}, 'body': body}))\n"
        "except ValueError:\n"
        " print(json.dumps({'ok': True, 'fm': {}, 'body': txt}))\n"
    )
    try:
        res = subprocess.run(
            [uv, "run", "--no-project", "--with", "pyyaml>=6.0.2,<7", "python", "-c", helper, str(fm_path), str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=8.0,
        )
        if res.returncode == 0 and res.stdout.strip():
            parsed = json.loads(res.stdout)
            if isinstance(parsed, dict) and parsed.get("ok") is True and isinstance(parsed.get("fm"), dict):
                return _store(parsed["fm"], str(parsed.get("body", "")))
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    _UV_YAML_UNAVAILABLE = True
    return {}, text, True


def read_frontmatter_and_body(path: Path, repo_root: Path | None = None) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and body strictly via `frontmatter.py` (in-process or `uv run` fallback)."""
    fm, body, _unavailable = _read_frontmatter_result(path, repo_root)
    return fm, body


def _load_tickets_toml_status(folder: Path) -> tuple[dict[str, Any], str | None]:
    """Return `(tickets_data, parse_error)` where `parse_error` is None when missing or valid."""
    path = folder / "tickets.toml"
    if not path.is_file():
        return {}, None
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as exc:
        return {}, str(exc)
    if not isinstance(data, dict):
        return {}, f"expected TOML table, got {type(data).__name__}"
    return data, None


def _load_tickets_toml(folder: Path) -> dict[str, Any]:
    return _load_tickets_toml_status(folder)[0]


def _entry_by_id(tickets_data: dict[str, Any], ticket_id: str) -> dict[str, Any] | None:
    entries = tickets_data.get("entry")
    if not isinstance(entries, list) or not ticket_id:
        return None
    want = str(ticket_id).strip()
    for row in entries:
        if isinstance(row, dict) and str(row.get("id", "")).strip() == want:
            return row
    return None


def _is_plan_filename(name: str) -> bool:
    return (name.endswith("-plan.md") and len(name) > len("-plan.md")) or (
        name.startswith("plan-") and name.endswith(".md") and len(name) > len("plan-.md")
    )


def _iter_plan_files(root_dir: Path) -> list[Path]:
    found: set[Path] = set()
    try:
        for pattern in ("*-plan.md", "plan-*.md"):
            for candidate in root_dir.rglob(pattern):
                if candidate.is_file() and _is_plan_filename(candidate.name):
                    found.add(candidate)
    except OSError:
        return []
    return sorted(found)


def _find_fleshed_leaf(folder: Path, plan_path: Path, ticket_id: str, repo_root: Path) -> Path | None:
    """Locate the fleshed `story-*.md` / `bug-*.md` / `spike-*.md` matching a plan, if one exists."""
    # Direct stem match (`story-foo-plan.md` or `plan-story-foo.md` -> `story-foo.md`).
    if plan_path.name.endswith("-plan.md"):
        direct = folder / f"{plan_path.name[: -len('-plan.md')]}.md"
        if direct.is_file() and _LEAF_NAME_RE.match(direct.name):
            return direct
    elif plan_path.name.startswith("plan-") and plan_path.name.endswith(".md"):
        direct = folder / plan_path.name[len("plan-") :]
        if direct.is_file() and _LEAF_NAME_RE.match(direct.name):
            return direct
    if not ticket_id:
        return None
    want = str(ticket_id).strip()
    try:
        candidates = sorted(p for p in folder.iterdir() if p.is_file() and _LEAF_NAME_RE.match(p.name))
    except OSError:
        return None
    for cand in candidates:
        fm, _ = read_frontmatter_and_body(cand, repo_root)
        if str(fm.get("id", "")).strip() == want:
            return cand
    return None


def _strip_comments_and_fences(text: str) -> str:
    return _FENCE_RE.sub("", _COMMENT_RE.sub("", text))


def _extract_section(
    body: str,
    heading_keywords: tuple[str, ...],
    *,
    exclude_keywords: tuple[str, ...] = (),
) -> str:
    """Extract the first section matching `heading_keywords` in candidate priority order."""
    clean = _strip_comments_and_fences(body)
    matches = list(_SECTION_HEADING_RE.finditer(clean))
    for kw in heading_keywords:
        for idx, m in enumerate(matches):
            title = m.group(2).strip().lower()
            if kw in title and not any(ex in title for ex in exclude_keywords):
                level = len(m.group(1))
                start = m.end()
                end = len(clean)
                for nxt in matches[idx + 1 :]:
                    if len(nxt.group(1)) <= level:
                        end = nxt.start()
                        break
                return clean[start:end]
    return ""


def _has_section_heading(body: str, heading_keywords: tuple[str, ...]) -> bool:
    clean = _strip_comments_and_fences(body)
    for m in _SECTION_HEADING_RE.finditer(clean):
        title = m.group(2).strip().lower()
        if any(kw in title for kw in heading_keywords):
            return True
    return False


def _parse_table_row(line: str) -> list[str] | None:
    """Parse a Markdown pipe-table row into trimmed cells, returning `None` for non-table or divider lines."""
    stripped = line.strip()
    if not stripped or "|" not in stripped:
        return None
    has_outer_pipes = stripped.startswith("|") and stripped.count("|") >= 2
    if has_outer_pipes:
        inner = stripped[1:]
        if inner.endswith("|") and not inner.endswith(r"\|"):
            inner = inner[:-1]
        raw_cells = _ESCAPED_PIPE_SPLIT_RE.split(inner)
    else:
        if _UNCHECKED_BOX_RE.match(stripped) or _CHECKED_LIST_PREFIX_RE.match(stripped):
            return None
        raw_cells = _ESCAPED_PIPE_SPLIT_RE.split(stripped)
        if len(raw_cells) < 3:
            return None
    cells = [c.strip().replace(r"\|", "|") for c in raw_cells]
    if len(cells) < 2:
        return None
    if any(_TABLE_SEP_CELL_RE.match(c) for c in cells) and all(c == "" or _TABLE_SEP_CELL_RE.match(c) for c in cells):
        return None
    return cells


def _is_placeholder_cell(text: str) -> bool:
    cleaned = text.strip(" `*~_()[]")
    if not cleaned:
        return False
    return bool(_PLACEHOLDER_RE.match(cleaned) or _PLACEHOLDER_PREFIX_RE.match(cleaned))


def _has_concrete_proof_line(
    line: str,
    id_rx: re.Pattern[str],
    *,
    table_cells: list[str] | None = None,
) -> bool:
    stripped = line.lstrip()
    if _UNCHECKED_BOX_RE.match(stripped):
        return False
    cells = table_cells if table_cells is not None else _parse_table_row(line)
    if cells is not None:
        if not cells or not id_rx.search(cells[0]):
            return False
        value_cells = cells[1:]
        cleaned_values: list[str] = []
        for raw_cell in value_cells:
            cell = raw_cell.strip()
            if cell and _is_placeholder_cell(cell):
                return False
            cleaned = cell.strip(" :#*`~_-()[]\t—–")
            if cleaned and _is_placeholder_cell(cleaned):
                return False
            cleaned_values.append(cleaned)
        if len(cells) >= 4:
            # Standard 4+ col proof table (`| ID | Implementation | Executed Test | Observed Result |`):
            # require non-empty Executed Test (col 2) and Observed Result (col 3).
            if not cleaned_values[1] or not cleaned_values[2]:
                return False
        elif len(cells) == 3:
            if not cleaned_values[0] or not cleaned_values[1]:
                return False
        elif not cleaned_values or not cleaned_values[0]:
            return False
        return len(" ".join(c for c in cleaned_values if c).strip()) >= 8
    body = _CHECKED_LIST_PREFIX_RE.sub("", stripped)
    remainder = id_rx.sub("", body).strip(" |:-#*`~_\t—–")
    if not remainder or _is_placeholder_cell(remainder):
        return False
    return len(remainder) >= 8


def _collect_required_ids(
    entry: dict[str, Any] | None,
    leaf_body: str,
    plan_body: str,
) -> list[str]:
    """Collect every traced ID verbatim from `[[entry]]`, fleshed story, or standalone plan."""
    ordered: list[str] = []

    def _add(raw_id: str) -> None:
        cleaned = raw_id.strip()
        if cleaned and cleaned not in ordered:
            ordered.append(cleaned)

    # 1. Unfleshed or fleshed `[[entry]]` metadata in `tickets.toml`.
    if isinstance(entry, dict):
        for field in ("covers", "invariants", "okrs"):
            vals = entry.get(field)
            if isinstance(vals, list):
                for item in vals:
                    if isinstance(item, str) and item.strip():
                        _add(item)

    # 2. Fleshed story/bug/spike file body.
    if leaf_body:
        clean_leaf = _strip_comments_and_fences(leaf_body)
        for found in _TRACED_ID_RE.findall(clean_leaf):
            _add(found)

    # 3. Standalone plan's Intent/Invariants/AC sections when no story or entry declared IDs.
    if not ordered and plan_body:
        for kw in (("intent",), ("invariant",), ("acceptance criteria",)):
            sec = _extract_section(plan_body, kw)
            for found in _TRACED_ID_RE.findall(sec):
                _add(found)

    return ordered


def validate_config(table: dict[str, Any]) -> list[str]:
    """Validate `[hooks.method]` configuration settings for `config.py --check`."""
    errors: list[str] = []
    if not isinstance(table, dict):
        return [f"hooks.method: expected table, got {type(table).__name__}"]
    for key, val in table.items():
        if key not in _METHOD_ALLOWED_KEYS:
            allowed = ", ".join(sorted(_METHOD_ALLOWED_KEYS))
            errors.append(f"hooks.method.{key}: unknown setting; expected one of {allowed}")
            continue
        if key in _METHOD_MODE_KEYS:
            if not isinstance(val, str) or val not in _METHOD_MODES:
                errors.append(f"hooks.method.{key}: invalid value {val!r}; expected one of {', '.join(_METHOD_MODES)}")
        elif key == "in_progress_stop":
            if not isinstance(val, str) or val not in _IN_PROGRESS_STOP_MODES:
                errors.append(
                    f"hooks.method.{key}: invalid value {val!r}; expected one of {', '.join(_IN_PROGRESS_STOP_MODES)}"
                )
        elif key == "context_survival":
            if not isinstance(val, str) or val not in _CONTEXT_SURVIVAL_MODES:
                errors.append(
                    f"hooks.method.{key}: invalid value {val!r}; expected one of {', '.join(_CONTEXT_SURVIVAL_MODES)}"
                )
        elif key == "allowed_terminal_statuses":
            if not isinstance(val, list) or not val or not all(isinstance(item, str) and item.strip() for item in val):
                errors.append(f"hooks.method.{key}: expected non-empty list of status strings, got {val!r}")
    return errors


def _method_settings(config: dict[str, Any]) -> dict[str, Any]:
    profile = str(config.get("profile", "advisory")).strip()
    if profile == "off":
        defaults: dict[str, Any] = {
            "ticket_status": "off",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "in_progress_stop": "off",
            "plan_invariants": "off",
            "ac_proof": "off",
            "review_presence": "off",
            "diff_hygiene": "off",
            "lint_check": "off",
            "context_survival": "off",
        }
    elif profile == "block":
        defaults = {
            "ticket_status": "block",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "in_progress_stop": "auto",
            "plan_invariants": "block",
            "ac_proof": "block",
            "review_presence": "advisory",
            "diff_hygiene": "block",
            "lint_check": "advisory",
            "context_survival": "active",
        }
    else:
        # Both explicit `advisory` and any unknown profile fail safe to non-blocking advisory mode.
        defaults = {
            "ticket_status": "advisory",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "in_progress_stop": "advisory",
            "plan_invariants": "advisory",
            "ac_proof": "advisory",
            "review_presence": "advisory",
            "diff_hygiene": "advisory",
            "lint_check": "advisory",
            "context_survival": "active",
        }
    user_method = config.get("method")
    if isinstance(user_method, dict):
        defaults.update(user_method)
    return defaults


def _find_worktree_counterpart(project_root: Path) -> Path | None:
    """Resolve main-checkout counterpart when `project_root` is inside a linked git worktree."""
    try:
        resolved = project_root.resolve()
    except OSError:
        return None
    for candidate in (resolved, *resolved.parents):
        git_entry = candidate / ".git"
        if git_entry.is_dir():
            return None
        if not git_entry.is_file():
            continue
        try:
            first = git_entry.read_text(encoding="utf-8-sig").splitlines()[0].strip()
        except (OSError, UnicodeError, IndexError):
            return None
        if not first.startswith("gitdir:"):
            return None
        raw_gitdir = first[len("gitdir:") :].strip()
        gitdir = Path(raw_gitdir) if Path(raw_gitdir).is_absolute() else (candidate / raw_gitdir)
        commondir_file = gitdir / "commondir"
        if not commondir_file.is_file():
            continue
        try:
            raw_common = commondir_file.read_text(encoding="utf-8-sig").splitlines()[0].strip()
        except (OSError, UnicodeError, IndexError):
            return None
        common = Path(raw_common) if Path(raw_common).is_absolute() else (gitdir / raw_common)
        try:
            main_root = common.resolve().parent
            rel_sub = resolved.relative_to(candidate)
            counterpart = main_root / rel_sub if rel_sub.parts else main_root
            return None if counterpart == resolved else counterpart
        except (OSError, ValueError):
            return None
    return None


def _load_config_utils(repo_root: Path) -> Any | None:
    here = Path(__file__).resolve()
    candidates: list[Path] = [
        repo_root / "_bmad" / "scripts" / "config_utils.py",
    ]
    # Installed layout (`_bmad/method/scripts/hooks/hook_checks_method.py` -> `_bmad/scripts/config_utils.py`)
    if len(here.parents) > 3:
        candidates.append(here.parents[3] / "scripts" / "config_utils.py")
    # Source layout (`skills/method/bmod-method/scripts/hooks/hook_checks_method.py` -> `skills/core-tools/bmad/scripts/config_utils.py`)
    if len(here.parents) > 4:
        candidates.append(here.parents[4] / "core-tools" / "bmad" / "scripts" / "config_utils.py")
    candidates.append(repo_root / "skills" / "core-tools" / "bmad" / "scripts" / "config_utils.py")

    def _try_load(paths: list[Path]) -> Any | None:
        for cand in paths:
            if not cand.is_file():
                continue
            try:
                key = cand.resolve()
            except OSError:
                key = cand
            if key in _CONFIG_UTILS_CACHE:
                return _CONFIG_UTILS_CACHE[key]
            try:
                spec = importlib.util.spec_from_file_location("bmad_method_hook_config_utils", cand)
                if spec is None or spec.loader is None:
                    continue
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                _CONFIG_UTILS_CACHE[key] = mod
                return mod
            except Exception:  # noqa: BLE001 — fall back to local TOML reader
                continue
        return None

    loaded = _try_load(candidates)
    if loaded is not None:
        return loaded
    common_parent = _find_git_common_parent(repo_root)
    if common_parent is not None:
        return _try_load([r / "_bmad" / "scripts" / "config_utils.py" for r in (common_parent, *common_parent.parents)])
    return None


def _load_core_config_and_anchor(repo_root: Path) -> tuple[dict[str, Any], Path, Any | None]:
    """Read merged `[core]` config and its anchor root across local, linked-worktree, and `bmad.workspace` layers."""
    cu = _load_config_utils(repo_root)
    if cu is not None:
        try:
            roots = cu.find_bmad_roots(repo_root, include_workspace=True)
            if roots:
                layers = cu.central_config_layers_for_roots(roots, require_project=False, include_module_defaults=False)
                merged = cu.merge_layers(layers)
                core = merged.get("core")
                return (dict(core) if isinstance(core, dict) else {}), roots[-1], cu
        except Exception:  # noqa: BLE001 — fall back to local TOML reader
            pass

    merged_core: dict[str, Any] = {}
    roots_fallback: list[Path] = []
    # Check local `git config bmad.workspace` if config_utils.py was not installed next to the plugin.
    git = shutil.which("git")
    if git and repo_root.is_dir():
        try:
            ws_res = subprocess.run(
                [git, "config", "--local", "--get", "bmad.workspace"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=3.0,
            )
            if ws_res.returncode == 0 and ws_res.stdout.strip():
                raw_ws = Path(ws_res.stdout.strip())
                ws_cand = raw_ws if raw_ws.is_absolute() else (repo_root / raw_ws)
                ws_root = ws_cand.parent if ws_cand.name == "_bmad" else ws_cand
                if (ws_root / "_bmad").is_dir():
                    roots_fallback.append(ws_root.resolve())
        except (OSError, subprocess.SubprocessError):
            pass

    local_bmad = (repo_root / "_bmad").is_dir()
    common_parent = _find_git_common_parent(repo_root)
    if local_bmad:
        roots_fallback.append(repo_root)
    elif common_parent is not None:
        for cand_root in (common_parent, *common_parent.parents):
            if (cand_root / "_bmad").is_dir():
                roots_fallback.append(cand_root)
                break

    anchor = roots_fallback[-1] if roots_fallback else repo_root
    for r in roots_fallback:
        for cfg_file in (
            r / "_bmad" / "config.toml",
            r / "_bmad" / "custom" / "config.toml",
            r / "_bmad" / "custom" / "config.user.toml",
        ):
            if not cfg_file.is_file():
                continue
            try:
                data = tomllib.loads(cfg_file.read_text(encoding="utf-8-sig"))
            except (OSError, UnicodeError, tomllib.TOMLDecodeError):
                continue
            core = data.get("core")
            if isinstance(core, dict):
                merged_core.update(core)
    if common_parent is not None and local_bmad and not (repo_root / "_bmad" / "custom" / "config.user.toml").is_file():
        cand = common_parent / "_bmad" / "custom" / "config.user.toml"
        if cand.is_file():
            try:
                data = tomllib.loads(cand.read_text(encoding="utf-8-sig"))
                core = data.get("core")
                if isinstance(core, dict):
                    merged_core.update(core)
            except (OSError, UnicodeError, tomllib.TOMLDecodeError):
                pass
    return merged_core, anchor, None


def _load_core_config(repo_root: Path) -> dict[str, Any]:
    """Read merged `[core]` settings from `_bmad/` config layers (linked-worktree & `bmad.workspace` aware)."""
    merged_core, _anchor, _cu = _load_core_config_and_anchor(repo_root)
    return merged_core


def _resolve_output_dir(repo_root: Path) -> Path:
    merged_core, anchor_root, cu = _load_core_config_and_anchor(repo_root)
    raw_output = str(merged_core.get("output_folder") or "_bmad-output").strip()
    try:
        resolved_repo = repo_root.resolve()
    except OSError:
        resolved_repo = repo_root
    if cu is not None:
        fallback = cu.resolve_worktree_path_fallback(raw_output, resolved_repo)
        if fallback is not None:
            return fallback
    raw_path = Path(raw_output).expanduser()
    if raw_path.is_absolute():
        return raw_path
    wt_counterpart = (
        cu._worktree_counterpart_root(resolved_repo) if cu is not None else _find_worktree_counterpart(resolved_repo)
    )
    if wt_counterpart is not None and anchor_root == wt_counterpart:
        local_expanded = Path(raw_output.replace("{project-root}", str(resolved_repo))).expanduser()
        local_cand = local_expanded if local_expanded.is_absolute() else (resolved_repo / local_expanded)
        if local_cand.is_dir():
            return local_cand
    expanded = raw_output.replace("{project-root}", str(anchor_root))
    output_path = Path(expanded).expanduser()
    if not output_path.is_absolute():
        output_path = anchor_root / output_path
    return output_path


def _resolve_active_initiative_dir(repo_root: Path) -> Path | None:
    """Read `core.output_folder` and `core.active_initiative` from `_bmad/` config layers."""
    merged_core = _load_core_config(repo_root)
    active_init = str(merged_core.get("active_initiative") or "").strip().strip("/\\")
    if not active_init:
        return None
    candidate = _resolve_output_dir(repo_root) / active_init
    return candidate if candidate.is_dir() else None


def _safe_mtime(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:
        return -1.0


def _resolve_path_in_repo(repo_root: Path, rel: str) -> Path:
    p = Path(rel)
    return p if p.is_absolute() else (repo_root / p)


def _to_scoped_rel(path: Path, repo_root: Path) -> str:
    try:
        return path.resolve().relative_to(repo_root.resolve()).as_posix()
    except (OSError, ValueError):
        return path.as_posix()


def _find_modified_output_plans(repo_root: Path, since_ts: float | None) -> list[Path]:
    """Scan configured output folder (e.g. `_bmad-output/`) for plans modified since `since_ts`."""
    if since_ts is None:
        return []
    output_dir = _resolve_output_dir(repo_root)
    if not output_dir.is_dir():
        return []
    return [pf for pf in _iter_plan_files(output_dir) if _safe_mtime(pf) >= since_ts]


def _has_code_edits(scoped_paths: list[str]) -> bool:
    return any(Path(p).suffix.lower() in _CODE_EXTENSIONS for p in scoped_paths)


def discover_scoped_paths(event: Any, ctx: dict[str, Any]) -> list[str]:
    """Expose gitignored output-folder plans modified since session baseline into core engine scope."""
    repo_root = Path(ctx["repo_root"])
    baseline_created_at = ctx.get("baseline_created_at")
    if not isinstance(baseline_created_at, (int, float)) or isinstance(baseline_created_at, bool):
        return []
    modified = _find_modified_output_plans(repo_root, float(baseline_created_at))
    return [_to_scoped_rel(pf, repo_root) for pf in modified]


def is_metadata_path(rel_path: str, ctx: dict[str, Any]) -> bool:
    """Recognize Method ticket-tree `.toml` manifests as non-code metadata for `plan_only` detection."""
    p = Path(rel_path)
    if p.suffix.lower() != ".toml":
        return False
    if p.name == "tickets.toml":
        return True
    return any(part.lower() == "tickets" for part in p.parts)


def _discover_active_plans(
    repo_root: Path,
    scoped_paths: list[str],
    *,
    baseline_created_at: float | None = None,
) -> list[tuple[Path, Path | None]]:
    """Return `[(plan_path, leaf_path_or_none)]` in scope for this session.

    Returns an empty list on standalone `LIGHT` changes with no touched/active ticket or plan.
    """
    results: list[tuple[Path, Path | None]] = []
    seen_plans: set[Path] = set()

    def _add_plan(plan_file: Path, leaf: Path | None = None) -> None:
        try:
            key = plan_file.resolve()
        except OSError:
            key = plan_file
        if key in seen_plans:
            return
        seen_plans.add(key)
        if leaf is None:
            fm, _ = read_frontmatter_and_body(plan_file, repo_root)
            leaf = _find_fleshed_leaf(plan_file.parent, plan_file, str(fm.get("ticket", "")), repo_root)
        results.append((plan_file, leaf))

    # 1. Plans directly edited in this session (both `*-plan.md` and `plan-*.md`, fleshed or unfleshed).
    for rel in scoped_paths:
        if not _is_plan_filename(Path(rel).name):
            continue
        p = _resolve_path_in_repo(repo_root, rel)
        if p.is_file():
            _add_plan(p)

    # 2. Fleshed story/bug/spike files edited directly in this session.
    for rel in scoped_paths:
        p = _resolve_path_in_repo(repo_root, rel)
        if not p.is_file() or not _LEAF_NAME_RE.match(p.name):
            continue
        sibling_plan = p.parent / f"{p.stem}-plan.md"
        if sibling_plan.is_file():
            _add_plan(sibling_plan, p)
        elif not (p.parent / "tickets.toml").is_file():
            # Standalone story without a ticket tree -> inspect story file directly.
            _add_plan(p, p)

    # 3. Mtime fallback for gitignored `_bmad-output/` plans modified since session baseline.
    for plan_file in _find_modified_output_plans(repo_root, baseline_created_at):
        _add_plan(plan_file)

    if results:
        return results

    # 4. Fallback when resuming an already-committed `in-progress` plan under active_initiative
    #    (or output folder) whose declared `context:` overlaps the edited code files.
    if not _has_code_edits(scoped_paths):
        return []
    scan_dir = _resolve_active_initiative_dir(repo_root)
    if scan_dir is None:
        output_dir = _resolve_output_dir(repo_root)
        scan_dir = output_dir if output_dir.is_dir() else None
    if scan_dir is None:
        return []
    scoped_norm = {p.replace("\\", "/").lstrip("./") for p in scoped_paths}
    for plan_file in _iter_plan_files(scan_dir):
        fm, _ = read_frontmatter_and_body(plan_file, repo_root)
        if str(fm.get("status", "")).strip() != "in-progress":
            continue
        ctx_paths = fm.get("context")
        if not isinstance(ctx_paths, list):
            continue
        norm_ctx = {
            str(item).split("#", 1)[0].strip().replace("{project-root}/", "").replace("\\", "/").lstrip("./")
            for item in ctx_paths
            if isinstance(item, str) and item.split("#", 1)[0].strip()
        }
        if norm_ctx & scoped_norm:
            _add_plan(plan_file)
    return results


def _dev_workflow_setting(repo_root: Path, key: str) -> str | None:
    """Read `[workflow].<key>` from `_bmad/custom/bmad-agent-dev.user.toml` or `bmad-agent-dev.toml`."""
    for name in ("bmad-agent-dev.user.toml", "bmad-agent-dev.toml"):
        cfg_path = repo_root / "_bmad" / "custom" / name
        if not cfg_path.is_file():
            continue
        try:
            data = tomllib.loads(cfg_path.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            continue
        wf = data.get("workflow")
        if isinstance(wf, dict) and key in wf:
            return str(wf.get(key, "")).strip()
    return None


def _dev_review_disabled(repo_root: Path) -> bool:
    """Return True when `_bmad/custom/bmad-agent-dev*.toml` explicitly sets `workflow.review = "none"`."""
    return _dev_workflow_setting(repo_root, "review") == "none"


def _is_auto_workflow(repo_root: Path, fm: dict[str, Any]) -> bool:
    """Return True when the active build runs autonomously (plan frontmatter, env var, or dev config)."""
    plan_mode = str(fm.get("mode", "")).strip().lower()
    if plan_mode == "auto":
        return True
    if plan_mode == "interactive":
        return False
    if os.environ.get("BMAD_WORKFLOW_MODE", "").strip().lower() == "auto":
        return True
    return (_dev_workflow_setting(repo_root, "mode") or "").lower() == "auto"


def _in_progress_stop_action(repo_root: Path, fm: dict[str, Any], settings: dict[str, Any]) -> str:
    """Resolve effective stop action (`block` | `advisory` | `off`) for an `in-progress` plan."""
    mode = str(settings.get("in_progress_stop", "auto")).strip()
    if mode == "off":
        return "off"
    if mode == "block":
        return "block"
    if mode == "advisory":
        return "advisory"
    return "block" if _is_auto_workflow(repo_root, fm) else "advisory"


def _is_test_path(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/").lstrip("./")
    return bool(_TEST_PATH_RE.search(norm))


def _strip_string_literals(line: str) -> str:
    return _STRING_LITERAL_RE.sub('""', line)


def _collect_added_diff_lines(
    repo_root: Path,
    baseline_rev: str | None,
    scoped_paths: list[str],
) -> dict[str, list[tuple[int, str]]]:
    """Return `{rel_path: [(line_no, text), ...]}` for git-added lines and untracked scoped code files."""
    added: dict[str, list[tuple[int, str]]] = {}
    scoped_norm = {p.replace("\\", "/").lstrip("./") for p in scoped_paths if p}
    if not scoped_norm:
        return added
    git = shutil.which("git")
    has_git = bool(git) and any((p / ".git").exists() for p in (repo_root, *repo_root.parents))
    if git and has_git:
        rev = baseline_rev if (baseline_rev and _SHA_RE.match(baseline_rev)) else "HEAD"
        res = None
        for candidate_rev in [rev, "HEAD"] if rev != "HEAD" else ["HEAD"]:
            try:
                res = subprocess.run(
                    [git, "diff", "--relative", "--unified=0", "--no-color", candidate_rev],
                    cwd=repo_root,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=5.0,
                )
            except (OSError, subprocess.SubprocessError):
                res = None
                break
            if res.returncode == 0:
                break
        if res is not None and res.returncode == 0 and res.stdout:
            current_file: str | None = None
            current_line = 0
            hunk_re = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
            for raw in res.stdout.splitlines():
                if raw.startswith("+++ b/"):
                    cand = raw[6:].strip().replace("\\", "/").lstrip("./")
                    current_file = cand if cand in scoped_norm else None
                    continue
                if raw.startswith("+++ "):
                    current_file = None
                    continue
                m = hunk_re.match(raw)
                if m:
                    current_line = int(m.group(1))
                    continue
                if current_file is None:
                    continue
                if raw.startswith("+") and not raw.startswith("+++"):
                    added.setdefault(current_file, []).append((current_line, raw[1:]))
                    current_line += 1

    # Also inspect untracked scoped code files not yet in git diff.
    if git and has_git:
        try:
            untracked_res = subprocess.run(
                [git, "ls-files", "--others", "--exclude-standard"],
                cwd=repo_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=5.0,
            )
            untracked = (
                {ln.strip().replace("\\", "/").lstrip("./") for ln in untracked_res.stdout.splitlines() if ln.strip()}
                if untracked_res.returncode == 0
                else set()
            )
        except (OSError, subprocess.SubprocessError):
            untracked = set()
        for rel in sorted(untracked & scoped_norm):
            if rel in added or Path(rel).suffix.lower() not in _CODE_EXTENSIONS:
                continue
            full = repo_root / rel
            if not full.is_file():
                continue
            try:
                lines = full.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            added[rel] = [(idx, txt) for idx, txt in enumerate(lines, start=1)]
    return added


def check_diff_hygiene(
    repo_root: Path,
    baseline_rev: str | None,
    scoped_paths: list[str],
    mode: str,
) -> dict[str, list[str]]:
    """Scan git-added code lines for skipped tests, stubs, and unexplained production suppressions."""
    failures: list[str] = []
    advisories: list[str] = []
    if mode == "off":
        return {"failures": failures, "advisories": advisories}

    added_map = _collect_added_diff_lines(repo_root, baseline_rev, scoped_paths)
    hits: list[str] = []
    for rel, lines in added_map.items():
        if Path(rel).suffix.lower() not in _CODE_EXTENSIONS:
            continue
        is_test = _is_test_path(rel)
        for line_no, raw_line in lines:
            cleaned = _strip_string_literals(raw_line)
            if is_test:
                if _TEST_SKIP_RE.search(cleaned):
                    hits.append(f"`{rel}:{line_no}` adds unconditional test skip/only")
            else:
                if _STUB_RE.search(raw_line):
                    hits.append(f"`{rel}:{line_no}` adds unimplemented stub/TODO")
                elif _SUPPRESSION_RE.search(cleaned):
                    m = _SUPPRESSION_RE.search(cleaned)
                    tail = cleaned[m.end() :] if m else ""
                    if not _SUPPRESSION_REASON_RE.search(tail):
                        hits.append(f"`{rel}:{line_no}` adds unexplained linter/type suppression in production code")
            if len(hits) >= 6:
                break
        if len(hits) >= 6:
            break

    if hits:
        msg = "Diff hygiene flagged added code: " + "; ".join(hits) + "."
        if mode == "block":
            failures.append(msg)
        elif mode == "advisory":
            advisories.append(msg)
    return {"failures": failures, "advisories": advisories}


def check_touched_lint(
    repo_root: Path,
    scoped_paths: list[str],
    mode: str,
) -> dict[str, list[str]]:
    """Run fast touched-file Python lint (ruff / uvx ruff) and pyproject.toml metadata check."""
    failures: list[str] = []
    advisories: list[str] = []
    if mode == "off":
        return {"failures": failures, "advisories": advisories}

    def _record(msg: str) -> None:
        if mode == "block":
            failures.append(msg)
        elif mode == "advisory":
            advisories.append(msg)

    norm_paths = [p.replace("\\", "/").lstrip("./") for p in scoped_paths]
    py_files = [p for p in norm_paths if p.endswith(".py") and (repo_root / p).is_file()]
    if py_files:
        ruff = shutil.which("ruff")
        cmd: list[str] | None = None
        if ruff:
            cmd = [ruff, "check", "--no-fix", "--output-format", "concise", *py_files[:30]]
        else:
            uvx = shutil.which("uvx")
            if uvx:
                cmd = [uvx, "ruff", "check", "--no-fix", "--output-format", "concise", *py_files[:30]]
        if cmd is not None:
            try:
                res = subprocess.run(
                    cmd,
                    cwd=repo_root,
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=8.0,
                )
            except (OSError, subprocess.SubprocessError):
                res = None
            if res is not None and res.returncode == 1 and res.stdout.strip():
                err_lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip() and not ln.startswith("Found ")]
                preview = "; ".join(err_lines[:4])
                _record(f"Ruff found lint issues in touched Python file(s): {preview}")

    if "pyproject.toml" in norm_paths and (repo_root / "pyproject.toml").is_file() and py_files:
        try:
            pyproj = tomllib.loads((repo_root / "pyproject.toml").read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            pyproj = None
        if isinstance(pyproj, dict) and "project" not in pyproj and "poetry" not in (pyproj.get("tool") or {}):
            _record("`pyproject.toml` is missing a `[project]` metadata table.")

    return {"failures": failures, "advisories": advisories}


def check_plan_and_ticket(
    plan_path: Path,
    leaf_path: Path | None,
    repo_root: Path,
    settings: dict[str, Any],
    *,
    plan_only: bool = False,
    scoped_paths: list[str] | None = None,
) -> dict[str, Any]:
    """Validate one active plan/ticket target, returning `{failures, advisories}`."""
    failures: list[str] = []
    advisories: list[str] = []

    fm, plan_body, parser_unavailable = _read_frontmatter_result(plan_path, repo_root)
    rel_plan = _to_scoped_rel(plan_path, repo_root)
    if parser_unavailable:
        return {
            "failures": [],
            "advisories": [
                f"Skipped `{rel_plan}` frontmatter checks because PyYAML is unavailable offline; "
                "run via `uv` or install PyYAML in `.venv`."
            ],
        }
    status = str(fm.get("status", "")).strip()
    is_plan_file = _is_plan_filename(plan_path.name)
    ip_action = _in_progress_stop_action(repo_root, fm, settings) if status == "in-progress" else "block"
    if status == "in-progress" and ip_action == "off":
        return {"failures": [], "advisories": []}

    # When zero production/test source files were touched (`plan_only=True`), allow valid PO & review
    # states (`draft`, `ready-for-dev`, `done`, `dropped`, omitted status on new leaf tickets, or
    # `## Code Review` appends on existing plans) without blocking them as unfinished dev builds.
    if plan_only:
        if status in _PLAN_ONLY_ALLOWED_STATUSES:
            return {"failures": [], "advisories": []}
        if not is_plan_file and status == "":
            return {"failures": [], "advisories": []}
        if _has_section_heading(plan_body, ("code review",)):
            return {"failures": [], "advisories": []}

    tickets_data, tickets_error = _load_tickets_toml_status(plan_path.parent)
    has_ticket_tree = bool(tickets_data)
    ticket_id = str(fm.get("ticket", "")).strip()
    entry = _entry_by_id(tickets_data, ticket_id) if has_ticket_tree else None

    def _record(mode: str, msg: str) -> None:
        effective = "advisory" if (mode == "block" and ip_action == "advisory") else mode
        if effective == "block":
            failures.append(msg)
        elif effective == "advisory":
            advisories.append(msg)

    # 1. Terminal ticket status check.
    status_mode = str(settings.get("ticket_status", "block"))
    raw_allowed = settings.get("allowed_terminal_statuses")
    if isinstance(raw_allowed, list) and raw_allowed and all(isinstance(s, str) and s.strip() for s in raw_allowed):
        allowed_statuses = [s.strip() for s in raw_allowed]
    else:
        allowed_statuses = ["built", "in-review", "blocked"]
    if status_mode != "off":
        if status == "done" and "done" not in allowed_statuses:
            _record(
                status_mode,
                f"`{rel_plan}` has `status: done`; build ends at `built` (only users or orchestrators mark `done`).",
            )
        elif status not in allowed_statuses:
            _record(
                status_mode,
                f"`{rel_plan}` has `status: {status or '<missing>'}`; expected one of {', '.join(allowed_statuses)}.",
            )
        elif status == "blocked":
            blocked_reason = str(fm.get("blocked_reason", "")).strip()
            if not blocked_reason:
                _record(
                    status_mode,
                    f"`{rel_plan}` has `status: blocked` without a non-empty `blocked_reason` in frontmatter.",
                )

    # 2. Plan invariants (`baseline_revision`, `ticket` matching `tickets.toml`).
    inv_mode = str(settings.get("plan_invariants", "block"))
    if inv_mode != "off" and is_plan_file:
        baseline = str(fm.get("baseline_revision", "")).strip()
        if not baseline or (baseline != "NO_VCS" and not _SHA_RE.match(baseline)):
            _record(
                inv_mode,
                f"`{rel_plan}` missing valid `baseline_revision` (full git SHA or `NO_VCS`).",
            )
        if tickets_error is not None:
            _record(
                inv_mode,
                f"`{plan_path.parent.name}/tickets.toml` is malformed and could not be parsed: {tickets_error}.",
            )
        elif has_ticket_tree:
            if not ticket_id:
                _record(
                    inv_mode,
                    f"`{rel_plan}` missing exact `ticket:` ID matching an `[[entry]]` in `tickets.toml`.",
                )
            elif entry is None:
                _record(
                    inv_mode,
                    f"`{rel_plan}` `ticket: {ticket_id!r}` does not match any `[[entry]]` ID in `{plan_path.parent.name}/tickets.toml`.",
                )

    # 3. Verbatim AC / REQ / INV proof check (skipped on valid `status: blocked`).
    ac_mode = str(settings.get("ac_proof", "block"))
    if ac_mode != "off" and status != "blocked":
        leaf_body = ""
        if leaf_path is not None and leaf_path != plan_path and leaf_path.is_file():
            _, leaf_body = read_frontmatter_and_body(leaf_path, repo_root)

        # Block range shorthand like `E01-REQ-01..05` or `AC-1..4` in Intent or Proof sections.
        intent_sec = _extract_section(plan_body, ("intent", "invariant"))
        proof_sec = _extract_section(
            plan_body,
            (
                "verification & ac proof",
                "verification and ac proof",
                "ac proof",
                "verification proof",
                "verification results",
            ),
            exclude_keywords=("verification plan", "verification steps", "verification checklist"),
        )
        for label, sec in (("Intent", intent_sec), ("Verification & AC Proof", proof_sec)):
            ranges = _RANGE_SHORTHAND_RE.findall(sec)
            if ranges:
                _record(
                    ac_mode,
                    f"`{rel_plan}` {label} uses range shorthand ({', '.join(ranges[:4])}); list every ID individually and verbatim.",
                )

        required_ids = _collect_required_ids(entry, leaf_body, plan_body)
        if required_ids:
            if not proof_sec.strip():
                _record(
                    ac_mode,
                    f"`{rel_plan}` missing `## Verification & AC Proof` covering {len(required_ids)} ID(s) ({', '.join(required_ids[:5])}).",
                )
            else:
                proof_lines = proof_sec.splitlines()
                parsed_rows = [(ln, _parse_table_row(ln)) for ln in proof_lines]
                missing: list[str] = []
                weak: list[str] = []
                for req_id in required_ids:
                    id_rx = re.compile(rf"(?<![A-Za-z0-9_.-]){re.escape(req_id)}(?![A-Za-z0-9_-]|\.[0-9A-Za-z])")
                    matching: list[tuple[str, list[str] | None]] = []
                    for ln, cells in parsed_rows:
                        if cells is not None:
                            if cells and id_rx.search(cells[0]):
                                matching.append((ln, cells))
                        elif id_rx.search(ln):
                            matching.append((ln, None))
                    if not matching:
                        missing.append(req_id)
                        continue
                    if not any(_has_concrete_proof_line(ln, id_rx, table_cells=cells) for ln, cells in matching):
                        weak.append(req_id)
                if missing:
                    _record(ac_mode, f"`{rel_plan}` AC proof missing verbatim ID(s): {', '.join(missing[:8])}.")
                if weak:
                    _record(
                        ac_mode,
                        f"`{rel_plan}` AC proof has placeholder/unchecked/empty evidence for: {', '.join(weak[:8])}.",
                    )

    # 4. Review record presence check (skipped on blocked, plan-only, or review=none).
    review_mode = str(settings.get("review_presence", "advisory"))
    if (
        review_mode != "off"
        and is_plan_file
        and status != "blocked"
        and not plan_only
        and not _dev_review_disabled(repo_root)
    ):
        review_sec = _extract_section(plan_body, ("review", "code review"))
        review_lines = [
            ln.strip()
            for ln in review_sec.splitlines()
            if ln.strip() and not _PLACEHOLDER_RE.match(ln.strip()) and not _PLACEHOLDER_PREFIX_RE.match(ln.strip())
        ]
        if not review_lines:
            _record(
                review_mode,
                f"`{rel_plan}` missing `## Review` record (mode, verdict, and any pushbacks).",
            )
        elif scoped_paths:
            try:
                plan_mtime = plan_path.stat().st_mtime
            except OSError:
                plan_mtime = 0.0
            newer_code = []
            for sp in scoped_paths:
                if Path(sp).suffix.lower() not in _CODE_EXTENSIONS:
                    continue
                full = repo_root / sp
                try:
                    if full.is_file() and full.stat().st_mtime > plan_mtime + 2.0:
                        newer_code.append(sp)
                except OSError:
                    continue
            if newer_code:
                _record(
                    review_mode,
                    f"`{rel_plan}` `## Review` may be stale; code edited after plan update ({', '.join(newer_code[:3])}).",
                )

    return {
        "failures": failures,
        "advisories": advisories,
    }


def _build_compaction_capsule(
    repo_root: Path,
    scoped_paths: list[str],
    *,
    baseline_created_at: float | None = None,
) -> str:
    plans = _discover_active_plans(repo_root, scoped_paths, baseline_created_at=baseline_created_at)
    if not plans:
        scan_dir = _resolve_active_initiative_dir(repo_root)
        if scan_dir is None:
            output_dir = _resolve_output_dir(repo_root)
            scan_dir = output_dir if output_dir.is_dir() else None
        if scan_dir is not None:
            for pf in _iter_plan_files(scan_dir):
                fm, _ = read_frontmatter_and_body(pf, repo_root)
                if str(fm.get("status", "")).strip() == "in-progress":
                    leaf = _find_fleshed_leaf(pf.parent, pf, str(fm.get("ticket", "")), repo_root)
                    plans.append((pf, leaf))
                    break
    if not plans:
        return ""
    plan_path, leaf_path = plans[0]
    fm, body = read_frontmatter_and_body(plan_path, repo_root)
    rel = _to_scoped_rel(plan_path, repo_root)
    tickets_data = _load_tickets_toml(plan_path.parent)
    ticket_id = str(fm.get("ticket", "")).strip()
    entry = _entry_by_id(tickets_data, ticket_id) if tickets_data else None
    leaf_body = ""
    if leaf_path is not None and leaf_path != plan_path and leaf_path.is_file():
        _, leaf_body = read_frontmatter_and_body(leaf_path, repo_root)
    req_ids = _collect_required_ids(entry, leaf_body, body)
    lines = [
        "[bmad-method-context] Preserve active ticket state across compaction:",
        f"- plan: {rel}",
        f"- ticket: {ticket_id or 'standalone'} | status: {fm.get('status', '')} | baseline: {fm.get('baseline_revision', '')}",
    ]
    if req_ids:
        lines.append(f"- traced_ids: {', '.join(req_ids[:12])}")
    if str(fm.get("status", "")).strip() == "in-progress":
        lines.append("- remaining_gates: simplify, review, ac_proof, status=built")
    return "\n".join(lines)


def on_session_start(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if settings.get("context_survival") != "active":
        return {}
    if getattr(event, "source", "") not in ("compact", "resume"):
        return {}
    repo_root = Path(ctx["repo_root"])
    edits = list(ctx.get("session_edits") or [])
    raw_created = ctx.get("baseline_created_at")
    baseline_created_at = (
        float(raw_created) if isinstance(raw_created, (int, float)) and not isinstance(raw_created, bool) else None
    )
    capsule = _build_compaction_capsule(repo_root, edits, baseline_created_at=baseline_created_at)
    return {"context": [capsule], "check_id": "method-context-survival"} if capsule else {}


def on_pre_compact(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if settings.get("context_survival") != "active":
        return {}
    repo_root = Path(ctx["repo_root"])
    edits = list(ctx.get("session_edits") or [])
    raw_created = ctx.get("baseline_created_at")
    baseline_created_at = (
        float(raw_created) if isinstance(raw_created, (int, float)) and not isinstance(raw_created, bool) else None
    )
    capsule = _build_compaction_capsule(repo_root, edits, baseline_created_at=baseline_created_at)
    return {"context": [capsule], "check_id": "method-pre-compact"} if capsule else {}


def cache_key(_event: Any, ctx: dict[str, Any]) -> dict[str, str]:
    """Expose external workflow inputs that affect Stop enforcement so pass caches bust on mode changes."""
    repo_root = Path(ctx["repo_root"])
    return {
        "env_mode": os.environ.get("BMAD_WORKFLOW_MODE", "").strip().lower(),
        "dev_mode": _dev_workflow_setting(repo_root, "mode") or "",
        "dev_review": _dev_workflow_setting(repo_root, "review") or "",
    }


def on_stop(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if all(settings.get(k) == "off" for k in _METHOD_MODE_KEYS):
        return {}

    repo_root = Path(ctx["repo_root"])
    scoped_paths = list(ctx.get("scoped_paths") or [])
    plan_only = bool(ctx.get("plan_only", False))
    raw_created = ctx.get("baseline_created_at")
    baseline_created_at = (
        float(raw_created) if isinstance(raw_created, (int, float)) and not isinstance(raw_created, bool) else None
    )

    active = _discover_active_plans(repo_root, scoped_paths, baseline_created_at=baseline_created_at)
    if not active:
        return {}

    failures: list[str] = []
    advisories: list[str] = []
    first_baseline: str | None = None
    all_blocked = True
    all_in_progress_nonblocking = True
    all_in_progress_off = True
    for plan_path, leaf_path in active:
        fm, _ = read_frontmatter_and_body(plan_path, repo_root)
        st = str(fm.get("status", "")).strip()
        if st != "blocked":
            all_blocked = False
        ip_act = _in_progress_stop_action(repo_root, fm, settings) if st == "in-progress" else "block"
        if st != "in-progress" or ip_act == "block":
            all_in_progress_nonblocking = False
        if st != "in-progress" or ip_act != "off":
            all_in_progress_off = False
        if first_baseline is None:
            raw_base = str(fm.get("baseline_revision", "")).strip()
            if _SHA_RE.match(raw_base):
                first_baseline = raw_base
        res = check_plan_and_ticket(
            plan_path,
            leaf_path,
            repo_root,
            settings,
            plan_only=plan_only,
            scoped_paths=scoped_paths,
        )
        failures.extend(res["failures"])
        advisories.extend(res["advisories"])

    if not plan_only and not all_blocked and not all_in_progress_off and _has_code_edits(scoped_paths):
        hygiene_mode = str(settings.get("diff_hygiene", "block"))
        if all_in_progress_nonblocking and hygiene_mode == "block":
            hygiene_mode = "advisory"
        hygiene = check_diff_hygiene(
            repo_root,
            first_baseline,
            scoped_paths,
            hygiene_mode,
        )
        failures.extend(hygiene["failures"])
        advisories.extend(hygiene["advisories"])

        lint_mode = str(settings.get("lint_check", "advisory"))
        if all_in_progress_nonblocking and lint_mode == "block":
            lint_mode = "advisory"
        lint = check_touched_lint(
            repo_root,
            scoped_paths,
            lint_mode,
        )
        failures.extend(lint["failures"])
        advisories.extend(lint["advisories"])

    return {
        "failures": failures,
        "advisories": advisories,
        "check_id": "method-ticket-gate",
    }
