"""Broker-level accumulation / distribution metrics from the Summary archive.

The ``Summary/<date>_brokers.csv`` files hold one netted row per broker x scrip
per day. That is exactly the grain needed for a NEPSE-native "smart money"
read: *who* is persistently building or exiting a position.

Terminology used here:

* persistent buyer  - broker ended the window net positive and was net-buying
                      on >= ``persistence_ratio`` of the days it traded the scrip
* persistent seller - mirror image on the sell side
* accumulation_score - 0..100. 50 means persistent buyers and persistent sellers
  net out (or neither exists); >50 means persistent buyers dominate; <50 means
  persistent sellers dominate.

All quantities are summed across the requested window.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import (
    DEFAULT_FLOW_DAYS,
    MIN_ACTIVE_DAYS,
    PERSISTENCE_RATIO,
    SUMMARY_DIR,
)

SUMMARY_USECOLS = [
    "business_date", "broker_id", "broker_name", "stock_symbol",
    "buy_qty", "buy_amount", "sell_qty", "sell_amount",
    "net_qty", "net_cash", "gross_turnover", "contracts",
]


def summary_files(start=None, end=None, summary_dir=None):
    """Return [(YYYY-MM-DD, Path), ...] of ``*_brokers.csv`` files in range."""
    d = Path(summary_dir or SUMMARY_DIR)
    out = []
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*_brokers.csv")):
        day = p.name[:10]
        if len(day) != 10 or day[4] != "-":
            continue
        if start and day < start:
            continue
        if end and day > end:
            continue
        out.append((day, p))
    return out


def load_brokers(start=None, end=None, symbols=None, summary_dir=None) -> pd.DataFrame:
    """Load Summary/_brokers.csv rows for the date range (inclusive)."""
    files = summary_files(start, end, summary_dir)
    frames = []
    for day, path in files:
        d = pd.read_csv(path, usecols=SUMMARY_USECOLS, dtype={"stock_symbol": str})
        if symbols is not None:
            d = d[d["stock_symbol"].isin(set(symbols))]
        if not d.empty:
            frames.append(d)
    if not frames:
        return pd.DataFrame(columns=SUMMARY_USECOLS)
    d = pd.concat(frames, ignore_index=True)
    # Some archived days carry Summary rows with a blank broker_id (an
    # "unknown broker" bucket from days whose floorsheet lacks member IDs).
    # Those rows cannot be attributed to a broker, so drop them for flow work.
    before = len(d)
    d = d[d["broker_id"].notna()].copy()
    if len(d) < before and d.empty:
        return pd.DataFrame(columns=SUMMARY_USECOLS)
    if not d.empty:
        d["broker_id"] = d["broker_id"].astype("int64")
    return d.reset_index(drop=True)


def broker_scrip_table(
    brokers: pd.DataFrame,
    persistence_ratio: float = PERSISTENCE_RATIO,
    min_active_days: int = MIN_ACTIVE_DAYS,
) -> pd.DataFrame:
    """One row per broker x scrip with persistence flags over the loaded window."""
    if brokers.empty:
        return pd.DataFrame()
    d = brokers[brokers["broker_id"].notna()].copy()
    if d.empty:
        return pd.DataFrame()
    d["broker_id"] = d["broker_id"].astype("int64")
    d["buy_day"] = (d["net_qty"] > 0).astype(int)
    d["sell_day"] = (d["net_qty"] < 0).astype(int)
    g = (
        d.groupby(["stock_symbol", "broker_id"], as_index=False)
        .agg(
            broker_name=("broker_name", "first"),
            days=("business_date", "nunique"),
            buy_days=("buy_day", "sum"),
            sell_days=("sell_day", "sum"),
            buy_qty=("buy_qty", "sum"),
            sell_qty=("sell_qty", "sum"),
            buy_amount=("buy_amount", "sum"),
            sell_amount=("sell_amount", "sum"),
            net_qty=("net_qty", "sum"),
            net_cash=("net_cash", "sum"),
            contracts=("contracts", "sum"),
        )
    )
    g["buy_ratio"] = g["buy_days"] / g["days"]
    g["sell_ratio"] = g["sell_days"] / g["days"]
    g["is_persistent_buyer"] = (
        (g["net_qty"] > 0)
        & (g["days"] >= min_active_days)
        & (g["buy_ratio"] >= persistence_ratio)
    )
    g["is_persistent_seller"] = (
        (g["net_qty"] < 0)
        & (g["days"] >= min_active_days)
        & (g["sell_ratio"] >= persistence_ratio)
    )
    return g


def flow_summary(
    brokers: pd.DataFrame,
    persistence_ratio: float = PERSISTENCE_RATIO,
    min_active_days: int = MIN_ACTIVE_DAYS,
) -> pd.DataFrame:
    """Per-scrip accumulation score and supporting broker metrics."""
    if brokers.empty:
        return pd.DataFrame()
    brokers = brokers[brokers["broker_id"].notna()]
    if brokers.empty:
        return pd.DataFrame()
    t = broker_scrip_table(brokers, persistence_ratio, min_active_days)
    rows = []
    for sym, g in t.groupby("stock_symbol", sort=True):
        dsub = brokers[brokers["stock_symbol"] == sym]
        volume = float(dsub["buy_qty"].sum())
        turnover = float(dsub["buy_amount"].sum())
        n_days = int(dsub["business_date"].nunique())
        if volume <= 0:
            continue

        pb = g[g["is_persistent_buyer"]]
        ps = g[g["is_persistent_seller"]]
        pb_qty = float(pb["net_qty"].sum())
        ps_qty = float(-ps["net_qty"].sum())

        if pb_qty + ps_qty > 0:
            score = 50.0 + 50.0 * (pb_qty - ps_qty) / (pb_qty + ps_qty)
        else:
            score = 50.0

        by_net = g.sort_values("net_qty", ascending=False)
        top_acc = by_net.iloc[0] if by_net.iloc[0]["net_qty"] > 0 else None
        top_dist = by_net.iloc[-1] if by_net.iloc[-1]["net_qty"] < 0 else None

        side_amt = (g["buy_amount"] + g["sell_amount"]).sort_values(ascending=False)
        total_amt = float(side_amt.sum())
        top5_share = float(side_amt.head(5).sum() / total_amt * 100.0) if total_amt else 0.0

        rows.append({
            "stock_symbol": sym,
            "days": n_days,
            "volume": volume,
            "turnover": turnover,
            "active_brokers": int(g["broker_id"].nunique()),
            "persistent_buyers": int(len(pb)),
            "persistent_sellers": int(len(ps)),
            "persistent_buyer_qty": pb_qty,
            "persistent_seller_qty": ps_qty,
            "accumulation_score": round(score, 2),
            "persistent_imbalance_pct": round(100.0 * (pb_qty - ps_qty) / volume, 3),
            "top_accumulator_id": int(top_acc["broker_id"]) if top_acc is not None else None,
            "top_accumulator": top_acc["broker_name"] if top_acc is not None else None,
            "top_accumulator_net_qty": float(top_acc["net_qty"]) if top_acc is not None else None,
            "top_accumulator_buy_days": int(top_acc["buy_days"]) if top_acc is not None else None,
            "top_distributor_id": int(top_dist["broker_id"]) if top_dist is not None else None,
            "top_distributor": top_dist["broker_name"] if top_dist is not None else None,
            "top_distributor_net_qty": float(top_dist["net_qty"]) if top_dist is not None else None,
            "top_distributor_sell_days": int(top_dist["sell_days"]) if top_dist is not None else None,
            "top5_turnover_share_pct": round(top5_share, 2),
        })
    out = pd.DataFrame(rows)
    if not out.empty:
        out = out.sort_values(["accumulation_score", "turnover"], ascending=[False, False]).reset_index(drop=True)
    return out


def broker_ranking(
    brokers: pd.DataFrame,
    persistence_ratio: float = PERSISTENCE_RATIO,
    min_active_days: int = MIN_ACTIVE_DAYS,
) -> pd.DataFrame:
    """Market-wide broker ranking across all scrips in the window."""
    if brokers.empty:
        return pd.DataFrame()
    brokers = brokers[brokers["broker_id"].notna()]
    if brokers.empty:
        return pd.DataFrame()
    t = broker_scrip_table(brokers, persistence_ratio, min_active_days)
    per_broker = (
        brokers.groupby(["broker_id", "broker_name"], as_index=False)
        .agg(
            days=("business_date", "nunique"),
            scrips=("stock_symbol", "nunique"),
            buy_qty=("buy_qty", "sum"),
            sell_qty=("sell_qty", "sum"),
            buy_amount=("buy_amount", "sum"),
            sell_amount=("sell_amount", "sum"),
            net_qty=("net_qty", "sum"),
            net_cash=("net_cash", "sum"),
            contracts=("contracts", "sum"),
        )
    )
    counts = (
        t.groupby("broker_id")
        .agg(
            persistent_buy_scrips=("is_persistent_buyer", "sum"),
            persistent_sell_scrips=("is_persistent_seller", "sum"),
            scrips_net_long=("net_qty", lambda s: int((s > 0).sum())),
            scrips_net_short=("net_qty", lambda s: int((s < 0).sum())),
        )
        .reset_index()
    )
    out = per_broker.merge(counts, on="broker_id", how="left")
    # share of the broker's scrip count on each side
    out["long_scrip_share_pct"] = np.where(
        out["scrips"] > 0, 100.0 * out["scrips_net_long"] / out["scrips"], 0.0
    ).round(2)
    return out.sort_values("net_qty", ascending=False).reset_index(drop=True)


def symbol_broker_table(brokers: pd.DataFrame, symbol: str) -> pd.DataFrame:
    """Broker rows for one scrip over the loaded window, net-long first."""
    d = brokers[brokers["stock_symbol"] == symbol]
    t = broker_scrip_table(d)
    if t.empty:
        return t
    return t.sort_values("net_qty", ascending=False).reset_index(drop=True)


def load_broker_window(
    candle_dates,
    end=None,
    days: int = DEFAULT_FLOW_DAYS,
    summary_dir=None,
):
    """Load the last ``days`` trading days that actually have broker data.

    Some archived days only contain an "unknown broker" Summary row (blank
    ``broker_id``). Those days are skipped when counting the window so the
    window always means N days of real broker flow.

    Returns ``(brokers, start, end, window_dates, excluded_days)`` where
    ``excluded_days`` are calendar days between ``start`` and ``end`` that had
    no broker-attributed data.
    """
    candle_dates = sorted(set(candle_dates))
    summ_days = [d for d, _ in summary_files(summary_dir=summary_dir)]
    empty = pd.DataFrame(columns=SUMMARY_USECOLS)
    if not candle_dates or not summ_days:
        return empty, None, None, [], []
    if end is None:
        end = min(candle_dates[-1], summ_days[-1])
    else:
        end = min(end, candle_dates[-1], summ_days[-1])
    summ_upto = [d for d in summ_days if d <= end]
    if not summ_upto:
        return empty, None, None, [], []
    end = summ_upto[-1]
    cal = [d for d in candle_dates if d <= end]
    if not cal:
        return empty, None, None, [], []

    margin = min(len(cal), max(days, 10))
    brokers = empty
    window_dates = []
    while True:
        start_try = cal[-margin] if margin > 0 else cal[0]
        brokers = load_brokers(start_try, end, summary_dir=summary_dir)
        usable = sorted(set(brokers["business_date"])) if not brokers.empty else []
        if len(usable) >= days or margin >= len(cal):
            window_dates = usable[-days:] if len(usable) >= days else usable
            break
        margin = min(len(cal), margin * 2)

    if not window_dates:
        return empty, None, end, [], []
    start = window_dates[0]
    wset = set(window_dates)
    brokers = brokers[brokers["business_date"].isin(wset)].reset_index(drop=True)
    excluded = [d for d in cal if start <= d <= end and d not in wset]
    return brokers, start, end, window_dates, excluded


def latest_window(candles_dates, brokers, end=None, days: int = DEFAULT_FLOW_DAYS):
    """Pick the last ``days`` Summary trading dates ending at ``end``.

    Returns (start, end, selected_dates). ``candles_dates`` is an iterable of
    YYYY-MM-DD strings (trading calendar from the floorsheet). Falls back to
    the dates present in ``brokers`` if candles are unavailable.
    """
    cal = sorted(set(candles_dates))
    bdates = sorted(set(brokers["business_date"])) if not brokers.empty else []
    if not cal:
        cal = bdates
    if not cal:
        return None, None, []
    if end is None:
        end = max(cal)
    usable = [d for d in cal if d <= end]
    if not usable:
        return None, None, []
    end = usable[-1]
    window = usable[-days:]
    start = window[0]
    return start, end, window
