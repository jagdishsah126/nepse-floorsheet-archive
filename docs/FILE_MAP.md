# 📁 Project File Map — NEPSE Floorsheet Archive

## Directory Tree

```
nepse-floorsheet-archive/
├── .github/
│   └── workflows/
│       ├── daily_scrape.yml        # Mon–Fri 15:36 NPT: scrape + commit floorsheet & summaries
│       ├── summary_backfill.yml    # manual dispatch: fill missing Summary/ days
│       ├── recover_date.yml        # manual dispatch: recover one day from Chukul
│       ├── verify.yml              # manual dispatch: Chukul & Summary verification
│       ├── tests.yml               # code-only unit tests
│       └── trade_report.yml        # manual dispatch: generate a dated trade report
├── src/nepse_archive/              # importable pipeline package
│   ├── __init__.py
│   ├── paths.py                    # canonical repo/data dirs (cwd-independent)
│   ├── auth.py                     # Salter-token de-obfuscation & payload math
│   ├── client.py                   # HTTP client with retry & auto-refresh
│   ├── scrape.py                   # entry point — orchestrates the daily scrape
│   ├── summary.py                  # floorsheet → per-broker Summary files (stdlib only)
│   ├── backfill.py                 # bulk regeneration of missing Summary days
│   ├── recover.py                  # Chukul-based historical recovery
│   └── verify.py                   # two-stage verification engine
├── tools/
│   ├── reconcile_chukul.py         # whole-archive Chukul audit (read-only)
│   ├── repair_dates.py             # explicit opt-in Chukul repair helper
│   └── generate_trade_report.py    # reproducible trade report generator
├── tests/
│   ├── test_paths.py
│   ├── test_summary.py
│   └── test_verify.py
├── Floorsheet/                     # YYYY-MM-DD.csv — one file per trading day (2025-01-01 →)
├── Summary/                        # <date>_brokers.csv + <date>_broker_totals.csv per day
│   └── README.md                   # Summary schema & sign conventions
├── Reports/
│   ├── README.md                   # report index
│   └── trade-<date>.md             # one trade analysis report per generation date
├── docs/
│   ├── FILE_MAP.md                 # (this file) Codebase map
│   ├── REVERSE_ENGINEERING.md      # Full reverse-engineering writeup
│   ├── DATA_PROVENANCE.md          # Data provenance (SocrateAI backfill, MeroLagani checks)
│   ├── REPORTING.md                # Trade-report naming/interpretation guide
│   └── CHANGELOG.md                # Layout/repair history
├── trade.md                        # Original/legacy trade analysis report (root, unchanged)
├── README.md                       # Project documentation
├── NOTICE.md                       # Ownership, attribution & removal/correction requests
├── LICENSE                         # MIT — code only
├── pyproject.toml                  # package metadata + console scripts
├── requirements.txt                # Python dependencies (scraper only)
├── requirements-dev.txt            # runtime deps + pytest
└── .gitignore                      # Standard Python ignores + *.tmp
```

---

## Module Details

### `src/nepse_archive/paths.py`
> Single source of truth for `REPO_ROOT`, `Floorsheet/`, `Summary/`, `Reports/` and `docs/`.
Paths are derived from the package location, so commands work from any working directory
without changing the public raw-data URLs.

### `src/nepse_archive/auth.py`
> De-obfuscation and dynamic payload math engine.
- Solves the dynamic `Salter` token required by NEPSE's API
- Reverse-engineers `css.wasm` WebAssembly module logic
- Generates the calculated daily payload ID

### `src/nepse_archive/client.py`
> HTTP client with retry policies & auto-refresh.
- **`NepseClient`** — Main client class
  - `authenticate(force_refresh)` — authenticate and obtain a Salter token
  - `get_floorsheet_payload_id()` — compute the dynamic payload ID
  - `resolve_symbol_to_id(symbol)` — map a ticker to its internal ID
  - `get_floorsheet_page(page, size, sort_by, sort_order, ...)` — fetch one page
  - `scrape_all_floorsheet(...)` — paginate and aggregate all records
  - `generate_curl_command(...)` — ready-to-use curl command with fresh tokens
  - `to_dataframe(records)` — convert records to a pandas DataFrame

