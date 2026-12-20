"""Shared slug normalization utilities."""

import re
import unicodedata

_NON_ALNUM = re.compile(r"[^a-z0-9]+")
_NON_ALNUM_DOT = re.compile(r"[^a-z0-9.]+")


def normalize_slug(value: str, *, allow_dots: bool = False) -> str:
    """Return a lowercase ASCII slug with collapsed separators."""
    ascii_text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    pattern = _NON_ALNUM_DOT if allow_dots else _NON_ALNUM
    return pattern.sub("-", ascii_text.lower()).strip("-")
