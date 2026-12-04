#!/usr/bin/env python3
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""list-templates — list the templates in a set of libraries, for any skill that fills templates.

Takes sources in search order; the first template with an id wins. A source is a local folder
or file, a GitHub URL (a repo, a /tree/ folder or a /blob/ file, with an optional @ref, read
through `gh`), a URL to one .md file, or a sentence naming a tool, which only the agent can
follow; a source with a space and no path separator is a sentence. Each --root is a skills
folder; the --folder folder (default `doc-templates`) of every module record in it is searched
after the sources. A file is a template when its frontmatter has `template:`, the template's id.
A file with `extends:` adds to the template of that id wherever it sits, and an earlier
extension's values win over a later one's and the template's. `--libraries-of <skill folder>` reads that skill's `workflow.template_libraries`, through its
customization layers, as the first sources, and the first such skill's `mode`, `view` and `style` win over
each template's. `--project-root` fills `{project-root}` in each source. A missing local path adds nothing
and is listed. `--agent <skill>` keeps only that agent's templates: those whose `agents:` list names
it, those with no list in that skill's own folder, and those with no list that replace one of these.

`facilitation_order` lists a template's `##` sections by id, each heading lowercased with its
punctuation dropped and spaces as hyphens; a section's comment says whether it is required, and a `?`
left on an id is an order problem. An extension's list replaces the template's. A section an extension
adds without a list of its own is appended to the order. Each listed id must
name a heading, no id may repeat, and every heading of the template, and of the extensions that
set a list, must be listed; what breaks this comes back in `order_problems`. An extension's list
may leave out a heading of the template: that section is removed and named in `removed`. `guidance`,
`rubric`, `methods`, `style`, `layout` and relative-script `lint` values are relative to their file
and come back resolved; a bare name with no extension, such as `slides`, and command-string `lint` hooks
come back as written. `companions` and `forbid_id_prefixes` come back as lists.

`mode` is the mode a run starts in and `view` whether a rendered view is made: the first `--libraries-of`
skill's `workflow` value when set, else the template's, else `freeform` and `offer`; with `order: fixed`,
`freeform` becomes `step-by-step`. A value not allowed (`freeform`, `step-by-step` or `fast`; `offer`, `always`
or `never`; `order` other than `fixed`) is skipped and named in `order_problems`. `style` is the customization's when set, else the
template's. An extension's empty `mode`, `order`, `lint`, `companions` or `forbid_id_prefixes` clears the template's.

`--brief` keeps only each template's id, label, description, not_for, category, agents and output, for choosing
one; `agents` there is who offers the template: those it names, else the skill whose folder holds it,
else those of the template of the same id it replaces.
`--template <id>` keeps only that template; `--merge <path>` then writes it as one file to read
whole: the merged frontmatter, each extension's body in search order, then the template's body
without its removed sections, with every path made absolute.

Prints JSON:
  templates     id, version, label, description, not_for, category, agents, facilitation_order, guidance, rubric,
                methods, output, style, layout, view, mode, order, companions, forbid_id_prefixes, lint,
                file, source, extensions, order_problems, removed, in search order
  shadowed      id, file, source, kept, agents: templates hidden by an earlier one with the same id
  orphaned      extends, file, source: extensions whose template was not found
  unreachable   source, reason: sources that could not be read, and files whose frontmatter is not YAML
  missing       local paths that do not exist
  tool_sources  sentences for the agent to follow
  merged        the path written, with --merge
Exits 0, 1 when --template names no template, or 2 with no sources and no roots.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import quote, urljoin, urlsplit
from urllib.parse import unquote as url_unquote
from urllib.request import Request, urlopen

sys.dont_write_bytecode = True  # Keep cache files out of the installed scripts tree.

import frontmatter  # noqa: E402

