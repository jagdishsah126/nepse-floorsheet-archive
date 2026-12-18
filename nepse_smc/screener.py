"""Combined NEPSE watchlist: broker flow + Smart Money Concepts structure.

The score is a transparent heuristic, documented in ``nepse_smc/README.md``:

    combined = 0.60 * flow_score + 0.40 * smc_score

* flow_score (0-100) comes from ``broker_flow.flow_summary``:
  50 = persistent buyers and persistent sellers cancel out,
  >50 = persistent buyers dominate, <50 = persistent sellers dominate.
* smc_score (0-100) starts at 50 and adds 25 x the most recent structure
  event on the full-history candle series (+15 x the most recent event on
  the exact-OHLC subset, when available): bullish BOS/CHoCH +1, bearish -1.

Nothing here is a prediction or investment advice.
"""

from __future__ import annotations

import datetime as _dt
from pathlib import Path

import numpy as np
import pandas as pd

from .broker_flow import (
    flow_summary,
    latest_window,
    load_broker_window,
    load_brokers,
    summary_files,
    symbol_broker_table,
)
from .candles import candles_for_symbol, load_candles
from .config import (
    DEFAULT_EXACT_SWING_LENGTH,
    DEFAULT_FLOW_DAYS,
    DEFAULT_MIN_TURNOVER,
    DEFAULT_RANGE_PERCENT,
    DEFAULT_SWING_LENGTH,
    REPORTS_DIR,
    SCORE_FLOW_WEIGHT,
    SCORE_SMC_WEIGHT,
)
from .indicators import compute_indicators, signal_tags

OUTPUT_COLUMNS = [
    "rank", "symbol", "date", "close", "close_exact", "window_days",
    "turnover", "volume", "active_brokers", "combined_score", "flow_score", "smc_score",
    "persistent_buyers", "persistent_sellers",
    "persistent_buyer_qty", "persistent_seller_qty", "persistent_imbalance_pct",
    "top_accumulator", "top_accumulator_net_qty", "top_accumulator_buy_days",
    "top_distributor", "top_distributor_net_qty", "top_distributor_sell_days",
    "top5_turnover_share_pct",
    "structure", "structure_date", "structure_level", "structure_bias",
    "exact_structure", "exact_structure_date", "exact_bars",
    "fvg_open_bull", "fvg_open_bear", "fvg_nearest_type", "fvg_nearest_side",
    "fvg_nearest_top", "fvg_nearest_bottom",
    "ob_open_bull", "ob_open_bear", "ob_nearest_type", "ob_nearest_side",
    "ob_nearest_top", "ob_nearest_bottom",
    "liq_above_level", "liq_below_level",
    "retracement_direction", "retracement_current_pct",
    "swing_high_level", "swing_low_level", "tags",
]


def _smc_score(proxy: dict, exact: dict | None) -> float:
    bias = int(proxy.get("structure_bias") or 0)
    score = 50.0 + 25.0 * bias
    if exact and not exact.get("error"):
        score += 15.0 * int(exact.get("structure_bias") or 0)
    return float(min(100.0, max(0.0, score)))


def _tags(flow: dict, proxy: dict, exact: dict | None) -> str:
    tags = []
    fscore = flow.get("accumulation_score", 50.0)
    if fscore >= 65:
        tags.append("persistent_accumulation")
    elif fscore <= 35:
        tags.append("persistent_distribution")
    if flow.get("persistent_buyers", 0) >= 2:
        tags.append(f"persistent_buyers_x{int(flow['persistent_buyers'])}")
    if flow.get("persistent_sellers", 0) >= 2:
        tags.append(f"persistent_sellers_x{int(flow['persistent_sellers'])}")
    tags.extend(signal_tags(proxy))
    if exact and not exact.get("error"):
        for t in signal_tags(exact):
            tags.append("exact_" + t)
    # de-duplicate, keep order
    seen = set()
    return ",".join(t for t in tags if not (t in seen or seen.add(t)))


