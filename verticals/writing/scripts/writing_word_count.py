#!/usr/bin/env python3
"""Count basic text statistics for a local UTF-8 file."""
import sys
from pathlib import Path

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 writing_word_count.py <text-file>", file=sys.stderr)
        return 2
    path = Path(sys.argv[1])
    if not path.is_file():
        print(f"File not found: {path}", file=sys.stderr)
        return 2
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as exc:
        print(f"Cannot read text: {exc}", file=sys.stderr)
        return 2
    print(f"Characters incl. whitespace: {len(text)}")
    print(f"Non-whitespace characters: {sum(not char.isspace() for char in text)}")
    print(f"Whitespace-separated tokens: {len(text.split())}")
    print(f"Lines: {len(text.splitlines())}")
    print("Counting conventions vary by publisher and platform.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
