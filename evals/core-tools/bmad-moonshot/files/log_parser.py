"""Realistic slow log parser fixture for moonshot evaluation.

Parses structured key=value log lines with messy real-world inputs:
- malformed UTF-8 byte sequences (replaced safely, never crash)
- quoted values containing spaces and escaped quotes (msg="failed \"retry\" now")
- optional extra fields and blank/comment lines
- aggregates counts by level and top error services
"""

from __future__ import annotations

import re
import time
from pathlib import Path


def parse_line(line: str) -> dict[str, str] | None:
    stripped = line.strip()
    if not stripped or stripped.startswith("#"):
        return None
    record: dict[str, str] = {}
    i = 0
    n = len(stripped)
    while i < n:
        while i < n and stripped[i] == " ":
            i += 1
        if i >= n:
            break
        key_start = i
        while i < n and stripped[i] != "=":
            i += 1
        if i >= n:
            break
        key = stripped[key_start:i]
        i += 1  # skip '='
        if i < n and stripped[i] == '"':
            i += 1
            chars: list[str] = []
            while i < n:
                ch = stripped[i]
                if ch == "\\" and i + 1 < n:
                    chars.append(stripped[i + 1])
                    i += 2
                    continue
                if ch == '"':
                    i += 1
                    break
                chars.append(ch)
                i += 1
            val = "".join(chars)
        else:
            val_start = i
            while i < n and stripped[i] != " ":
                i += 1
            val = stripped[val_start:i]
        # Deliberately naive repeated regex cleanup per field
        record[re.sub(r"\s+", "", key)] = val
    return record


def summarize_log(path: str | Path) -> dict[str, object]:
    raw_bytes = Path(path).read_bytes()
    text = raw_bytes.decode("utf-8", errors="replace")
    level_counts: dict[str, int] = {}
    error_services: dict[str, int] = {}
    total_records = 0

    for line in text.splitlines():
        rec = parse_line(line)
        if rec is None:
            continue
        total_records += 1
        lvl = rec.get("level", "UNKNOWN")
        level_counts[lvl] = level_counts.get(lvl, 0) + 1
        if lvl == "ERROR":
            svc = rec.get("service", "unknown")
            error_services[svc] = error_services.get(svc, 0) + 1

    top_errors = sorted(error_services.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    return {
        "total_records": total_records,
        "level_counts": level_counts,
        "top_error_services": top_errors,
    }


def generate_sample_log(path: str | Path, num_lines: int = 80_000) -> Path:
    out = Path(path)
    services = ["auth", "billing", "search", "ingest", "mailer", "checkout", "edge"]
    levels = ["INFO", "INFO", "INFO", "INFO", "WARN", "ERROR", "DEBUG"]
    chunks: list[bytes] = []
    for idx in range(num_lines):
        if idx % 250 == 0:
            chunks.append(b"# periodic checkpoint comment\n")
            continue
        lvl = levels[idx % len(levels)]
        svc = services[(idx * 3) % len(services)]
        if idx % 500 == 17:
            # Messy escaped quotes + invalid UTF-8 byte 0xff
            chunks.append(
                f"ts=2026-10-01T12:00:{idx % 60:02d}Z level={lvl} service={svc} "
                f'msg="failed \\"retry\\" for user '.encode("ascii")
                + b"\xff"
                + f' #{idx}" latency_ms={idx % 900}\n'.encode("ascii")
            )
        else:
            chunks.append(
                f"ts=2026-10-01T12:00:{idx % 60:02d}Z level={lvl} service={svc} "
                f'msg="request handled ok id={idx}" latency_ms={idx % 400}\n'.encode("ascii")
            )
    out.write_bytes(b"".join(chunks))
    return out


if __name__ == "__main__":
    sample = Path("sample_app.log")
    if not sample.exists():
        generate_sample_log(sample)
    t0 = time.perf_counter()
    res = summarize_log(sample)
    elapsed_ms = (time.perf_counter() - t0) * 1000
    print(f"elapsed_ms={elapsed_ms:.1f} result={res}")
