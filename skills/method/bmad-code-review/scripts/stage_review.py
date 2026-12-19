#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""stage_review: deterministic staging, cleanroom worktrees, diff numbering, and rule pinning for bmad-code-review.

Subcommands:
  stage    Resolve VCS state, optionally create a hooks-disabled detached cleanroom git worktree,
           write a head-line-numbered diff (pr/change) or ranked audit manifest (audit), pin modified
           or deleted rule files and 1-hop linked standards from base revision, collect claims, and
           extract deterministic ticket hints. Emits JSON on stdout.
  cleanup  Safely remove a staging temp directory (and detached cleanroom git worktree unless
           --keep-worktree is set).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

EMPTY_TREE_SHA = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
STAGING_PREFIX = "bmad-code-review-"
NUMBERED_HEADER = "# Head-line-numbered diff: left column is line number in {review_root}; '-' lines were removed."

RULE_FILENAMES = (
    "AGENTS.md",
    "CLAUDE.md",
    "REVIEW.md",
    "CODE_REVIEW_GUIDELINES.md",
    "CODING_STANDARDS.md",
    "CONTRIBUTING.md",
    "TESTING.md",
    "ARCHITECTURE.md",
    "DESIGN.md",
    "SECURITY.md",
    "GLOSSARY.md",
    ".github/copilot-instructions.md",
    ".coderabbit.yaml",
    ".coderabbit.yml",
    "greptile.json",
)
RULE_DIRS = (
    "docs/adr",
    "docs/decisions",
    ".github/agents",
    ".github/instructions",
    ".cursor/rules",
)
RULE_DIR_SUFFIXES = {".md", ".mdc", ".yaml", ".yml"}
POINTER_SOURCES = {"AGENTS.md", "CLAUDE.md", "REVIEW.md"}
TIER3_BASENAMES = {"readme.md", "changelog.md", "codeowners", "llms.txt"}

SKIP_DIR_PARTS = {
    ".git",
    "node_modules",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    "coverage",
}
SKIP_PREFIXES = ("_bmad/rendered/",)
LOCKFILE_BASENAMES = {
    "package-lock.json",
    "pnpm-lock.yaml",
    "yarn.lock",
    "uv.lock",
    "cargo.lock",
    "poetry.lock",
    "gemfile.lock",
    "composer.lock",
}

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")
ALREADY_NUMBERED_LINE_RE = re.compile(r"^\s*\d+\s+[ +]")
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]*)?\)")
BACKTICK_PATH_RE = re.compile(r"`([A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*\.(?:md|mdc|yaml|yml|json|toml|txt|rst))`")
EXPLICIT_TICKET_RE = re.compile(
    r"\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?|implement[sd]?|ticket|story|ref)"
    r"(?:\s*[:=]\s*|\s+)"
    r"([A-Z][A-Z0-9]+-\d+|#\d+|story-[a-z0-9-]+|\d+\.\d+)",
    re.IGNORECASE,
)
BRANCH_STORY_RE = re.compile(r"(?<![A-Za-z0-9])(story-[a-z0-9-]+)(?![A-Za-z0-9])", re.IGNORECASE)
BRANCH_KEY_RE = re.compile(r"(?<![A-Za-z0-9])([A-Za-z][A-Za-z0-9]{1,9}-\d+)(?![A-Za-z0-9])")
NON_TICKET_PREFIXES = {"utf", "sha", "http", "https", "node", "py", "es", "rfc", "iso", "cve"}


_STRIPPED_GIT_ENV = (
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_PREFIX",
    "GIT_SUPER_PREFIX",
)


def _run_git(cwd: Path, args: list[str], *, check: bool = False) -> subprocess.CompletedProcess[str]:
    env = {k: v for k, v in os.environ.items() if k not in _STRIPPED_GIT_ENV}
    try:
        proc = subprocess.run(
            ["git", "-C", str(cwd), *args],
            env=env,
            text=True,
            encoding="utf-8",
            errors="replace",
            capture_output=True,
            check=False,
        )
    except FileNotFoundError:
        return subprocess.CompletedProcess(["git", *args], 127, "", "git executable not found")
    if check and proc.returncode != 0:
        msg = proc.stderr.strip() or proc.stdout.strip() or f"git {' '.join(args)} failed"
        raise RuntimeError(msg)
    return proc


def _is_git_repo(root: Path) -> bool:
    proc = _run_git(root, ["rev-parse", "--is-inside-work-tree"])
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def _is_skipped_rel(rel: str) -> bool:
    norm = rel.replace("\\", "/").lstrip("./")
    if any(norm.startswith(prefix) for prefix in SKIP_PREFIXES):
        return True
    parts = norm.split("/")
    if any(part in SKIP_DIR_PARTS for part in parts):
        return True
    base = parts[-1].lower()
    return base in LOCKFILE_BASENAMES


