"""Fast (<50ms) deterministic PreToolUse guards for shell commands and file edits."""

from __future__ import annotations

import argparse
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
_SHELL_WRAPPERS = frozenset({"then", "do", "else", "elif", "!", "time", "command", "exec", "nohup", "sudo"})
_SUBSHELL_EXES = frozenset({"bash", "sh", "zsh", "dash", "ksh"})
_VENDORED_SET = frozenset(VENDORED_FRONTMATTER_PATHS)
_VENDORED_LOWER_SET = frozenset(p.lower() for p in VENDORED_FRONTMATTER_PATHS)
_SHLEX_SEPARATORS = frozenset({"&&", "||", ";", "|", "&", "\n"})


class _CommandFlagParser(argparse.ArgumentParser):
    """Non-exiting, stderr-silent `argparse` parser for deterministic `git`/`gh` flag inspection."""

    def __init__(self) -> None:
        super().__init__(add_help=False, exit_on_error=False, allow_abbrev=False)
        self._req_long: set[str] = set()
        self._req_short: set[str] = set()
        self._bool_long: set[str] = set()
        self._bool_short: set[str] = set()

    def error(self, message: str) -> Any:
        raise argparse.ArgumentError(None, message)

    def exit(self, status: int = 0, message: str | None = None) -> Any:
        raise argparse.ArgumentError(None, message or "")

    def add_argument(self, *args: Any, **kwargs: Any) -> argparse.Action:
        action = super().add_argument(*args, **kwargs)
        action_name = kwargs.get("action")
        nargs = kwargs.get("nargs")
        is_bool = action_name in ("store_true", "store_false", "store_const", "count") or nargs == 0
        is_required_val = not is_bool and nargs is None
        for opt in action.option_strings:
            if opt.startswith("--"):
                if is_required_val:
                    self._req_long.add(opt)
                elif is_bool:
                    self._bool_long.add(opt)
            elif opt.startswith("-") and len(opt) == 2:
                ch = opt[1]
                if is_required_val:
                    self._req_short.add(ch)
                elif is_bool:
                    self._bool_short.add(ch)
        return action

    def _has_bool_equals(self, tok: str) -> bool:
        """Detect `=val` attached to a registered boolean flag (e.g. Go pflag `-d=true` or `--dry-run=false`)."""
        if tok.startswith("--") and "=" in tok:
            return tok.split("=", 1)[0] in self._bool_long
        if tok.startswith("-") and not tok.startswith("--") and "=" in tok:
            prefix = tok[1:].split("=", 1)[0]
            return bool(prefix) and all(ch in self._bool_short for ch in prefix)
        return False

    def _needs_next_value(self, tok: str) -> tuple[bool, bool, str]:
        if tok in self._req_long:
            return True, True, ""
        if tok.startswith("-") and not tok.startswith("--") and len(tok) >= 2:
            shorts = tok[1:]
            for idx, ch in enumerate(shorts):
                if ch in self._bool_short:
                    continue
                if ch in self._req_short:
                    if idx == len(shorts) - 1:
                        return True, False, tok[:-1] if len(tok) > 2 else ""
                    return False, False, ""
                return False, False, ""
        return False, False, ""

    def _prepare(self, tokens: list[str]) -> tuple[list[str], list[str]]:
        """Split at the first real `--` and bind dash-prefixed values for required-value flags."""
        pre_dd: list[str] = []
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok == "--":
                return pre_dd, tokens[i + 1 :]
            if self._has_bool_equals(tok):
                i += 1
                continue
            takes_next, is_long, prefix = self._needs_next_value(tok)
            if takes_next:
                if i + 1 < len(tokens):
                    nxt = tokens[i + 1]
                    if nxt.startswith("-"):
                        pre_dd.append(f"{tok}={nxt}" if is_long else f"{tok}{nxt}")
                    else:
                        pre_dd.append(tok)
                        pre_dd.append(nxt)
                    i += 2
                    continue
                if prefix:
                    pre_dd.append(prefix)
                i += 1
                continue
            pre_dd.append(tok)
            i += 1
        return pre_dd, []

    def parse_tokens(self, tokens: list[str]) -> tuple[argparse.Namespace, list[str], list[str]]:
        """Parse intermixed options and positionals, preserving `--` and dash-prefixed values."""
        pre_dd, post_dd = self._prepare(tokens)
        try:
            ns, extra = self.parse_known_intermixed_args(pre_dd)
        except argparse.ArgumentError:
            ns, _ = self.parse_known_intermixed_args([])
            extra = pre_dd
        unknown_flags = [t for t in extra if t.startswith("-")]
        positionals = [t for t in extra if not t.startswith("-")] + post_dd
        return ns, positionals, unknown_flags

    def parse_prefix(self, tokens: list[str]) -> tuple[argparse.Namespace, str | None, list[str]]:
        """Parse only leading options before the first subcommand positional."""
        prefix_tokens: list[str] = []
        i = 0
        while i < len(tokens):
            tok = tokens[i]
            if tok == "--":
                if i + 1 < len(tokens):
                    ns, _, _ = self.parse_tokens(prefix_tokens)
                    return ns, tokens[i + 1], tokens[i + 2 :]
                break
            takes_next, is_long, _ = self._needs_next_value(tok)
            if takes_next:
                if i + 1 < len(tokens):
                    nxt = tokens[i + 1]
                    if nxt.startswith("-"):
                        prefix_tokens.append(f"{tok}={nxt}" if is_long else f"{tok}{nxt}")
                    else:
                        prefix_tokens.append(tok)
                        prefix_tokens.append(nxt)
                    i += 2
                    continue
                break
            if tok.startswith("-") and tok != "-":
                prefix_tokens.append(tok)
                i += 1
                continue
            ns, _, _ = self.parse_tokens(prefix_tokens)
            return ns, tok, tokens[i + 1 :]
        ns, _, _ = self.parse_tokens(prefix_tokens)
        return ns, None, []


