"""Skills never run a script that has dependencies through `uv run --no-cache`.

With `--no-cache`, uv fetches a script's inline (PEP 723) dependencies from the
package index on every call, so the skill halts without network even after an
earlier online run (#3114). Scripts without dependencies need no index and may
keep the flag.
"""

import re
import shlex
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import repo_invariants as inv

CONTINUATION = re.compile(r"\\\r?\n")
UV_RUN = re.compile(r"\buv run\b([^`\n]*)")
ANCHORED_SCRIPT = re.compile(r"^\{(?:project-root|skill-root)\}/.+\.py$")
HUB_SCRIPTS = inv.SKILLS_DIR / "core-tools" / "bmad" / "scripts"


def _owning_skill(doc: Path) -> Path | None:
    for parent in doc.parents:
        if (parent / "SKILL.md").is_file():
            return parent
        if parent == inv.SKILLS_DIR:
            return None
    return None


def _source_script(doc: Path, script: str) -> Path | None:
    if script.startswith("{project-root}/_bmad/scripts/"):
        return HUB_SCRIPTS / script.removeprefix("{project-root}/_bmad/scripts/")
    if script.startswith("{skill-root}/"):
        skill = _owning_skill(doc)
        return skill / script.removeprefix("{skill-root}/") if skill else None
    return None


def _uv_run_calls(text: str):
    """Yield `(options, script)` for each `uv run` call of an anchored script in `text`."""
    for match in UV_RUN.finditer(CONTINUATION.sub(" ", text)):
        try:
            tokens = shlex.split(match.group(1))
        except ValueError:
            continue
        for index, token in enumerate(tokens):
            if ANCHORED_SCRIPT.match(token):
                yield tokens[:index], token
                break


class UvRunCacheTest(unittest.TestCase):
    def test_reads_a_command_split_over_lines(self):
        text = 'uv run --no-cache \\\n  "{project-root}/_bmad/scripts/render_skill.py" --skill x\n'
        self.assertEqual(
            list(_uv_run_calls(text)),
            [(["--no-cache"], "{project-root}/_bmad/scripts/render_skill.py")],
        )

    def test_scripts_with_dependencies_are_not_run_with_no_cache(self):
        offenders = []
        seen = 0
        for doc in sorted(inv.SKILLS_DIR.rglob("*.md")):
            rel = doc.relative_to(inv.REPO_ROOT).as_posix()
            for options, script in _uv_run_calls(doc.read_text(encoding="utf-8-sig")):
                seen += 1
                if "--no-cache" not in options:
                    continue
                source = _source_script(doc, script)
                if source is None or not source.is_file():
                    offenders.append(f"{rel}: cannot find the source of {script}")
                    continue
                meta = inv.read_pep723_metadata(source.read_text(encoding="utf-8-sig")) or {}
                if meta.get("dependencies"):
                    offenders.append(f"{rel}: {script} needs {meta['dependencies']}")
        self.assertGreater(seen, 0, "no `uv run` calls of skill scripts found; the pattern may be stale")
        self.assertEqual(offenders, [], "\n".join(offenders))


if __name__ == "__main__":
    unittest.main()