def _is_binary_file(path: Path) -> bool:
    try:
        with path.open("rb") as fh:
            chunk = fh.read(8192)
    except OSError:
        return True
    return b"\x00" in chunk


def _is_tier3_basename(name: str) -> bool:
    low = name.lower()
    return low in TIER3_BASENAMES or low.startswith("license")


def _looks_like_rule_path(rel: str) -> bool:
    norm = rel.replace("\\", "/")
    parts = norm.split("/")
    name = parts[-1]
    if name in RULE_FILENAMES:
        return True
    for suffix in RULE_FILENAMES:
        if "/" in suffix and (norm == suffix or norm.endswith("/" + suffix)):
            return True
    for rule_dir in RULE_DIRS:
        if norm.startswith(rule_dir + "/") or f"/{rule_dir}/" in norm:
            return Path(name).suffix.lower() in RULE_DIR_SUFFIXES
    return False


def _strip_diff_path(raw: str) -> str:
    text = raw.strip()
    if text.startswith('"') and text.endswith('"') and len(text) >= 2:
        text = text[1:-1]
    if text.startswith(("a/", "b/")):
        return text[2:]
    return text


def _parse_diff_files_and_stats(diff_text: str) -> tuple[list[str], dict[str, dict[str, int]]]:
    files: list[str] = []
    seen: set[str] = set()
    stats: dict[str, dict[str, int]] = {}
    current_minus: str | None = None
    current_file: str | None = None
    in_hunk = False

    def register(path: str) -> None:
        nonlocal current_file
        norm = path.replace("\\", "/")
        if not norm or norm == "/dev/null" or _is_skipped_rel(norm):
            current_file = None
            return
        current_file = norm
        if norm not in seen:
            seen.add(norm)
            files.append(norm)
        stats.setdefault(norm, {"added": 0, "removed": 0})

    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            current_minus = None
            current_file = None
            in_hunk = False
            continue
        if not in_hunk and line.startswith("--- "):
            current_minus = _strip_diff_path(line[4:])
            continue
        if not in_hunk and line.startswith("+++ "):
            plus_path = _strip_diff_path(line[4:])
            if plus_path == "/dev/null" and current_minus:
                register(current_minus)
            else:
                register(plus_path)
            continue
        if line.startswith("@@ "):
            in_hunk = True
            continue
        if in_hunk and current_file:
            if line.startswith("diff --git "):
                in_hunk = False
                continue
            if line.startswith("+") and not line.startswith("+++ "):
                stats[current_file]["added"] += 1
            elif line.startswith("-") and not line.startswith("--- "):
                stats[current_file]["removed"] += 1
    return files, stats


def _is_already_numbered(diff_text: str) -> bool:
    if diff_text.lstrip().startswith("# Head-line-numbered diff"):
        return True
    in_hunk = False
    for line in diff_text.splitlines():
        if line.startswith("@@ "):
            in_hunk = True
            continue
        if line.startswith("diff --git "):
            in_hunk = False
            continue
        if in_hunk and line and not line.startswith("\\"):
            return bool(ALREADY_NUMBERED_LINE_RE.match(line))
    return False


def _number_diff(diff_text: str, review_root: Path) -> str:
    if not diff_text.strip():
        return ""
    if _is_already_numbered(diff_text):
        return diff_text if diff_text.endswith("\n") else diff_text + "\n"
    out: list[str] = [NUMBERED_HEADER.format(review_root=review_root.as_posix())]
    in_hunk = False
    head_line = 0
    for line in diff_text.splitlines():
        if line.startswith(
            (
                "diff --git ",
                "index ",
                "--- ",
                "+++ ",
                "new file mode ",
                "deleted file mode ",
                "rename ",
                "similarity ",
                "dissimilarity ",
                "old mode ",
                "new mode ",
            )
        ):
            in_hunk = False
            out.append(line)
            continue
        hunk_match = HUNK_RE.match(line)
        if hunk_match:
            in_hunk = True
            head_line = int(hunk_match.group(1))
            out.append(line)
            continue
        if not in_hunk:
            out.append(line)
            continue
        if line.startswith("\\"):
            out.append(line)
        elif line.startswith("+"):
            out.append(f"{head_line:>5} +{line[1:]}")
            head_line += 1
        elif line.startswith("-"):
            out.append(f"{'':>5} -{line[1:]}")
        elif line.startswith(" "):
            out.append(f"{head_line:>5}  {line[1:]}")
            head_line += 1
        else:
            out.append(line)
    return "\n".join(out) + "\n"


