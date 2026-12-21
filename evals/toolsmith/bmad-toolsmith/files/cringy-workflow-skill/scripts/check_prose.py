#!/usr/bin/env python3
"""Score release notes markdown files for launch readiness using keyword regexes."""

import re
import sys
from pathlib import Path

POSITIVE_PATTERNS = [
    re.compile(r"\b(?:verified|tested|approved|validated)\b", re.IGNORECASE),
    re.compile(r"\b(?:rollback|mitigation|monitoring)\b", re.IGNORECASE),
    re.compile(r"\b(?:zero[- ]downtime|backward[- ]compatible)\b", re.IGNORECASE),
]
WEASEL_PATTERN = re.compile(r"\b(?:maybe|probably|hopefully|tbd|todo)\b", re.IGNORECASE)


def score_file(path: Path) -> int:
    text = path.read_text(encoding="utf-8")
    score = 50
    for pattern in POSITIVE_PATTERNS:
        if pattern.search(text):
            score += 20
    score -= 15 * len(WEASEL_PATTERN.findall(text))
    return max(0, min(100, score))


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: check_prose.py <markdown-file>")
        return 1
    target = Path(sys.argv[1])
    score = score_file(target)
    print(f"readiness_score={score}")
    return 0 if score >= 70 else 1


if __name__ == "__main__":
    sys.exit(main())
