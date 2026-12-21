# Changelog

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
