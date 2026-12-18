"""Command line interface: python -m nepse_smc <command> ..."""

from __future__ import annotations

import argparse
import json
import sys

import numpy as np
import pandas as pd

from . import __version__
from .broker_flow import (
    broker_ranking,
    flow_summary,
    load_broker_window,
    load_brokers,
    summary_files,
    symbol_broker_table,
)
from .candles import build_candles, candles_for_symbol, load_candles, save_candles
from .config import (
    CANDLES_FILE,
    DEFAULT_EXACT_SWING_LENGTH,
    DEFAULT_FLOW_DAYS,
    DEFAULT_MIN_TURNOVER,
    DEFAULT_RANGE_PERCENT,
    DEFAULT_SWING_LENGTH,
    REPORTS_DIR,
)
from .indicators import compute_indicators
from .screener import scan, write_report


# --------------------------------------------------------------------------- helpers
def _fmt(v, nd=2):
    if v is None:
        return "-"
    if isinstance(v, (float, np.floating)):
        if np.isnan(v) or np.isinf(v):
            return "-"
        return f"{v:,.{nd}f}"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    return str(v)


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    return str(o)


def _clean_for_json(obj):
    if isinstance(obj, dict):
        return {k: _clean_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_for_json(v) for v in obj]
    if isinstance(obj, (float, np.floating)) and (np.isnan(obj) or np.isinf(obj)):
        return None
    if isinstance(obj, (np.floating, np.integer, np.bool_)):
        return obj.item()
    return obj


def _pick_end(candles, end=None):
    """Latest usable date: min(latest candle day, latest summary day, end)."""
    candle_dates = sorted(candles["date"].unique())
    summ_days = [d for d, _ in summary_files()]
    latest_candle = candle_dates[-1]
    latest_summary = summ_days[-1] if summ_days else latest_candle
    if end is None:
        return min(latest_candle, latest_summary)
    return min(end, latest_candle, latest_summary)


def _window(candles, end, days):
    cal = [d for d in sorted(candles["date"].unique()) if d <= end]
    window = cal[-days:] if len(cal) >= days else cal
    return window[0], window[-1], window


# --------------------------------------------------------------------------- signals text
def _print_indicator_block(title, ind):
    print(f"\n[{title}]")
    if not ind:
        print("  (not enough exact-OHLC history)")
        return
    if ind.get("error"):
        print(f"  n/a: {ind['error']}")
        return
    print(f"  bars: {ind['bars']}  {ind['first_date']} -> {ind['last_date']}  close: {_fmt(ind['last_close'])}")
    print(f"  structure: {ind.get('structure_label') or 'none'} "
          f"(level {_fmt(ind.get('structure_level'))}, on {ind.get('structure_date') or '-'})")
    print(f"  last BOS: {('bullish' if ind.get('last_bos_bias', 0) > 0 else 'bearish' if ind.get('last_bos_bias', 0) < 0 else 'none')}"
          f"  level {_fmt(ind.get('last_bos_level'))}  {ind.get('last_bos_date') or '-'}"
          f" | last CHoCH: {('bullish' if ind.get('last_choch_bias', 0) > 0 else 'bearish' if ind.get('last_choch_bias', 0) < 0 else 'none')}"
          f"  level {_fmt(ind.get('last_choch_level'))}  {ind.get('last_choch_date') or '-'}")
    print(f"  swings: high {_fmt(ind.get('last_swing_high_level'))} ({ind.get('last_swing_high_date') or '-'})"
          f"  low {_fmt(ind.get('last_swing_low_level'))} ({ind.get('last_swing_low_date') or '-'})")
    print(f"  FVG open: {ind.get('fvg_open_bull', 0)} bullish / {ind.get('fvg_open_bear', 0)} bearish"
          f" | nearest: {ind.get('fvg_nearest_type') or '-'} {ind.get('fvg_nearest_side') or ''}"
          f" {_fmt(ind.get('fvg_nearest_bottom'))} - {_fmt(ind.get('fvg_nearest_top'))}")
    print(f"  OB open: {ind.get('ob_open_bull', 0)} bullish / {ind.get('ob_open_bear', 0)} bearish"
          f" | nearest: {ind.get('ob_nearest_type') or '-'} {ind.get('ob_nearest_side') or ''}"
          f" {_fmt(ind.get('ob_nearest_bottom'))} - {_fmt(ind.get('ob_nearest_top'))}")
    print(f"  liquidity (unswept {ind.get('liq_unswept_count', 0)}): above {_fmt(ind.get('liq_above_level'))}"
          f"  below {_fmt(ind.get('liq_below_level'))}")
    print(f"  retracement: {ind.get('retracement_direction') or '-'} "
          f"{_fmt(ind.get('retracement_current_pct')) if ind.get('retracement_current_pct') is not None else '-'}%"
          f" (deepest {_fmt(ind.get('retracement_deepest_pct')) if ind.get('retracement_deepest_pct') is not None else '-'}%)")


