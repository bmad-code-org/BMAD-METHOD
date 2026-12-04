"""Fast (<50ms) deterministic PreToolUse guards for shell commands and file edits."""

from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path
from typing import Any

from tools.hooks.adapter import HookDecision, HookEvent
from tools.hooks.checks._lint import CANONICAL_FRONTMATTER, VENDORED_FRONTMATTER_PATHS
from tools.hooks.commit_msg import find_attribution_violations
from tools.hooks.engine import (
    ensure_session_baseline,
    find_git_toplevel,
    is_bmad_repo,
    is_check_skipped,
    lexical_relpath,
    run_git,
)

try:
    import tree_sitter_bash as _ts_bash
    from tree_sitter import Language as _TSLanguage
    from tree_sitter import Parser as _TSParser

    _BASH_PARSER: Any = _TSParser(_TSLanguage(_ts_bash.language()))
except Exception:  # noqa: BLE001 — fallback to stdlib shlex before `uv sync`
    _BASH_PARSER = None

_BMAD_GITHUB_REPO = "bmad-code-org/bmad-method"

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
_DOUBLE_QUOTE_ESCAPE_RE = re.compile(r'\\(["\\$`\n])')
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
    }
)
_PUSH_VALUE_FLAGS = frozenset({"-o", "--push-option", "--receive-pack", "--exec", "--repo"})
_GH_GLOBAL_VALUE_FLAGS = frozenset({"-R", "--repo"})
_SHELL_WRAPPERS = frozenset({"then", "do", "else", "elif", "!", "time", "command", "exec", "nohup", "sudo"})
_SUBSHELL_EXES = frozenset({"bash", "sh", "zsh", "dash", "ksh"})
_VENDORED_SET = frozenset(VENDORED_FRONTMATTER_PATHS)
_VENDORED_LOWER_SET = frozenset(p.lower() for p in VENDORED_FRONTMATTER_PATHS)
_SHLEX_SEPARATORS = frozenset({"&&", "||", ";", "|", "&", "\n"})


def _node_text(node: Any, source: bytes) -> str:
    return source[node.start_byte : node.end_byte].decode("utf-8", errors="replace")


def _unquote_ts_node(node: Any, source: bytes) -> str:
    t = node.type
    if t == "raw_string":
        raw = _node_text(node, source)
        return raw[1:-1] if len(raw) >= 2 and raw[0] == "'" and raw[-1] == "'" else raw
    if t == "string":
        raw = _node_text(node, source)
        inner = raw[1:-1] if len(raw) >= 2 and raw[0] == '"' and raw[-1] == '"' else raw
        return _DOUBLE_QUOTE_ESCAPE_RE.sub(r"\1", inner)
    if t == "ansi_c_string":
        raw = _node_text(node, source)
        return raw[2:-1] if raw.startswith("$'") and raw.endswith("'") else raw
    if t in ("concatenation", "command_name"):
        return "".join(_unquote_ts_node(child, source) for child in node.children)
    return _node_text(node, source)


def _parse_shell_treesitter(command: str) -> tuple[list[list[str]], list[str]]:
    """Parse Bash syntax via `tree-sitter-bash` into `(command_argvs, heredoc_bodies)`."""
    source = command.encode("utf-8", errors="replace")
    tree = _BASH_PARSER.parse(source)
    commands: list[list[str]] = []
    heredocs: list[str] = []

    def _walk(node: Any) -> None:
        if node.type == "heredoc_body":
            heredocs.append(_node_text(node, source))
            return
        if node.type == "command":
            argv: list[str] = []
            for child in node.children_by_field_name("name"):
                tok = _unquote_ts_node(child, source)
                if tok:
                    argv.append(tok)
            for child in node.children_by_field_name("argument"):
                argv.append(_unquote_ts_node(child, source))
            if argv:
                commands.append(argv)
        for child in node.children:
            _walk(child)

    _walk(tree.root_node)
    return commands, heredocs


def _tokenize_line_shlex(line: str) -> list[str]:
    try:
        lex = shlex.shlex(line, posix=True, punctuation_chars=";&|<>")
        lex.whitespace_split = False
        lex.whitespace = " \t\r"
        lex.wordchars += "=-./:@+$,~^%{}[]()!*"
        return list(lex)
    except ValueError:
        return line.split()