def _synthesize_untracked_diff(project_root: Path, paths: list[str]) -> str:
    args = ["ls-files", "--others", "--exclude-standard"]
    if paths:
        args.extend(["--", *paths])
    proc = _run_git(project_root, args)
    if proc.returncode != 0:
        return ""
    chunks: list[str] = []
    for raw in proc.stdout.splitlines():
        rel = raw.strip().replace("\\", "/")
        if not rel or _is_skipped_rel(rel):
            continue
        full = project_root / rel
        if not full.is_file() or _is_binary_file(full):
            continue
        try:
            text = full.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        lines = text.splitlines()
        chunks.append(f"diff --git a/{rel} b/{rel}")
        chunks.append("new file mode 100644")
        chunks.append("--- /dev/null")
        chunks.append(f"+++ b/{rel}")
        if lines:
            chunks.append(f"@@ -0,0 +1,{len(lines)} @@")
            chunks.extend(f"+{ln}" for ln in lines)
    return ("\n".join(chunks) + "\n") if chunks else ""


def _cluster_key(rel: str) -> str:
    parts = rel.replace("\\", "/").split("/")
    if len(parts) <= 1:
        return "root"
    if len(parts) == 2:
        return parts[0]
    return f"{parts[0]}/{parts[1]}"


def _build_clusters(
    items: list[str],
    metric_fn: Any,
    *,
    churn_map: dict[str, int] | None = None,
) -> list[dict[str, Any]]:
    grouped: dict[str, list[str]] = {}
    for rel in sorted(dict.fromkeys(items)):
        grouped.setdefault(_cluster_key(rel), []).append(rel)

    clusters: list[dict[str, Any]] = []
    for cid, files in sorted(grouped.items()):
        weight = sum(metric_fn(f) for f in files)
        churn = sum((churn_map or {}).get(f, 0) for f in files)
        entry: dict[str, Any] = {
            "id": cid,
            "files": files,
            "lines": weight,
        }
        if churn_map is not None:
            entry["churn"] = churn
            entry["score"] = (churn + 1) * max(weight, 1)
        clusters.append(entry)
    if churn_map is not None:
        clusters.sort(key=lambda c: (-c["score"], c["id"]))
    return clusters


def _discover_audit_files(review_root: Path, scope_paths: list[str]) -> tuple[list[str], dict[str, int]]:
    roots: list[Path] = []
    if scope_paths:
        for raw in scope_paths:
            candidate = Path(raw)
            resolved = candidate.resolve() if candidate.is_absolute() else (review_root / candidate).resolve()
            if not resolved.exists():
                raise RuntimeError(f"audit path not found: {raw}")
            if not resolved.is_relative_to(review_root.resolve()):
                raise RuntimeError(f"audit path escapes review root: {raw}")
            roots.append(resolved)
    else:
        roots.append(review_root.resolve())

    discovered: set[str] = set()
    loc_map: dict[str, int] = {}
    root_resolved = review_root.resolve()
    for target in roots:
        if target.is_file():
            candidates = [target]
        else:
            candidates = []
            for dirpath, dirnames, filenames in os.walk(target):
                dirnames[:] = sorted(d for d in dirnames if d not in SKIP_DIR_PARTS)
                for fname in filenames:
                    candidates.append(Path(dirpath) / fname)
        for path in candidates:
            rel = path.relative_to(root_resolved).as_posix()
            if _is_skipped_rel(rel) or _is_binary_file(path):
                continue
            if rel in discovered:
                continue
            try:
                loc = len(path.read_text(encoding="utf-8", errors="replace").splitlines())
            except OSError:
                continue
            discovered.add(rel)
            loc_map[rel] = loc
    return sorted(discovered), loc_map


def _git_churn_90d(review_root: Path) -> dict[str, int]:
    proc = _run_git(review_root, ["log", "--since=90 days ago", "--name-only", "--pretty=format:"])
    if proc.returncode != 0:
        return {}
    counts: Counter[str] = Counter()
    for line in proc.stdout.splitlines():
        rel = line.strip().replace("\\", "/")
        if rel:
            counts[rel] += 1
    return dict(counts)


def _write_manifest(
    staging_dir: Path,
    mode: str,
    scale_tier: str,
    clusters: list[dict[str, Any]],
    *,
    stats: dict[str, int],
    file_stats: dict[str, dict[str, int]] | None = None,
    loc_map: dict[str, int] | None = None,
    churn_map: dict[str, int] | None = None,
) -> Path:
    manifest_json = staging_dir / "manifest.json"
    manifest_md = staging_dir / "manifest.md"
    payload = {
        "mode": mode,
        "scale_tier": scale_tier,
        "stats": stats,
        "clusters": clusters,
    }
    manifest_json.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")

    lines = [
        f"# Review Manifest ({mode}, {scale_tier})",
        "",
        f"Files: {stats['files_count']} | Added: {stats['added']} | Removed: {stats['removed']} | Total LOC: {stats['total_loc']}",
        "",
    ]
    for idx, cluster in enumerate(clusters, 1):
        heading = f"## Wave {idx}: `{cluster['id']}`" if mode == "audit" else f"## Cluster: `{cluster['id']}`"
        if mode == "audit":
            heading += f" (score {cluster['score']}, {cluster['lines']} LOC, {cluster['churn']} touches/90d)"
        else:
            heading += f" ({cluster['lines']} changed lines)"
        lines.append(heading)
        lines.append("")
        for rel in cluster["files"]:
            if mode == "audit":
                loc = (loc_map or {}).get(rel, 0)
                ch = (churn_map or {}).get(rel, 0)
                lines.append(f"- [ ] `{rel}` ({loc} LOC, {ch} touches)")
            else:
                fs = (file_stats or {}).get(rel, {"added": 0, "removed": 0})
                lines.append(f"- [ ] `{rel}` (+{fs['added']}/-{fs['removed']})")
        lines.append("")
    manifest_md.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return manifest_md