def scan(
    end: str | None = None,
    days: int = DEFAULT_FLOW_DAYS,
    min_turnover: float = DEFAULT_MIN_TURNOVER,
    swing_length: int = DEFAULT_SWING_LENGTH,
    exact_swing_length: int = DEFAULT_EXACT_SWING_LENGTH,
    range_percent: float = DEFAULT_RANGE_PERCENT,
    candles: pd.DataFrame | None = None,
    brokers: pd.DataFrame | None = None,
    refresh_candles: bool = False,
    candles_path=None,
    floorsheet_dir=None,
    summary_dir=None,
) -> tuple[pd.DataFrame, dict]:
    """Build the combined watchlist.

    Returns ``(watchlist_df, meta)``. ``meta`` carries the window dates and
    parameters used, for the report header.
    """
    if candles is None:
        candles = load_candles(refresh=refresh_candles, path=candles_path)

    # Trading calendar (all floorsheet days), latest summary day.
    candle_dates = sorted(candles["date"].unique())
    if not candle_dates:
        raise RuntimeError("No candles available - run `python -m nepse_smc build` first.")

    if brokers is None:
        brokers, start, end, window_dates, excluded = load_broker_window(
            candle_dates, end=end, days=days, summary_dir=summary_dir
        )
    else:
        summ_days = [d for d, _ in summary_files(summary_dir=summary_dir)]
        if end is None:
            end = min(candle_dates[-1], summ_days[-1] if summ_days else candle_dates[-1])
        else:
            end = min(end, candle_dates[-1], summ_days[-1] if summ_days else candle_dates[-1])
        b = brokers[brokers["business_date"] <= end]
        w = sorted(set(b["business_date"]))[-days:]
        window_dates = w
        start = w[0] if w else None
        excluded = []
        brokers = b[b["business_date"].isin(set(w))]

    if start is None or brokers.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS), {
            "start": start, "end": end, "days": 0, "symbols": 0,
            "excluded_days": excluded,
        }

    c = candles[candles["date"] <= end].copy()

    flow = flow_summary(brokers)
    flow = flow[flow["turnover"] >= float(min_turnover)].copy()

    rows = []
    for _, f in flow.iterrows():
        sym = f["stock_symbol"]
        hist = candles_for_symbol(c, sym)
        if len(hist) < 12:
            continue
        try:
            proxy = compute_indicators(hist, swing_length=swing_length, range_percent=range_percent)
        except Exception:
            continue
        if proxy.get("error"):
            continue

        exact = None
        exact_hist = hist[hist["close_exact"]]
        if len(exact_hist) >= 20:
            try:
                exact = compute_indicators(
                    exact_hist, swing_length=exact_swing_length, range_percent=range_percent
                )
                if exact.get("error"):
                    exact = None
            except Exception:
                exact = None

        flow_score = float(f["accumulation_score"])
        smc_score = _smc_score(proxy, exact)
        combined = SCORE_FLOW_WEIGHT * flow_score + SCORE_SMC_WEIGHT * smc_score

        rows.append({
            "symbol": sym,
            "date": end,
            "close": proxy["last_close"],
            "close_exact": bool(hist["close_exact"].iloc[-1]),
            "window_days": int(f["days"]),
            "turnover": float(f["turnover"]),
            "volume": float(f["volume"]),
            "active_brokers": int(f["active_brokers"]),
            "combined_score": round(combined, 2),
            "flow_score": round(flow_score, 2),
            "smc_score": round(smc_score, 2),
            "persistent_buyers": int(f["persistent_buyers"]),
            "persistent_sellers": int(f["persistent_sellers"]),
            "persistent_buyer_qty": float(f["persistent_buyer_qty"]),
            "persistent_seller_qty": float(f["persistent_seller_qty"]),
            "persistent_imbalance_pct": float(f["persistent_imbalance_pct"]),
            "top_accumulator": f["top_accumulator"],
            "top_accumulator_net_qty": f["top_accumulator_net_qty"],
            "top_accumulator_buy_days": f["top_accumulator_buy_days"],
            "top_distributor": f["top_distributor"],
            "top_distributor_net_qty": f["top_distributor_net_qty"],
            "top_distributor_sell_days": f["top_distributor_sell_days"],
            "top5_turnover_share_pct": float(f["top5_turnover_share_pct"]),
            "structure": proxy.get("structure_label"),
            "structure_date": proxy.get("structure_date"),
            "structure_level": proxy.get("structure_level"),
            "structure_bias": int(proxy.get("structure_bias") or 0),
            "exact_structure": (exact or {}).get("structure_label"),
            "exact_structure_date": (exact or {}).get("structure_date"),
            "exact_bars": int(len(exact_hist)),
            "fvg_open_bull": int(proxy.get("fvg_open_bull") or 0),
            "fvg_open_bear": int(proxy.get("fvg_open_bear") or 0),
            "fvg_nearest_type": proxy.get("fvg_nearest_type"),
            "fvg_nearest_side": proxy.get("fvg_nearest_side"),
            "fvg_nearest_top": proxy.get("fvg_nearest_top"),
            "fvg_nearest_bottom": proxy.get("fvg_nearest_bottom"),
            "ob_open_bull": int(proxy.get("ob_open_bull") or 0),
            "ob_open_bear": int(proxy.get("ob_open_bear") or 0),
            "ob_nearest_type": proxy.get("ob_nearest_type"),
            "ob_nearest_side": proxy.get("ob_nearest_side"),
            "ob_nearest_top": proxy.get("ob_nearest_top"),
            "ob_nearest_bottom": proxy.get("ob_nearest_bottom"),
            "liq_above_level": proxy.get("liq_above_level"),
            "liq_below_level": proxy.get("liq_below_level"),
            "retracement_direction": proxy.get("retracement_direction"),
            "retracement_current_pct": proxy.get("retracement_current_pct"),
            "swing_high_level": proxy.get("last_swing_high_level"),
            "swing_low_level": proxy.get("last_swing_low_level"),
            "tags": _tags(f.to_dict(), proxy, exact),
        })

    out = pd.DataFrame(rows)
    if out.empty:
        return pd.DataFrame(columns=OUTPUT_COLUMNS), {
            "start": start, "end": end, "days": days, "symbols": 0,
            "min_turnover": min_turnover, "swing_length": swing_length,
            "exact_swing_length": exact_swing_length,
        }

    out = out.sort_values(["combined_score", "flow_score", "turnover"], ascending=[False, False, False]).reset_index(drop=True)
    out.insert(0, "rank", range(1, len(out) + 1))
    out = out[OUTPUT_COLUMNS]
    meta = {
        "start": start,
        "end": end,
        "days": len(window_dates),
        "window_dates": window_dates,
        "excluded_days": excluded,
        "symbols": int(len(out)),
        "min_turnover": min_turnover,
        "swing_length": swing_length,
        "exact_swing_length": exact_swing_length,
        "flow_weight": SCORE_FLOW_WEIGHT,
        "smc_weight": SCORE_SMC_WEIGHT,
    }
    return out, meta


