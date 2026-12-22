#!/usr/bin/env python3
"""Repair explicitly listed dates from Chukul's archive (opt-in, destructive).

This tool rewrites `Floorsheet/<date>.csv` and its two Summary files. It is
gated: dates must be supplied with `--dates` and the caller must pass `--yes`
(unless `--dry-run`). Repaired rows carry Chukul's schema, so `tradeTime`,
`tradeBookId` and `stockId` are blank — see `docs/DATA_PROVENANCE.md`.

Examples:
    python3 tools/repair_dates.py --dates 2026-12-01 --dry-run
    python3 tools/repair_dates.py --dates 2026-12-01 2026-12-02 --yes
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from nepse_archive import recover, summary  # noqa: E402
from nepse_archive.client import NepseClient  # noqa: E402


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dates", nargs="+", required=True, help="Dates to repair (YYYY-MM-DD)")
    parser.add_argument("--dry-run", action="store_true", help="Fetch and count only; write nothing")
    parser.add_argument("--yes", action="store_true", help="Confirm that market data may be rewritten")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    dates = sorted(set(args.dates))
    if not args.dry_run and not args.yes:
        print("error: refusing to rewrite market data without --yes (use --dry-run to inspect)", file=sys.stderr)
        return 2

    print("=" * 60)
    print("Chukul-based date repair")
    print(f"Dates: {', '.join(dates)}")
    print("Mode: " + ("DRY RUN (no writes)" if args.dry_run else "WRITE (--yes supplied)"))
    print("=" * 60)

    broker_map: dict = {}
    sec_map: dict = {}
    if not args.dry_run:
        broker_map, sec_map = recover.get_nepse_metadata(NepseClient())

    failed: list[str] = []
    for date in dates:
        raw_records = recover.fetch_chukul_floorsheet(date)
        if not raw_records:
            print(f"[{date}] ERROR: no Chukul records retrieved", file=sys.stderr)
            failed.append(date)
            continue
        print(f"[{date}] Chukul rows: {len(raw_records):,}")
        if args.dry_run:
            continue
        recover.build_and_save_floorsheet(date, raw_records, broker_map, sec_map)
        exit_code = summary.main(["--date", date, "--force"])
        if exit_code != 0:
            print(f"[{date}] ERROR: summary regeneration exited {exit_code}", file=sys.stderr)
            failed.append(date)

    print(f"\nDone: {len(dates) - len(failed)}/{len(dates)} date(s) handled, {len(failed)} failure(s)")
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