def _pin_rule_file(
    rel: str,
    *,
    project_root: Path,
    review_root: Path,
    staging_dir: Path,
    vcs: str,
    merge_base: str,
    changed_set: set[str],
    via_pointer_from: str | None = None,
) -> tuple[dict[str, Any] | None, str | None]:
    """Return (trusted_entry, untrusted_new_rel)."""
    norm = rel.replace("\\", "/")
    modified = norm in changed_set
    live_path = review_root / norm

    if modified and vcs == "git" and merge_base:
        proc = _run_git(project_root, ["show", f"{merge_base}:{norm}"])
        if proc.returncode == 0:
            dest = staging_dir / "baseline-rules" / norm
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(proc.stdout, encoding="utf-8", newline="\n")
            entry: dict[str, Any] = {
                "path": norm,
                "read_path": dest.as_posix(),
                "modified_in_diff": True,
                "pinned_from_base": True,
            }
            if via_pointer_from:
                entry["via_pointer_from"] = via_pointer_from
            return entry, None
        return None, norm

    if modified and vcs == "none":
        base_name = Path(norm).name
        for candidate in (project_root / "baseline" / base_name, project_root / "baseline" / norm):
            if candidate.is_file():
                entry = {
                    "path": norm,
                    "read_path": candidate.resolve().as_posix(),
                    "modified_in_diff": True,
                    "pinned_from_base": True,
                }
                if via_pointer_from:
                    entry["via_pointer_from"] = via_pointer_from
                return entry, None

    if not live_path.is_file() or _is_binary_file(live_path):
        return None, None
    entry = {
        "path": norm,
        "read_path": live_path.resolve().as_posix(),
        "modified_in_diff": modified,
        "pinned_from_base": False,
    }
    if via_pointer_from:
        entry["via_pointer_from"] = via_pointer_from
    return entry, None


def _extract_pointer_targets(source_rel: str, source_text: str, review_root: Path, changed_set: set[str]) -> list[str]:
    root_resolved = review_root.resolve()
    source_dir = (review_root / source_rel).parent
    raw_targets: list[str] = []
    for match in MD_LINK_RE.finditer(source_text):
        raw_targets.append(match.group(1))
    for match in BACKTICK_PATH_RE.finditer(source_text):
        raw_targets.append(match.group(1))

    resolved_rels: list[str] = []
    seen: set[str] = set()
    for raw in raw_targets:
        target = raw.strip()
        if not target or "://" in target or target.startswith(("mailto:", "/", "#")):
            continue
        if _is_tier3_basename(Path(target).name):
            continue
        candidates = [source_dir / target, review_root / target]
        chosen_rel: str | None = None
        for cand in candidates:
            try:
                resolved = cand.resolve()
            except OSError:
                continue
            if not resolved.is_relative_to(root_resolved):
                continue
            rel = resolved.relative_to(root_resolved).as_posix()
            if resolved.is_file() and not _is_binary_file(resolved):
                chosen_rel = rel
                break
            if rel in changed_set:
                chosen_rel = rel
                break
        if chosen_rel and chosen_rel != source_rel and chosen_rel not in seen and not _is_skipped_rel(chosen_rel):
            seen.add(chosen_rel)
            resolved_rels.append(chosen_rel)
    return resolved_rels