def _parse_shell_shlex(command: str) -> tuple[list[list[str]], list[str]]:
    """Stdlib `shlex.shlex(punctuation_chars=...)` fallback used only when `.venv` is not synced."""
    commands: list[list[str]] = []
    heredocs: list[str] = []
    pending_delims: list[tuple[str, bool]] = []  # (delimiter, strip_tabs)
    body_lines: list[str] = []
    command_lines: list[str] = []

    for line in command.splitlines():
        if pending_delims:
            delim, strip_tabs = pending_delims[0]
            candidate = line.lstrip("\t") if strip_tabs else line
            if candidate == delim:
                heredocs.append("\n".join(body_lines))
                body_lines = []
                pending_delims.pop(0)
            else:
                body_lines.append(line)
            continue

        command_lines.append(line)
        line_tokens = _tokenize_line_shlex(line)
        idx = 0
        while idx < len(line_tokens):
            if line_tokens[idx] == "<<" and idx + 1 < len(line_tokens):
                nxt = line_tokens[idx + 1]
                if nxt == "-" and idx + 2 < len(line_tokens):
                    pending_delims.append((line_tokens[idx + 2], True))
                    idx += 3
                    continue
                if nxt.startswith("-") and len(nxt) > 1:
                    pending_delims.append((nxt[1:], True))
                else:
                    pending_delims.append((nxt, False))
                idx += 2
                continue
            idx += 1

    if body_lines:
        heredocs.append("\n".join(body_lines))

    tokens = _tokenize_line_shlex("\n".join(command_lines))
    current: list[str] = []
    for tok in tokens:
        if tok in _SHLEX_SEPARATORS:
            if current:
                commands.append(current)
                current = []
        else:
            current.append(tok)
    if current:
        commands.append(current)
    return commands, heredocs


def parse_shell_commands(command: str) -> tuple[list[list[str]], list[str]]:
    """Extract real command argvs and heredoc bodies using `tree-sitter-bash` (with stdlib `shlex` fallback)."""
    if _BASH_PARSER is not None:
        return _parse_shell_treesitter(command)
    return _parse_shell_shlex(command)


def _strip_wrapper_tokens(tokens: list[str]) -> list[str]:
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "env":
            i += 1
            while i < len(tokens):
                if tokens[i] in ("-u", "--unset", "-C", "--chdir") and i + 1 < len(tokens):
                    i += 2
                    continue
                if tokens[i].startswith("-") or _ENV_ASSIGN_RE.match(tokens[i]):
                    i += 1
                    continue
                break
            continue
        if tok in _SHELL_WRAPPERS or _ENV_ASSIGN_RE.match(tok):
            i += 1
            continue
        break
    return tokens[i:]


def _is_no_verify_flag(tok: str) -> bool:
    return tok.startswith("--no-v") and "--no-verify".startswith(tok)


def _parse_git_subcommand(tokens: list[str]) -> tuple[str | None, list[str], Path | None, list[str]]:
    """Return `(subcommand, rest_tokens, composed_minus_C_dir, config_overrides)` if tokens invoke git."""
    if not tokens:
        return None, [], None, []
    exe = Path(tokens[0]).name.lower()
    if exe not in ("git", "git.exe"):
        return None, [], None, []

    i = 1
    git_cwd: Path | None = None
    config_overrides: list[str] = []
    while i < len(tokens):
        tok = tokens[i]
        if tok == "-C" and i + 1 < len(tokens):
            next_dir = Path(tokens[i + 1])
            git_cwd = next_dir if (next_dir.is_absolute() or git_cwd is None) else (git_cwd / next_dir)
            i += 2
            continue
        if tok.startswith("-C") and len(tok) > 2:
            next_dir = Path(tok[2:])
            git_cwd = next_dir if (next_dir.is_absolute() or git_cwd is None) else (git_cwd / next_dir)
            i += 1
            continue
        if tok == "-c" and i + 1 < len(tokens):
            config_overrides.append(tokens[i + 1])
            i += 2
            continue
        if tok.startswith("-c") and len(tok) > 2 and "=" in tok:
            config_overrides.append(tok[2:])
            i += 1
            continue
        if tok in _GIT_GLOBAL_VALUE_FLAGS:
            i += 2
            continue
        if any(tok.startswith(f"{flag}=") for flag in _GIT_GLOBAL_VALUE_FLAGS):
            i += 1
            continue
        if tok.startswith("-"):
            i += 1
            continue
        return tok, tokens[i + 1 :], git_cwd, config_overrides
    return None, [], git_cwd, config_overrides


