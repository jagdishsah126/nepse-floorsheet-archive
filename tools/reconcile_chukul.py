#!/usr/bin/env python3
"""Read-only whole-archive reconciliation against the Chukul API.

Compares each archived Floorsheet date with Chukul's published contract count
and turnover. It never writes to `Floorsheet/` or `Summary/`.

Examples:
    python3 tools/reconcile_chukul.py                 # last 30 days (polite default)
    python3 tools/reconcile_chukul.py --all
    python3 tools/reconcile_chukul.py --start 2026-12-01 --end 2026-12-18
    python3 tools/reconcile_chukul.py --all --output /tmp/opencode/chukul-audit.json
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from nepse_archive.verify import (  # noqa: E402
    FLOAT_TOLERANCE,
    fetch_chukul_floorsheet,
    get_available_dates,
    read_repo_csv,
)


def archive_totals(date: str) -> tuple[int, float] | None:
    content = read_repo_csv(f"Floorsheet/{date}.csv")
    if not content:
        return None
    count = 0
    turnover = 0.0
    for row in csv.DictReader(io.StringIO(content)):
        if not (row.get("contractId") or "").strip():
            continue
        count += 1
        try:
            turnover += float(row.get("contractAmount") or 0.0)
        except ValueError:
            pass
    return count, round(turnover, 2)


def reconcile(date: str, tolerance: float) -> dict:
    result = {
        "date": date,
        "archive_contracts": 0,
        "chukul_contracts": 0,
        "archive_turnover": 0.0,
        "chukul_turnover": 0.0,
        "count_delta": None,
        "turnover_delta": None,
        "passed": False,
        "error": None,
    }
    local = archive_totals(date)
    if local is None:
        result["error"] = "floorsheet not found"
        return result
    result["archive_contracts"], result["archive_turnover"] = local

    ok, records, error = fetch_chukul_floorsheet(date)
    if not ok:
        result["error"] = error
        return result

    count = sum(1 for item in records if str(item.get("transaction", "")).strip())
    turnover = 0.0
    for item in records:
        try:
            turnover += float(item.get("amount") or 0.0)
        except (TypeError, ValueError):
            pass
    result["chukul_contracts"] = count
    result["chukul_turnover"] = round(turnover, 2)
    result["count_delta"] = count - result["archive_contracts"]
    result["turnover_delta"] = round(result["chukul_turnover"] - result["archive_turnover"], 2)
    result["passed"] = (
        result["count_delta"] == 0
        and abs(result["turnover_delta"]) <= tolerance * max(1, count)
    )
    return result


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", help="First date (YYYY-MM-DD)")
    parser.add_argument("--end", help="Last date (YYYY-MM-DD)")
    parser.add_argument("--limit", type=int, default=30, help="Last N dates (default: 30)")
    parser.add_argument("--all", action="store_true", help="Audit every archived date")
    parser.add_argument("--tolerance", type=float, default=FLOAT_TOLERANCE)
    parser.add_argument("--output", type=Path, help="Write full JSON results here")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    dates = get_available_dates()
    if not dates:
        print("error: no Floorsheet dates found", file=sys.stderr)
        return 2

    if args.start:
        dates = [date for date in dates if date >= args.start]
    if args.end:
        dates = [date for date in dates if date <= args.end]
    if not args.all:
        dates = dates[-args.limit :]
    if not dates:
        print("error: no dates matched the requested range", file=sys.stderr)
        return 2

    results = []
    print(f"Auditing {len(dates)} date(s) against Chukul (read-only)...")
    for index, date in enumerate(dates, 1):
        result = reconcile(date, args.tolerance)
        results.append(result)
        status = "PASS" if result["passed"] else "FAIL"
        print(
            f"[{index}/{len(dates)}] {date}: {status} | "
            f"archive={result['archive_contracts']:,} chukul={result['chukul_contracts']:,} | "
            f"count_delta={result['count_delta']} turnover_delta={result['turnover_delta']}"
            + (f" | {result['error']}" if result["error"] else "")
        )
        time.sleep(0.3)

    failures = [result for result in results if not result["passed"]]
    print(f"\n{len(results) - len(failures)}/{len(results)} passed, {len(failures)} failed")
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps({"dates": len(results), "failures": len(failures), "results": results}, indent=2),
            encoding="utf-8",
        )
        print(f"JSON report: {args.output}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