def _discover_rules_and_pointers(
    *,
    project_root: Path,
    review_root: Path,
    staging_dir: Path,
    vcs: str,
    merge_base: str,
    scope_files: list[str],
    changed_files: list[str],
) -> tuple[list[dict[str, Any]], list[str]]:
    changed_set = set(changed_files)
    candidate_rels: set[str] = set()
    touched_dirs: set[Path] = {Path(".")}
    for rel in scope_files:
        parent = Path(rel).parent
        cur = parent
        while True:
            touched_dirs.add(cur)
            if cur == Path(".") or cur == cur.parent:
                break
            cur = cur.parent

    for rel_dir in sorted(touched_dirs, key=lambda p: p.as_posix()):
        base_dir = review_root if rel_dir == Path(".") else review_root / rel_dir
        for fname in RULE_FILENAMES:
            fpath = base_dir / fname
            if fpath.is_file():
                candidate_rels.add((rel_dir / fname).as_posix().lstrip("./"))
        for rdir in RULE_DIRS:
            dpath = base_dir / rdir
            if dpath.is_dir():
                for child in sorted(dpath.iterdir()):
                    if child.is_file() and child.suffix.lower() in RULE_DIR_SUFFIXES:
                        candidate_rels.add((rel_dir / rdir / child.name).as_posix().lstrip("./"))

    # Catch deleted rule files that exist only in diff headers.
    for rel in changed_files:
        if _looks_like_rule_path(rel):
            candidate_rels.add(rel)

    rule_files: list[dict[str, Any]] = []
    untrusted_new: list[str] = []
    seen_rules: set[str] = set()
    seen_untrusted: set[str] = set()

    for rel in sorted(candidate_rels):
        entry, untrusted = _pin_rule_file(
            rel,
            project_root=project_root,
            review_root=review_root,
            staging_dir=staging_dir,
            vcs=vcs,
            merge_base=merge_base,
            changed_set=changed_set,
        )
        if untrusted and untrusted not in seen_untrusted:
            seen_untrusted.add(untrusted)
            untrusted_new.append(untrusted)
        elif entry and entry["path"] not in seen_rules:
            seen_rules.add(entry["path"])
            rule_files.append(entry)

    # Follow 1-hop links and backticked file pointers from trusted AGENTS.md / CLAUDE.md / REVIEW.md.
    pointer_sources = [e for e in list(rule_files) if Path(e["path"]).name in POINTER_SOURCES]
    for src in pointer_sources:
        try:
            text = Path(src["read_path"]).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for linked_rel in _extract_pointer_targets(src["path"], text, review_root, changed_set):
            if linked_rel in seen_rules or linked_rel in seen_untrusted:
                continue
            entry, untrusted = _pin_rule_file(
                linked_rel,
                project_root=project_root,
                review_root=review_root,
                staging_dir=staging_dir,
                vcs=vcs,
                merge_base=merge_base,
                changed_set=changed_set,
                via_pointer_from=src["path"],
            )
            if untrusted:
                seen_untrusted.add(untrusted)
                untrusted_new.append(untrusted)
            elif entry:
                seen_rules.add(entry["path"])
                rule_files.append(entry)

    return rule_files, untrusted_new


def _extract_ticket_hints(text: str, branch_name: str) -> dict[str, list[str]]:
    explicit: list[str] = []
    seen_exp: set[str] = set()
    for match in EXPLICIT_TICKET_RE.finditer(text):
        val = match.group(1)
        norm = val.lower() if val.lower().startswith("story-") else val.upper()
        if norm not in seen_exp:
            seen_exp.add(norm)
            explicit.append(norm)

    branch_tokens: list[str] = []
    seen_br: set[str] = set()
    story_spans: list[tuple[int, int]] = []
    for match in BRANCH_STORY_RE.finditer(branch_name):
        token = match.group(1).lower()
        story_spans.append(match.span(1))
        if token not in seen_br:
            seen_br.add(token)
            branch_tokens.append(token)
    for match in BRANCH_KEY_RE.finditer(branch_name):
        s, e = match.span(1)
        if any(s >= ss and e <= se for ss, se in story_spans):
            continue
        token = match.group(1)
        prefix = token.split("-", 1)[0].lower()
        if prefix in NON_TICKET_PREFIXES:
            continue
        norm = token.upper()
        if norm not in seen_br:
            seen_br.add(norm)
            branch_tokens.append(norm)
    return {"explicit_refs": explicit, "branch_tokens": branch_tokens}