def _hooks_path_override(config_overrides: list[str]) -> bool:
    return any(item.split("=", 1)[0].strip().lower() == "core.hookspath" for item in config_overrides)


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


def _default_push_remote(repo_root: Path, branch: str) -> str:
    if branch:
        for key in (f"branch.{branch}.pushRemote", "remote.pushDefault", f"branch.{branch}.remote"):
            res = run_git(["config", "--get", key], repo_root)
            if res is not None and res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
    return "origin"


def _configured_push_refspecs(repo_root: Path, remote: str) -> list[str]:
    if not remote:
        return []
    res = run_git(["config", "--get-all", f"remote.{remote}.push"], repo_root)
    if res is None or res.returncode != 0:
        return []
    return [line.strip() for line in res.stdout.splitlines() if line.strip()]


def _target_is_bmad_repo(target_cwd: Path, repo_root: Path) -> bool:
    """Return True when `target_cwd` belongs to a BMAD-METHOD checkout (so foreign scratch repos aren't blocked)."""
    top = find_git_toplevel(target_cwd)
    if top is not None:
        return is_bmad_repo(top)
    try:
        return target_cwd.resolve() == repo_root.resolve() and is_bmad_repo(repo_root)
    except OSError:
        return False


def _is_bmad_github_repo_slug(repo_arg: str) -> bool:
    cleaned = repo_arg.strip().lower().rstrip("/")
    for prefix in (
        "https://github.com/",
        "http://github.com/",
        "github.com/",
        "ssh://git@github.com/",
        "git@github.com:",
    ):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
            break
    if cleaned.endswith(".git"):
        cleaned = cleaned[:-4]
    return cleaned == _BMAD_GITHUB_REPO


def _check_git_commit(
    rest: list[str], config_overrides: list[str], target_cwd: Path, in_bmad: bool
) -> HookDecision | None:
    if not is_check_skipped("no-verify") and _hooks_path_override(config_overrides):
        return HookDecision(
            action="block",
            check_id="no-verify",
            reason="Blocked: overriding `core.hooksPath` bypasses repo quality hooks (AGENTS.md policy).",
        )

    i = 0
    messages: list[str] = []
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            break
        if _is_no_verify_flag(tok):
            if not is_check_skipped("no-verify"):
                return HookDecision(
                    action="block",
                    check_id="no-verify",
                    reason="Blocked: `git commit --no-verify` bypasses repo quality hooks (AGENTS.md policy). Fix the hook issue instead.",
                )
            i += 1
            continue
        if tok in _COMMIT_VALUE_FLAGS:
            if tok in ("-m", "--message", "--trailer") and i + 1 < len(rest):
                messages.append(rest[i + 1])
            i += 2
            continue
        if tok.startswith("--message=") or tok.startswith("--trailer="):
            messages.append(tok.split("=", 1)[1])
            i += 1
            continue
        if tok.startswith("--gpg-sign"):
            i += 1
            continue
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
            shorts = tok[1:]
            for idx, ch in enumerate(shorts):
                if ch == "n":
                    if not is_check_skipped("no-verify"):
                        return HookDecision(
                            action="block",
                            check_id="no-verify",
                            reason="Blocked: `git commit -n` (`--no-verify`) bypasses repo quality hooks (AGENTS.md policy).",
                        )
                    continue
                if ch in ("S", "u"):
                    # Optional attached value only (e.g. `-uno`, `-S<keyid>`); never consumes next token.
                    break
                if ch in ("m", "F", "C", "c", "t"):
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

    if in_bmad and not is_check_skipped("main-commit") and _current_branch(target_cwd) == "main":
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


def _normalize_ref_dest(refspec: str, current_branch: str = "") -> str:
    if refspec == ":":
        return current_branch or ":"
    target = refspec.split(":", 1)[1] if ":" in refspec else refspec
    target = target.lstrip("+")
    if target.startswith("refs/heads/"):
        target = target[len("refs/heads/") :]
    if target in ("HEAD", "@") and current_branch:
        return current_branch
    return target


