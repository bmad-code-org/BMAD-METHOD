#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# ///
"""scan_scripts: lint a skill's scripts/*.py for the repository's script conventions.

Rules, each a `rule` value in the findings:
  pep723-missing   no `# /// script` inline metadata block; `uv run` needs it to pick dependencies
  pep723-floor     the block has no requires-python, or its floor is below 3.11
  test-missing     no test_<name>.py (hyphens as underscores) in the skill's folder under tests/ at the root
                   holding it (the first folder above with .git or _bmad/, mirroring the skill's path below
                   skills/), nor in the skill's own scripts/tests/; an exact copy (line endings aside)
                   of the memory-agent shape's wake.py, init-sanctum.py or frontmatter.py is tested in Toolsmith and never flagged
  network-call     imports a network module (urllib.request, requests, httpx, socket, http.client, aiohttp);
                   a skill script should work offline unless its docstring says why it cannot
  model-id         a string literal naming a model id (claude-*, gpt-*, gemini-*); users run any model,
                   so a script never hardcodes or validates against one
  custom-io        a string literal naming `_bmad/custom` or a `.user.toml` file; resolve_customization.py reads
                   overrides and the bmad-customize skill writes them, so a skill's own script touches neither.
                   Not flagged in those two owners (the `bmad` and `bmad-customize` skills), nor in a literal
                   with whitespace, a message that names the path for the user
  argparse-missing a script with an `if __name__ == "__main__":` entry point that imports none of argparse,
                   click or typer, so it has no --help for the agent to read; a module only imported by its
                   siblings is not flagged, nor one whose entry point only refuses to run
                   (`sys.exit("...")` or `raise SystemExit("...")` with a message)
  syntax-error     the file does not parse

A shebang is optional. Only scripts/*.py is linted.

Usage:
  scan_scripts.py <skill-folder>

Output, one JSON object on stdout:
  {"skill": str, "scripts": [{"path", "has_pep723", "floor", "has_test", "has_argparse", "copy_of" (copies only)}, ...],
   "findings": [{"path", "line", "rule", "text", "fix"}, ...]}
Exit 0 when clean, 1 when there are findings, 2 on a usage error.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
import tomllib
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from scan_paths import project_mirror  # noqa: E402

FLOOR = (3, 11)
SKILL_ROOT = Path(__file__).resolve().parent.parent
# Copied byte for byte from Toolsmith's shape assets into skills; their canonical tests live elsewhere.
COPIED_SCRIPTS = (
    "shapes/memory-agent/assets/wake-template.py",
    "shapes/memory-agent/assets/init-sanctum-template.py",
    "shapes/memory-agent/assets/frontmatter-template.py",
)
PEP723_RE = re.compile(r"^# /// script[ \t]*\n(?P<body>(?:^#(?: .*|[ \t]*)\n)*?)^# ///[ \t]*$", re.MULTILINE)
SPEC_CLAUSE_RE = re.compile(r"^\s*(>=|~=|>|==)\s*(\d+)\.(\d+)(?:\.(?:\d+|\*))?\s*$")
# Pieces are joined so this file's own literals do not match the rule.
CUSTOM_IO_RE = re.compile("|".join([r"_bmad/" + "custom", r"\.user\." + "toml"]))
NETWORK_MODULES = {"urllib.request", "requests", "httpx", "socket", "http.client", "aiohttp"}
# The skills that read and write customization overrides, so custom-io is their job, not a finding.
CUSTOMIZATION_OWNERS = {"bmad", "bmad-customize"}
# A model id carries a version digit; "claude-code" is a product name, not a model.
MODEL_ID_RE = re.compile(r"\b(?:claude|gpt|gemini)-(?:[a-z]+-)*\d[a-z0-9.-]*\b", re.IGNORECASE)


def finding(path: str, line: int, rule: str, text: str, fix: str) -> dict:
    return {"path": path, "line": line, "rule": rule, "text": text.strip()[:200], "fix": fix}


def pep723_floor(content: str) -> tuple[bool, str | None]:
    """Return (has_block, requires-python value or None), parsing the PEP 723 TOML block."""
    normalized = content.replace("\r\n", "\n").replace("\r", "\n")
    match = PEP723_RE.search(normalized)
    if not match:
        return False, None
    body_lines = [line[2:] if line.startswith("# ") else line[1:] for line in match.group("body").splitlines()]
    try:
        meta = tomllib.loads("\n".join(body_lines))
    except tomllib.TOMLDecodeError:
        return True, None
    req = meta.get("requires-python")
    return True, req if isinstance(req, str) else None


def floor_ok(requires: str) -> bool:
    for clause in requires.split(","):
        match = SPEC_CLAUSE_RE.match(clause)
        if not match:
            continue
        op, major, minor = match.group(1), int(match.group(2)), int(match.group(3))
        if op in (">=", "~=", "==", ">") and (major, minor) >= FLOOR:
            return True
    return False


def scan_ast(tree: ast.AST, rel: str, custom_io: bool = True) -> list[dict]:
    findings = []
    docstring = tree.body[0].value if tree.body and isinstance(tree.body[0], ast.Expr) else None
    for node in ast.walk(tree):
        if node is docstring:
            continue
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            names = [node.module] + [f"{node.module}.{alias.name}" for alias in node.names]
        for name in names:
            if name in NETWORK_MODULES or name.split(".")[0] in {"requests", "httpx", "socket", "aiohttp"}:
                findings.append(
                    finding(rel, node.lineno, "network-call", name, "work offline, or say in the docstring why not")
                )
                break
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if custom_io and CUSTOM_IO_RE.search(node.value) and not any(c.isspace() for c in node.value):
                findings.append(
                    finding(
                        rel,
                        node.lineno,
                        "custom-io",
                        node.value,
                        "drop it: resolve_customization.py reads overrides and the bmad-customize skill writes them",
                    )
                )
            match = MODEL_ID_RE.search(node.value)
            if match:
                findings.append(
                    finding(
                        rel, node.lineno, "model-id", match.group(0), "take the model from the caller, never a list"
                    )
                )
    return findings


def imports_any(tree: ast.AST, modules: set[str]) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import) and any(alias.name.split(".")[0] in modules for alias in node.names):
            return True
        if isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in modules:
            return True
    return False


def _is_win32_reconfigure_guard(stmt: ast.stmt) -> bool:
    """Standard `if sys.platform == "win32": sys.std*.reconfigure(...)` boilerplate inside __main__."""
    if not isinstance(stmt, ast.If) or stmt.orelse or not isinstance(stmt.test, ast.Compare):
        return False
    if len(stmt.test.ops) != 1 or not isinstance(stmt.test.ops[0], ast.Eq) or len(stmt.test.comparators) != 1:
        return False
    left, right = stmt.test.left, stmt.test.comparators[0]
    is_platform = (
        isinstance(left, ast.Attribute)
        and isinstance(left.value, ast.Name)
        and left.value.id == "sys"
        and left.attr == "platform"
        and isinstance(right, ast.Constant)
        and right.value == "win32"
    )
    if not is_platform or not stmt.body:
        return False
    for inner in stmt.body:
        if not (isinstance(inner, ast.Expr) and isinstance(inner.value, ast.Call)):
            return False
        func = inner.value.func
        if not (isinstance(func, ast.Attribute) and func.attr == "reconfigure"):
            return False
    return True


def is_refusal(stmt: ast.stmt) -> bool:
    """`sys.exit("...")`, `exit("...")` or `raise SystemExit("...")`: a library that will not run on its own."""
    call = stmt.exc if isinstance(stmt, ast.Raise) else stmt.value if isinstance(stmt, ast.Expr) else None
    if not isinstance(call, ast.Call) or call.keywords or len(call.args) != 1:
        return False
    func = call.func
    if isinstance(stmt, ast.Raise):
        ok_func = isinstance(func, ast.Name) and func.id == "SystemExit"
    else:
        ok_func = (isinstance(func, ast.Name) and func.id == "exit") or (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "sys"
            and func.attr == "exit"
        )
    arg = call.args[0]
    return ok_func and isinstance(arg, ast.Constant) and isinstance(arg.value, str)


def has_entry_point(tree: ast.Module) -> bool:
    for node in tree.body:
        if (
            isinstance(node, ast.If)
            and isinstance(node.test, ast.Compare)
            and len(node.test.ops) == 1
            and isinstance(node.test.ops[0], ast.Eq)
            and len(node.test.comparators) == 1
        ):
            sides = (node.test.left, node.test.comparators[0])
            has_name = any(isinstance(s, ast.Name) and s.id == "__name__" for s in sides)
            has_main = any(isinstance(s, ast.Constant) and s.value == "__main__" for s in sides)
            if has_name and has_main:
                is_refusal_only = any(is_refusal(s) for s in node.body) and all(
                    is_refusal(s) or _is_win32_reconfigure_guard(s) for s in node.body
                )
                if not is_refusal_only:
                    return True
    return False


def lf_bytes(path: Path) -> bytes:
    return path.read_bytes().replace(b"\r\n", b"\n")


def shape_scripts() -> dict[bytes, str]:
    """The copied scripts by content, line endings normalized."""
    out: dict[bytes, str] = {}
    for rel in COPIED_SCRIPTS:
        p = SKILL_ROOT / rel
        if p.is_file():
            try:
                out[lf_bytes(p)] = rel
            except OSError:
                continue
    return out


def scan_script(
    path: Path,
    scripts_dir: Path,
    copies: dict[bytes, str],
    tests_dir: Path | None,
    tests_rel: str = "",
    custom_io: bool = True,
) -> tuple[dict, list[dict]]:
    rel = f"scripts/{path.name}"
    name = f"test_{path.stem.replace('-', '_')}.py"
    has_test = any(d is not None and (d / name).is_file() for d in (tests_dir, scripts_dir / "tests"))
    try:
        content = path.read_text(encoding="utf-8-sig", errors="replace")
        raw_bytes = lf_bytes(path)
    except OSError as err:
        info = {"path": rel, "has_pep723": False, "floor": None, "has_test": has_test, "has_argparse": False}
        return info, [finding(rel, 1, "syntax-error", str(err), "make the script readable")]
    has_block, requires = pep723_floor(content)
    info = {
        "path": rel,
        "has_pep723": has_block,
        "floor": requires,
        "has_test": has_test,
        "has_argparse": False,
    }
    copy_of = copies.get(raw_bytes)
    if copy_of:
        info["copy_of"] = copy_of
    findings = []
    if not has_block:
        findings.append(
            finding(rel, 1, "pep723-missing", path.name, 'add `# /// script` with requires-python = ">=3.11"')
        )
    elif requires is None or not floor_ok(requires):
        findings.append(finding(rel, 1, "pep723-floor", requires or "(none)", 'set requires-python = ">=3.11"'))
    if not info["has_test"] and not copy_of:
        where = tests_rel or "scripts/tests"
        findings.append(finding(rel, 1, "test-missing", path.name, f"add {where}/{name} (unittest)"))
    try:
        tree = ast.parse(content)
    except SyntaxError as err:
        findings.append(finding(rel, err.lineno or 1, "syntax-error", str(err.msg), "fix the syntax"))
        return info, findings
    info["has_argparse"] = imports_any(tree, {"argparse"})
    if not imports_any(tree, {"argparse", "click", "typer"}) and has_entry_point(tree):
        findings.append(finding(rel, 1, "argparse-missing", path.name, "parse arguments with argparse"))
    findings.extend(scan_ast(tree, rel, custom_io))
    return info, findings


def scan_scripts(skill_root: Path) -> dict:
    skill_root = skill_root.resolve()
    scripts_dir = skill_root / "scripts"
    scripts: list[dict] = []
    findings: list[dict] = []
    mirror = project_mirror(skill_root)
    tests_dir = mirror[0] / "tests" / mirror[1] if mirror else None
    tests_rel = (Path("tests") / mirror[1]).as_posix() if mirror else ""
    if scripts_dir.is_dir():
        copies = shape_scripts()
        for path in sorted((p for p in scripts_dir.glob("*.py") if p.is_file()), key=lambda p: p.as_posix()):
            info, found = scan_script(
                path, scripts_dir, copies, tests_dir, tests_rel, skill_root.name not in CUSTOMIZATION_OWNERS
            )
            scripts.append(info)
            findings.extend(found)
    findings.sort(key=lambda f: (f["path"], f["line"], f["rule"]))
    return {"skill": skill_root.name, "scripts": scripts, "findings": findings}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("skill", type=Path, help="skill folder to scan")
    args = p.parse_args(argv)
    if not args.skill.is_dir():
        p.error(f"not a directory: {args.skill}")
    result = scan_scripts(args.skill)
    print(json.dumps(result, indent=2))
    return 1 if result["findings"] else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main())
