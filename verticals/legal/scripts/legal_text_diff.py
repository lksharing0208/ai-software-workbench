#!/usr/bin/env python3
"""Show a unified text diff; it is not a legal risk assessment."""
import difflib
import sys
from pathlib import Path

def main() -> int:
    if len(sys.argv) != 3:
        print("Usage: python3 legal_text_diff.py <old.txt> <new.txt>", file=sys.stderr)
        return 2
    old_path, new_path = map(Path, sys.argv[1:])
    if not old_path.is_file() or not new_path.is_file():
        print("Both inputs must be existing files.", file=sys.stderr)
        return 2
    try:
        old = old_path.read_text(encoding="utf-8").splitlines(keepends=True)
        new = new_path.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeError) as exc:
        print(f"Cannot read text: {exc}", file=sys.stderr)
        return 2
    result = "".join(difflib.unified_diff(old, new, fromfile=str(old_path), tofile=str(new_path)))
    print(result if result else "No line-level differences found.")
    print("Text diff is not legal analysis; review the full contract, attachments and applicable law.", file=sys.stderr)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
