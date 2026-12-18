# NEPSE Smart Money Concepts toolkit (`nepse_smc`)

Bridges the two halves of NEPSE analysis that normally live apart:

1. **`Floorsheet/`** — 14-column contract-level trades (who bought/sold, at what price).
2. **`Summary/`** — pre-netted broker × scrip rows per day.

The toolkit turns that raw archive into:

| Layer | What it does | Module |
|---|---|---|
| **Candles** | Aggregates each floorsheet day into per-scrip daily OHLCV. Exact on timestamped days; flagged proxies on backfilled days. | `candles.py` |
| **SMC structure** | Runs the [`smartmoneyconcepts`](https://github.com/joshyattridge/smart-money-concepts) library (MIT) and flattens current state: BOS/CHoCH, swings, open FVG, order blocks, liquidity, retracement. | `indicators.py` |
| **Broker flow** | NEPSE-native "smart money": persistent buyers/sellers per scrip and an accumulation score. | `broker_flow.py` |
| **Screener + reports** | Combines flow + structure into a ranked daily watchlist and writes CSV + Markdown. | `screener.py` |
| **CLI** | `python -m nepse_smc <build\|signals\|brokers\|rank-brokers\|scan>` | `cli.py` |

> Research tooling, **not investment advice**. See [Caveats](#caveats).

---

## Install

The only extra dependency beyond the repo's scraper requirements (`pandas`, `numpy`) is `smartmoneyconcepts`:

```bash
pip install -r nepse_smc/requirements.txt
```

Requires Python 3.10+, `pandas>=1.5`, `numpy>=1.24`, `smartmoneyconcepts>=0.0.27`.
Run everything from the repository root.

---

## Quickstart

```bash
# 1. Sanity check the math (6 unit tests, no data files needed)
python -m unittest discover -s nepse_smc/tests -t .

# 2. See SMC structure for one symbol
python -m nepse_smc signals NABIL

# 3. See who was accumulating / distributing it recently
python -m nepse_smc brokers NABIL --days 20

# 4. Market-wide broker ranking
python -m nepse_smc rank-brokers --days 20

# 5. Build the combined watchlist (writes nepse_smc/Reports/)
python -m nepse_smc scan --days 20 --top 25
```

A pre-built candle cache ships in `nepse_smc/data/daily_candles.csv.gz`, so the first command runs immediately. To rebuild it from `Floorsheet/` yourself:

```bash
python -m nepse_smc build --start 2025-01-01 --end 2026-12-17
```

---

## The data gap this closes

`smartmoneyconcepts` needs an OHLCV DataFrame. The floorsheet archive has no candles. Aggregating contracts gives you one:

```
high     = max(contractRate)        exact every day
low      = min(contractRate)        exact every day
volume   = sum(contractQuantity)    exact every day
turnover = sum(contractAmount)      exact every day
vwap     = turnover / volume        exact every day
```

True **open/close** need the intraday order of trades, which only exists when `tradeTime` is populated. In the archive as of **2026-12-17**:

| | Days | Notes |
|---|---:|---|
| Total floorsheet days | 445 | 2025-01-01 → 2026-12-17 |
| Days with `tradeTime` (exact open/close) | 49 | 2026-09-17 → 2026-12-17 (scraper-observed; a few gaps) |
| Backfilled days (no `tradeTime`) | 396 | close = VWAP, open = previous close |

Every candle row carries **`close_exact`** (`True`/`False`). The `signals` command always shows two views side by side: **full history** (proxy close on backfilled days) and **exact OHLC only** (49-day subset). Treat the proxy view as approximate — highs, lows and volume are real, the close used for BOS/CHoCH is not.

---

## Methodology

### SMC indicators (`indicators.py`)

Wraps the library's functions with no changes to their logic:

| Field | Source |
|---|---|
| `structure_label`, `structure_bias`, `structure_level`, `structure_date` | latest non-null `BOS`/`CHoCH` row from `smc.bos_choch(close_break=True)` |
| `last_bos_*`, `last_choch_*` | most recent of each kind separately |
| `last_swing_high/low_*` | `smc.swing_highs_lows` |
| `fvg_open_*`, `fvg_nearest_*` | `smc.fvg(join_consecutive=True)`; open = `MitigatedIndex == 0` |
| `ob_open_*`, `ob_nearest_*` | `smc.ob(close_mitigation=False)`; open = `MitigatedIndex == 0` |
| `liq_above_level`, `liq_below_level`, `liq_unswept_count` | `smc.liquidity(range_percent=0.01)`; unswept = `Swept == 0` |
| `retracement_*` | `smc.retracements` |

Swing length defaults: `10` for full history, `5` for the exact-OHLC subset (fewer bars). Both are auto-clamped for short series.

> Library convention: open/unmitigated zones have `MitigatedIndex == 0` (not NaN).

### Data quality: days without broker attribution

Six archived days currently have **no broker data**: `2026-12-01`, `2026-12-02`, `2026-12-10`, `2026-12-11`, `2026-12-15`, `2026-12-16`. Their floorsheets have blank `buyerMemberId`/`sellerMemberId` (and far fewer contracts than normal), and their `Summary/` files contain a single unknown-broker row with blank `broker_id`.

Handling built into the toolkit:

* `load_brokers` drops rows with blank `broker_id`; they cannot be attributed.
* The broker-flow window counts the **last N trading days that actually have broker data**, skipping unknown-broker days. Skipped days between the window start and end are listed in the report header and in the CLI output (and in `meta["excluded_days"]`).
* Because those days have partial floorsheets, their candle high/low/volume may be understated too. They still get candles; only the flow window skips them.

### Broker flow (`broker_flow.py`)

Window = last *N* trading days with broker data (default 20) from `Summary/*_brokers.csv`.

For each scrip × broker over the window:

* `days` — days the broker traded the scrip
* `buy_days` / `sell_days` — days ending net long / net short
* `is_persistent_buyer` — net long over the window **and** `buy_days / days >= 0.60` **and** active `>= 3` days
* `is_persistent_seller` — mirror on the sell side

Scrip accumulation score:

```
PB = sum of net_qty for persistent buyers
PS = sum of -net_qty for persistent sellers

flow_score = 50 + 50 * (PB - PS) / (PB + PS)      (50 if PB + PS = 0)
```

**50** = persistent buyers and sellers cancel out (or neither exists). **> 50** = persistent buyers dominate. **< 50** = persistent sellers dominate. `persistent_imbalance_pct = 100 * (PB - PS) / volume`.

Also reported: top accumulator/distributor by net qty, active brokers, top-5 turnover concentration.

Broker-level caveat: `Summary/` identifies broker **houses**, not beneficial owners. A broker buying may be acting for many clients.

### Combined watchlist (`screener.py`)

```
smc_score = 50 + 25 * structure_bias(full history) + 15 * structure_bias(exact-OHLC subset)
combined  = 0.60 * flow_score + 0.40 * smc_score
```

Both components are 0–100; the combined score is a ranking heuristic, not a probability. Filters: turnover over the window ≥ `--min-turnover` (default NPR 5,000,000; lower it for small caps). Tags explain the drivers, e.g. `persistent_accumulation`, `persistent_buyers_x3`, `bullish_bos`, `open_bull_fvg_x1`, `active_bull_ob`, `exact_bearish_choch`.

---

## Outputs

`python -m nepse_smc scan` writes:

* `nepse_smc/Reports/watchlist_<date>.csv` — every symbol that passed the filter, all columns
* `nepse_smc/Reports/watchlist_<date>.md` — top N table, methodology reminder, caveats

Key CSV columns:

| Column | Meaning |
|---|---|
| `rank`, `symbol`, `date`, `close`, `close_exact` | ranking and price context (`close_exact=False` → VWAP proxy close) |
| `combined_score`, `flow_score`, `smc_score` | scores explained above |
| `persistent_buyers/sellers`, `persistent_buyer_qty/seller_qty`, `persistent_imbalance_pct` | flow detail |
| `top_accumulator`, `top_accumulator_net_qty`, `top_accumulator_buy_days` | largest net buyer |
| `top_distributor`, `top_distributor_net_qty`, `top_distributor_sell_days` | largest net seller |
| `top5_turnover_share_pct`, `active_brokers` | concentration |
| `structure`, `structure_date`, `structure_level`, `structure_bias` | latest BOS/CHoCH on full history |
| `exact_structure`, `exact_structure_date`, `exact_bars` | same on exact-OHLC subset (`exact_bars` = how many exact candles the symbol has; analysis runs at >= 20) |
| `fvg_open_*`, `fvg_nearest_*`, `ob_open_*`, `ob_nearest_*` | open zones and nearest zone to price |
| `liq_above_level`, `liq_below_level` | nearest unswept liquidity levels |
| `retracement_direction`, `retracement_current_pct` | current pullback vs last swing leg |
| `swing_high_level`, `swing_low_level` | last confirmed swings |
| `tags` | comma-separated driver labels |

---

## CLI reference

```
python -m nepse_smc build        [--start YYYY-MM-DD] [--end YYYY-MM-DD] [--out PATH]
python -m nepse_smc signals SYM  [--end DATE] [--swing 10] [--range-percent 0.01] [--refresh] [--json]
python -m nepse_smc brokers SYM  [--end DATE] [--days 20] [--top 10] [--refresh] [--json]
python -m nepse_smc rank-brokers [--end DATE] [--days 20] [--top 15] [--refresh] [--json]
python -m nepse_smc scan         [--end DATE] [--days 20] [--top 25] [--min-turnover 5000000]
                                 [--swing 10] [--exact-swing 5] [--out DIR] [--refresh] [--no-write]
```

Notes:

* `--end` defaults to the latest day present in both `Floorsheet/` and `Summary/`.
* `--refresh` rebuilds the candle cache from `Floorsheet/` (445 files, a couple of minutes) before running.
* `signals`, `brokers`, `rank-brokers`, `scan` all accept `--json` where useful for scripting (scan is tabular; use the CSV).

### Daily refresh (optional)

Once a day has been scraped and committed (`Floorsheet/YYYY-MM-DD.csv` + `Summary/`), run:

```bash
python -m nepse_smc build --start 2026-12-18      # or full rebuild / incremental single day
python -m nepse_smc scan --top 25
```

`build --start <date>` produces a partial cache; pass all days you need, or omit `--start`/`--end` for a full rebuild.

---

## Caveats

* **Not investment advice.** Scores are transparent heuristics over short windows. No backtest has been run; the archive has only 49 days of true open/close for SMC validation.
* **Data quality gaps.** Six recent days (`2026-12-01`, `12-02`, `12-10`, `12-11`, `12-15`, `12-16`) lack broker attribution in this archive and are skipped in the flow window (listed in each report). Their floorsheets are also partial, so candles for those days may understate high/low/volume. Re-scrape or repair before trusting those dates.
* **Proxy closes.** 396 of 445 days have no `tradeTime`; close = VWAP, open = previous close there. Real high/low/volume, synthetic open/close. Always check `close_exact` / prefer the exact view for SMC signals.
* **SMC was designed for 24h intraday markets.** NEPSE has one ~5-hour session and price bands. Daily-bar BOS/FVG/OB on NEPSE is an adaptation, not the original context. Intraday candles could be built for the 49 timestamped days (`Floorsheet` has `tradeTime`).
* **Broker houses ≠ beneficial owners.** Net broker flow is an inference about a house's clients, not proof of one smart operator.
* **Window sensitivity.** 20 days is short; raising `--days` changes persistence flags and scores. Persistence thresholds (60%, min 3 days) live in `config.py`.
* **Data provenance/licence.** Code here is MIT. Market data remains © NEPSE and is governed by the repository's `NOTICE.md` / `credit.md`. The `smartmoneyconcepts` library is MIT © Josh Yattridge. See `smartmoneyconcepts` credit banner (`export SMC_CREDIT=0` silences it; this package sets that by default).

---

## Files

```
nepse_smc/
├── __init__.py
├── __main__.py            # python -m nepse_smc
├── cli.py                 # argparse commands
├── config.py              # paths + thresholds
├── candles.py             # floorsheet → daily OHLCV (exact / proxy)
├── indicators.py          # smartmoneyconcepts wrapper + state flattening
├── broker_flow.py         # Summary → persistent flow metrics
├── screener.py            # combined score + report writer
├── requirements.txt
├── data/
│   └── daily_candles.csv.gz   # committed candle cache (rebuilt by `build`)
├── Reports/
│   └── watchlist_<date>.{csv,md}
└── tests/
    └── test_pipeline.py   # unittest suite (no data files required)
```
