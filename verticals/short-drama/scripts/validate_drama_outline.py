#!/usr/bin/env python3
"""Validate a short-drama episode-outline CSV without changing the input."""
import csv
import sys
from pathlib import Path

REQUIRED = {"episode", "title", "summary", "hook"}

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 validate_drama_outline.py <outline.csv>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 2
    try:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            missing = REQUIRED - set(reader.fieldnames or [])
            if missing:
                print("Missing fields: " + ", ".join(sorted(missing)), file=sys.stderr)
                return 1
            rows = list(reader)
    except (OSError, UnicodeError, csv.Error) as exc:
        print(f"Cannot read CSV: {exc}", file=sys.stderr)
        return 2
    seen, errors = set(), []
    for line_no, row in enumerate(rows, start=2):
        episode = (row.get("episode") or "").strip()
        if not episode:
            errors.append(f"line {line_no}: episode is empty")
        elif episode in seen:
            errors.append(f"line {line_no}: duplicate episode {episode}")
        seen.add(episode)
        for field in ("title", "summary", "hook"):
            if not (row.get(field) or "").strip():
                errors.append(f"line {line_no}: {field} is empty")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(rows)} episodes; this validates format only, not story quality or market performance.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
