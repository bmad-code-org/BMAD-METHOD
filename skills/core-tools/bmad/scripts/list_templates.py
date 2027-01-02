#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7", "markdown-it-py>=3,<5"]
# ///
"""Discover and resolve facilitation templates.

Sources are project, configured and caller libraries, skill assets, then modules.
The first base per ID wins. Apply extensions from low priority to high, in filename
order within each source. An override names an existing field or H2 to replace.
Network access is needed only for remote libraries and their declared resources.

--brief lists choices. --template ID selects the effective offering. --exact FILE
or URL pins a base. Use --with-extensions for discovery or repeat --extension
in recorded order to reopen just those files.
--resolve returns its assembled Markdown, guidance and contextual links in memory.
--merge PATH materializes that same Markdown for authorized document work.
"""

from __future__ import annotations

import argparse
import json
import re
import stat
import subprocess
import sys
from pathlib import Path
from threading import Timer
from urllib.parse import quote, urljoin, urlsplit
from urllib.parse import unquote as url_unquote
from urllib.request import HTTPRedirectHandler, Request, build_opener

from markdown_it import MarkdownIt

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.

import bmod_utils  # noqa: E402
import frontmatter  # noqa: E402

GITHUB = re.compile(
    r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/@]+?)(?:\.git)?"
    r"(?:/(?:tree|blob)/(?P<tree_ref>[^/@]+)(?:/(?P<path>[^@]*?))?)?/?(?:@(?P<ref>[^/]+))?/?$"
)
MODULE_FOLDER = "doc-templates"
PROJECT_LIBRARY = "_bmad/custom/facilitate-templates"
LABEL_ACRONYMS = frozenset(
    {"api", "ai", "faq", "kpi", "okr", "qa", "rfc", "rfp", "seo", "sla", "slo", "tco", "ui", "ux"}
)
FIELDS = (
    "version", "label", "description", "not_for", "category", "agents", "facilitation_order", "guidance", "rubric", "methods", "output", "style",
    "layout", "view", "mode", "order", "companions", "forbid_id_prefixes", "lint",
)  # fmt: skip
LIST_FIELDS = ("agents", "companions", "forbid_id_prefixes", "facilitation_order")
MODES = ("freeform", "step-by-step", "fast")
VIEWS = ("offer", "always", "never")
ALLOWED = {"mode": MODES, "view": VIEWS, "order": ("fixed",)}
_BLOCKS = MarkdownIt("commonmark").disable("inline")
NOT_REQUIRED = re.compile(r"^\s*<!--\s*(optional|include when)\b", re.IGNORECASE)
BUILT = re.compile(r"^\s*<!--\s*built\s*:", re.IGNORECASE)
TIMEOUT = 30
GUIDANCE_LIMIT = 16
READ_LIMIT = bmod_utils.READ_LIMIT