def _build_git_global_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("-C", dest="chdir", action="append", default=[])
    p.add_argument("-c", "--config-env", dest="config", action="append", default=[])
    p.add_argument("--git-dir", "--work-tree", "--namespace", dest="ignored", action="append", default=[])
    for short in ("-v", "-h", "-p", "-P"):
        p.add_argument(short, action="store_true")
    return p


def _build_git_commit_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("-n", "--no-verify", dest="no_verify", action="store_true")
    p.add_argument("-m", "--message", "--trailer", dest="messages", action="append", default=[])
    p.add_argument(
        "-F",
        "--file",
        "-C",
        "--reuse-message",
        "-c",
        "--reedit-message",
        "-t",
        "--template",
        "-U",
        "--unified",
        "--fixup",
        "--squash",
        "--author",
        "--date",
        "--cleanup",
        "--inter-hunk-context",
        "--pathspec-from-file",
        dest="ignored",
        action="append",
        default=[],
    )
    # Optional attached values (`-uno`, `-S<keyid>`): never confuse `-uno` with `-n`.
    p.add_argument("-u", nargs="?", const="")
    p.add_argument("-S", nargs="?", const="")
    for short in ("-a", "-e", "-i", "-o", "-p", "-q", "-s", "-v", "-z"):
        p.add_argument(short, action="store_true")
    return p


def _build_git_push_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("--no-verify", dest="no_verify", action="store_true")
    p.add_argument("-n", "--dry-run", dest="dry_run", action="store_true")
    p.add_argument("--all", "--branches", "--mirror", dest="push_all", action="store_true")
    p.add_argument("--repo", dest="repo", default=None)
    p.add_argument(
        "-o",
        "--push-option",
        "--receive-pack",
        "--exec",
        "--recurse-submodules",
        dest="ignored",
        action="append",
        default=[],
    )
    for short in ("-v", "-q", "-d", "-f", "-u", "-4", "-6"):
        p.add_argument(short, action="store_true")
    return p


def _build_git_no_verify_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("--no-verify", dest="no_verify", action="store_true")
    p.add_argument("-m", "--message", "-F", "--file", dest="ignored", action="append", default=[])
    return p


def _build_gh_global_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("-R", "--repo", dest="repo", default=None)
    return p


def _build_gh_pr_parser() -> _CommandFlagParser:
    p = _CommandFlagParser()
    p.add_argument("-R", "--repo", dest="repo", default=None)
    p.add_argument("-B", "--base", dest="base", default=None)
    p.add_argument("-b", "--body", "-t", "--title", dest="texts", action="append", default=[])
    p.add_argument(
        "-a",
        "--assignee",
        "--attach",
        "-F",
        "--body-file",
        "-H",
        "--head",
        "-l",
        "--label",
        "-m",
        "--milestone",
        "-p",
        "--project",
        "--recover",
        "-r",
        "--reviewer",
        "-T",
        "--template",
        "--add-assignee",
        "--add-label",
        "--add-project",
        "--add-reviewer",
        "--remove-assignee",
        "--remove-label",
        "--remove-project",
        "--remove-reviewer",
        dest="ignored",
        action="append",
        default=[],
    )
    for short in ("-d", "-e", "-f", "-w"):
        p.add_argument(short, action="store_true")
    return p


_GIT_GLOBAL_PARSER = _build_git_global_parser()
_GIT_COMMIT_PARSER = _build_git_commit_parser()
_GIT_PUSH_PARSER = _build_git_push_parser()
_GIT_NO_VERIFY_PARSER = _build_git_no_verify_parser()
_GH_GLOBAL_PARSER = _build_gh_global_parser()
_GH_PR_PARSER = _build_gh_pr_parser()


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


def _tokenize_shlex(text: str) -> list[str]:
    try:
        lex = shlex.shlex(text, posix=True, punctuation_chars=";&|<>")
        lex.whitespace_split = False
        lex.whitespace = " \t\r"
        lex.wordchars += "=-./:@+$,~^%{}[]()!*"
        return list(lex)
    except ValueError:
        return text.split()