GITHUB = re.compile(
    r"^https://github\.com/(?P<owner>[^/]+)/(?P<repo>[^/@]+?)(?:\.git)?"
    r"(?:/(?:tree|blob)/(?P<tree_ref>[^/@]+)(?:/(?P<path>[^@]*?))?)?/?(?:@(?P<ref>[^/]+))?/?$"
)
MODULE_FOLDER = "doc-templates"
LABEL_ACRONYMS = frozenset(
    {"api", "ai", "faq", "kpi", "okr", "qa", "rfc", "rfp", "seo", "sla", "slo", "tco", "ui", "ux"}
)
FIELDS = (
    "version", "label", "description", "not_for", "category", "agents", "facilitation_order", "guidance", "rubric", "methods", "output", "style",
    "layout", "view", "mode", "order", "companions", "forbid_id_prefixes", "lint",
)  # fmt: skip
LIST_CLEARABLE = ("companions", "forbid_id_prefixes")
CLEARABLE = ("mode", "order", "lint", *LIST_CLEARABLE)
MODES = ("freeform", "step-by-step", "fast")
VIEWS = ("offer", "always", "never")
ALLOWED = {"mode": MODES, "view": VIEWS, "order": ("fixed",)}
SECTION = re.compile(r"^##[ \t]+(.+?)[ \t#]*$")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})")
NOT_REQUIRED = re.compile(r"^\s*<!--\s*(optional|include when)\b", re.IGNORECASE)
BUILT = re.compile(r"^\s*<!--\s*built\s*:", re.IGNORECASE)
TIMEOUT = 30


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
    return subprocess.run(
        ["gh", "api", *args], capture_output=True, text=True, encoding="utf-8", check=True, timeout=TIMEOUT
    ).stdout


def fetch_url(url: str) -> str:
    with urlopen(Request(url, headers={"User-Agent": "bmad-list-templates"}), timeout=TIMEOUT) as response:
        return response.read().decode("utf-8-sig")


def github_files(m: re.Match) -> list[tuple[str, str]]:
    ref = m.group("ref") or m.group("tree_ref")
    query = f"?ref={quote(ref, safe='')}" if ref else ""
    repo = f"repos/{m.group('owner')}/{m.group('repo')}/contents"
    listing = json.loads(run_gh([f"{repo}/{quote(url_unquote(m.group('path') or ''))}{query}"]))
    entries = listing if isinstance(listing, list) else [listing]
    return [
        (e["html_url"], run_gh(["-H", "Accept: application/vnd.github.raw", f"{repo}/{quote(e['path'])}{query}"]))
        for e in entries
        if e["type"] == "file" and e["name"].endswith(".md")
    ]


def read_source(source: str) -> list[tuple[str, str]]:
    """(file, text) for each markdown file a source holds."""
    if "://" not in source:
        try:
            path = Path(source).expanduser()
        except RuntimeError as e:
            raise OSError(str(e)) from e
        files = sorted(path.glob("*.md")) if path.is_dir() else [path]
        return [(str(f), f.read_text(encoding="utf-8-sig")) for f in files]
    m = GITHUB.match(source)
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


