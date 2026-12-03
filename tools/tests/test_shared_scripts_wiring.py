"""Every `_bmad/scripts/<name>.py` referenced by a skill is installed by `setup.py`.

Skills invoke shared core scripts from `{project-root}/_bmad/scripts/<name>.py`. Because those paths are
materialized at setup time rather than living at that path in the repository, cross-check every mention
against `setup.py`'s `SHARED_SCRIPTS` allowlist and the actual scripts directory.
"""

import ast
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SKILLS_DIR = REPO_ROOT / "skills"
BMAD_SCRIPTS_DIR = SKILLS_DIR / "core-tools" / "bmad" / "scripts"
SETUP_PY = BMAD_SCRIPTS_DIR / "setup.py"
SHARED_SCRIPT_REF_RE = re.compile(r"_bmad/scripts/([A-Za-z0-9_.-]+\.py)\b")


def load_shared_scripts() -> set[str]:
    tree = ast.parse(SETUP_PY.read_text(encoding="utf-8-sig"), filename=str(SETUP_PY))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "SHARED_SCRIPTS":
                    val = node.value.args[0] if isinstance(node.value, ast.Call) and node.value.args else node.value
                    return set(ast.literal_eval(val))
    raise AssertionError("SHARED_SCRIPTS not found in setup.py")


class SharedScriptsWiringTest(unittest.TestCase):
    def test_every_referenced_bmad_script_is_installed_by_setup(self):
        shared = load_shared_scripts()
        self.assertGreater(len(shared), 0)
        missing_on_disk = sorted(name for name in shared if not (BMAD_SCRIPTS_DIR / name).is_file())
        self.assertEqual(
            missing_on_disk, [], f"SHARED_SCRIPTS entries missing from {BMAD_SCRIPTS_DIR}: {missing_on_disk}"
        )

        missing_from_allowlist: list[str] = []
        for pattern in ("*.md", "*.toml"):
            for path in sorted(SKILLS_DIR.rglob(pattern)):
                rel = path.relative_to(REPO_ROOT).as_posix()
                text = path.read_text(encoding="utf-8-sig")
                for match in SHARED_SCRIPT_REF_RE.finditer(text):
                    name = match.group(1)
                    if name not in shared:
                        missing_from_allowlist.append(f"{rel}: references _bmad/scripts/{name} (not in SHARED_SCRIPTS)")
        self.assertEqual(missing_from_allowlist, [], "\n".join(missing_from_allowlist))


if __name__ == "__main__":
    unittest.main()