def _fmt(v, nd=2):
    if v is None or (isinstance(v, float) and (np.isnan(v) or np.isinf(v))):
        return "-"
    if isinstance(v, (float, np.floating)):
        return f"{v:,.{nd}f}"
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    return str(v)


def write_report(
    watchlist: pd.DataFrame,
    meta: dict,
    top: int = 25,
    out_dir=None,
    prefix: str = "watchlist",
) -> tuple[Path, Path]:
    """Write CSV (all symbols) + Markdown (top N) reports."""
    out_dir = Path(out_dir or REPORTS_DIR)
    out_dir.mkdir(parents=True, exist_ok=True)
    end = meta.get("end", "unknown")
    csv_path = out_dir / f"{prefix}_{end}.csv"
    md_path = out_dir / f"{prefix}_{end}.md"

    watchlist.to_csv(csv_path, index=False)

    lines = []
    lines.append(f"# NEPSE combined watchlist — {end}")
    lines.append("")
    lines.append(
        f"Broker-flow window: **{meta.get('start')} → {end}** "
        f"({meta.get('days')} trading days) · min turnover NPR {meta.get('min_turnover', 0):,.0f} · "
        f"symbols passing filter: **{meta.get('symbols', len(watchlist))}**"
    )
    if meta.get("excluded_days"):
        skipped = ", ".join(meta["excluded_days"])
        lines.append("")
        lines.append(
            f"> **Data quality:** {len(meta['excluded_days'])} day(s) between {meta.get('start')} and {end} "
            f"have no broker-attributed Summary rows and were skipped when counting the {meta.get('days')} flow days: {skipped}."
        )
    lines.append("")
    lines.append(
        f"Combined score = {meta.get('flow_weight', SCORE_FLOW_WEIGHT):.0%} broker-flow score + "
        f"{meta.get('smc_weight', SCORE_SMC_WEIGHT):.0%} SMC structure score (both 0-100). "
        "See `nepse_smc/README.md` for the exact formula."
    )
    lines.append("")
    lines.append(f"## Top {min(top, len(watchlist))}")
    lines.append("")
    if watchlist.empty:
        lines.append("_No symbols passed the filter._")
    else:
        lines.append(
            "| # | Symbol | Close | Combined | Flow | SMC | Structure (proxy) | Exact structure | "
            "Top accumulator (net qty, buy days) | Tags |"
        )
        lines.append("|---:|---|---:|---:|---:|---:|---|---|---|---|")
        for _, r in watchlist.head(top).iterrows():
            acc = "-"
            if r.get("top_accumulator") is not None and not pd.isna(r.get("top_accumulator")):
                acc = f"{r['top_accumulator']} ({_fmt(r.get('top_accumulator_net_qty'), 0)}, {_fmt(r.get('top_accumulator_buy_days'), 0)}d)"
            lines.append(
                "| {rank} | {sym} | {close} | {comb} | {flow} | {smc} | {struct} | {exact} | {acc} | {tags} |".format(
                    rank=_fmt(r.get("rank"), 0),
                    sym=r.get("symbol"),
                    close=_fmt(r.get("close"), 2),
                    comb=_fmt(r.get("combined_score"), 1),
                    flow=_fmt(r.get("flow_score"), 1),
                    smc=_fmt(r.get("smc_score"), 1),
                    struct=_fmt(r.get("structure") or "none"),
                    exact=_fmt(r.get("exact_structure") or "n/a"),
                    acc=acc,
                    tags=_fmt(r.get("tags") or ""),
                )
            )
    lines.append("")
    lines.append("## How to read this")
    lines.append("")
    lines.append("- **Flow score > 65**: net-long brokers were persistent buyers for most of the window. **< 35**: persistent distribution.")
    lines.append("- **SMC structure**: most recent BOS / CHoCH on daily candles. `exact` uses only days with true open/close timestamps.")
    lines.append("- **Structure (proxy)** uses the full history where backfilled days have `close = VWAP` and `open = previous close`. Treat it as approximate.")
    lines.append("- Open FVG / order-block levels and liquidity levels are in the CSV (`fvg_*`, `ob_*`, `liq_*` columns).")
    lines.append("")
    lines.append("## Caveats")
    lines.append("")
    lines.append("- Research output, **not investment advice**. Scores are heuristics over short windows; validate before acting.")
    lines.append("- NEPSE trades one ~5-hour session with price bands, so classic ICT intraday assumptions do not map cleanly to daily bars.")
    lines.append("- Broker summary rows identify broker houses, not beneficial owners; a broker buying may be acting for many clients.")
    lines.append("")
    lines.append(f"_Generated by `nepse_smc` on {_dt.datetime.now(_dt.timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}._")
    lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    return csv_path, md_path


