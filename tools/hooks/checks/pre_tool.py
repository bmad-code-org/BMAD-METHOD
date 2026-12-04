"""Fast (<50ms) deterministic PreToolUse guards for shell commands and file edits."""

from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.checks._lint import CANONICAL_FRONTMATTER, VENDORED_FRONTMATTER_PATHS
from tools.hooks.commit_msg import find_attribution_violations
from tools.hooks.engine import is_check_skipped, lexical_relpath, run_git

_DOGFOOD_SKILL_PREFIXES = (
    ".agents/skills/",
    ".claude/skills/",
    ".codex/skills/",
    ".cursor/skills/",
)

_ALLOWED_BMAD_PREFIXES = (
    "_bmad/custom/",
    "_bmad/memory/",
    "_bmad/render/",
    "_bmad/knowledge/",
)

_BLOCKED_BMAD_EXACT = frozenset({"_bmad/config.toml"})
_BLOCKED_BMAD_PREFIXES = ("_bmad/scripts/", "_bmad/_rendered/")
_BLOCKED_BMAD_MODULE_SCRIPTS_RE = re.compile(r"^_bmad/[^/]+/scripts/")

_ENV_ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=.*$")
_GIT_GLOBAL_VALUE_FLAGS = frozenset({"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"})
_COMMIT_VALUE_FLAGS = frozenset(
    {
        "-m",
        "--message",
        "-F",
        "--file",
        "-C",
        "--reuse-message",
        "-c",
        "--reedit-message",
        "--fixup",
        "--squash",
        "--author",
        "--date",
        "--template",
        "-t",
        "--cleanup",
        "--trailer",
        "-S",
        "--gpg-sign",
    }
)
_PUSH_VALUE_FLAGS = frozenset({"-o", "--push-option", "--receive-pack", "--exec", "--repo"})
_VENDORED_SET = frozenset(VENDORED_FRONTMATTER_PATHS)


def split_shell_commands(command: str) -> list[str]:
    """Split a shell command string on unquoted `&&`, `||`, `;`, `|`, and newlines."""
    segments: list[str] = []
    buf: list[str] = []
    quote: str | None = None
    escaped = False
    i = 0
    n = len(command)

    while i < n:
        ch = command[i]
        if escaped:
            buf.append(ch)
            escaped = False
            i += 1
            continue
        if quote is None and ch == "\\":
            buf.append(ch)
            escaped = True
            i += 1
            continue
        if quote is not None:
            buf.append(ch)
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            buf.append(ch)
            i += 1
            continue
        if ch in (";", "\n"):
            seg = "".join(buf).strip()
            if seg:
                segments.append(seg)
            buf = []
            i += 1
            continue
        if ch in ("&", "|"):
            if i + 1 < n and command[i + 1] == ch:
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 2
                continue
            if ch == "|":
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 1
                continue
        buf.append(ch)
        i += 1

    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _tokenize(segment: str) -> list[str]:
    try:
        return shlex.split(segment, posix=True)
    except ValueError:
        return segment.split()


def _strip_env_and_wrapper(tokens: list[str]) -> tuple[dict[str, str], list[str]]:
    env_vars: dict[str, str] = {}
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "env":
            i += 1
            continue
        if _ENV_ASSIGN_RE.match(tok):
            k, _, v = tok.partition("=")
            env_vars[k] = v
            i += 1
            continue
        break
    return env_vars, tokens[i:]


def _parse_git_subcommand(tokens: list[str]) -> tuple[str | None, list[str], Path | None]:
    """Return `(subcommand, rest_tokens, minus_C_dir)` if tokens invoke git."""
    if not tokens:
        return None, [], None
    exe = Path(tokens[0]).name.lower()
    if exe not in ("git", "git.exe"):
        return None, [], None

    i = 1
    git_cwd: Path | None = None
    while i < len(tokens):
        tok = tokens[i]
        if tok in _GIT_GLOBAL_VALUE_FLAGS:
            if tok == "-C" and i + 1 < len(tokens):
                git_cwd = Path(tokens[i + 1])
            i += 2
            continue
        if any(tok.startswith(f"{flag}=") for flag in _GIT_GLOBAL_VALUE_FLAGS):
            i += 1
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok, tokens[i + 1 :], git_cwd
    return None, [], git_cwd