def _parse_shell_shlex(command: str) -> tuple[list[list[str]], list[str]]:
    """Minimal stdlib `shlex` fallback used only when `tree-sitter-bash` is unavailable."""
    heredocs: list[str] = []
    if "<<" in command:
        cmd_lines: list[str] = []
        pending: list[tuple[str, bool]] = []
        body: list[str] = []
        for line in command.splitlines():
            if pending:
                delim, strip_tabs = pending[0]
                if (line.lstrip("\t") if strip_tabs else line) == delim:
                    heredocs.append("\n".join(body))
                    body = []
                    pending.pop(0)
                else:
                    body.append(line)
                continue
            cmd_lines.append(line)
            if "<<" not in line:
                continue
            toks = _tokenize_shlex(line)
            for idx, tok in enumerate(toks):
                if tok == "<<" and idx + 1 < len(toks):
                    nxt = toks[idx + 1]
                    if nxt == "-" and idx + 2 < len(toks):
                        pending.append((toks[idx + 2], True))
                    else:
                        pending.append((nxt[1:], True) if nxt.startswith("-") and len(nxt) > 1 else (nxt, False))
        if body:
            heredocs.append("\n".join(body))
        command = "\n".join(cmd_lines)

    commands: list[list[str]] = []
    current: list[str] = []
    for tok in _tokenize_shlex(command):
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

    ns, sub, rest = _GIT_GLOBAL_PARSER.parse_prefix(tokens[1:])
    git_cwd: Path | None = None
    for raw_dir in ns.chdir:
        next_dir = Path(raw_dir)
        git_cwd = next_dir if (next_dir.is_absolute() or git_cwd is None) else (git_cwd / next_dir)
    return sub, rest, git_cwd, list(ns.config)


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

    ns, _positionals, unknown_flags = _GIT_COMMIT_PARSER.parse_tokens(rest)
    if (ns.no_verify or any(_is_no_verify_flag(t) for t in unknown_flags)) and not is_check_skipped("no-verify"):
        return HookDecision(
            action="block",
            check_id="no-verify",
            reason="Blocked: `git commit --no-verify` (`-n`) bypasses repo quality hooks (AGENTS.md policy). Fix the hook issue instead.",
        )

    if in_bmad and not is_check_skipped("main-commit") and _current_branch(target_cwd) == "main":
        return HookDecision(
            action="block",
            check_id="main-commit",
            reason="Blocked: direct commits on `main` are disallowed (AGENTS.md policy). Branch from `dev` instead.",
        )

    if not is_check_skipped("attribution"):
        for msg in ns.messages:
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

    ns, positional, unknown_flags = _GIT_PUSH_PARSER.parse_tokens(rest)
    if (ns.no_verify or any(_is_no_verify_flag(t) for t in unknown_flags)) and not is_check_skipped("no-verify"):
        return HookDecision(
            action="block",
            check_id="no-verify",
            reason="Blocked: `git push --no-verify` bypasses repo push hooks (AGENTS.md policy).",
        )

    if ns.dry_run or not in_bmad or is_check_skipped("main-push"):
        return None
    if os.environ.get("BMAD_ALLOW_MAIN_PUSH") == "1":
        return None

    if ns.push_all:
        return HookDecision(
            action="block",
            check_id="main-push",
            reason="Blocked: `git push --all/--branches/--mirror` can push `main` (AGENTS.md policy). Push your feature branch explicitly.",
        )

    branch = _current_branch(target_cwd)
    has_repo_flag = ns.repo is not None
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

    remote = ns.repo if has_repo_flag else (positional[0] if positional else _default_push_remote(target_cwd, branch))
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

    ns_top, group, after_group = _GH_GLOBAL_PARSER.parse_prefix(tokens[1:])
    if group != "pr":
        return None, [], ns_top.repo
    ns_pr, sub, rest = _GH_GLOBAL_PARSER.parse_prefix(after_group)
    explicit_repo = ns_pr.repo if ns_pr.repo is not None else ns_top.repo
    if sub in ("create", "edit"):
        return sub, rest, explicit_repo
    return None, [], explicit_repo


def _check_gh_pr(tokens: list[str], target_cwd: Path, in_bmad: bool) -> tuple[bool, HookDecision | None]:
    sub, rest, explicit_repo = _parse_gh_pr(tokens)
    if sub is None:
        return False, None

    ns, _positionals, _unknown = _GH_PR_PARSER.parse_tokens(rest)
    if ns.repo is not None:
        explicit_repo = ns.repo
    base_branch = ns.base

    # Explicit `-R` / `--repo` takes precedence over `cwd` when deciding whether this PR targets BMAD-METHOD.
    pr_in_bmad = _is_bmad_github_repo_slug(explicit_repo) if explicit_repo is not None else in_bmad

    if not is_check_skipped("attribution"):
        for text in ns.texts:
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
            nv_ns, _, nv_unknown = _GIT_NO_VERIFY_PARSER.parse_tokens(rest)
            if (
                _hooks_path_override(config_overrides)
                or nv_ns.no_verify
                or any(_is_no_verify_flag(t) for t in nv_unknown)
            ):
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
