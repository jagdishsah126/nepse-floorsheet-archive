# Changelog

## Organized branch — scraper resilience & 2026-12-22 recovery

- `nepse_archive.client.get_floorsheet_page()` now retries transient HTTP 404/429/5xx
  and malformed responses with backoff (5 attempts), recomputes the dynamic payload
  ID per attempt, and forces re-authentication on 401/`UNAUTHORIZED`.
- `nepse_archive.scrape` falls back to Chukul's archived records when NEPSE pagination
  still fails, so a flaky API response no longer costs an entire trading day.
- Added `tests/test_client.py` covering 404 retry, 401 re-auth, and persistent-failure
  behaviour.
- Restored `Floorsheet/2026-12-22.csv` + both Summary files from Chukul (37,707
  contracts, NPR 3,534,627,460.84); Step-2 reconciliation PASS and 0 missing/extra
  contracts vs Chukul. Disclosed in `docs/DATA_PROVENANCE.md` and `NOTICE.md`.

## Organized branch — Phase 4 (automation & hygiene)

- Added `tests.yml` (path-filtered unit-test CI, so multi-GB data pushes do not trigger it).
- Added `trade_report.yml` (manual generation of a dated report into `Reports/`).
- Added operator tools: `tools/reconcile_chukul.py` (read-only audit),
  `tools/repair_dates.py` (explicit opt-in repairs, `--yes` required) and
  `tools/generate_trade_report.py` (reproducible Summary-only report).
- Added a `concurrency` group to `daily_scrape.yml` to prevent overlapping scrape runs.

## Organized branch — Phase 3 (cleanup)

- Removed the temporary root-level compatibility shims.
- README and `docs/FILE_MAP.md` now document only `python -m nepse_archive.*`
  entrypoints and installed console scripts.

## Organized branch — Phase 2 (code relocation)

- Moved all seven scripts into the importable `src/nepse_archive/` package.
- Added `paths.py` as the single source of truth for `Floorsheet/` and `Summary/`,
  making commands independent of the current working directory while preserving
  the public raw-data URLs.
- Converted cross-script imports and `recover`'s shell-out into direct package calls.
- Workflows now install the package and call `python -m nepse_archive.<module>`.
- Added offline unit tests (`tests/test_paths.py`, `test_summary.py`, `test_verify.py`)
  and `requirements-dev.txt`.
- Verified byte-identical regenerated summaries and full offline Step-2 reconciliation.

## Organized branch — Phase 1 (repository layout)

- Moved docs to `docs/`: `FILE_MAP.md`, `REVERSE_ENGINEERING.md`, `DATA_PROVENANCE.md`.
- Moved `trade-2026-12-21.md` to `Reports/` and added `Reports/README.md` index.
- Added `docs/REPORTING.md` and `docs/CHANGELOG.md`.
- Added `pyproject.toml` for package/console-script metadata.
- Updated README/NOTICE/FILE_MAP links; kept `trade.md` at root as legacy.

## Archive repairs (main branch)

- Repaired 10 floorsheet dates via Chukul-verified records and regenerated their summaries:
  2026-03-23/24/29, 2026-04-10 (missing contracts) and
  2026-12-01/02/10/11/15/16 (blank broker IDs, duplicates, self-trade artifacts).
- Added `trade.md` and `trade-2026-12-21.md` analysis reports.
