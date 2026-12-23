#!/usr/bin/env python3
"""Generate a dated trade analysis report from `Summary/` CSVs only.

The generator never touches `Floorsheet/` or rewrites market data. Every number
comes from the broker summaries, so the report is reproducible from the archive.

Examples:
    python3 tools/generate_trade_report.py
    python3 tools/generate_trade_report.py --date 2026-12-21 --update-index
    python3 tools/generate_trade_report.py --date 2026-12-21 --output /tmp/report.md
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from nepse_archive.paths import REPORTS_DIR, SUMMARY_DIR  # noqa: E402


def trading_days() -> list[str]:
    return sorted({path.name[:10] for path in SUMMARY_DIR.glob("????-??-??_brokers.csv")})


def read_summary(date: str, kind: str) -> list[dict]:
    path = SUMMARY_DIR / f"{date}_{kind}.csv"
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def amount(value: str) -> float:
    return float(value or 0)


def quantity(value: str) -> int:
    return int(float(value or 0))


def money(value: float) -> str:
    return f"{value:,.0f}"


def money2(value: float) -> str:
    return f"{value:,.2f}"


def day_metrics(date: str) -> dict:
    """Market-wide metrics derived from one day's broker totals."""
    totals = read_summary(date, "broker_totals")
    return {
        "turnover": sum(amount(row["buy_amount"]) for row in totals),
        "contracts": sum(quantity(row["contracts"]) for row in totals) / 2,
        "qty": sum(quantity(row["buy_qty"]) for row in totals),
        "brokers": len(totals),
    }


def symbol_turnover(date: str) -> dict[str, float]:
    """Buy-side amount per symbol (one side of each contract)."""
    totals: dict[str, float] = defaultdict(float)
    for row in read_summary(date, "brokers"):
        totals[row["stock_symbol"]] += amount(row["buy_amount"])
    return dict(totals)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="Report generation date YYYY-MM-DD (default: today, NPT)")
    parser.add_argument("--latest", help="Last trading day to analyse (default: newest in Summary/)")
    parser.add_argument("--days", type=int, default=10, help="Rows in the market-context table")
    parser.add_argument("--window", type=int, default=20, help="Trailing-day average window")
    parser.add_argument("--flows", type=int, default=5, help="Days used for broker flow analysis")
    parser.add_argument("--top", type=int, default=12, help="Top symbols to list")
    parser.add_argument("--spike-ratio", type=float, default=2.5, help="Spike threshold vs average")
    parser.add_argument("--spike-min", type=float, default=5_000_000, help="Minimum latest turnover for a spike")
    parser.add_argument("--output", type=Path, help="Output path (default: Reports/trade-<date>.md)")
    parser.add_argument("--update-index", action="store_true", help="Add the report to Reports/README.md")
    parser.add_argument("--force", action="store_true", help="Overwrite an existing report")
    return parser.parse_args(argv)