def module_libraries(roots: list[str], folder_name: str = MODULE_FOLDER) -> list[str]:
    """The `folder_name` folder of each module record, once each, roots in order."""
    libraries: dict[Path, str] = {}
    for root in roots:
        try:
            base = Path(root).expanduser()
        except (RuntimeError, OSError):
            continue
        # A source checkout may group a module's skills in a folder of their own, such as `skills/founder/`.
        for folder in sorted(base.glob(f"*/{folder_name}")) + sorted(base.glob(f"*/*/{folder_name}")):
            try:
                record = tomllib.loads((folder.parent / "bmod.toml").read_text(encoding="utf-8-sig"))
            except (OSError, ValueError):
                continue
            if "bmod" in record:
                libraries.setdefault(folder.resolve(), str(folder))
    return list(libraries.values())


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
    found, fence, open_comment = [], None, False
    for line in text.replace("\r\n", "\n").split("\n"):
        m = FENCE.match(line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and line.strip() == marker:
                fence = None
            continue
        if fence is not None:
            continue
        heading = SECTION.match(line)
        if heading:
            open_comment = section_id(heading.group(1)) != "table-of-contents"
            if open_comment:
                found.append((section_id(heading.group(1)), ""))
        elif open_comment and "<!--" in line:
            found[-1] = (found[-1][0], line)
            open_comment = False
    return found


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


def fields(file: str, meta: dict) -> dict[str, object]:
    """What a template or extension sets, with its paths resolved."""
    return {
        "version": scalar(meta, "version"),
        "label": scalar(meta, "label"),
        "description": scalar(meta, "description"),
        "not_for": scalar(meta, "not_for"),
        "category": scalar(meta, "category"),
        "agents": listed(meta.get("agents")),
        "facilitation_order": listed(meta.get("facilitation_order")),
        "guidance": beside(file, scalar(meta, "guidance")),
        "rubric": beside(file, scalar(meta, "rubric")),
        "methods": beside(file, scalar(meta, "methods")),
        "output": scalar(meta, "output"),
        "style": beside(file, scalar(meta, "style")),
        "layout": beside(file, scalar(meta, "layout")),
        "view": scalar(meta, "view"),
        "mode": scalar(meta, "mode", None),
        "order": scalar(meta, "order", None),
        "companions": listed(meta["companions"]) if "companions" in meta else None,
        "forbid_id_prefixes": listed(meta["forbid_id_prefixes"]) if "forbid_id_prefixes" in meta else None,
        "lint": beside_lint(file, scalar(meta, "lint")) if "lint" in meta else None,
    }


def scan(sources: list[str]) -> dict:
    found: dict[str, dict] = {}
    extensions: dict[str, list[dict]] = {}
    shadowed, unreachable, tool_sources, orphaned, missing = [], [], [], [], []
    for source in sources:
        if "://" not in source:
            try:
                source_exists = Path(source).expanduser().exists()
            except (RuntimeError, OSError) as e:
                unreachable.append({"source": source, "reason": str(e)})
                continue
            if not source_exists:
                if any(c.isspace() for c in source.strip()) and "/" not in source and "\\" not in source:
                    tool_sources.append(source)
                else:
                    missing.append(source)
                continue
        try:
            files = read_source(source)
        except subprocess.CalledProcessError as e:
            unreachable.append({"source": source, "reason": e.stderr.strip() or str(e)})
            continue
        except (OSError, RuntimeError, ValueError, KeyError, subprocess.SubprocessError) as e:
            unreachable.append({"source": source, "reason": str(e)})
            continue
        for file, text in files:
            try:
                meta = frontmatter.load(frontmatter.split(text)[0])
            except ValueError as e:
                if text.startswith("---") and "not terminated" not in str(e):
                    unreachable.append(
                        {"source": file, "reason": f"its frontmatter is not YAML: {' '.join(str(e).split())}"}
                    )
                continue
            if scalar(meta, "extends"):
                extensions.setdefault(meta["extends"], []).append(
                    {
                        "file": file,
                        "source": source,
                        "_sections": sections(text),
                        "_text": text,
                        "_bad_order": unreadable_order(meta),
                        **fields(file, meta),
                    }
                )
                continue
            template_id = scalar(meta, "template")
            if not template_id:
                continue
            if template_id in found:
                kept = found[template_id]["file"]
                agents = listed(meta.get("agents"))
                shadowed.append({"id": template_id, "file": file, "source": source, "kept": kept, "agents": agents})
                continue
            found[template_id] = {
                "id": template_id,
                **fields(file, meta),
                "file": file,
                "source": source,
                "extensions": [],
                "_extension_texts": [],
                "order_problems": [],
                "_headings": section_ids(text),
                "_text": text,
                "_own": fields(file, meta),
                "_bad_order": unreadable_order(meta),
            }
    for base, adding in extensions.items():
        template = found.get(base)
        if template is None:
            orphaned.extend({"extends": base, "file": e["file"], "source": e["source"]} for e in adding)
            continue
        template["extensions"] = [e["file"] for e in adding]
        template["_extension_texts"] = [(e["file"], e["_text"]) for e in adding]
        for key in FIELDS:
            # An empty `mode` or `order` clears the template's, so only a missing key leaves it be.
            sets = [e for e in adding if (e[key] is not None if key in CLEARABLE else e[key])]
            if key in ALLOWED:
                bad = [e for e in sets if e[key] and e[key] not in ALLOWED[key]]
                template.setdefault("_extension_problems", []).extend(
                    f"`{key}` in {e['file']} is `{e[key]}`, not one of {', '.join(ALLOWED[key])}, so it is ignored"
                    for e in bad
                )
                sets = [e for e in sets if e not in bad]
            template[key] = sets[0][key] if sets else template[key]
        own, order = template["_headings"], list(template["facilitation_order"])
        template["facilitation_order"] = order
        if order:
            listed_ids = {entry.rstrip("?") for entry in order}
            for e in adding:
                if e["facilitation_order"]:
                    continue
                for section, _ in e["_sections"]:
                    if section not in listed_ids and section not in own:
                        order.append(section)
                        listed_ids.add(section)
                        template.setdefault("_placed", []).append(section)
        template["_extension_headings"] = [s for e in adding for s, _ in e["_sections"]]
        template["_must_list"] = [s for e in adding if e["facilitation_order"] for s, _ in e["_sections"]]
        template["_order_from_extension"] = any(e["facilitation_order"] for e in adding)
        template["_bad_extension_orders"] = [e["file"] for e in adding if e["_bad_order"]]
    for template in found.values():
        if not template["label"]:
            template["label"] = format_label(template["id"])
        for key in CLEARABLE:
            default: object = [] if key in LIST_CLEARABLE else ""
            if template[key] is None:
                template[key] = list(default) if isinstance(default, list) else default
            if template["_own"][key] is None:
                template["_own"][key] = list(default) if isinstance(default, list) else default
        own, added = template.pop("_headings"), template.pop("_extension_headings", [])
        must, template["removed"] = own + template.pop("_must_list", []), []
        if template.pop("_order_from_extension", False):
            listed_ids = {entry.rstrip("?") for entry in template["facilitation_order"]}
            template["removed"] = [h for h in dict.fromkeys(own) if h not in listed_ids]
            must = [h for h in must if h not in template["removed"]]
        if template["facilitation_order"]:
            built = built_ids(template["_text"]) + [
                i for _, text in template["_extension_texts"] for i in built_ids(text)
            ]
            template["order_problems"] = order_problems(
                template["facilitation_order"], must, own + added, built, template.get("_placed", [])
            )
        if template.pop("_bad_order") and not template["facilitation_order"]:
            template["order_problems"] = [
                "`facilitation_order` must be a list of section ids, such as `[problem, scope]`"
            ]
        template["order_problems"] += template.pop("_extension_problems", [])
        template["order_problems"] += [
            f"`facilitation_order` in {file} is ignored: it must be a list of section ids, such as `[problem, scope]`"
            for file in template.pop("_bad_extension_orders", [])
        ]
    return {
        "templates": list(found.values()),
        "shadowed": shadowed,
        "orphaned": orphaned,
        "unreachable": unreachable,
        "missing": missing,
        "tool_sources": tool_sources,
    }


PATH_KEYS = ("guidance", "rubric", "methods", "style", "layout")
BRIEF = ("id", "label", "description", "not_for", "category", "agents", "output")


def body(text: str) -> str:
    """A file's text after its frontmatter."""
    text = text.replace("\r\n", "\n")
    try:
        text = frontmatter.split(text)[1]
    except ValueError:
        pass
    return text.strip("\n")


def drop_sections(text: str, ids: list[str]) -> str:
    """`text` without the `##` sections whose ids are listed, each to the next `##` heading."""
    kept, fence, dropping = [], None, False
    for line in text.split("\n"):
        m = FENCE.match(line)
        if m:
            marker = m.group(1)
            if fence is None:
                fence = (marker[0], len(marker))
            elif marker[0] == fence[0] and len(marker) >= fence[1] and line.strip() == marker:
                fence = None
        elif fence is None and (heading := SECTION.match(line)):
            dropping = section_id(heading.group(1)) in ids
        elif fence is None and line.startswith("# "):
            dropping = False
        if not dropping:
            kept.append(line)
    return "\n".join(kept)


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


def merged_frontmatter(template: dict) -> str:
    """The template's frontmatter with every value its extensions changed, paths made absolute."""
    text = template["_text"].replace("\r\n", "\n")
    own = template["_own"]
    values = {
        key: template[key]
        for key in FIELDS
        if template[key] != own[key]
        and not (key == "label" and not own["label"] and template[key] == format_label(template["id"]))
    }
    raw = read_fields(text)
    values.update({key: absolute(template[key]) for key in PATH_KEYS if absolute(template[key]) != scalar(raw, key)})
    if absolute_lint(template["lint"]) != scalar(raw, "lint"):
        values["lint"] = absolute_lint(template["lint"])
    return "---\n" + frontmatter.set_fields(frontmatter.split(text)[0], values) + "---"


def merged(template: dict) -> str:
    """The template and its extensions as one file, the extensions first."""
    parts = [merged_frontmatter(template)]
    for file, text in template["_extension_texts"]:
        parts.append(
            f"<!-- Customization from {file}. It changes the template below and wins where they conflict:"
            " each of its sections goes where its comment says, and a comment saying it replaces or removes"
            " part of the template is followed. -->"
        )
        if body(text):
            parts.append(body(text))
    parts.append(f"<!-- The template, from {template['file']}. -->")
    parts.append(drop_sections(body(template["_text"]), template["removed"]))
    return "\n\n".join(parts) + "\n"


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
    workflow = dict(cu.load_customization(root, skill_dir).get("workflow", {}))
    libraries = workflow.get("template_libraries", [])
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


def offers(agents: list[str], file: str, agent: str) -> bool:
    """Whether `agent` offers a file: it names the agent, or it names none and sits in the agent's skill."""
    if agents:
        return agent in agents
    return "://" not in file and Path(file).resolve().parent.parent.name == agent


def named_or_holding(agents: list[str], file: str) -> list[str]:
    """The agents a file names, or with none, the skill whose own folder holds it; a module record holds for no one."""
    if agents or "://" in file:
        return agents
    skill = Path(file).resolve().parent.parent
    return [skill.name] if (skill / "SKILL.md").is_file() and not skill.name.startswith("bmod-") else []


def owners(template: dict, shadowed: list[dict] = ()) -> list[str]:
    """Who offers a template: itself, or with no one, the templates of the same id it replaces."""
    own = named_or_holding(template["agents"], template["file"])
    if own:
        return own
    replaced = [s for s in shadowed if s["kept"] == template["file"]]
    return list(dict.fromkeys(a for s in replaced for a in named_or_holding(s["agents"], s["file"])))


def owned_by(template: dict, agent: str, shadowed: list[dict] = ()) -> bool:
    """Whether `agent` offers the template, itself or through a template of the same id it replaces."""
    if offers(template["agents"], template["file"], agent):
        return True
    return not template["agents"] and any(
        offers(s["agents"], s["file"], agent) for s in shadowed if s["kept"] == template["file"]
    )


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="List the templates in a set of libraries.")
    parser.add_argument("sources", nargs="*")
    parser.add_argument("--root", action="append", default=[], help="a skills folder to search for module templates")
    parser.add_argument("--folder", default=MODULE_FOLDER, help="the templates folder in each module record")
    parser.add_argument("--agent", help="keep only the templates this agent skill offers")
    parser.add_argument("--project-root", help="the folder that fills `{project-root}` in each source")
    parser.add_argument(
        "--libraries-of", action="append", default=[], help="a skill whose template_libraries come first (repeatable)"
    )
    parser.add_argument("--brief", action="store_true", help="keep only what choosing a template needs")
    parser.add_argument("--template", help="keep only the template with this id")
    parser.add_argument("--merge", help="with --template, write the template and its extensions as one file here")
    args = parser.parse_intermixed_args(argv)
    if not args.sources and not args.root and not args.libraries_of:
        parser.print_usage(sys.stderr)
        return 2
    try:
        cu = _load_config_utils()
    except ImportError:
        cu = None
    try:
        effective_root = Path(args.project_root).resolve() if args.project_root else None
    except OSError as e:
        print(json.dumps({"error": f"invalid --project-root: {e}"}, indent=2))
        return 1
    if effective_root is None and cu is not None:
        effective_root = cu.find_project_root()
    project_root_str = args.project_root or (str(effective_root) if effective_root is not None else None)
    try:
        workflows = [workflow_of(skill, project_root_str) for skill in args.libraries_of]
    except Exception as e:  # a broken customization file names itself; the listing cannot go on without it
        print(json.dumps({"error": f"could not read the template libraries: {e}"}, indent=2))
        return 1
    raw_sources = [lib for w in workflows for lib in w["template_libraries"]] + args.sources
    sources: list[str] = []
    for src in raw_sources:
        if cu is not None and effective_root is not None and "://" not in src:
            cwd_exists = False
            if "{project-root}" not in src:
                try:
                    cwd_exists = Path(src).expanduser().exists()
                except (RuntimeError, OSError):
                    cwd_exists = False
            if not cwd_exists:
                fallback = cu.resolve_worktree_path_fallback(src, effective_root)
                if fallback is not None:
                    sources.append(fallback.as_posix())
                    continue
        sources.append(src.replace("{project-root}", project_root_str) if project_root_str else src)
    result = scan(sources + module_libraries(args.root, args.folder))
    for template in result["templates"]:
        resolve(template, workflows[0] if workflows else {})
    if args.agent:
        result["templates"] = [t for t in result["templates"] if owned_by(t, args.agent, result["shadowed"])]
    if args.template:
        result["templates"] = [t for t in result["templates"] if t["id"] == args.template]
        if not result["templates"]:
            print(
                json.dumps(
                    {
                        "error": f"no template `{args.template}`",
                        **{k: v for k, v in result.items() if k != "templates"},
                    },
                    indent=2,
                )
            )
            return 1
        if args.merge:
            try:
                out = Path(args.merge).expanduser()
            except (RuntimeError, OSError) as e:
                print(json.dumps({"error": f"cannot merge `{args.template}`: {e}"}, indent=2))
                return 1
            try:
                text = merged(result["templates"][0])
            except ValueError as e:  # frontmatter set_fields cannot rewrite, such as a flow mapping
                print(json.dumps({"error": f"cannot merge `{args.template}`: {e}"}, indent=2))
                return 1
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(text, encoding="utf-8", newline="\n")
            result["merged"] = str(out)
    for template in result["templates"]:
        for key in [k for k in template if k.startswith("_")]:
            del template[key]
    if args.brief:
        result["templates"] = [
            {key: t[key] for key in BRIEF} | {"agents": owners(t, result["shadowed"])} for t in result["templates"]
        ]
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8", errors=getattr(sys.stdout, "errors", None) or "strict")
        sys.stderr.reconfigure(encoding="utf-8", errors=getattr(sys.stderr, "errors", None) or "strict")
    sys.exit(main(sys.argv[1:]))
