"""CLI command for exporting report bundles."""

import argparse
import re
from pathlib import Path


def _make_export_slug(label: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", label.lower())
    return cleaned.strip("-")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Export report data.")
    parser.add_argument("name", help="Report label used for the output filename.")
    parser.add_argument("--output-format", choices=("csv", "json", "parquet"), default="csv", help="Output format.")
    parser.add_argument("--out", type=Path, default=Path("dist"), help="Destination directory.")
    return parser


def resolve_output_path(name: str, out_dir: Path, fmt: str) -> Path:
    return out_dir / f"{_make_export_slug(name)}.{fmt}"