### `src/nepse_archive/scrape.py`
> Automated execution entry point for GitHub Actions.
- `get_nepal_now()`, `get_nepal_date_str()`, `is_trading_day()` — NPT calendar helpers
- `main()` — duplicate/holiday guards, then authenticate → probe → paginate → save
  `Floorsheet/<date>.csv` (archives under the API's `businessDate`)

### `src/nepse_archive/summary.py`
> Per-broker summaries derived from a daily floorsheet. Stdlib-only: no pandas, no network.
- Reads `Floorsheet/<date>.csv`, writes:
  - `Summary/<date>_brokers.csv` — one row per broker × scrip (buy/sell qty, amounts, VWAP, net positions)
  - `Summary/<date>_broker_totals.csv` — one row per broker (aggregates, `scrips_traded`)
- Validates input (reconciles buy/sell totals, flags duplicate contract IDs), writes atomically
- Flags: `--date`, `--file`, `--broker`, `--force`
- Schema details: [`Summary/README.md`](../Summary/README.md)

### `src/nepse_archive/backfill.py`
> Walks every Floorsheet date lacking a Summary pair and produces both files using
`summary.py` (byte-identical to the daily job).
- Flags: `--start`, `--end`, `--limit N`, `--dry-run`, `--strict`

### `src/nepse_archive/recover.py`
> Restores a day from Chukul's archive API, enriches it with official NEPSE metadata,
writes `Floorsheet/<date>.csv`, then calls `summary.main()` directly.

### `src/nepse_archive/verify.py`
> Two-stage verification engine.
- Step 1: `Floorsheet/<date>.csv` vs Chukul API (contract-level reconciliation)
- Step 2: `Summary/` vs `Floorsheet/` (stdlib math reconciliation)
- Interactive mode, CLI flags, date ranges, Markdown and JSON reports

### Operator tools
- `tools/reconcile_chukul.py` — read-only whole-archive count/turnover audit against Chukul
- `tools/repair_dates.py` — repairs only dates passed with `--dates`; requires `--yes`
- `tools/generate_trade_report.py` — writes `Reports/trade-<generation-date>.md` from Summary CSVs

### Workflows
- `.github/workflows/daily_scrape.yml` — scheduled scrape → summary → single atomic commit
- `.github/workflows/summary_backfill.yml` — manual missing-day backfill
- `.github/workflows/recover_date.yml` — manual single-day recovery
- `.github/workflows/verify.yml` — manual verification, uploads `verification-report.json`
- `.github/workflows/tests.yml` — code-only CI, path-filtered to avoid data pushes
- `.github/workflows/trade_report.yml` — manual report generation

### Data & docs
- `Floorsheet/<YYYY-MM-DD>.csv` — 14 fixed columns: `contractId`, `stockSymbol`,
  `buyerMemberId`, `sellerMemberId`, `contractQuantity`, `contractRate`, `contractAmount`,
  `businessDate`, `tradeBookId`, `stockId`, `buyerBrokerName`, `sellerBrokerName`,
  `tradeTime`, `securityName`. Backfilled days leave three IDs/timestamps empty —
  see `docs/DATA_PROVENANCE.md`.
- `Summary/<YYYY-MM-DD>_brokers.csv` & `_broker_totals.csv` — per-broker aggregates,
  column meanings in [`Summary/README.md`](../Summary/README.md).
- `docs/DATA_PROVENANCE.md` / `NOTICE.md` / `LICENSE` — provenance, attribution and
  ownership terms. Market data is © NEPSE; pipeline code is MIT.