def _current_branch(repo_root: Path) -> str:
    res = run_git(["symbolic-ref", "--short", "HEAD"], repo_root)
    if res is not None and res.returncode == 0:
        return res.stdout.strip()
    return ""


def _upstream_branch(repo_root: Path) -> str:
    res = run_git(["rev-parse", "--abbrev-ref", "@{upstream}"], repo_root)
    if res is not None and res.returncode == 0:
        return res.stdout.strip()
    return ""


def _check_git_commit(rest: list[str], target_cwd: Path) -> HookDecision | None:
    i = 0
    messages: list[str] = []
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            break
        if tok == "--no-verify":
            return HookDecision(
                action="block",
                check_id="no-verify",
                reason="Blocked: `git commit --no-verify` bypasses repo quality hooks (AGENTS.md policy). Fix the hook issue instead.",
            )
        if tok in _COMMIT_VALUE_FLAGS:
            if tok in ("-m", "--message") and i + 1 < len(rest):
                messages.append(rest[i + 1])
            i += 2
            continue
        if tok.startswith("--message="):
            messages.append(tok.split("=", 1)[1])
            i += 1
            continue
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
            # Inspect combined short flags (e.g. -an, -anm); stop once a value-taking flag is reached.
            shorts = tok[1:]
            for idx, ch in enumerate(shorts):
                if ch == "n":
                    return HookDecision(
                        action="block",
                        check_id="no-verify",
                        reason="Blocked: `git commit -n` (`--no-verify`) bypasses repo quality hooks (AGENTS.md policy).",
                    )
                if ch in ("m", "F", "C", "c", "t", "S"):
                    if ch == "m":
                        inline_msg = shorts[idx + 1 :]
                        if inline_msg:
                            messages.append(inline_msg)
                        elif i + 1 < len(rest):
                            messages.append(rest[i + 1])
                            i += 1
                    elif idx + 1 == len(shorts) and i + 1 < len(rest):
                        i += 1
                    break
        i += 1

    if not is_check_skipped("main-commit") and _current_branch(target_cwd) == "main":
        return HookDecision(
            action="block",
            check_id="main-commit",
            reason="Blocked: direct commits on `main` are disallowed (AGENTS.md policy). Branch from `dev` instead.",
        )

    if not is_check_skipped("attribution"):
        for msg in messages:
            violations = find_attribution_violations(msg)
            if violations:
                return HookDecision(
                    action="block",
                    check_id="attribution",
                    reason=f"Blocked: {violations[0]} (AGENTS.md: no tool or model attribution, anywhere).",
                )
    return None


def _normalize_ref_dest(refspec: str) -> str:
    target = refspec.split(":", 1)[1] if ":" in refspec else refspec
    target = target.lstrip("+")
    if target.startswith("refs/heads/"):
        target = target[len("refs/heads/") :]
    return target


