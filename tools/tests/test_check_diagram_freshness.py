"""Unit tests for tools/check_diagram_freshness.py."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import check_diagram_freshness as freshness


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


class DiagramFreshnessTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def test_extract_svg_semantic_tokens_ignores_geometry_and_styles(self):
        svg_v1 = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
            "<title>Flow</title><desc>A to B</desc>"
            '<rect x="1" y="2" width="10" height="10"/>'
            "<text>Step 1</text><text>Step  2</text></svg>"
        )
        svg_v2 = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            "<title>Flow</title><desc>A   to B</desc>"
            '<rect x="5" y="6" width="20" height="20" rx="4"/>'
            "<text>Step 1</text><text>Step 2</text></svg>"
        )
        svg_v3 = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">'
            "<title>Flow</title><desc>A to B</desc>"
            "<text>Step 1</text><text>Step 2 Updated</text></svg>"
        )
        self.assertEqual(
            freshness.extract_svg_semantic_tokens(svg_v1),
            freshness.extract_svg_semantic_tokens(svg_v2),
        )
        self.assertNotEqual(
            freshness.extract_svg_semantic_tokens(svg_v1),
            freshness.extract_svg_semantic_tokens(svg_v3),
        )
        self.assertIsNone(freshness.extract_svg_semantic_tokens("<svg><unclosed"))

    def test_cosmetic_svg_edit_passes_without_sidecar_change(self):
        problems = freshness.check_diagram_freshness(
            self.root,
            [("M", "docs-site/src/diagrams/build-run.svg")],
            svg_change_checker=lambda _path, _status: False,
        )
        self.assertEqual(problems, [])

    def test_semantic_svg_edit_without_sidecar_fails(self):
        problems = freshness.check_diagram_freshness(
            self.root,
            [("M", "docs-site/src/diagrams/build-run.svg")],
            svg_change_checker=lambda _path, _status: True,
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("docs-site/src/diagrams/build-run.txt", problems[0])

    def test_semantic_svg_edit_with_sidecar_passes(self):
        problems = freshness.check_diagram_freshness(
            self.root,
            [
                ("M", "docs-site/src/diagrams/build-run.svg"),
                ("M", "docs-site/src/diagrams/build-run.txt"),
            ],
            svg_change_checker=lambda _path, _status: True,
        )
        self.assertEqual(problems, [])

    def test_standalone_raster_image_with_sidecar_requires_sidecar_update(self):
        write(self.root / "docs" / "images" / "bmad-v7-overview.txt", "Overview\n")
        problems = freshness.check_diagram_freshness(
            self.root,
            [("M", "docs/images/bmad-v7-overview.png")],
        )
        self.assertEqual(len(problems), 1)
        self.assertIn("docs/images/bmad-v7-overview.txt", problems[0])

        ok = freshness.check_diagram_freshness(
            self.root,
            [
                ("M", "docs/images/bmad-v7-overview.png"),
                ("M", "docs/images/bmad-v7-overview.txt"),
            ],
        )
        self.assertEqual(ok, [])

    def test_exported_diagram_png_defers_to_source_svg(self):
        write(self.root / "docs-site" / "src" / "diagrams" / "bmad-delivery-loop.svg", "<svg/>")
        write(self.root / "docs" / "images" / "bmad-delivery-loop.txt", "Loop\n")
        problems = freshness.check_diagram_freshness(
            self.root,
            [("M", "docs/images/bmad-delivery-loop.png")],
        )
        self.assertEqual(problems, [])


if __name__ == "__main__":
    unittest.main()
