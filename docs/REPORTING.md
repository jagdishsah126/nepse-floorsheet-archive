# Reporting conventions

## Where reports live

- `Reports/trade-<YYYY-MM-DD>.md` — one file per generation date.
- The date in the filename is the **generation date**, not the trading day.
- Every report must state: generation date, coverage range, and latest trading day used.
- `trade.md` at the root is a legacy artifact and is not updated.

## How to generate

```bash
python3 tools/generate_trade_report.py            # writes Reports/trade-<today>.md
python3 tools/generate_trade_report.py --date 2026-12-21 --output /tmp/report.md
```

The generator reads `Summary/*_broker_totals.csv` and `Summary/*_brokers.csv` only;
it never modifies market data.

## What a report contains

1. Data audit and repair summary.
2. Last 10 trading days: turnover/contracts vs 20-day averages.
3. Latest-day snapshot and top brokers.
4. Unusual turnover spikes (>=2.5x 20-day average and >= NPR 5M).
5. Five-day broker accumulation/distribution on active symbols.
6. Cautious, rule-based buy/sell **screening signals**.

## Interpretation rules

- Broker `buy`/`sell` is client-side flow routed through a broker, not broker proprietary
  trading or intent.
- A turnover spike means unusual attention/liquidity, not a direction by itself.
- Net accumulation (buy amount > sell amount) means cash outflow; net distribution means
  cash inflow.
- All signals are descriptive and are **not investment advice**. Confirm with price
  action, filings/news, and risk management.