def build_report(args: argparse.Namespace, generation_date: str, latest: str, days: list[str]) -> str:
    metrics = {date: day_metrics(date) for date in days[-args.window - args.days :]}
    context = days[-args.days :]
    lines: list[str] = []

    lines.append("# Trade Analysis Report")
    lines.append("")
    lines.append(f"Generated: {generation_date}")
    lines.append(f"Coverage: {days[0]} to {latest} ({len(days)} trading days)")
    lines.append(
        "Data source: repository `Floorsheet/` + derived `Summary/` CSVs; "
        f"latest trading day = {latest}."
    )
    lines.append("")

    # --- Audit -------------------------------------------------------------
    pairs = sum(
        (SUMMARY_DIR / f"{date}_brokers.csv").is_file()
        and (SUMMARY_DIR / f"{date}_broker_totals.csv").is_file()
        for date in days
    )
    lines.append("## Data audit")
    lines.append("")
    lines.append("| Check | Result |")
    lines.append("|---|---|")
    lines.append(f"| Summary pairs present | {pairs}/{len(days)} broker + broker_totals pairs |")
    lines.append(f"| Trading days covered | {len(days)} (`{days[0]}` → `{days[-1]}`) |")
    lines.append("| Market data written by this report | None — read-only from `Summary/` |")
    lines.append("")
    lines.append(
        "For contract-level checks run "
        "`python -m nepse_archive.verify --step 2 --all --non-interactive` (offline) and "
        "the Chukul step via `.github/workflows/verify.yml`."
    )
    lines.append("")

    # --- Market context ----------------------------------------------------
    lines.append(f"## Market context (latest {len(context)} trading days up to {latest})")
    lines.append("")
    lines.append("| Date | Turnover (NPR) | vs trailing avg | Contracts | vs trailing avg | Qty |")
    lines.append("|---|---:|---:|---:|---:|---:|")
    for date in context:
        prior = [d for d in days if d < date][-args.window :]
        if prior:
            avg_turnover = sum(metrics[d]["turnover"] for d in prior) / len(prior)
            avg_contracts = sum(metrics[d]["contracts"] for d in prior) / len(prior)
            turnover_pct = (metrics[date]["turnover"] / avg_turnover - 1) * 100 if avg_turnover else 0.0
            contracts_pct = (metrics[date]["contracts"] / avg_contracts - 1) * 100 if avg_contracts else 0.0
        else:
            turnover_pct = contracts_pct = 0.0
        lines.append(
            f"| {date} | {money(metrics[date]['turnover'])} | {turnover_pct:+.1f}% | "
            f"{metrics[date]['contracts']:,.0f} | {contracts_pct:+.1f}% | "
            f"{metrics[date]['qty']:,} |"
        )
    lines.append("")
    lines.append("Percentages compare each session with its own trailing average; negative values mean lower activity.")
    lines.append("")

    # --- Latest snapshot ---------------------------------------------------
    snap = metrics[latest]
    totals = read_summary(latest, "broker_totals")
    leaders = sorted(totals, key=lambda row: amount(row["gross_turnover"]), reverse=True)[:5]
    leader_text = "; ".join(
        f"{row['broker_id']} {row['broker_name']} (NPR {money(amount(row['gross_turnover']) / 2)})"
        for row in leaders
    )
    lines.append(f"## Latest day snapshot ({latest})")
    lines.append("")
    lines.append(f"- Total turnover: NPR {money2(snap['turnover'])}")
    lines.append(f"- Contracts: {snap['contracts']:,.0f}")
    lines.append(f"- Traded quantity: {snap['qty']:,}")
    lines.append(f"- Active brokers: {snap['brokers']}")
    lines.append(f"- Top brokers by gross turnover: {leader_text}.")
    lines.append("")

    # --- Signals -----------------------------------------------------------
    lines.append("## Unusual activity / signals (evidence-based)")
    lines.append("")
    current = symbol_turnover(latest)
    previous_days = [date for date in days if date < latest][-args.window :]
    averages: dict[str, float] = defaultdict(float)
    for date in previous_days:
        for symbol, value in symbol_turnover(date).items():
            averages[symbol] += value
    if previous_days:
        averages = {symbol: value / len(previous_days) for symbol, value in averages.items()}

    spikes = [
        (symbol, value, averages.get(symbol, 0.0))
        for symbol, value in current.items()
        if value >= args.spike_min
        and averages.get(symbol, 0.0) > 0
        and value / averages[symbol] >= args.spike_ratio
    ]
    spikes.sort(key=lambda item: item[1] / item[2], reverse=True)

    lines.append(f"### 1) Turnover spikes ({latest} vs {len(previous_days)}-day average)")
    lines.append("")
    lines.append(
        f"Symbols with >={args.spike_ratio:g}x their trailing average turnover and "
        f">=NPR {money(args.spike_min)} turnover:"
    )
    lines.append("")
    lines.append("| Symbol | Latest turnover (NPR) | Trailing avg (NPR) | Multiple |")
    lines.append("|---|---:|---:|---:|")
    for symbol, value, average in spikes[: args.top]:
        lines.append(f"| {symbol} | {money(value)} | {money(average)} | {value / average:.2f}x |")
    if not spikes:
        lines.append("| — | None met both thresholds | — | — |")
    lines.append("")
    lines.append("Spikes indicate unusual attention/liquidity, not a direction by themselves.")
    lines.append("")

    lines.append(f"### 2) Top traded symbols ({latest})")
    lines.append("")
    lines.append("| Symbol | Turnover (NPR) | Market share |")
    lines.append("|---|---:|---:|")
    for symbol, value in sorted(current.items(), key=lambda item: item[1], reverse=True)[: args.top]:
        share = value / snap["turnover"] * 100 if snap["turnover"] else 0.0
        lines.append(f"| {symbol} | {money(value)} | {share:.2f}% |")
    lines.append("")

    flow_days = days[-args.flows :]
    flow_symbols = [symbol for symbol, _ in sorted(current.items(), key=lambda item: item[1], reverse=True)[: min(3, args.top)]]
    lines.append(
        f"### 3) Broker accumulation/distribution (last {len(flow_days)} trading days, "
        "top symbols by turnover)"
    )
    lines.append("")
    lines.append(
        f"Net = buy_amount − sell_amount over {flow_days[0]} to {flow_days[-1]} "
        "(accumulation = cash outflow; distribution = cash inflow)."
    )
    lines.append("")
    for symbol in flow_symbols:
        buy: dict[tuple[str, str], float] = defaultdict(float)
        sell: dict[tuple[str, str], float] = defaultdict(float)
        for date in flow_days:
            for row in read_summary(date, "brokers"):
                if row["stock_symbol"] != symbol:
                    continue
                key = (row["broker_id"], row["broker_name"])
                buy[key] += amount(row["buy_amount"])
                sell[key] += amount(row["sell_amount"])
        net = {key: buy[key] - sell[key] for key in set(buy) | set(sell)}
        ranked = sorted(net.items(), key=lambda item: abs(item[1]), reverse=True)[:6]
        total_buy = sum(buy.values())
        lines.append(f"#### {symbol} ({len(flow_days)}-day buy turnover: NPR {money(total_buy)})")
        lines.append("")
        lines.append("| Side | Broker | Net (NPR) | Buy (NPR) | Sell (NPR) |")
        lines.append("|---|---|---:|---:|---:|")
        for (broker_id, broker_name), value in ranked:
            side = "Accumulating" if value > 0 else "Distributing"
            lines.append(
                f"| {side} | {broker_id} {broker_name} | {money(abs(value))} | "
                f"{money(buy[(broker_id, broker_name)])} | {money(sell[(broker_id, broker_name)])} |"
            )
        lines.append("")

    lines.append("### 4) Screening signals (not recommendations)")
    lines.append("")
    if spikes:
        lines.append("- Above-threshold turnover spikes: " + ", ".join(symbol for symbol, _, _ in spikes[:10]) + ".")
    else:
        lines.append("- No symbols met the turnover-spike thresholds in this session.")
    lines.append(
        "- Broker flows are client-side flow routed through a broker, not proprietary "
        "trading or evidence of intent."
    )
    lines.append(
        "- Confirm any candidate with price action, disclosures/news, and risk management. "
        "This report is descriptive and is **not investment advice**."
    )
    lines.append("")
    return "\n".join(lines)