class _DirectOnly(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Use a direct Markdown URL without redirects.")


def _read_text(stream) -> str:
    raw = stream.read(READ_LIMIT + 1)
    if len(raw) > READ_LIMIT:
        raise ValueError(f"Resource exceeds the {READ_LIMIT} byte limit.")
    return raw.decode("utf-8-sig")


def read_fields(text: str) -> dict:
    """A file's frontmatter fields, empty when it has none or they are not YAML."""
    try:
        return frontmatter.load(frontmatter.split(text)[0])
    except ValueError:
        return {}


def scalar(meta: dict, key: str, default: str | None = "") -> str | None:
    """The field's text, or default when it is absent or not text."""
    value = meta.get(key)
    return value if isinstance(value, str) else default


def run_gh(args: list[str]) -> str:
    with subprocess.Popen(["gh", "api", *args], stdout=subprocess.PIPE) as proc:
        timer = Timer(TIMEOUT, proc.kill)
        timer.start()
        try:
            text = _read_text(proc.stdout)
            if proc.wait():
                raise ValueError("GitHub API request failed or timed out.")
            return text
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()


def fetch_url(url: str) -> str:
    request = Request(url, headers={"User-Agent": "bmad-list-templates"})
    open_url = build_opener(_DirectOnly).open
    with open_url(request, timeout=TIMEOUT) as response:
        return _read_text(response)


def github_files(m: re.Match) -> list[tuple[str, str]]:
    ref = m.group("ref") or m.group("tree_ref")
    query = f"?ref={quote(ref, safe='')}" if ref else ""
    repo = f"repos/{m.group('owner')}/{m.group('repo')}/contents"
    path = url_unquote(m["path"] or "")
    if ".." in path.split("/") or "\\" in path:
        raise ValueError("Invalid GitHub file path.")

    def blob(name: str, revision: str) -> str:
        return f"https://github.com/{m['owner']}/{m['repo']}/blob/{revision}/{quote(name)}"

    endpoint = f"{repo}/{quote(path)}{query}"
    if "/blob/" in m[0] and path.endswith(".md"):
        return [(blob(path, ref), run_gh(["-H", "Accept: application/vnd.github.raw", endpoint]))]
    listing = json.loads(run_gh([endpoint]))
    if isinstance(listing, list):
        listing = [e for e in listing if not e["name"].casefold().endswith(".draft.md")]
    else:
        listing = [listing]
    entries = [e for e in listing if e["type"] == "file" and e["name"].endswith(".md")]
    if any(not GITHUB.fullmatch(e.get("html_url") or "") for e in entries):
        raise ValueError("Invalid GitHub library entry.")
    return [
        (
            blob(e["path"], ref) if ref else e["html_url"],
            run_gh(["-H", "Accept: application/vnd.github.raw", f"{repo}/{quote(e['path'])}{query}"]),
        )
        for e in entries
    ]


def _mode(path: Path) -> int:
    """Keep access failures distinct from absence even on hosts where Path.exists() hides both."""
    try:
        return path.stat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        return 0


def _markdown_files(path: Path) -> list[Path]:
    if not stat.S_ISDIR(_mode(path)):
        return [path]
    # glob() silently returns no matches on a denied directory read.
    return sorted(file for file in path.iterdir() if file.match("*.md"))


def _local_input(file: Path, library: Path) -> Path:
    if file != library and not file.resolve().is_relative_to(library.resolve()):
        raise ValueError(f"{file} resolves outside the library")
    return file


def read_source(source: str) -> list[tuple[str, str]]:
    """(file, text) for each markdown file a source holds."""
    if "://" not in source:
        try:
            path = Path(source).expanduser()
        except RuntimeError as e:
            raise OSError(str(e)) from e
        return [(str(f), _local_input(f, path).read_text(encoding="utf-8-sig")) for f in _markdown_files(path)]
    if urlsplit(source).scheme not in ("https", "http") or not urlsplit(source).hostname:
        raise ValueError("Use an HTTP or HTTPS Markdown URL.")
    m = GITHUB.fullmatch(urlsplit(source)._replace(query="", fragment="").geturl())
    if m:
        return github_files(m)
    if urlsplit(source).path.endswith(".md"):
        return [(source, fetch_url(source))]
    raise ValueError("a plain URL cannot be listed; point at one .md file or name a tool")


def beside(file: str, value: str) -> str:
    """`value`, a path relative to `file`, made usable from anywhere. A bare name stays a name."""
    if (
        not value
        or "://" in value
        or value.startswith(("{", "~"))
        or Path(value).is_absolute()
        or not Path(value).suffix
    ):
        return value
    return urljoin(file, value) if "://" in file else str(Path(file).parent / value)


COMMAND_RUNNERS = frozenset({
    "uv", "python", "python3", "py", "node", "npx", "bash", "sh", "zsh", "fish",
    "pwsh", "powershell", "ruby", "perl", "deno", "bun", "go", "cargo", "make",
    "just", "ruff", "pytest", "npm", "pnpm", "yarn", "cmd",
})  # fmt: skip
LINT_SCRIPT_SUFFIXES = frozenset({".py", ".sh", ".bash", ".zsh", ".js", ".mjs", ".cjs", ".ts", ".rb", ".pl", ".ps1"})


def is_lint_script_path(value: str, base_file: str = "") -> bool:
    """Whether `value` names a local/URL script path rather than a shell command string."""
    if not value or "://" in value or value.startswith("{") or not Path(value).suffix:
        return False
    if any(ch in value for ch in ('"', "'", "{", "}", "|", ";", "&")) or re.search(r"\s--?[A-Za-z0-9]", value):
        return False
    if not any(c.isspace() for c in value):
        return True
    if base_file and "://" not in base_file and (Path(base_file).parent / value).is_file():
        return True
    try:
        if Path(value).expanduser().is_file():
            return True
    except (RuntimeError, OSError):
        pass
    first = value.split(None, 1)[0].lower()
    if first in COMMAND_RUNNERS:
        return False
    return Path(value).suffix.lower() in LINT_SCRIPT_SUFFIXES or "/" in value or "\\" in value


def beside_lint(file: str, value: str) -> str:
    """Resolve `lint:` relative to `file` when it is a script path; leave command strings verbatim."""
    if not is_lint_script_path(value, base_file=file):
        return value
    return beside(file, value)


def module_libraries(roots: list[str] | bmod_utils.Scan, folder_name: str = MODULE_FOLDER) -> list[str]:
    """Use the same first-root module records as help, including grouped source checkouts."""
    found = bmod_utils.scan([Path(root).expanduser() for root in roots]) if isinstance(roots, list) else roots
    relative = bmod_utils.safe_skill_relative(folder_name)
    if not relative:
        raise ValueError("Choose a relative module template folder.")
    paths = []
    for module in found.modules:
        library = module.folder / relative
        if not library.resolve().is_relative_to(module.folder.resolve()):
            raise ValueError(f"Template folder escapes the installed module: {library}")
        if stat.S_ISDIR(_mode(library)):
            paths.append(str(library))
    return paths


def template_module(file: str, found: bmod_utils.Scan, folder: str = MODULE_FOLDER) -> bmod_utils.Module | None:
    """Only the installed base's location establishes ownership, even for an exact pin."""
    if "://" in file:
        return None
    library = Path(file).expanduser().resolve().parent
    relative = bmod_utils.safe_skill_relative(folder)
    if relative:
        for module in found.modules:
            if (module.folder / relative).resolve() == library and library.is_relative_to(module.folder.resolve()):
                return module
    if library.name == "assets":
        return bmod_utils.skill_module(found, library.parent)
    return None


def listed(value: object) -> list[str]:
    """A YAML list's text items; anything else is no list."""
    return [item.strip() for item in value if isinstance(item, str) and item.strip()] if isinstance(value, list) else []


def unreadable_order(meta: dict) -> bool:
    """Whether the file has a `facilitation_order` key that is not a list of ids."""
    return "facilitation_order" in meta and not listed(meta["facilitation_order"])


def section_id(heading: str) -> str:
    """A heading's id: lowercase, punctuation dropped, spaces as hyphens, as its anchor is built."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def sections(text: str) -> list[tuple[str, bool]]:
    """Each `##` heading outside code fences, the table of contents left out, as its id and
    whether its first comment marks it not required."""
    return [(i, bool(NOT_REQUIRED.match(comment))) for i, comment in first_comments(text)]


def built_ids(text: str) -> list[str]:
    """The ids of the sections whose first comment starts `built:`, assembled from the others."""
    return [i for i, comment in first_comments(text) if BUILT.match(comment)]


def first_comments(text: str) -> list[tuple[str, str]]:
    """Each `##` heading outside code fences, the table of contents left out, as its id and the
    first line of its first comment, empty when it has none."""
    return [
        (section_id(title), comment)
        for _, title, comment in _headings(text)
        if section_id(title) != "table-of-contents"
    ]


def section_ids(text: str) -> list[str]:
    """The ids of a file's `##` headings outside code fences, the table of contents left out."""
    return [i for i, _ in sections(text)]


def order_problems(
    order: list[str], required_headings: list[str], known: list[str], built: list[str] = (), placed: list[str] = ()
) -> list[str]:
    """What is wrong with a facilitation order against the headings it must cover. `placed` are the
    sections an extension appended, whose comments place them, so their position proves nothing."""
    ids = [entry.rstrip("?") for entry in order]
    problems = [
        f"`{entry}`: drop the `?`; a section's comment says whether it is required"
        for entry in order
        if entry.endswith("?")
    ]
    problems += [f"`{i}` is listed twice" for i in sorted({i for i in ids if ids.count(i) > 1})]
    problems += [f"`{i}` names no heading" for i in dict.fromkeys(ids) if i not in known]
    problems += [f"heading `{h}` is not listed" for h in dict.fromkeys(required_headings) if h not in ids]
    for n, i in enumerate(ids):
        later = next((j for j in ids[n + 1 :] if j not in built and j not in placed), None)
        if i in built and later:
            problems.append(f"`{i}` is built from the other sections but is taken up before `{later}`")
    return problems


def format_label(template_id: str) -> str:
    """Derive a plain-English display label from a kebab-case template id."""
    words = [
        part.upper() if part.lower() in LABEL_ACRONYMS else part.capitalize() for part in template_id.split("-") if part
    ]
    return " ".join(words) or template_id


PATH_KEYS = ("guidance", "rubric", "methods", "style", "layout")
BRIEF = ("id", "label", "description", "not_for", "category", "agents", "output")
IDENTIFIER = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
READ_ERRORS = (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError)


def _headings(text: str):
    """Yield top-level ## headings and their first comments, preserving source line offsets."""
    blocks = _BLOCKS.parse(text)
    start, title, first = None, "", ""
    for i, block in enumerate(blocks):
        if block.level:
            continue
        if block.type == "heading_open" and block.markup == "##":
            heading = blocks[i + 1].content
            if not heading:
                continue
            if start is not None:
                yield start, title, first
            start, title, first = block.map[0], heading, ""
        elif not first and block.type == "html_block" and block.content.lstrip().startswith("<!--"):
            first = block.content.partition("\n")[0]
    if start is not None:
        yield start, title, first


def _parts(file: str, text: str) -> dict[str, list[tuple[str, str]]]:
    """Keep the origin of each contributed fragment, including the unsectioned opening."""
    lines = text.splitlines()
    result = {}
    start, name = 0, ""
    for line, heading, _ in _headings(text):
        result[name] = [(file, "\n".join(lines[start:line]).strip("\n"))]
        if heading in result:
            raise ValueError(f"{file}: duplicate heading `{heading}`. Give each H2 a distinct name.")
        start, name = line + 1, heading
    result[name] = [(file, "\n".join(lines[start:]).strip("\n"))]
    return result


def _check_options(file: str, meta: dict) -> None:
    for name, choices in ALLOWED.items():
        if meta.get(name) and meta[name] not in choices:
            raise ValueError(f"{file}: set `{name}` to one of {', '.join(choices)}.")


def _check_metadata(file: str, meta: dict, content: str) -> None:
    if ("template" in meta) == ("extends" in meta):
        raise ValueError(f"{file}: declare exactly one of `template` or `extends`.")
    key = "template" if "template" in meta else "extends"
    if not IDENTIFIER.fullmatch(scalar(meta, key)):
        raise ValueError(f"{file}: use a nonempty kebab-case ID for `{key}`.")
    if key == "template":
        if not scalar(meta, "description").strip() or not content.strip():
            raise ValueError(f"{file}: supply a description and a nonempty Markdown body.")
        if "override" in meta:
            raise ValueError(f"{file}: use `override` only with `extends`.")
    for key in ("override", "agents", "companions", "forbid_id_prefixes"):
        if key in meta and (not isinstance(meta[key], list) or len(listed(meta[key])) != len(meta[key])):
            raise ValueError(f"{file}: `{key}` must be a list of names.")
    for key in (*FIELDS, "capture"):
        if key not in LIST_FIELDS and key in meta and not isinstance(meta[key], str):
            raise ValueError(f"{file}: supply text for `{key}`.")
    order = meta.get("facilitation_order")
    if isinstance(order, list) and len(listed(order)) != len(order):
        raise ValueError(f"{file}: list only nonempty section IDs in `facilitation_order`.")
    if "description" in meta and not scalar(meta, "description").strip():
        raise ValueError(f"{file}: supply a nonempty description.")
    if "extends" in meta:
        _check_options(file, meta)
        if unreadable_order(meta):
            raise ValueError(f"{file}: `facilitation_order` must be a list of section ids.")
    if "guidance" in meta and not meta["guidance"].strip():
        raise ValueError(f"{file}: provide a path for required `guidance`.")


def _legacy_document(meta: dict, body: str) -> bool:
    """Recognize the blank document scaffold, never just a destination or a topic heading."""
    return (
        meta.get("status") == "draft"
        and all(meta.get(key) == "" for key in ("title", "created", "updated"))
        and "# {title}" in body.splitlines()
        and bool(section_ids(body))
    )


def _combine(base, patches, legacy):
    file, raw, text = base
    meta = dict(raw)
    origins = dict.fromkeys(meta, file)
    sections = _parts(file, text)
    replaced = {}
    for source, path, patch, content in patches:
        _check_metadata(path, patch, content)
        additions = _parts(path, content)
        overrides = listed(patch.get("override"))
        if len(overrides) != len(set(overrides)):
            raise ValueError(f"{path}: list each `override` target only once.")
        # Earlier document extensions set steering fields directly. Still reject
        # conflicts at equal priority and check the resulting order at activation.
        if legacy and "override" not in patch:
            overrides = [k for k in FIELDS if k in meta and k in patch]
        for target in overrides:
            field = target in meta and target in patch and target not in ("template", "extends", "override")
            section = target in sections and target in additions and bool(additions[target][0][1].strip())
            if field == section or (target in sections and target in meta):
                raise ValueError(f"{path}: `override` needs one existing target and a replacement for `{target}`.")
            if conflict := replaced.get((source, target)):
                raise ValueError(f"{path}: conflicting override of `{target}` with {conflict}. Keep one replacement.")
            replaced[source, target] = path
        for key, value in patch.items():
            if key in ("extends", "override"):
                continue
            if key in meta and key not in overrides:
                raise ValueError(
                    f"{path}: `{key}` already set in {origins[key]}. Add `override: [{key}]` to replace it."
                )
            meta[key], origins[key] = value, path
        for name, pieces in additions.items():
            if name in overrides:
                sections[name] = pieces
            else:
                sections.setdefault(name, []).extend(pieces)
    return meta, origins, sections


def _outputs(file: str, items: object) -> list[dict]:
    if not isinstance(items, list) or not items:
        raise ValueError(f"{file}: `outputs` must list at least one artifact.")
    result, paths = [], set()
    for i, entry in enumerate(items):
        if not isinstance(entry, dict) or set(entry) - {"path", "definition", "when"}:
            raise ValueError(f"{file}: outputs[{i}] needs a path and optional definition or when.")
        path = scalar(entry, "path").strip()
        key = path.casefold()
        if (
            not path
            or "\\" in path
            or ":" in path
            or any(p in ("", ".", "..", ".bmad-save.lock") for p in key.split("/"))
            or key in paths
            or any(key.startswith(other + "/") or other.startswith(key + "/") for other in paths)
        ):
            raise ValueError(
                f"{file}: outputs[{i}].path `{path}` must be a distinct relative file path without reserved names or file/directory conflicts."
            )
        paths.add(key)
        item = {"path": path}
        if "when" in entry:
            if not i or not scalar(entry, "when").strip():
                raise ValueError(f"{file}: keep the primary output unconditional and give each condition text.")
            item["when"] = entry["when"]
        if "definition" in entry:
            if not scalar(entry, "definition").strip():
                raise ValueError(f"{file}: provide a resource path in outputs[{i}].definition.")
            item["definition"] = resource(file, entry["definition"])
        result.append(item)
    return result


def _assemble(base, patches, source: str) -> dict:
    file, raw, content = base
    _check_metadata(*base)
    legacy = _legacy_document(raw, content)
    meta, origins, parts = _combine(base, patches, legacy)
    # A 7.3 extension could remove base sections by supplying a shorter order.
    # Explicit overrides and new outlines require complete orders.
    removed = []
    if legacy and meta.get("facilitation_order"):
        for _, path, patch, _ in patches:
            if path == origins["facilitation_order"] and "override" not in patch:
                retained = set(listed(meta["facilitation_order"]))
                removed = [name for name in section_ids(content) if name not in retained]
                parts = {name: entries for name, entries in parts.items() if section_id(name) not in removed}
    outputs = _outputs(origins["outputs"], meta["outputs"]) if "outputs" in meta else []
    if "Output" in parts and not any(text.strip() for _, text in parts["Output"]):
        raise ValueError(f"{parts['Output'][0][0]}: describe the output under `## Output` or omit the heading.")
    available = bool(legacy or outputs or "Output" in parts)
    capture = meta.get("capture", "artifact" if available else "none")
    if capture not in ("none", "chat", "artifact") or (capture == "artifact" and not available):
        raise ValueError(
            f"{origins.get('capture', file)}: use `capture` none, chat or artifact with an output definition."
        )
    values = {k: listed(meta.get(k)) if k in LIST_FIELDS else scalar(meta, k) for k in FIELDS}
    for key in PATH_KEYS:
        if key in meta:
            values[key] = resource(origins[key], meta[key]) if key == "guidance" else beside(origins[key], meta[key])
    if "lint" in meta:
        values["lint"] = beside_lint(origins["lint"], scalar(meta, "lint"))
    values["label"] = values["label"] or format_label(raw["template"])
    fragments = []
    for name, entries in parts.items():
        if name:
            fragments.append((entries[0][0], f"## {name}"))
        fragments.extend((owner, text) for owner, text in entries if text)
    body = "\n\n".join(text for _, text in fragments)
    order, problems = values["facilitation_order"], []
    if order:
        known = section_ids(body)
        placed = []
        if patches:
            # Auto-place additions from patches without an order.
            explicit = set(section_ids(content))
            for _, _, patch, text in patches:
                if "facilitation_order" in patch:
                    explicit.update(section_ids(text))
            for section in known:
                if section not in order and section not in explicit:
                    order.append(section)
                    placed.append(section)
        problems = order_problems(order, known, known, built_ids(body), placed)
    if unreadable_order(meta):
        problems.append("`facilitation_order` must be a list of section ids, such as `[problem, scope]`")
    return {
        "id": raw["template"],
        **values,
        "file": file,
        "source": source,
        "capture": capture,
        "legacy_document": legacy,
        "outputs": outputs,
        "extensions": [entry[1] for entry in patches],
        "removed": removed,
        "order_problems": problems.copy(),
        "_order_errors": problems,
        "origins": {
            "fields": origins,
            "sections": {name: [path for path, text in entries if text or name] for name, entries in parts.items()},
        },
        "_meta": meta,
        "_fragments": fragments,
        "_body": body,
    }


def _identity(path: str) -> str:
    return path if "://" in path else str(Path(path).expanduser().resolve())


def _pin_path(path: str, project: Path | None) -> str:
    """Keep local pins portable when the project moves."""
    if "://" in path:
        return path
    local = Path(path).expanduser().resolve()
    if project and local.is_relative_to(project):
        return local.relative_to(project).as_posix()
    return local.as_posix()


def _check_destination(out: Path, item: dict, loaded: dict) -> None:
    """Protect selected local inputs, including aliases and hard links."""
    inputs = [item["file"], *item["extensions"]]
    inputs.extend(g["file"] for g in loaded["guidance"])
    inputs.extend(link["target"] for link in loaded["links"])
    inputs.extend(o["definition"] for o in item["outputs"] if "definition" in o)
    inputs.extend(absolute(item[k]) for k in PATH_KEYS if item.get(k) and Path(item[k]).suffix)
    if is_lint_script_path(item["lint"]):
        inputs.append(absolute(item["lint"]))
    target = out.resolve()
    exists = _mode(target)
    for value in inputs:
        if "://" in value or value.startswith("{"):
            continue
        path = Path(value).resolve()
        if path == target or (exists and _mode(path) and target.samefile(path)):
            raise ValueError("Choose a merge destination separate from the template and its resources.")


def _tool_instruction(value: str) -> bool:
    """Keep legacy lookup instructions distinct from missing folders and Markdown filenames."""
    return (
        (":" in value or value.casefold().startswith(("search ", "use ", "ask ", "look up ", "fetch ")))
        and any(c.isspace() for c in value.strip())
        and "/" not in value
        and "\\" not in value
        and not value.casefold().endswith(".md")
    )


def _files(source: str, errors: list, reader, *, exact: bool):
    if "://" in source:
        if not exact and url_unquote(urlsplit(source).path).split("@")[0].casefold().endswith(".draft.md"):
            return
        yield from read_source(source)
        return
    path = Path(source).expanduser()
    for file in _markdown_files(path):
        if not exact and file.name.casefold().endswith(".draft.md"):
            continue
        try:
            _local_input(file, path)
            if not stat.S_ISREG(_mode(file)):
                raise ValueError("expected a regular file")
            yield str(file), reader(file) if reader else file.read_text(encoding="utf-8-sig")
        except READ_ERRORS as exc:
            errors.append({"source": str(file), "library": source, "reason": f"Cannot read {file}: {exc}"})


def scan(sources: list[str], *, exact: str | None = None, reader=None, implicit=None) -> dict:
    """Index each file once. Select the first base and compose its patches from lowest precedence up."""
    found, extensions, seen, ambiguous = {}, {}, set(), set()
    shadowed, unreachable, tool_sources, orphaned, missing = [], [], [], [], []
    implicit = implicit or {}
    for source in ([exact] if exact else []) + sources:
        try:
            if "://" not in source and not _mode(Path(source).expanduser()):
                if _tool_instruction(source):
                    tool_sources.append(source)
                else:
                    missing.append(source)
                continue
            for file, text in _files(source, unreachable, reader, exact=source == exact):
                # A saved authoring draft can be tried by exact path but never competes for an ID.
                name = url_unquote(urlsplit(file).path) if "://" in file else file
                if source != exact and name.lower().endswith(".draft.md"):
                    continue
                identity = _identity(file)
                # Resolve relative resources beside the same file that a saved pin will reopen.
                if exact:
                    file = identity
                if identity in seen:
                    continue
                seen.add(identity)
                try:
                    header, content = frontmatter.split(text)
                    meta = frontmatter.load(header)
                except ValueError as exc:
                    if text.startswith("---") or source == exact:
                        unreachable.append(
                            {"source": file, "library": source, "reason": f"Fix the frontmatter in {file}: {exc}"}
                        )
                    continue
                if "template" in meta and not IDENTIFIER.fullmatch(scalar(meta, "template")):
                    unreachable.append(
                        {"source": file, "library": source, "reason": f"{file}: use a kebab-case ID in `template`."}
                    )
                    continue
                if "template" in meta and "extends" in meta:
                    unreachable.append(
                        {
                            "source": file,
                            "library": source,
                            "reason": f"{file}: declare only one of `template` or `extends`.",
                        }
                    )
                    if not exact:
                        ambiguous.update(scalar(meta, k) for k in ("template", "extends"))
                    continue
                if "extends" in meta and source != exact:
                    key = scalar(meta, "extends")
                    if not IDENTIFIER.fullmatch(key):
                        unreachable.append(
                            {"source": file, "library": source, "reason": f"{file}: use a kebab-case ID in `extends`."}
                        )
                    else:
                        extensions.setdefault(key, {}).setdefault(source, []).append((source, file, meta, content))
                    continue
                if exact and source != exact:
                    continue
                if "template" not in meta and source != exact:
                    continue
                key = scalar(meta, "template")
                if key in found:
                    kept, original = found[key]
                    if kept == source:
                        unreachable.append(
                            {
                                "source": file,
                                "library": source,
                                "id": key,
                                "reason": f"Duplicate `{key}` in {file} and {original[0]}. Keep one base.",
                            }
                        )
                        ambiguous.add(key)
                    else:
                        agents = listed(meta["agents"]) if "agents" in meta else implicit.get(source) or holding(file)
                        shadowed.append(
                            {"id": key, "file": file, "source": source, "kept": original[0], "agents": agents}
                        )
                    continue
                found[key] = source, (file, meta, content)
        except READ_ERRORS as exc:
            detail = exc.stderr.strip() if isinstance(exc, subprocess.CalledProcessError) and exc.stderr else str(exc)
            unreachable.append({"source": source, "reason": detail})
    templates = []
    for key, (source, base) in found.items():
        groups = extensions.pop(key, {})
        if key in ambiguous:
            continue
        patches = [entry for group in reversed(groups.values()) for entry in group]
        try:
            item = _assemble(base, patches, source)
            if "agents" not in item["_meta"]:
                item["agents"] = implicit.get(source, []) or owners(item, shadowed)
            templates.append(item)
        except ValueError as exc:
            unreachable.append({"source": base[0], "library": source, "reason": str(exc), "id": key})
    if not exact:
        for key, groups in extensions.items():
            for group in groups.values():
                orphaned.extend({"extends": key, "file": e[1], "source": e[0]} for e in group)
    return {
        "templates": templates,
        "shadowed": shadowed,
        "orphaned": orphaned,
        "unreachable": unreachable,
        "missing": missing,
        "tool_sources": tool_sources,
    }


def absolute(value: str) -> str:
    """A local relative path made absolute, so it still resolves from the run folder, with forward
    slashes so no backslash needs escaping in YAML."""
    if not value or "://" in value or value.startswith("{") or not Path(value).suffix:
        return value
    try:
        return Path(value).expanduser().resolve().as_posix()
    except (RuntimeError, OSError):
        return value


def absolute_lint(value: str) -> str:
    """Make a script-path `lint:` absolute; leave command strings verbatim."""
    if not is_lint_script_path(value):
        return value
    return absolute(value)


def resource(file: str, value: str) -> str:
    """Resolve a declared file beside its author, independently of the eventual output directory."""
    if "://" in file:
        if value.strip().startswith(("~", "{")) or "\\" in value:
            raise ValueError(f"{file}: remote resources cannot refer to local paths.")
        target = urljoin(file, value)
        if urlsplit(target).scheme not in ("http", "https") or not urlsplit(target).hostname:
            raise ValueError(f"{file}: use HTTP or HTTPS resources.")
        return target
    if value.startswith("~"):
        return Path(value).expanduser().resolve().as_posix()
    if "://" in value or value.startswith("{"):
        return value
    return (Path(file).parent / value).resolve().as_posix()


def merged(template: dict) -> str:
    """One effective Markdown source, identical for live resolution and materialization."""
    meta = dict(template["_meta"])
    for key in FIELDS:
        if key in meta or key in ("mode", "view", "style", "facilitation_order") and template[key]:
            meta[key] = template[key]
    for key in PATH_KEYS:
        if key in meta:
            meta[key] = absolute(meta[key])
    if "lint" in meta:
        meta["lint"] = absolute_lint(meta["lint"])
    if "outputs" in meta:
        meta["outputs"] = template["outputs"]
    return frontmatter.dump(meta) + "\n" + template["_body"] + "\n"


def _guidance(file: str, path: str, allowed: set[Path | str]) -> list[dict]:
    """Only a declared guidance dependency is followed recursively. Ordinary links remain lazy."""
    library = None if "://" in file else Path(file).parent.resolve()
    seen = {_identity(file)}
    result = []
    remaining = 4 * READ_LIMIT
    while path:
        try:
            if len(result) >= GUIDANCE_LIMIT:
                raise ValueError(f"guidance limit of {GUIDANCE_LIMIT} files exceeded")
            if "://" in file:
                origin, target = urlsplit(file), urlsplit(path)
                if (origin.scheme, origin.netloc) != (target.scheme, target.netloc):
                    raise ValueError("keep remote guidance on the same origin")
                repo, child = GITHUB.fullmatch(file), GITHUB.fullmatch(path)
                if repo or child:
                    if not repo or not child or child.groups()[:3] != repo.groups()[:3] or child["ref"]:
                        raise ValueError("keep guidance in the same repository and revision")
            if library is not None and "://" in path and path not in allowed:
                raise ValueError("approve the remote guidance URL with --allow-resource before fetching it")
            key = _identity(path)
            if key in seen:
                raise ValueError("guidance cycle")
            seen.add(key)
            if "://" in path:
                if GITHUB.fullmatch(path) and ("/blob/" not in path or not path.endswith(".md")):
                    raise ValueError("name a single GitHub Markdown file")
                entries = read_source(path)
                if len(entries) != 1:
                    raise ValueError("name one guidance file")
                path, text = entries[0]
            else:
                local = Path(path).expanduser().resolve()
                if local not in allowed and (library is None or not local.is_relative_to(library)):
                    raise ValueError(
                        "outside the declaring library; explicitly approve this file with --allow-resource"
                    )
                if not stat.S_ISREG(_mode(local)):
                    raise ValueError("name an existing regular guidance file")
                with local.open("rb") as stream:
                    text = _read_text(stream)
            remaining -= len(text.encode("utf-8"))
            if remaining < 0:
                raise ValueError("combined guidance byte limit exceeded")
            meta = {}
            if text.startswith("---") and text.splitlines()[0].strip() == "---":
                fields_text, text = frontmatter.split(text)
                meta = frontmatter.load(fields_text)
            if not text.strip():
                raise ValueError("empty guidance")
            result.append({"file": path, "text": text})
            if "guidance" not in meta:
                break
            if not scalar(meta, "guidance").strip():
                raise ValueError("expected a path in guidance")
            file, path = path, resource(path, meta["guidance"])
        except READ_ERRORS as exc:
            raise ValueError(f"{file}: fix required `guidance` at {path}: {exc}") from exc
    return result


def activation(template: dict, allowed=()) -> dict:
    """Read essential guidance and return source-relative links without opening exercises."""
    origins = template["origins"]["fields"]
    _check_options(template["file"], template["_meta"])
    if errors := template["_order_errors"]:
        file = origins.get("facilitation_order", template["file"])
        raise ValueError(f"{file}: fix `facilitation_order` before starting: " + ", ".join(errors))
    approved = {p if "://" in p else Path(p).expanduser().resolve() for p in allowed}
    author = origins.get("guidance", template["file"])
    guidance = _guidance(author, template["guidance"], approved)
    links = []
    parser = MarkdownIt()
    # A reference may be used and defined in different contributions. Resolve the
    # effective Markdown once and follow the definition's path, not the use site.
    parser.options["store_labels"] = True
    documents = [(None, template["_fragments"])]
    documents.extend((author, [(g["file"], g["text"])]) for g in guidance)
    for guide_author, fragments in documents:
        owners = []
        for owner, text in fragments:
            owners.extend([owner] * (text.count("\n") + 2))
        env = {}
        blocks = parser.parse("\n\n".join(text for _, text in fragments), env)
        for duplicate in env.get("duplicate_refs", []):
            label = duplicate["label"]
            original = env["references"][label]
            first = owners[original["map"][0]]
            second = owners[duplicate["map"][0]]
            if first != second or original["href"] != duplicate["href"]:
                raise ValueError(f"Conflicting reference [{label}] in {first} and {second}. Keep one definition.")
        for block in blocks:
            for token in block.children or []:
                if token.type not in ("link_open", "image"):
                    continue
                ref = env.get("references", {}).get(token.meta.get("label"))
                file = owners[(ref["map"] if ref else block.map)[0]]
                origin = guide_author or file
                library = None if "://" in origin else Path(origin).parent.resolve()
                href = token.attrGet("src" if token.type == "image" else "href")
                if not href or href.startswith("#") or urlsplit(href).scheme:
                    continue
                relative = href if "://" in file else url_unquote(urlsplit(href).path)
                target = resource(file, relative)
                entry = {"file": file, "href": href, "target": target}
                if "://" not in target:
                    local = Path(target)
                    if local not in approved and (library is None or not local.is_relative_to(library)):
                        entry["warning"] = "Outside the declaring library. Ask before reading this file."
                    elif not local.is_file():
                        entry["warning"] = "Missing resource. Check the link before using it."
                if entry not in links:
                    links.append(entry)
    return {"markdown": merged(template), "guidance": guidance, "links": links}


def _load_config_utils():
    scripts_dir = str(Path(__file__).resolve().parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import config_utils

    return config_utils


def workflow_of(skill: str, project_root: str | None) -> dict:
    """A skill's `workflow` table after its customization layers, `{skill-root}` filled in its libraries."""
    cu = _load_config_utils()
    skill_dir = Path(skill).expanduser().resolve()
    root = Path(project_root).resolve() if project_root else cu.find_project_root()
    roots = (cu.find_bmad_roots(root) or (root,)) if root else ()
    workflow = dict(cu.load_customization_for_roots(roots, skill_dir).get("workflow", {}))
    libraries = workflow.get("template_libraries", [])
    if not isinstance(libraries, list) or any(not isinstance(lib, str) or not lib.strip() for lib in libraries):
        raise ValueError("set workflow.template_libraries to a list of paths or tool instructions")
    workflow["template_libraries"] = [str(lib).replace("{skill-root}", str(skill_dir)) for lib in libraries]
    return workflow


def resolved(key: str, template: dict, customized: str, allowed: tuple[str, ...]) -> tuple[str, list[str]]:
    """The customization's value, else the template's, else the first allowed; a value not
    allowed is named and skipped."""
    problems, value = [], ""
    for where, given in (("the customization", customized), ("the template", template[key])):
        if given and given not in allowed:
            problems.append(f"`{key}` in {where} is `{given}`, not one of {', '.join(allowed)}, so it is ignored")
        elif given and not value:
            value = given
    return value or allowed[0], problems


def resolve(template: dict, workflow: dict) -> None:
    """Set the template's `mode`, `view` and `style` from the customization over the template's own.
    `order: fixed` turns freeform into step-by-step."""
    template["mode"], problems = resolved("mode", template, str(workflow.get("mode", "")), MODES)
    if template["order"] == "fixed" and template["mode"] == "freeform":
        template["mode"] = "step-by-step"
    template["view"], more = resolved("view", template, str(workflow.get("view", "")), VIEWS)
    if template["order"] not in ("", "fixed"):
        more.append(f"`order` is `{template['order']}`, not `fixed`, so it is ignored")
        template["order"] = ""
    template["style"] = str(workflow.get("style", "")) or template["style"]
    template["order_problems"] += problems + more


def holding(file: str) -> list[str]:
    """An agent's own assets belong to it. A module record or arbitrary custom folder is not an agent."""
    if "://" in file:
        return []
    directory = Path(file).resolve().parent
    owner = directory.parent
    if owner.name.startswith("bmod-"):
        return []
    return [owner.name] if directory.name == "assets" or (owner / "SKILL.md").is_file() else []


def owners(template: dict, shadowed: list[dict]) -> list[str]:
    """A project replacement with no owner inherits the offerings it shadows."""
    replaced = [s for s in shadowed if s["kept"] == template["file"]]
    return holding(template["file"]) or list(dict.fromkeys(a for s in replaced for a in s["agents"]))


def _source_path(value: str, root: Path | None, *, configured: bool = False) -> str:
    if not root or "://" in value:
        return value
    if _tool_instruction(value) and not (root / value).exists():
        return value
    if configured or "{project-root}" in value or not Path(value).expanduser().exists():
        fallback = _load_config_utils().resolve_worktree_path_fallback(value, root)
        if fallback:
            return fallback.as_posix()
    value = value.replace("{project-root}", str(root))
    if configured and not value.startswith(("~", "{")):
        return str(root / value)
    return value


def catalog(
    *,
    project: Path | None,
    found: bmod_utils.Scan,
    folder_name: str = MODULE_FOLDER,
    libraries=(),
    sources=(),
    agent=None,
    exact=None,
    with_extensions=False,
    extensions=(),
    remote=True,
) -> dict:
    """Plan the same ordered libraries for the CLI and help index, then resolve each offering once."""
    if exact:
        if not bmod_utils.safe_skill_relative(folder_name):
            raise ValueError("Choose a relative module template folder.")
        for path in (exact, *extensions):
            if "://" not in path and not stat.S_ISREG(_mode(Path(path).expanduser())):
                raise ValueError(f"{path}: name an existing template file.")
            if "://" in path and not urlsplit(path).path.split("@")[0].endswith(".md"):
                raise ValueError(f"{path}: name a single Markdown URL.")
        if not with_extensions:
            # scan applies lower-priority sources first. Pins already list the application order.
            result = scan(list(reversed(extensions)), exact=exact)
            for template in result["templates"]:
                if len(template["extensions"]) != len(extensions):
                    raise ValueError("Restore every recorded extension for this template before resuming.")
                resolve(template, {})
            return result
    folders = found.folders
    paths, implicit, deferred, installed = [], {}, [], {}

    def add(value: str, owner: str = "", *, configured=False):
        path = _source_path(value, project, configured=configured)
        if "://" in path and not remote:
            deferred.append(path)
            return
        if path not in paths:
            paths.append(path)
        if owner and owner not in implicit.get(path, []):
            implicit.setdefault(path, []).append(owner)

    if project:
        local = project / PROJECT_LIBRARY
        mode = _mode(local)
        if (mode and not stat.S_ISDIR(mode)) or (not mode and local.is_symlink()):
            raise ValueError(f"Restore the project library directory at {local}.")
        if mode:
            add(str(local))
    facilitator = folders.get("bmad-facilitate")
    skills = {}
    if facilitator and (facilitator / "customize.toml").is_file():
        skills[facilitator.name] = facilitator
    for path in libraries:
        directory = Path(path).expanduser()
        skills[directory.name] = directory
    for name, folder in sorted(folders.items()):
        config = folder / "customize.toml"
        if (
            (name == agent or (not agent and not libraries and not sources))
            and config.is_file()
            and "template_libraries" in config.read_text(encoding="utf-8-sig")
        ):
            skills.setdefault(name, folder)
    defaults = {}
    configured_sources = set()
    for i, (name, folder) in enumerate(skills.items()):
        try:
            workflow = workflow_of(str(folder), str(project) if project else None)
        except (ValueError, RuntimeError, OSError) as exc:
            raise ValueError(f"Cannot load template libraries for {name}. Fix the customization: {exc}") from exc
        if i == 0 and (name == "bmad-facilitate" or libraries):
            defaults = workflow
        for lib in workflow["template_libraries"]:
            configured_sources.add(lib)
            if lib == "{project-root}/" + PROJECT_LIBRARY:
                continue
            add(lib, name if name != "bmad-facilitate" else "", configured=True)
    for path in sources:
        # Callers also pass their configured libraries on the command line.
        if path not in configured_sources:
            add(path)
    team = set(paths)
    assets_of = {**skills, **folders}
    for name, folder in sorted(assets_of.items(), key=lambda item: item[0] != "bmad-facilitate"):
        assets = folder / "assets"
        if stat.S_ISDIR(_mode(assets)):
            add(str(assets), name)
            installed[assets] = folder
    for path in module_libraries(found, folder_name):
        add(path)
        installed[Path(path)] = Path(path).parent

    def read(path):
        if path.parent in installed:
            return bmod_utils.read_document(path, installed[path.parent]).decode("utf-8-sig")
        return path.read_text(encoding="utf-8-sig")

    result = scan(paths, exact=exact, reader=read, implicit=implicit)
    result["tool_sources"].extend(deferred)
    # An unidentified team file could replace or extend any ID. Known failures stay scoped to their ID.
    for error in result["unreachable"]:
        if error.get("library", error["source"]) in team and not error.get("id"):
            result["blocked"] = error["reason"]
            break
    for path in result["missing"]:
        if path in team:
            result["blocked"] = f"Missing template library: {path}"
            break
    if "blocked" in result:
        result["templates"] = []
    for template in result["templates"]:
        resolve(template, {} if exact else defaults)
    return result


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Discover facilitation templates or resolve one for use.")
    parser.add_argument("sources", nargs="*")
    parser.add_argument("--root", action="append", default=[], help="active skills folder, project first")
    parser.add_argument("--folder", default=MODULE_FOLDER, help="module template directory")
    parser.add_argument("--agent", help="only offerings of this skill")
    parser.add_argument("--project-root", help="project holding _bmad/")
    parser.add_argument("--libraries-of", action="append", default=[], help="skill whose template libraries to include")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--template", help="select an ID by library priority")
    selection.add_argument("--exact", help="use one specific file or URL, bypassing libraries")
    overlays = parser.add_mutually_exclusive_group()
    overlays.add_argument(
        "--with-extensions", action="store_true", help="include matching library patches with --exact"
    )
    overlays.add_argument("--extension", action="append", default=[], help="repeat in recorded order with --exact")
    parser.add_argument(
        "--allow-resource", action="append", default=[], help="approve one external resource file or guidance URL"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--brief", action="store_true", help="only fields for choosing a template")
    mode.add_argument(
        "--resolve", action="store_true", help="return effective Markdown, essential guidance and links without writing"
    )
    mode.add_argument("--merge", help="write the selected template's effective Markdown here")
    parser.add_argument(
        "--with-guidance",
        action="store_true",
        help="identify owning modules in --brief (automatic with --resolve)",
    )
    parser.add_argument(
        "--activate",
        type=Path,
        metavar="SKILL",
        help="include the facilitator’s private context on a successful selection",
    )
    parser.add_argument("--known-guidance", help="ID of module text still present in this conversation")
    args = parser.parse_intermixed_args(argv)
    if args.activate and not (args.resolve or args.brief):
        parser.error("--activate requires --resolve or --brief")
    if args.with_guidance and not (args.resolve or args.brief):
        parser.error("--with-guidance requires --resolve or --brief")
    if args.known_guidance and not args.resolve:
        parser.error("--known-guidance requires --resolve")
    if not (args.sources or args.root or args.libraries_of or args.exact):
        parser.print_usage(sys.stderr)
        return 2
    needs_markdown = args.resolve or bool(args.merge)
    if needs_markdown and not (args.template or args.exact):
        parser.error("--resolve and --merge require --template or --exact")
    if args.with_extensions and not args.exact:
        parser.error("--with-extensions requires --exact")
    if args.extension and not args.exact:
        parser.error("--extension requires --exact")
    result = {}
    try:
        project = Path(args.project_root).resolve() if args.project_root else _load_config_utils().find_project_root()
        pinned = args.exact and not args.with_extensions
        roots = [] if pinned and not (needs_markdown or args.with_guidance) else args.root
        found = bmod_utils.scan([Path(root).expanduser() for root in roots])
        result = catalog(
            project=project,
            found=found,
            folder_name=args.folder,
            libraries=args.libraries_of,
            sources=args.sources,
            agent=args.agent,
            exact=args.exact,
            with_extensions=args.with_extensions,
            extensions=args.extension,
        )
        selected = result["templates"]
        if args.agent and not args.exact:
            selected = [t for t in selected if args.agent in t["agents"]]
        if args.template:
            selected = [t for t in selected if t["id"] == args.template]
        result["templates"] = selected
        if (args.template or args.exact) and len(selected) != 1:
            if "blocked" in result:
                raise ValueError(f"Could not resolve team templates. {result['blocked']}")
            if result["unreachable"] or result["tool_sources"]:
                raise ValueError(f"Could not resolve `{args.template or args.exact}`. Check the library diagnostics.")
            raise ValueError(f"no template `{args.template or args.exact}`. Check the source and diagnostics.")
        include_context = args.activate is not None and "blocked" not in result
        if include_context or (needs_markdown and project):
            cu = _load_config_utils()
            start = project if args.project_root else Path.cwd()
            projects = (cu.find_bmad_roots(start) or (project,)) if project else ()
            active = tuple(Path(root) for root in args.root)
            config = cu.activation_config(projects, active, start=start)
            # Pinned sources bypass the library defaults applied by catalog().
            skill = args.activate.absolute() if args.activate else found.folders.get("bmad-facilitate")
            workflow = {}
            if include_context or (args.exact and skill and (skill / "customize.toml").is_file()):
                workflow = cu.load_customization_for_roots(projects, skill).get("workflow", {})
            view = "never" if config.get("core.projections") is False else workflow.get("view")
            if needs_markdown and view in VIEWS:
                selected[0]["view"] = view
        if needs_markdown:
            loaded = activation(selected[0], args.allow_resource)
            if args.resolve:
                result["resolved"] = loaded
                module = template_module(selected[0]["file"], found, args.folder)
                guidance = bmod_utils.module_guidance(module, args.known_guidance)
                if guidance:
                    result["module_guidance"] = guidance
                if args.exact:
                    if project:
                        result["pin_root"] = project.as_posix()
                    result["pin"] = {
                        "template_source": _pin_path(selected[0]["file"], project),
                        "template_extensions": [_pin_path(p, project) for p in selected[0]["extensions"]],
                    }
                if module and args.folder != MODULE_FOLDER and bmod_utils.safe_skill_relative(args.folder):
                    result.setdefault("pin", {})["template_folder"] = args.folder
            else:
                out = Path(args.merge).expanduser()
                _check_destination(out, selected[0], loaded)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(loaded["markdown"], encoding="utf-8", newline="\n")
                result["merged"] = str(out)
        for item in selected:
            for key in [k for k in item if k.startswith("_")]:
                del item[key]
            # Most fields and headings come from the base file. Only explain changes.
            origins = item["origins"]
            origins["fields"] = {k: v for k, v in origins["fields"].items() if v != item["file"]}
            origins["sections"] = {k: v for k, v in origins["sections"].items() if v and v != [item["file"]]}
        if args.brief:
            result["templates"] = [{key: t[key] for key in BRIEF} for t in selected]
            if args.with_guidance:
                for brief, item in zip(result["templates"], selected, strict=True):
                    module = template_module(item["file"], found, args.folder)
                    if module and "guidance" in module.table:
                        brief["guidance_module"] = module.code
        if include_context:
            result.update(activation=cu.private_guidance(projects), config=config, workflow=workflow)
    except READ_ERRORS as exc:
        result.pop("templates", None)
        print(json.dumps({"error": str(exc), **result}, indent=2))
        return 1
    print(json.dumps(result, indent=2))
    return 1 if "blocked" in result else 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main(sys.argv[1:]))
