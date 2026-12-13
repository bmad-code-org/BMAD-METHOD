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

import importlib.util
import json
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
_TRACED_ID_RE = re.compile(r"\b(?:AC-\d+|E\d+-REQ-\d+|REQ-\d+|CAP-\d+|INV-\d+|OKR-\d+)\b")
_RANGE_SHORTHAND_RE = re.compile(
    r"\b(?:AC|CAP|INV|OKR|REQ|E\d+-REQ)-\d+\s*(?:\.\.|…)\s*(?:(?:AC|CAP|INV|OKR|REQ|E\d+-REQ)-)?\d+\b"
)
_PLACEHOLDER_RE = re.compile(r"\b(?:todo|tbd|pending|placeholder|n/a|pass\?|later)\b|\.\.\.", re.IGNORECASE)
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

_FRONTMATTER_MOD: Any = None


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


def read_frontmatter_and_body(path: Path, repo_root: Path | None = None) -> tuple[dict[str, Any], str]:
    """Parse YAML frontmatter and body strictly via `frontmatter.py` (in-process or `uv run` fallback)."""
    if not path.is_file():
        return {}, ""
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeError):
        return {}, ""

    mod = _load_frontmatter_module(repo_root)
    if mod is not None:
        try:
            fm_raw, body = mod.split(text)
            data = mod.load(fm_raw, typed=True)
            return ({k: ("" if v is None else v) for k, v in data.items()}, body)
        except ValueError:
            return {}, text

    # Fallback: run `frontmatter.py` inside a `uv run --with pyyaml` subprocess (never hand-parsing YAML).
    fm_path = _locate_script("frontmatter.py", repo_root)
    uv = shutil.which("uv")
    if fm_path is None or uv is None:
        return {}, text
    helper = (
        "import importlib.util, json, pathlib, sys;"
        "spec = importlib.util.spec_from_file_location('fm', sys.argv[1]);"
        "mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod);"
        "txt = pathlib.Path(sys.argv[2]).read_text(encoding='utf-8-sig');"
        "fm, body = mod.split(txt); data = mod.load(fm, typed=True);"
        "print(json.dumps({'fm': {k: ('' if v is None else v) for k, v in data.items()}, 'body': body}))"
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
            if isinstance(parsed, dict) and isinstance(parsed.get("fm"), dict):
                return parsed["fm"], str(parsed.get("body", ""))
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return {}, text


def _load_tickets_toml(folder: Path) -> dict[str, Any]:
    path = folder / "tickets.toml"
    if not path.is_file():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _entry_by_id(tickets_data: dict[str, Any], ticket_id: str) -> dict[str, Any] | None:
    entries = tickets_data.get("entry")
    if not isinstance(entries, list) or not ticket_id:
        return None
    want = str(ticket_id).strip()
    for row in entries:
        if isinstance(row, dict) and str(row.get("id", "")).strip() == want:
            return row
    return None


def _find_fleshed_leaf(folder: Path, plan_path: Path, ticket_id: str, repo_root: Path) -> Path | None:
    """Locate the fleshed `story-*.md` / `bug-*.md` / `spike-*.md` matching a plan, if one exists."""
    # Direct stem match (`story-foo-plan.md` -> `story-foo.md`).
    if plan_path.name.endswith("-plan.md"):
        direct = folder / f"{plan_path.name[: -len('-plan.md')]}.md"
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


def _extract_section(body: str, heading_keywords: tuple[str, ...]) -> str:
    matches = list(_SECTION_HEADING_RE.finditer(body))
    for idx, m in enumerate(matches):
        title = m.group(2).strip().lower()
        if any(kw in title for kw in heading_keywords):
            level = len(m.group(1))
            start = m.end()
            end = len(body)
            for nxt in matches[idx + 1 :]:
                if len(nxt.group(1)) <= level:
                    end = nxt.start()
                    break
            return body[start:end]
    return ""


def _strip_comments_and_fences(text: str) -> str:
    return _FENCE_RE.sub("", _COMMENT_RE.sub("", text))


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

    # 3. Standalone plan's Intent/AC sections when no story or entry declared IDs.
    if not ordered and plan_body:
        for kw in (("intent", "invariant"), ("acceptance criteria",)):
            sec = _strip_comments_and_fences(_extract_section(plan_body, kw))
            for found in _TRACED_ID_RE.findall(sec):
                _add(found)

    return ordered


def _method_settings(config: dict[str, Any]) -> dict[str, Any]:
    profile = str(config.get("profile", "block"))
    if profile == "off":
        defaults: dict[str, Any] = {
            "ticket_status": "off",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "plan_invariants": "off",
            "ac_proof": "off",
            "context_survival": "off",
        }
    elif profile == "advisory":
        defaults = {
            "ticket_status": "advisory",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "plan_invariants": "advisory",
            "ac_proof": "advisory",
            "context_survival": "active",
        }
    else:
        defaults = {
            "ticket_status": "block",
            "allowed_terminal_statuses": ["built", "in-review", "blocked"],
            "plan_invariants": "block",
            "ac_proof": "block",
            "context_survival": "active",
        }
    user_method = config.get("method")
    if isinstance(user_method, dict):
        defaults.update(user_method)
    return defaults


def _resolve_active_initiative_dir(repo_root: Path) -> Path | None:
    """Read `core.output_folder` and `core.active_initiative` from `_bmad/` config layers."""
    merged_core: dict[str, Any] = {}
    for rel in (
        "_bmad/config.toml",
        "_bmad/custom/config.toml",
        "_bmad/custom/config.user.toml",
    ):
        cfg_file = repo_root / rel
        if not cfg_file.is_file():
            continue
        try:
            data = tomllib.loads(cfg_file.read_text(encoding="utf-8-sig"))
        except (OSError, UnicodeError, tomllib.TOMLDecodeError):
            continue
        core = data.get("core")
        if isinstance(core, dict):
            merged_core.update(core)

    output_folder = str(merged_core.get("output_folder") or "_bmad-output").replace("{project-root}/", "").strip("/")
    active_init = str(merged_core.get("active_initiative") or "").strip("/")
    if not active_init:
        return None
    candidate = repo_root / output_folder / active_init
    return candidate if candidate.is_dir() else None


def _has_code_edits(scoped_paths: list[str]) -> bool:
    return any(Path(p).suffix.lower() in _CODE_EXTENSIONS for p in scoped_paths)


def _discover_active_plans(repo_root: Path, scoped_paths: list[str]) -> list[tuple[Path, Path | None]]:
    """Return `[(plan_path, leaf_path_or_none)]` in scope for this session.

    Returns an empty list on standalone `LIGHT` changes with no touched/active ticket or plan.
    """
    results: list[tuple[Path, Path | None]] = []
    seen_plans: set[Path] = set()

    # 1. Plans directly edited in this session (covers BOTH fleshed stories AND unfleshed [[entry]] plans!).
    for rel in scoped_paths:
        if not rel.endswith("-plan.md"):
            continue
        p = repo_root / rel
        if p.is_file() and p not in seen_plans:
            seen_plans.add(p)
            fm, _ = read_frontmatter_and_body(p, repo_root)
            leaf = _find_fleshed_leaf(p.parent, p, str(fm.get("ticket", "")), repo_root)
            results.append((p, leaf))

    # 2. Fleshed story/bug/spike files edited directly in this session.
    for rel in scoped_paths:
        p = repo_root / rel
        if not p.is_file() or not _LEAF_NAME_RE.match(p.name):
            continue
        sibling_plan = p.parent / f"{p.stem}-plan.md"
        if sibling_plan.is_file():
            if sibling_plan not in seen_plans:
                seen_plans.add(sibling_plan)
                results.append((sibling_plan, p))
        elif not (p.parent / "tickets.toml").is_file():
            # Standalone story without a ticket tree -> inspect story file directly.
            if p not in seen_plans:
                seen_plans.add(p)
                results.append((p, p))

    if results:
        return results

    # 3. Fallback when resuming an already-committed `in-progress` plan under active_initiative
    #    whose declared `context:` overlaps the edited code files.
    if not _has_code_edits(scoped_paths):
        return []
    init_dir = _resolve_active_initiative_dir(repo_root)
    if init_dir is None:
        return []
    scoped_norm = {p.replace("\\", "/").lstrip("./") for p in scoped_paths}
    for plan_file in sorted(init_dir.rglob("*-plan.md")):
        if not plan_file.is_file():
            continue
        fm, _ = read_frontmatter_and_body(plan_file, repo_root)
        if str(fm.get("status", "")).strip() != "in-progress":
            continue
        ctx_paths = fm.get("context")
        if not isinstance(ctx_paths, list):
            continue
        norm_ctx = {
            str(item).replace("{project-root}/", "").replace("\\", "/").lstrip("./")
            for item in ctx_paths
            if isinstance(item, str) and item.strip()
        }
        if norm_ctx & scoped_norm:
            leaf = _find_fleshed_leaf(plan_file.parent, plan_file, str(fm.get("ticket", "")), repo_root)
            results.append((plan_file, leaf))
    return results


def check_plan_and_ticket(
    plan_path: Path,
    leaf_path: Path | None,
    repo_root: Path,
    settings: dict[str, Any],
    *,
    plan_only: bool = False,
) -> dict[str, Any]:
    """Validate one active plan/ticket target, returning `{failures, advisories, skip_code_checks}`."""
    failures: list[str] = []
    advisories: list[str] = []
    skip_code_checks = False

    fm, plan_body = read_frontmatter_and_body(plan_path, repo_root)
    rel_plan = plan_path.relative_to(repo_root).as_posix() if repo_root in plan_path.parents else plan_path.name
    status = str(fm.get("status", "")).strip()

    # Interactive Plan Gate: writing a `ready-for-dev` plan with zero code edits must pause cleanly.
    if plan_only and status == "ready-for-dev":
        return {"failures": [], "advisories": [], "skip_code_checks": True}

    tickets_data = _load_tickets_toml(plan_path.parent)
    has_ticket_tree = bool(tickets_data)
    ticket_id = str(fm.get("ticket", "")).strip()
    entry = _entry_by_id(tickets_data, ticket_id) if has_ticket_tree else None
    is_plan_file = plan_path.name.endswith("-plan.md")

    def _record(mode: str, msg: str) -> None:
        if mode == "block":
            failures.append(msg)
        elif mode == "advisory":
            advisories.append(msg)

    # 1. Terminal ticket status check.
    status_mode = str(settings.get("ticket_status", "block"))
    allowed_statuses = [
        str(s) for s in (settings.get("allowed_terminal_statuses") or ["built", "in-review", "blocked"])
    ]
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
            else:
                skip_code_checks = True

    # 2. Plan invariants (`baseline_revision`, `ticket` matching `tickets.toml`).
    inv_mode = str(settings.get("plan_invariants", "block"))
    if inv_mode != "off" and is_plan_file:
        baseline = str(fm.get("baseline_revision", "")).strip()
        if not baseline or (baseline != "NO_VCS" and not _SHA_RE.match(baseline)):
            _record(
                inv_mode,
                f"`{rel_plan}` missing valid `baseline_revision` (full git SHA or `NO_VCS`).",
            )
        if has_ticket_tree:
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
        intent_sec = _strip_comments_and_fences(_extract_section(plan_body, ("intent", "invariant")))
        proof_sec = _strip_comments_and_fences(
            _extract_section(plan_body, ("verification & ac proof", "ac proof", "verification"))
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
                missing: list[str] = []
                weak: list[str] = []
                for req_id in required_ids:
                    id_rx = re.compile(rf"(?<![A-Za-z0-9_-]){re.escape(req_id)}(?![A-Za-z0-9_-])")
                    matching = [ln for ln in proof_lines if id_rx.search(ln)]
                    if not matching:
                        missing.append(req_id)
                        continue
                    has_concrete = False
                    for ln in matching:
                        stripped = ln.lstrip()
                        if stripped.startswith(("- [ ]", "* [ ]")):
                            continue
                        if _PLACEHOLDER_RE.search(ln):
                            continue
                        remainder = id_rx.sub("", ln).strip(" |:-#*`\t")
                        if len(remainder) >= 8:
                            has_concrete = True
                            break
                    if not has_concrete:
                        weak.append(req_id)
                if missing:
                    _record(ac_mode, f"`{rel_plan}` AC proof missing verbatim ID(s): {', '.join(missing[:8])}.")
                if weak:
                    _record(
                        ac_mode,
                        f"`{rel_plan}` AC proof has placeholder/unchecked/empty evidence for: {', '.join(weak[:8])}.",
                    )

    return {
        "failures": failures,
        "advisories": advisories,
        "skip_code_checks": skip_code_checks,
    }


def _build_compaction_capsule(repo_root: Path, scoped_paths: list[str]) -> str:
    plans = _discover_active_plans(repo_root, scoped_paths)
    if not plans:
        init_dir = _resolve_active_initiative_dir(repo_root)
        if init_dir is not None:
            for pf in sorted(init_dir.rglob("*-plan.md")):
                fm, _ = read_frontmatter_and_body(pf, repo_root)
                if str(fm.get("status", "")).strip() == "in-progress":
                    leaf = _find_fleshed_leaf(pf.parent, pf, str(fm.get("ticket", "")), repo_root)
                    plans.append((pf, leaf))
                    break
    if not plans:
        return ""
    plan_path, leaf_path = plans[0]
    fm, body = read_frontmatter_and_body(plan_path, repo_root)
    rel = plan_path.relative_to(repo_root).as_posix() if repo_root in plan_path.parents else plan_path.name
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
    return "\n".join(lines)


def on_session_start(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if settings.get("context_survival") != "active":
        return {}
    if getattr(event, "source", "") not in ("compact", "resume"):
        return {}
    repo_root = Path(ctx["repo_root"])
    capsule = _build_compaction_capsule(repo_root, [])
    return {"context": [capsule], "check_id": "method-context-survival"} if capsule else {}


def on_pre_compact(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if settings.get("context_survival") != "active":
        return {}
    repo_root = Path(ctx["repo_root"])
    edits = list(ctx.get("session_edits") or [])
    capsule = _build_compaction_capsule(repo_root, edits)
    return {"context": [capsule], "check_id": "method-pre-compact"} if capsule else {}


def on_stop(event: Any, ctx: dict[str, Any]) -> dict[str, Any]:
    config = ctx.get("config") or {}
    settings = _method_settings(config)
    if (
        settings.get("ticket_status") == "off"
        and settings.get("plan_invariants") == "off"
        and settings.get("ac_proof") == "off"
    ):
        return {}

    repo_root = Path(ctx["repo_root"])
    scoped_paths = list(ctx.get("scoped_paths") or [])
    plan_only = bool(ctx.get("plan_only", False))

    active = _discover_active_plans(repo_root, scoped_paths)
    if not active:
        return {}

    failures: list[str] = []
    advisories: list[str] = []
    skip_code_checks = False
    for plan_path, leaf_path in active:
        res = check_plan_and_ticket(plan_path, leaf_path, repo_root, settings, plan_only=plan_only)
        failures.extend(res["failures"])
        advisories.extend(res["advisories"])
        if res["skip_code_checks"]:
            skip_code_checks = True

    return {
        "failures": failures,
        "advisories": advisories,
        "skip_code_checks": skip_code_checks,
        "check_id": "method-ticket-gate",
    }
