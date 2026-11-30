#!/usr/bin/env python3
"""Validate basic structure of a local market-data CSV; not source or freshness verification."""
import csv
import datetime as dt
import math
import sys
from pathlib import Path

REQUIRED = {"timestamp", "symbol", "price"}

def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python3 validate_market_csv.py <market.csv>", file=sys.stderr)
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
    if not rows:
        print("No market-data rows found", file=sys.stderr)
        return 1
    errors, seen = [], set()
    for line_no, row in enumerate(rows, start=2):
        timestamp = (row.get("timestamp") or "").strip()
        symbol = (row.get("symbol") or "").strip()
        raw_price = (row.get("price") or "").strip()
        if not timestamp:
            errors.append(f"line {line_no}: timestamp is empty")
        else:
            try:
                dt.datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            except ValueError:
                errors.append(f"line {line_no}: invalid ISO timestamp {timestamp}")
        if not symbol:
            errors.append(f"line {line_no}: symbol is empty")
        try:
            price = float(raw_price)
            if not math.isfinite(price) or price <= 0:
                errors.append(f"line {line_no}: price must be a positive finite number")
        except ValueError:
            errors.append(f"line {line_no}: invalid price {raw_price}")
        key = (timestamp, symbol)
        if key in seen:
            errors.append(f"line {line_no}: duplicate timestamp + symbol {key}")
        seen.add(key)
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Checked {len(rows)} rows. This does not verify source authenticity, freshness, currency or adjustment basis.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