def symbol_snapshot(symbol: str, end: str | None = None, days: int = DEFAULT_FLOW_DAYS,
                    candles_path=None, refresh_candles: bool = False,
                    floorsheet_dir=None, summary_dir=None) -> dict:
    """Detailed view for one symbol: indicators (both modes), flows, broker table."""
    candles = load_candles(refresh=refresh_candles, path=candles_path)
    candle_dates = sorted(candles["date"].unique())
    brokers, start, end, window, excluded = load_broker_window(
        candle_dates, end=end, days=days, summary_dir=summary_dir
    )
    hist = candles_for_symbol(candles[candles["date"] <= end], symbol) if end else candles_for_symbol(candles, symbol)

    proxy = compute_indicators(hist, swing_length=DEFAULT_SWING_LENGTH) if len(hist) >= 12 else {"error": "no data"}
    exact_hist = hist[hist["close_exact"]]
    exact = None
    if len(exact_hist) >= 20:
        exact = compute_indicators(exact_hist, swing_length=DEFAULT_EXACT_SWING_LENGTH)

    sym_brokers = brokers[brokers["stock_symbol"] == symbol] if not brokers.empty else brokers
    flow_row = None
    broker_rows = pd.DataFrame()
    if not sym_brokers.empty:
        fs = flow_summary(sym_brokers)
        if not fs.empty:
            flow_row = fs.iloc[0].to_dict()
        broker_rows = symbol_broker_table(sym_brokers, symbol)

    return {
        "symbol": symbol,
        "start": start,
        "end": end,
        "days": len(window),
        "excluded_days": excluded,
        "proxy": proxy,
        "exact": exact,
        "flow": flow_row,
        "brokers": broker_rows,
    }