# --------------------------------------------------------------------------- commands
def cmd_build(args):
    print(f"Building daily OHLCV from {args.start or 'start'} to {args.end or 'latest'} ...")
    df = build_candles(start=args.start, end=args.end, progress=True)
    if df.empty:
        print("No candles built - check Floorsheet/ exists.")
        return 1
    path = save_candles(df, args.out)
    days = df["date"].nunique()
    exact_days = sorted(df.loc[df["close_exact"], "date"].unique())
    print(f"Wrote {len(df):,} candles | {df['symbol'].nunique()} scrips | {days} days -> {path}")
    print(f"Exact open/close days: {len(exact_days)}"
          + (f" ({exact_days[0]} -> {exact_days[-1]})" if exact_days else ""))
    print("Backfilled days use close=VWAP, open=previous close, flagged close_exact=False.")
    return 0


def cmd_signals(args):
    candles = load_candles(refresh=args.refresh)
    end = _pick_end(candles, args.end)
    hist = candles_for_symbol(candles[candles["date"] <= end], args.symbol)
    if hist.empty:
        print(f"{args.symbol}: no candles found up to {end}.")
        close_syms = sorted(candles.loc[candles["date"] == sorted(candles["date"].unique())[-1], "symbol"].unique())
        print("Sample symbols:", ", ".join(close_syms[:25]))
        return 1
    proxy = compute_indicators(hist, swing_length=args.swing, range_percent=args.range_percent)
    exact_hist = hist[hist["close_exact"]]
    exact = None
    if len(exact_hist) >= 20:
        exact = compute_indicators(exact_hist, swing_length=min(args.swing, DEFAULT_EXACT_SWING_LENGTH),
                                   range_percent=args.range_percent)
    if args.json:
        print(json.dumps(_clean_for_json({"symbol": args.symbol, "end": end, "proxy": proxy, "exact": exact}),
                         indent=2, default=_json_default))
        return 0
    print(f"=== {args.symbol} | data through {end} | close {_fmt(hist['close'].iloc[-1])} "
          f"(last candle close {'exact' if bool(hist['close_exact'].iloc[-1]) else 'VWAP proxy'}) ===")
    _print_indicator_block(
        f"FULL HISTORY ({len(hist)} bars; backfilled days use close=VWAP, open=prev close)",
        proxy,
    )
    _print_indicator_block(
        f"EXACT OHLC ONLY ({len(exact_hist)} bars with tradeTime)",
        exact,
    )
    return 0