def update_index(generation_date: str, latest: str, filename: str) -> None:
    path = REPORTS_DIR / "README.md"
    text = path.read_text(encoding="utf-8")
    if filename in text:
        return
    row = f"| [{filename}]({filename}) | {generation_date} | {latest} |"
    rows = [line for line in text.splitlines() if line.startswith("| [trade-")]
    if rows:
        text = text.replace(rows[-1], rows[-1] + "\n" + row, 1)
    else:
        text = text.replace("## Index\n", "## Index\n\n" + row + "\n", 1)
    path.write_text(text, encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    days = trading_days()
    if not days:
        print("error: no Summary files found", file=sys.stderr)
        return 2

    generation_date = args.date or datetime.now(ZoneInfo("Asia/Kathmandu")).date().isoformat()
    latest = args.latest or days[-1]
    if latest not in days:
        print(f"error: {latest} is not an available summary date", file=sys.stderr)
        return 2

    output = args.output or REPORTS_DIR / f"trade-{generation_date}.md"
    if output.exists() and not args.force and not args.update_index:
        print(f"error: {output} exists (use --force)", file=sys.stderr)
        return 2

    report = build_report(args, generation_date, latest, days)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(f"wrote {output} ({len(report.splitlines())} lines)")

    if args.update_index and output.name.startswith("trade-") and not args.output:
        update_index(generation_date, latest, output.name)
        print(f"updated {REPORTS_DIR / 'README.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