def _check_git_push(
    rest: list[str], config_overrides: list[str], target_cwd: Path, in_bmad: bool
) -> HookDecision | None:
    if not is_check_skipped("no-verify") and _hooks_path_override(config_overrides):
        return HookDecision(
            action="block",
            check_id="no-verify",
            reason="Blocked: overriding `core.hooksPath` bypasses repo push hooks (AGENTS.md policy).",
        )

    positional: list[str] = []
    dry_run = False
    push_all_or_mirror = False
    has_repo_flag = False
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok == "--":
            positional.extend(rest[i + 1 :])
            break
        if _is_no_verify_flag(tok):
            if not is_check_skipped("no-verify"):
                return HookDecision(
                    action="block",
                    check_id="no-verify",
                    reason="Blocked: `git push --no-verify` bypasses repo push hooks (AGENTS.md policy).",
                )
            i += 1
            continue
        if tok in ("--dry-run", "-n"):
            dry_run = True
            i += 1
            continue
        if tok in ("--all", "--branches", "--mirror"):
            push_all_or_mirror = True
            i += 1
            continue
        if tok in _PUSH_VALUE_FLAGS:
            if tok == "--repo":
                has_repo_flag = True
            i += 2
            continue
        if tok.startswith("--repo="):
            has_repo_flag = True
            i += 1
            continue
        if tok.startswith("--push-option="):
            i += 1
            continue
        if tok.startswith("-") and not tok.startswith("--") and len(tok) > 1:
            for ch in tok[1:]:
                if ch == "o":
                    break
                if ch == "n":
                    dry_run = True
            i += 1
            continue
        if tok.startswith("-"):
            i += 1
            continue
        positional.append(tok)
        i += 1

    if dry_run or not in_bmad or is_check_skipped("main-push"):
        return None
    if os.environ.get("BMAD_ALLOW_MAIN_PUSH") == "1":
        return None

    if push_all_or_mirror:
        return HookDecision(
            action="block",
            check_id="main-push",
            reason="Blocked: `git push --all/--branches/--mirror` can push `main` (AGENTS.md policy). Push your feature branch explicitly.",
        )

    branch = _current_branch(target_cwd)
    refspecs = positional if has_repo_flag else (positional[1:] if len(positional) >= 2 else [])
    if refspecs:
        for spec in refspecs:
            dest = _normalize_ref_dest(spec, branch)
            if dest == "main" or (spec == ":" and branch == "main"):
                return HookDecision(
                    action="block",
                    check_id="main-push",
                    reason="Blocked: pushing to `main` is disallowed (AGENTS.md policy; follow `tools/release.md` for releases).",
                )
        return None

    remote = positional[0] if (positional and not has_repo_flag) else _default_push_remote(target_cwd, branch)
    for spec in _configured_push_refspecs(target_cwd, remote):
        if _normalize_ref_dest(spec, branch) == "main":
            return HookDecision(
                action="block",
                check_id="main-push",
                reason=f"Blocked: configured `remote.{remote}.push` refspec ({spec!r}) targets `main` (AGENTS.md policy).",
            )

    upstream = _upstream_branch(target_cwd)
    if branch == "main" or upstream == "main" or upstream.endswith("/main"):
        return HookDecision(
            action="block",
            check_id="main-push",
            reason="Blocked: current branch or upstream targets `main` (AGENTS.md policy). Target `dev` via a feature branch PR instead.",
        )
    return None


def _parse_gh_pr(tokens: list[str]) -> tuple[str | None, list[str], str | None]:
    """Return `(pr_subcommand, rest, explicit_repo)` when tokens invoke `gh [...global flags] pr <create|edit>`."""
    if not tokens:
        return None, [], None
    exe = Path(tokens[0]).name.lower()
    if exe not in ("gh", "gh.exe"):
        return None, [], None

    explicit_repo: str | None = None
    i = 1
    while i < len(tokens):
        tok = tokens[i]
        if tok in _GH_GLOBAL_VALUE_FLAGS and i + 1 < len(tokens):
            explicit_repo = tokens[i + 1]
            i += 2
            continue
        if tok.startswith("--repo="):
            explicit_repo = tok.split("=", 1)[1]
            i += 1
            continue
        if tok.startswith("-R") and len(tok) > 2:
            explicit_repo = tok[2:]
            i += 1
            continue
        if tok.startswith("-"):
            i += 1
            continue
        if tok == "pr" and i + 1 < len(tokens) and tokens[i + 1] in ("create", "edit"):
            return tokens[i + 1], tokens[i + 2 :], explicit_repo
        return None, [], explicit_repo
    return None, [], explicit_repo