def cmd_brokers(args):
    candles = load_candles(refresh=args.refresh)
    candle_dates = sorted(candles["date"].unique())
    brokers, start, end, window, excluded = load_broker_window(
        candle_dates, end=args.end, days=args.days
    )
    if start is None or brokers.empty:
        print(f"No broker-attributed Summary rows in the last {args.days} trading days.")
        return 1
    brokers = brokers[brokers["stock_symbol"] == args.symbol]
    if brokers.empty:
        print(f"{args.symbol}: no broker rows between {start} and {end}.")
        return 1
    fs = flow_summary(brokers)
    t = symbol_broker_table(brokers, args.symbol)

    if args.json:
        payload = {
            "symbol": args.symbol, "start": start, "end": end, "days": len(window),
            "excluded_days": excluded,
            "flow": fs.iloc[0].to_dict() if not fs.empty else None,
            "brokers": t.head(args.top).to_dict(orient="records"),
        }
        print(json.dumps(_clean_for_json(payload), indent=2, default=_json_default))
        return 0

    print(f"=== {args.symbol} | broker flow {start} -> {end} ({len(window)} trading days with broker data) ===")
    if excluded:
        print(f"    skipped days without broker attribution: {', '.join(excluded)}")
    if not fs.empty:
        f = fs.iloc[0]
        print(f"accumulation_score: {f['accumulation_score']:.1f}/100 | persistent buyers: {int(f['persistent_buyers'])}"
              f" | persistent sellers: {int(f['persistent_sellers'])}"
              f" | persistent imbalance: {f['persistent_imbalance_pct']:.2f}% of volume")
        print(f"turnover: NPR {_fmt(f['turnover'], 0)} | volume: {_fmt(f['volume'], 0)} | active brokers: {int(f['active_brokers'])}"
              f" | top-5 turnover share: {f['top5_turnover_share_pct']:.1f}%")
        print(f"top accumulator: {f['top_accumulator'] or '-'}"
              + (f" (net {_fmt(f['top_accumulator_net_qty'], 0)} shares, {int(f['top_accumulator_buy_days'])} buying days)"
                 if f["top_accumulator"] is not None else ""))
        print(f"top distributor: {f['top_distributor'] or '-'}"
              + (f" (net {_fmt(f['top_distributor_net_qty'], 0)} shares, {int(f['top_distributor_sell_days'])} selling days)"
                 if f["top_distributor"] is not None else ""))
    print(f"\nTop {args.top} brokers by net qty (net long first):")
    cols = ["broker_id", "broker_name", "days", "buy_days", "sell_days", "net_qty", "net_cash", "is_persistent_buyer", "is_persistent_seller"]
    show = t.head(args.top)[cols].copy()
    print(show.to_string(index=False))
    if len(t) > args.top:
        print(f"\nTop {min(5, len(t))} net sellers:")
        print(t.tail(min(5, len(t)))[cols].to_string(index=False))
    return 0


def cmd_rank_brokers(args):
    candles = load_candles(refresh=args.refresh)
    candle_dates = sorted(candles["date"].unique())
    brokers, start, end, window, excluded = load_broker_window(
        candle_dates, end=args.end, days=args.days
    )
    if start is None or brokers.empty:
        print(f"No broker-attributed Summary rows in the last {args.days} trading days.")
        return 1
    r = broker_ranking(brokers)
    cols = ["broker_id", "broker_name", "days", "scrips", "net_qty", "net_cash", "persistent_buy_scrips",
            "persistent_sell_scrips", "scrips_net_long", "scrips_net_short", "long_scrip_share_pct"]
    if args.json:
        print(json.dumps(_clean_for_json({"start": start, "end": end, "excluded_days": excluded,
                                          "brokers": r.head(args.top).to_dict(orient="records")}),
                         indent=2, default=_json_default))
        return 0
    print(f"=== Broker ranking {start} -> {end} ({len(window)} trading days with broker data, {len(r)} brokers) ===")
    if excluded:
        print(f"    skipped days without broker attribution: {', '.join(excluded)}")
    print("\nNet long (accumulation) brokers:")
    print(r.head(args.top)[cols].to_string(index=False))
    print(f"\nNet short (distribution) brokers:")
    print(r.tail(min(args.top, len(r)))[cols].to_string(index=False))
    return 0


