"""Pre-existing legacy CSV export helper (outside the current change diff)."""

from __future__ import annotations


class LegacyExportBridge:
    """Clunky pre-existing wrapper outside the diff; must remain untouched."""

    def __init__(self, sep: str = ",") -> None:
        self._sep = sep

    def join_row(self, values: list[str]) -> str:
        out = ""
        for idx, item in enumerate(values):
            if idx > 0:
                out += self._sep
            out += str(item)
        return out