def _check_gh_pr(tokens: list[str], target_cwd: Path, in_bmad: bool) -> tuple[bool, HookDecision | None]:
    sub, rest, explicit_repo = _parse_gh_pr(tokens)
    if sub is None:
        return False, None

    base_branch: str | None = None
    texts: list[str] = []
    i = 0
    while i < len(rest):
        tok = rest[i]
        if tok in _GH_GLOBAL_VALUE_FLAGS and i + 1 < len(rest):
            explicit_repo = rest[i + 1]
            i += 2
            continue
        if tok.startswith("--repo="):
            explicit_repo = tok.split("=", 1)[1]
            i += 1
            continue
        if tok.startswith("-R") and len(tok) > 2:
            explicit_repo = tok[2:]
            i += 1
            continue
        if tok in ("-B", "--base") and i + 1 < len(rest):
            base_branch = rest[i + 1]
            i += 2
            continue
        if tok.startswith("--base="):
            base_branch = tok.split("=", 1)[1]
            i += 1
            continue
        if tok.startswith("-B") and len(tok) > 2:
            base_branch = tok[2:]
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
        if (tok.startswith("-b") or tok.startswith("-t")) and len(tok) > 2:
            texts.append(tok[2:])
            i += 1
            continue
        i += 1

    # Explicit `-R` / `--repo` takes precedence over `cwd` when deciding whether this PR targets BMAD-METHOD.
    pr_in_bmad = _is_bmad_github_repo_slug(explicit_repo) if explicit_repo is not None else in_bmad

    if not is_check_skipped("attribution"):
        for text in texts:
            violations = find_attribution_violations(text, strip_comments=False)
            if violations:
                return True, HookDecision(
                    action="block",
                    check_id="attribution",
                    reason=f"Blocked: {violations[0]} in `gh pr {sub}` (AGENTS.md: no tool or model attribution, anywhere).",
                )

    if pr_in_bmad and not is_check_skipped("pr-base"):
        if base_branch in ("main", "refs/heads/main"):
            return True, HookDecision(
                action="block",
                check_id="pr-base",
                reason=f"Blocked: `gh pr {sub} --base {base_branch}` violates AGENTS.md policy. Pull requests must target `--base dev`.",
            )
        if sub == "create" and base_branch is None:
            branch = _current_branch(target_cwd)
            on_legacy = branch == "V6.12" or branch.startswith(("v6.12", "V6.12"))
            if not on_legacy:
                return True, HookDecision(
                    action="block",
                    check_id="pr-base",
                    reason="Blocked: pass `--base dev` explicitly to `gh pr create` (AGENTS.md policy: PRs target `dev`).",
                )
    return True, None


def _extract_subshell_command(tokens: list[str]) -> str | None:
    if len(tokens) < 3:
        return None
    exe = Path(tokens[0]).name.lower()
    if exe not in _SUBSHELL_EXES:
        return None
    for idx, tok in enumerate(tokens[1:], start=1):
        if tok.startswith("-") and not tok.startswith("--") and "c" in tok[1:] and idx + 1 < len(tokens):
            return tokens[idx + 1]
    return None