def _check_git_push(rest: list[str], env_vars: dict[str, str], target_cwd: Path) -> HookDecision | None:
    if is_check_skipped("main-push"):
        return None
    if env_vars.get("BMAD_ALLOW_MAIN_PUSH") == "1" or os.environ.get("BMAD_ALLOW_MAIN_PUSH") == "1":
        return None

    positional: list[str] = []
    dry_run = False
    push_all_or_mirror = False
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            positional.extend(rest[i + 1 :])
            break
        if tok in ("--dry-run", "-n"):
            dry_run = True
            i += 1
            continue
        if tok in ("--all", "--mirror"):
            push_all_or_mirror = True
            i += 1
            continue
        if tok in _PUSH_VALUE_FLAGS:
            i += 2
            continue
        if tok.startswith("-"):
            if not tok.startswith("--") and "n" in tok[1:]:
                dry_run = True
            i += 1
            continue
        positional.append(tok)
        i += 1

    if dry_run:
        return None

    if push_all_or_mirror:
        return HookDecision(
            action="block",
            check_id="main-push",
            reason="Blocked: `git push --all/--mirror` can push `main` (AGENTS.md policy). Push your feature branch explicitly.",
        )

    refspecs = positional[1:] if len(positional) >= 2 else []
    if refspecs:
        for spec in refspecs:
            # Deletion refspec (`:branch`) has empty src; still never delete main.
            dest = _normalize_ref_dest(spec)
            if dest == "main":
                return HookDecision(
                    action="block",
                    check_id="main-push",
                    reason="Blocked: pushing to `main` is disallowed (AGENTS.md policy; follow tools/release.md and set BMAD_ALLOW_MAIN_PUSH=1 for releases).",
                )
        return None

    # Bare `git push` or `git push origin` — check HEAD and upstream.
    branch = _current_branch(target_cwd)
    upstream = _upstream_branch(target_cwd)
    if branch == "main" or upstream == "main" or upstream.endswith("/main"):
        return HookDecision(
            action="block",
            check_id="main-push",
            reason="Blocked: current branch or upstream targets `main` (AGENTS.md policy). Target `dev` via a feature branch PR instead.",
        )
    return None


def _check_gh_pr(tokens: list[str], target_cwd: Path) -> HookDecision | None:
    if len(tokens) < 3:
        return None
    exe = Path(tokens[0]).name.lower()
    if exe not in ("gh", "gh.exe") or tokens[1] != "pr" or tokens[2] not in ("create", "edit"):
        return None

    sub = tokens[2]
    rest = tokens[3:]
    base_branch: str | None = None
    texts: list[str] = []
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok in ("-B", "--base") and i + 1 < len(rest):
            base_branch = rest[i + 1]
            i += 2
            continue
        if tok.startswith("--base="):
            base_branch = tok.split("=", 1)[1]
            i += 1
            continue
        if tok in ("-b", "--body", "-t", "--title") and i + 1 < len(rest):
            texts.append(rest[i + 1])
            i += 2
            continue
        if tok.startswith("--body=") or tok.startswith("--title="):
            texts.append(tok.split("=", 1)[1])
            i += 1
            continue
        i += 1

    if not is_check_skipped("attribution"):
        for text in texts:
            violations = find_attribution_violations(text)
            if violations:
                return HookDecision(
                    action="block",
                    check_id="attribution",
                    reason=f"Blocked: {violations[0]} in `gh pr {sub}` (AGENTS.md: no tool or model attribution, anywhere).",
                )

    if sub == "create" and not is_check_skipped("pr-base"):
        branch = _current_branch(target_cwd)
        on_legacy = branch == "V6.12" or branch.startswith("v6.12") or branch.startswith("V6.12")
        if base_branch == "main":
            return HookDecision(
                action="block",
                check_id="pr-base",
                reason="Blocked: `gh pr create --base main` violates AGENTS.md policy. Pull requests must target `--base dev`.",
            )
        if base_branch is None and not on_legacy:
            return HookDecision(
                action="block",
                check_id="pr-base",
                reason="Blocked: pass `--base dev` explicitly to `gh pr create` (AGENTS.md policy: PRs target `dev`).",
            )
    return None