def _parse_prior_review(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    open_patches: list[str] = []
    open_decisions: list[str] = []
    settled_defers: list[str] = []
    settled_applied: list[str] = []
    prior_rejected: list[str] = []
    current_rejected: list[str] = []

    in_code_review = False
    in_rejected = False
    for raw in text.splitlines():
        stripped = raw.strip()
        if re.match(r"^##\s+Code Review\s*$", stripped):
            in_code_review = True
            in_rejected = False
            continue
        if in_code_review and re.match(r"^##\s+", stripped):
            break
        if not in_code_review:
            continue
        if re.match(r"^###\s+", stripped):
            if current_rejected:
                prior_rejected = current_rejected
                current_rejected = []
            in_rejected = False
            continue
        if re.match(r"^(?:####\s+|\*\*)?Rejected(?:\s+appendix)?:?(?:\*\*)?:?\s*$", stripped, re.IGNORECASE):
            in_rejected = True
            current_rejected = []
            continue
        if re.match(r"^- \[ \] \[Review\]\[Patch\]", stripped):
            in_rejected = False
            open_patches.append(stripped)
        elif re.match(r"^- \[ \] \[Review\]\[Decision\]", stripped):
            in_rejected = False
            open_decisions.append(stripped)
        elif re.match(r"^- \[[xX]\] \[Review\]\[Defer\]", stripped):
            in_rejected = False
            settled_defers.append(stripped)
        elif re.match(r"^- \[[xX]\] \[Review\]\[Patch\]", stripped):
            in_rejected = False
            settled_applied.append(stripped)
        elif in_rejected:
            if stripped.startswith(("- ", "* ")):
                current_rejected.append(stripped)
            elif not stripped:
                continue
            elif stripped.startswith("#"):
                in_rejected = False
    if current_rejected:
        prior_rejected = current_rejected

    return {
        "open_patches": open_patches,
        "open_decisions": open_decisions,
        "settled_defers": settled_defers,
        "settled_applied": settled_applied,
        "prior_rejected": prior_rejected,
        "counts": {
            "open_patches": len(open_patches),
            "open_decisions": len(open_decisions),
            "settled_defers": len(settled_defers),
            "settled_applied": len(settled_applied),
            "prior_rejected": len(prior_rejected),
        },
    }


def _write_prior_review(staging_dir: Path, source_path: Path, data: dict[str, Any]) -> str:
    if not any(data["counts"].values()):
        return ""
    lines = [
        f"# Prior Code Review ({source_path.name})",
        "",
    ]
    sections = (
        ("Open Patches (verify fixed)", "open_patches"),
        ("Open Decisions", "open_decisions"),
        ("Settled Defers (do not re-raise on untouched lines)", "settled_defers"),
        ("Settled Applied Patches", "settled_applied"),
        ("Prior Rejected (latest appendix; do not re-raise on untouched lines)", "prior_rejected"),
    )
    for title, key in sections:
        items = data[key]
        if not items:
            continue
        lines.append(f"## {title}")
        lines.append("")
        lines.extend(items)
        lines.append("")
    out = staging_dir / "prior-review.md"
    out.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return out.as_posix()


def cmd_stage(args: argparse.Namespace) -> int:
    project_root = Path(args.project_root).expanduser().resolve()
    if not project_root.is_dir():
        print(f"error: project root is not a directory: {project_root}", file=sys.stderr)
        return 2

    diff_in_path: Path | None = None
    if args.diff_in:
        diff_in_path = Path(args.diff_in).expanduser().resolve()
        if not diff_in_path.is_file():
            print(f"error: diff input file not found: {diff_in_path}", file=sys.stderr)
            return 2

    prior_review_in: Path | None = None
    if args.prior_review_file:
        prior_review_in = Path(args.prior_review_file).expanduser().resolve()
        if not prior_review_in.is_file():
            print(f"error: prior review file not found: {prior_review_in}", file=sys.stderr)
            return 2

    staging_dir = Path(tempfile.mkdtemp(prefix=STAGING_PREFIX)).resolve()
    vcs = "git" if _is_git_repo(project_root) else "none"
    review_root = project_root
    cleanroom = False
    cleanroom_warning = ""
    base_revision = "NO_VCS"
    head_revision = ""
    merge_base = ""
    diff_file = ""
    diff_empty = True
    changed_files: list[str] = []
    file_stats: dict[str, dict[str, int]] = {}
    commit_messages = ""

    try:
        if vcs == "none" and args.mode in ("pr", "change") and diff_in_path is None:
            raise RuntimeError("non-git workspace requires --diff-in for pr/change mode")

        if vcs == "git":
            wt_head_proc = _run_git(project_root, ["rev-parse", "HEAD"])
            worktree_head = wt_head_proc.stdout.strip() if wt_head_proc.returncode == 0 else ""
            dirty_proc = _run_git(project_root, ["status", "--porcelain", "--untracked-files=no"])
            is_dirty = bool(dirty_proc.stdout.strip()) if dirty_proc.returncode == 0 else False

            if args.head:
                head_sha = _run_git(
                    project_root, ["rev-parse", "--verify", f"{args.head}^{{commit}}"], check=True
                ).stdout.strip()
                head_revision = head_sha
            else:
                head_revision = worktree_head

            if args.mode in ("pr", "change") and diff_in_path is None and args.head:
                if head_sha != worktree_head or is_dirty:
                    tree_dir = staging_dir / "tree"
                    wt_add = _run_git(
                        project_root,
                        ["-c", "core.hooksPath=/dev/null", "worktree", "add", "--detach", str(tree_dir), head_sha],
                    )
                    if wt_add.returncode == 0:
                        review_root = tree_dir
                        cleanroom = True
                    else:
                        cleanroom_warning = wt_add.stderr.strip() or "git worktree add failed"

            if args.base:
                base_sha = _run_git(
                    project_root, ["rev-parse", "--verify", f"{args.base}^{{commit}}"], check=True
                ).stdout.strip()
                target_for_mb = head_revision or worktree_head
                if target_for_mb:
                    mb_proc = _run_git(project_root, ["merge-base", base_sha, target_for_mb])
                    merge_base = mb_proc.stdout.strip() if mb_proc.returncode == 0 else base_sha
                else:
                    merge_base = base_sha
                base_revision = merge_base
            elif args.head and not args.staged:
                parent_proc = _run_git(project_root, ["rev-parse", "--verify", f"{head_revision}~1^{{commit}}"])
                merge_base = parent_proc.stdout.strip() if parent_proc.returncode == 0 else EMPTY_TREE_SHA
                base_revision = merge_base
            elif worktree_head:
                base_revision = worktree_head

        if args.mode in ("pr", "change"):
            raw_diff = ""
            if diff_in_path is not None:
                raw_diff = diff_in_path.read_text(encoding="utf-8", errors="replace")
            elif args.staged:
                d_args = ["diff", "--no-ext-diff", "--find-renames", "--cached"]
                if args.paths:
                    d_args.extend(["--", *args.paths])
                raw_diff = _run_git(project_root, d_args, check=True).stdout
            elif args.head:
                d_args = ["diff", "--no-ext-diff", "--find-renames", merge_base, head_revision]
                if args.paths:
                    d_args.extend(["--", *args.paths])
                raw_diff = _run_git(project_root, d_args, check=True).stdout
            elif args.base:
                d_args = ["diff", "--no-ext-diff", "--find-renames", merge_base]
                if args.paths:
                    d_args.extend(["--", *args.paths])
                raw_diff = _run_git(project_root, d_args, check=True).stdout
                if args.untracked:
                    raw_diff += _synthesize_untracked_diff(project_root, args.paths or [])
            else:
                d_args = ["diff", "--no-ext-diff", "--find-renames", "HEAD"]
                if args.paths:
                    d_args.extend(["--", *args.paths])
                raw_diff = _run_git(project_root, d_args, check=True).stdout
                if args.untracked:
                    raw_diff += _synthesize_untracked_diff(project_root, args.paths or [])

            changed_files, file_stats = _parse_diff_files_and_stats(raw_diff)
            numbered = _number_diff(raw_diff, review_root)
            diff_empty = not bool(raw_diff.strip())
            diff_path = staging_dir / "diff.patch"
            diff_path.write_text(numbered, encoding="utf-8", newline="\n")
            diff_file = diff_path.as_posix()

            added = sum(s["added"] for s in file_stats.values())
            removed = sum(s["removed"] for s in file_stats.values())
            clusters = _build_clusters(
                changed_files,
                lambda f: file_stats.get(f, {}).get("added", 0) + file_stats.get(f, {}).get("removed", 0),
            )
            scale_tier = "focused" if len(changed_files) <= 6 and (added + removed) <= 400 else "sharded"
            stats = {
                "files_count": len(changed_files),
                "added": added,
                "removed": removed,
                "total_loc": added + removed,
            }
            manifest_path = _write_manifest(
                staging_dir, args.mode, scale_tier, clusters, stats=stats, file_stats=file_stats
            )
            scope_files = changed_files

            if vcs == "git" and merge_base and not args.staged and diff_in_path is None:
                log_end = head_revision or "HEAD"
                if merge_base != EMPTY_TREE_SHA:
                    log_proc = _run_git(
                        project_root,
                        ["log", "--no-merges", "--format=commit %H%n%s%n%b", f"{merge_base}..{log_end}"],
                    )
                    if log_proc.returncode == 0:
                        commit_messages = log_proc.stdout.strip()
        else:
            audit_files, loc_map = _discover_audit_files(review_root, args.paths or [])
            churn_map = _git_churn_90d(review_root) if vcs == "git" else {}
            clusters = _build_clusters(audit_files, lambda f: loc_map.get(f, 0), churn_map=churn_map)
            total_loc = sum(loc_map.values())
            scale_tier = "slice" if len(audit_files) <= 40 and total_loc <= 8000 else "campaign"
            stats = {
                "files_count": len(audit_files),
                "added": 0,
                "removed": 0,
                "total_loc": total_loc,
            }
            manifest_path = _write_manifest(
                staging_dir,
                args.mode,
                scale_tier,
                clusters,
                stats=stats,
                loc_map=loc_map,
                churn_map=churn_map,
            )
            scope_files = audit_files
            base_revision = "NO_VCS"

        rule_files, untrusted_new_rule_files = _discover_rules_and_pointers(
            project_root=project_root,
            review_root=review_root,
            staging_dir=staging_dir,
            vcs=vcs,
            merge_base=merge_base,
            scope_files=scope_files,
            changed_files=changed_files,
        )

        extra_parts: list[str] = []
        pr_body_text = ""
        if args.pr_body_file:
            pr_body_text = Path(args.pr_body_file).expanduser().read_text(encoding="utf-8", errors="replace").strip()
            if pr_body_text:
                extra_parts.append(pr_body_text)
        if args.claims_extra_file:
            claims_extra = (
                Path(args.claims_extra_file).expanduser().read_text(encoding="utf-8", errors="replace").strip()
            )
            if claims_extra:
                extra_parts.append(claims_extra)
        if commit_messages:
            extra_parts.insert(0, commit_messages)

        claims_text = "\n\n".join(part for part in extra_parts if part)
        claims_file = ""
        if claims_text:
            claims_path = staging_dir / "claims.txt"
            claims_path.write_text(claims_text + "\n", encoding="utf-8", newline="\n")
            claims_file = claims_path.as_posix()

        ticket_hints = _extract_ticket_hints(
            "\n".join(part for part in (pr_body_text, commit_messages) if part),
            args.branch_name or "",
        )

        prior_review = (
            _parse_prior_review(prior_review_in)
            if prior_review_in is not None
            else {
                "open_patches": [],
                "open_decisions": [],
                "settled_defers": [],
                "settled_applied": [],
                "prior_rejected": [],
                "counts": {
                    "open_patches": 0,
                    "open_decisions": 0,
                    "settled_defers": 0,
                    "settled_applied": 0,
                    "prior_rejected": 0,
                },
            }
        )
        prior_review_file = (
            _write_prior_review(staging_dir, prior_review_in, prior_review) if prior_review_in is not None else ""
        )

        result: dict[str, Any] = {
            "staging_dir": staging_dir.as_posix(),
            "project_root": project_root.as_posix(),
            "review_root": review_root.as_posix(),
            "vcs": vcs,
            "cleanroom": cleanroom,
            "mode": args.mode,
            "base_revision": base_revision,
            "head_revision": head_revision,
            "diff_file": diff_file,
            "diff_empty": diff_empty,
            "manifest_file": manifest_path.as_posix(),
            "claims_file": claims_file,
            "prior_review_file": prior_review_file,
            "prior_review": prior_review,
            "scale_tier": scale_tier,
            "stats": stats,
            "clusters": clusters,
            "rule_files": rule_files,
            "untrusted_new_rule_files": untrusted_new_rule_files,
            "ticket_hints": ticket_hints,
        }
        if cleanroom_warning:
            result["cleanroom_warning"] = cleanroom_warning
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        if cleanroom and (staging_dir / "tree").exists():
            _run_git(project_root, ["worktree", "remove", "--force", str(staging_dir / "tree")])
            _run_git(project_root, ["worktree", "prune"])
        shutil.rmtree(staging_dir, ignore_errors=True)
        print(f"error: {exc}", file=sys.stderr)
        return 1


def cmd_cleanup(args: argparse.Namespace) -> int:
    staging_dir = Path(args.staging_dir).expanduser().resolve()
    temp_root = Path(tempfile.gettempdir()).resolve()
    if not staging_dir.name.startswith(STAGING_PREFIX) or not staging_dir.is_relative_to(temp_root):
        print(
            f"error: refusing to clean directory outside temp staging root ({STAGING_PREFIX}*): {staging_dir}",
            file=sys.stderr,
        )
        return 2

    tree_dir = staging_dir / "tree"
    if args.keep_worktree:
        print(json.dumps({"cleaned": False, "kept_worktree": tree_dir.as_posix() if tree_dir.exists() else ""}))
        return 0

    if tree_dir.exists() and args.project_root:
        project_root = Path(args.project_root).expanduser().resolve()
        if project_root.is_dir() and _is_git_repo(project_root):
            _run_git(project_root, ["worktree", "remove", "--force", str(tree_dir)])
            _run_git(project_root, ["worktree", "prune"])

    shutil.rmtree(staging_dir, ignore_errors=True)
    print(json.dumps({"cleaned": True}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    stage = sub.add_parser("stage", help="Stage diff or audit manifest, cleanroom tree, rules, and claims.")
    stage.add_argument("--project-root", required=True, help="Workspace root directory.")
    stage.add_argument("--mode", required=True, choices=("pr", "change", "audit"), help="Review target mode.")
    stage.add_argument("--base", default="", help="Base revision for diff and rule pinning.")
    stage.add_argument("--head", default="", help="Head revision (branch, tag, or SHA).")
    stage.add_argument("--untracked", action="store_true", help="Include untracked non-ignored files in working diff.")
    stage.add_argument("--staged", action="store_true", help="Diff staged index changes only.")
    stage.add_argument("--diff-in", default="", help="Existing unified diff file path.")
    stage.add_argument("--paths", nargs="*", default=[], help="Optional path scope filter.")
    stage.add_argument("--branch-name", default="", help="Branch name for ticket hint extraction.")
    stage.add_argument("--pr-body-file", default="", help="File holding PR body text.")
    stage.add_argument("--claims-extra-file", default="", help="File holding extra author claims.")
    stage.add_argument("--prior-review-file", default="", help="Result/plan file holding a prior ## Code Review block.")
    stage.set_defaults(func=cmd_stage)

    cleanup = sub.add_parser("cleanup", help="Remove a staging temp directory and optional detached worktree.")
    cleanup.add_argument("--staging-dir", required=True, help="Staging directory returned by stage.")
    cleanup.add_argument("--project-root", default="", help="Workspace git root for worktree removal.")
    cleanup.add_argument("--keep-worktree", action="store_true", help="Keep the detached cleanroom worktree.")
    cleanup.set_defaults(func=cmd_cleanup)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    raise SystemExit(main())