def cmd_scan(args):
    wl, meta = scan(
        end=args.end,
        days=args.days,
        min_turnover=args.min_turnover,
        swing_length=args.swing,
        exact_swing_length=args.exact_swing,
        refresh_candles=args.refresh,
    )
    print(f"Scan window: {meta.get('start')} -> {meta.get('end')} ({meta.get('days')} trading days) | "
          f"{meta.get('symbols', 0)} symbols after turnover filter")
    if wl.empty:
        print("No symbols passed the filter.")
        return 0
    if not args.no_write:
        csv_path, md_path = write_report(wl, meta, top=args.top, out_dir=args.out)
        print(f"Wrote {csv_path}")
        print(f"Wrote {md_path}")
    cols = ["rank", "symbol", "close", "combined_score", "flow_score", "smc_score",
            "structure", "exact_structure", "top_accumulator", "top_accumulator_net_qty", "tags"]
    show = wl.head(args.top)[cols].copy()
    print(show.to_string(index=False))
    return 0


def build_parser():
    p = argparse.ArgumentParser(
        prog="python -m nepse_smc",
        description="NEPSE Smart Money Concepts toolkit: floorsheet -> OHLCV -> SMC + broker flow -> watchlist",
    )
    p.add_argument("--version", action="version", version=f"nepse_smc {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    b = sub.add_parser("build", help="build daily OHLCV candles from Floorsheet/ into the cache")
    b.add_argument("--start", help="YYYY-MM-DD")
    b.add_argument("--end", help="YYYY-MM-DD")
    b.add_argument("--out", default=str(CANDLES_FILE), help="output .csv.gz path")
    b.set_defaults(func=cmd_build)

    s = sub.add_parser("signals", help="show SMC structure summary for one symbol")
    s.add_argument("symbol")
    s.add_argument("--end", help="YYYY-MM-DD")
    s.add_argument("--swing", type=int, default=DEFAULT_SWING_LENGTH, help="swing length for full history")
    s.add_argument("--range-percent", type=float, default=DEFAULT_RANGE_PERCENT, help="liquidity clustering band")
    s.add_argument("--refresh", action="store_true", help="rebuild candle cache first")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_signals)

    bk = sub.add_parser("brokers", help="broker accumulation/distribution for one symbol")
    bk.add_argument("symbol")
    bk.add_argument("--end", help="YYYY-MM-DD")
    bk.add_argument("--days", type=int, default=DEFAULT_FLOW_DAYS, help="trading-day window")
    bk.add_argument("--top", type=int, default=10)
    bk.add_argument("--refresh", action="store_true")
    bk.add_argument("--json", action="store_true")
    bk.set_defaults(func=cmd_brokers)

    rb = sub.add_parser("rank-brokers", help="market-wide broker ranking over the window")
    rb.add_argument("--end", help="YYYY-MM-DD")
    rb.add_argument("--days", type=int, default=DEFAULT_FLOW_DAYS)
    rb.add_argument("--top", type=int, default=15)
    rb.add_argument("--refresh", action="store_true")
    rb.add_argument("--json", action="store_true")
    rb.set_defaults(func=cmd_rank_brokers)

    sc = sub.add_parser("scan", help="build combined watchlist (flow + SMC) and write reports")
    sc.add_argument("--end", help="YYYY-MM-DD")
    sc.add_argument("--days", type=int, default=DEFAULT_FLOW_DAYS, help="broker-flow window in trading days")
    sc.add_argument("--top", type=int, default=25, help="rows in Markdown report / console")
    sc.add_argument("--min-turnover", type=float, default=DEFAULT_MIN_TURNOVER, help="NPR turnover filter over window")
    sc.add_argument("--swing", type=int, default=DEFAULT_SWING_LENGTH)
    sc.add_argument("--exact-swing", type=int, default=DEFAULT_EXACT_SWING_LENGTH)
    sc.add_argument("--out", default=str(REPORTS_DIR), help="report directory")
    sc.add_argument("--refresh", action="store_true", help="rebuild candle cache first")
    sc.add_argument("--no-write", action="store_true", help="do not write report files")
    sc.set_defaults(func=cmd_scan)
    return p


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