def check_shell_command(command: str, repo_root: Path, cwd: str = "") -> HookDecision:
    """Evaluate a shell command string against deterministic repo safety rules."""
    if not command.strip():
        return HookDecision(action="allow")

    base_cwd = Path(cwd) if cwd and Path(cwd).is_dir() else repo_root
    saw_commit_or_pr = False

    for segment in split_shell_commands(command):
        tokens = _tokenize(segment)
        env_vars, cmd_tokens = _strip_env_and_wrapper(tokens)
        if not cmd_tokens:
            continue

        sub, rest, git_dir_override = _parse_git_subcommand(cmd_tokens)
        target_cwd = (base_cwd / git_dir_override) if git_dir_override else base_cwd
        if sub == "commit":
            saw_commit_or_pr = True
            decision = _check_git_commit(rest, target_cwd)
            if decision is not None:
                return decision
        elif sub == "push":
            decision = _check_git_push(rest, env_vars, target_cwd)
            if decision is not None:
                return decision
        elif sub in ("merge", "cherry-pick") and "--no-verify" in rest and not is_check_skipped("no-verify"):
            return HookDecision(
                action="block",
                check_id="no-verify",
                reason=f"Blocked: `git {sub} --no-verify` bypasses repo hooks (AGENTS.md policy).",
            )

        if (
            len(cmd_tokens) >= 3
            and Path(cmd_tokens[0]).name.lower() in ("gh", "gh.exe")
            and cmd_tokens[1] == "pr"
            and cmd_tokens[2] in ("create", "edit")
        ):
            saw_commit_or_pr = True
        gh_decision = _check_gh_pr(cmd_tokens, target_cwd)
        if gh_decision is not None:
            return gh_decision

    # Catch AI attribution inside heredoc bodies attached to an actual git commit / gh pr command.
    if saw_commit_or_pr and not is_check_skipped("attribution"):
        heredoc_violations = find_attribution_violations(command)
        if heredoc_violations:
            return HookDecision(
                action="block",
                check_id="attribution",
                reason=f"Blocked: {heredoc_violations[0]} (AGENTS.md: no tool or model attribution, anywhere).",
            )

    return HookDecision(action="allow")


def check_file_edit(file_paths: tuple[str, ...], repo_root: Path, cwd: str = "") -> HookDecision:
    """Evaluate target file paths lexically against protected dogfood, runtime, and vendored paths."""
    for raw in file_paths:
        rel = lexical_relpath(raw, repo_root, cwd or None)
        if rel is None:
            continue

        if not is_check_skipped("dogfood-edit"):
            for prefix in _DOGFOOD_SKILL_PREFIXES:
                if rel.startswith(prefix):
                    return HookDecision(
                        action="block",
                        check_id="dogfood-edit",
                        reason=(
                            f"Blocked: `{rel}` is a dogfooded skill install copy (AGENTS.md). "
                            "Edit canonical skill source under `skills/` instead."
                        ),
                    )

        if not is_check_skipped("bmad-runtime-edit") and rel.startswith("_bmad/"):
            if any(rel.startswith(prefix) for prefix in _ALLOWED_BMAD_PREFIXES):
                continue
            if (
                rel in _BLOCKED_BMAD_EXACT
                or any(rel.startswith(prefix) for prefix in _BLOCKED_BMAD_PREFIXES)
                or _BLOCKED_BMAD_MODULE_SCRIPTS_RE.match(rel)
            ):
                return HookDecision(
                    action="block",
                    check_id="bmad-runtime-edit",
                    reason=(
                        f"Blocked: `{rel}` is a managed `_bmad/` runtime file overwritten by `bmad setup`. "
                        "Put local overrides in `_bmad/custom/` or edit canonical source in `skills/`."
                    ),
                )

        if not is_check_skipped("vendored-frontmatter") and rel in _VENDORED_SET:
            return HookDecision(
                action="block",
                check_id="vendored-frontmatter",
                reason=(
                    f"Blocked: `{rel}` is a vendored copy of `{CANONICAL_FRONTMATTER}`. "
                    f"Edit `{CANONICAL_FRONTMATTER}` first, then sync the vendored copies."
                ),
            )

    return HookDecision(action="allow")


def run_pre_tool_use(event: HookEvent, repo_root: Path) -> HookDecision:
    if event.canonical_tool == "shell" or event.command:
        decision = check_shell_command(event.command, repo_root, event.cwd)
        if decision.action != "allow":
            return decision
    if event.canonical_tool == "edit" or event.file_paths:
        return check_file_edit(event.file_paths, repo_root, event.cwd)
    return HookDecision(action="allow")