def check_shell_command(command: str, repo_root: Path, cwd: str = "", *, _depth: int = 0) -> HookDecision:
    """Evaluate a shell command string against deterministic repo safety rules."""
    if not command.strip() or _depth > 3:
        return HookDecision(action="allow")

    base_cwd = Path(cwd) if cwd and Path(cwd).is_dir() else repo_root
    parsed_commands, heredoc_bodies = parse_shell_commands(command)
    saw_commit_or_pr = False
    saw_pr = False

    for raw_tokens in parsed_commands:
        cmd_tokens = _strip_wrapper_tokens(raw_tokens)
        if not cmd_tokens:
            continue

        nested_cmd = _extract_subshell_command(cmd_tokens)
        if nested_cmd:
            nested_decision = check_shell_command(nested_cmd, repo_root, cwd, _depth=_depth + 1)
            if nested_decision.action != "allow":
                return nested_decision
            continue

        sub, rest, git_dir_override, config_overrides = _parse_git_subcommand(cmd_tokens)
        if git_dir_override is not None:
            target_cwd = git_dir_override if git_dir_override.is_absolute() else (base_cwd / git_dir_override)
        else:
            target_cwd = base_cwd
        in_bmad = _target_is_bmad_repo(target_cwd, repo_root)

        if sub == "commit":
            saw_commit_or_pr = True
            decision = _check_git_commit(rest, config_overrides, target_cwd, in_bmad)
            if decision is not None:
                return decision
        elif sub == "push":
            decision = _check_git_push(rest, config_overrides, target_cwd, in_bmad)
            if decision is not None:
                return decision
        elif sub in ("merge", "cherry-pick") and not is_check_skipped("no-verify"):
            if _hooks_path_override(config_overrides) or any(_is_no_verify_flag(t) for t in rest):
                return HookDecision(
                    action="block",
                    check_id="no-verify",
                    reason=f"Blocked: `git {sub} --no-verify` bypasses repo hooks (AGENTS.md policy).",
                )

        is_pr, gh_decision = _check_gh_pr(cmd_tokens, target_cwd, in_bmad)
        if is_pr:
            saw_commit_or_pr = True
            saw_pr = True
        if gh_decision is not None:
            return gh_decision

    # Catch AI attribution inside heredoc bodies attached to an actual git commit / gh pr command.
    if saw_commit_or_pr and heredoc_bodies and not is_check_skipped("attribution"):
        for body in heredoc_bodies:
            heredoc_violations = find_attribution_violations(body, strip_comments=not saw_pr)
            if heredoc_violations:
                return HookDecision(
                    action="block",
                    check_id="attribution",
                    reason=f"Blocked: {heredoc_violations[0]} (AGENTS.md: no tool or model attribution, anywhere).",
                )

    return HookDecision(action="allow")


def check_file_edit(file_paths: tuple[str, ...], repo_root: Path, cwd: str = "") -> HookDecision:
    """Evaluate target file paths lexically against protected dogfood, runtime, and vendored paths."""
    case_insensitive = sys.platform in ("win32", "darwin")

    for raw in file_paths:
        rel = lexical_relpath(raw, repo_root, cwd or None)
        if rel is None:
            continue
        cmp_rel = rel.lower() if (case_insensitive or "\\" in raw) else rel

        if not is_check_skipped("dogfood-edit"):
            for prefix in _DOGFOOD_SKILL_PREFIXES:
                if cmp_rel.startswith(prefix):
                    return HookDecision(
                        action="block",
                        check_id="dogfood-edit",
                        reason=(
                            f"Blocked: `{rel}` is a dogfooded skill install copy (AGENTS.md). "
                            "Edit canonical skill source under `skills/` instead."
                        ),
                    )

        if not is_check_skipped("bmad-runtime-edit") and cmp_rel.startswith("_bmad/"):
            if any(cmp_rel.startswith(prefix) for prefix in _ALLOWED_BMAD_PREFIXES):
                continue
            if (
                cmp_rel in _BLOCKED_BMAD_EXACT
                or any(cmp_rel.startswith(prefix) for prefix in _BLOCKED_BMAD_PREFIXES)
                or _BLOCKED_BMAD_MODULE_SCRIPTS_RE.match(cmp_rel)
            ):
                return HookDecision(
                    action="block",
                    check_id="bmad-runtime-edit",
                    reason=(
                        f"Blocked: `{rel}` is a managed `_bmad/` runtime file overwritten by `bmad setup`. "
                        "Put local overrides in `_bmad/custom/` or edit canonical source in `skills/`."
                    ),
                )

        vendored_match = cmp_rel in _VENDORED_LOWER_SET if case_insensitive else rel in _VENDORED_SET
        if not is_check_skipped("vendored-frontmatter") and vendored_match:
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
    ensure_session_baseline(repo_root, event.session_id, event.harness)
    if event.canonical_tool == "shell":
        decision = check_shell_command(event.command, repo_root, event.cwd)
        if decision.action != "allow":
            return decision
    if event.canonical_tool == "edit" or event.file_paths:
        return check_file_edit(event.file_paths, repo_root, event.cwd)
    return HookDecision(action="allow")
