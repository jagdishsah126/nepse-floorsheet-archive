"""Smart Money Concepts structure summary built on ``smartmoneyconcepts``.

Wraps the library's indicators (swings, BOS/CHoCH, FVG, order blocks,
liquidity, retracements) and flattens the *current* state of a single
symbol's candle series into one dictionary that a screener can rank.

The library works on positional indices and expects columns named
``open, high, low, close, volume``. We reset the index before calling it
and map indices back to dates for reporting.
"""

from __future__ import annotations

import os
import warnings

import numpy as np
import pandas as pd

os.environ.setdefault("SMC_CREDIT", "0")

try:
    from smartmoneyconcepts import smc
except ImportError as exc:  # pragma: no cover - friendly message path
    raise ImportError(
        "smartmoneyconcepts is required for indicator analysis.\n"
        "Install it with:  pip install -r nepse_smc/requirements.txt"
    ) from exc

from .config import DEFAULT_RANGE_PERCENT

OHLC = ["open", "high", "low", "close"]


def _date_at(dates, i):
    if dates is None or i is None:
        return None
    try:
        return str(dates.iloc[int(i)])
    except Exception:
        return None


def _clean_ohlcv(df: pd.DataFrame):
    """Return (ohlcv, dates) with RangeIndex and no NaN OHLC rows."""
    d = df.copy()
    for c in OHLC + ["volume"]:
        if c not in d.columns:
            d[c] = 0.0
    d = d.reset_index(drop=True)
    mask = d[OHLC].notna().all(axis=1)
    d = d[mask].reset_index(drop=True)
    dates = d["date"].reset_index(drop=True) if "date" in d.columns else None
    ohlcv = d[OHLC + ["volume"]].astype(float)
    return ohlcv, dates


def _safe(fn):
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return fn()
    except Exception:
        return None


def _last_event(bos: pd.DataFrame, dates):
    """Most recent BOS or CHoCH row -> dict (or None)."""
    ev = bos.dropna(subset=["BOS", "CHOCH"], how="all")
    if ev.empty:
        return None
    i = ev.index[-1]
    row = ev.loc[i]
    kind = "BOS" if pd.notna(row["BOS"]) else "CHoCH"
    val = row["BOS"] if pd.notna(row["BOS"]) else row["CHOCH"]
    bias = 1 if float(val) > 0 else -1
    return {
        "kind": kind,
        "bias": bias,
        "label": ("bullish" if bias > 0 else "bearish") + " " + ("BOS" if kind == "BOS" else "CHoCH"),
        "level": float(row["Level"]) if pd.notna(row["Level"]) else None,
        "date": _date_at(dates, i),
        "index": int(i),
    }


def _last_kind(bos: pd.DataFrame, dates, col):
    s = bos[col].dropna()
    if s.empty:
        return None
    i = s.index[-1]
    row = bos.loc[i]
    bias = 1 if float(row[col]) > 0 else -1
    return {
        "bias": bias,
        "level": float(row["Level"]) if pd.notna(row["Level"]) else None,
        "date": _date_at(dates, i),
    }


def _zone_side(close, top, bottom):
    if close > top:
        return "below"
    if close < bottom:
        return "above"
    return "inside"


def _nearest_zone(zones: pd.DataFrame, kind_col: str, dates, close):
    """Pick the open zone closest to the last close.

    Returns (nearest_info_dict_or_None, type_counts_dict).
    """
    out = {"bull": 0, "bear": 0, "nearest_type": None, "nearest_side": None,
           "nearest_top": None, "nearest_bottom": None, "nearest_date": None,
           "nearest_distance_pct": None}
    if zones is None or zones.empty:
        return out

    # MitigatedIndex is 0 when the zone is still open (library convention).
    mitigated = zones["MitigatedIndex"].fillna(0)
    opened = zones[zones[kind_col].notna() & (mitigated == 0)]
    if opened.empty:
        return out

    types = opened[kind_col].astype(float)
    out["bull"] = int((types > 0).sum())
    out["bear"] = int((types < 0).sum())

    best = None
    for i, row in opened.iterrows():
        top = float(row["Top"])
        bottom = float(row["Bottom"])
        if close > top:
            dist = close - top
            side = "below"
        elif close < bottom:
            dist = bottom - close
            side = "above"
        else:
            dist = 0.0
            side = "inside"
        if best is None or dist < best[0]:
            best = (dist, i, top, bottom, side, types.loc[i])
    if best is None:
        return out
    dist, i, top, bottom, side, t = best
    out.update({
        "nearest_type": "bullish" if t > 0 else "bearish",
        "nearest_side": side,
        "nearest_top": top,
        "nearest_bottom": bottom,
        "nearest_date": _date_at(dates, i),
        "nearest_distance_pct": round(100.0 * dist / close, 3) if close else None,
    })
    return out


def compute_indicators(
    df: pd.DataFrame,
    swing_length: int = 10,
    range_percent: float = DEFAULT_RANGE_PERCENT,
    close_break: bool = True,
    min_bars: int = 12,
) -> dict:
    """Run all SMC indicators on one symbol's candles and summarise state.

    ``df`` needs ``open/high/low/close`` (+ ``volume``, optional ``date``).
    Returns a flat dict; when there is not enough clean data it returns
    ``{"bars": n, "error": "..."}`` instead of raising.
    """
    ohlcv, dates = _clean_ohlcv(df)
    n = len(ohlcv)
    res = {
        "bars": n,
        "first_date": _date_at(dates, 0) if n else None,
        "last_date": _date_at(dates, n - 1) if n else None,
        "last_close": float(ohlcv["close"].iloc[-1]) if n else None,
    }
    if n < min_bars:
        res["error"] = f"only {n} usable bars (need >= {min_bars})"
        return res

    eff_swing = max(1, min(int(swing_length), (n - 3) // 2))
    res["swing_length"] = eff_swing

    shl = _safe(lambda: smc.swing_highs_lows(ohlcv, swing_length=eff_swing))
    if shl is None:
        res["error"] = "swing_highs_lows failed"
        return res

    bos = _safe(lambda: smc.bos_choch(ohlcv, shl, close_break=close_break))
    fvg = _safe(lambda: smc.fvg(ohlcv, join_consecutive=True))
    ob = _safe(lambda: smc.ob(ohlcv, shl, close_mitigation=False))
    liq = _safe(lambda: smc.liquidity(ohlcv, shl, range_percent=range_percent))
    retr = _safe(lambda: smc.retracements(ohlcv, shl))

    close = res["last_close"]

    # ---- swings -----------------------------------------------------------
    swings = shl[shl["HighLow"].notna()]
    res["swing_count"] = int(len(swings))
    highs = swings[swings["HighLow"] == 1]
    lows = swings[swings["HighLow"] == -1]
    res["last_swing_high_level"] = float(highs["Level"].iloc[-1]) if len(highs) else None
    res["last_swing_high_date"] = _date_at(dates, highs.index[-1]) if len(highs) else None
    res["last_swing_low_level"] = float(lows["Level"].iloc[-1]) if len(lows) else None
    res["last_swing_low_date"] = _date_at(dates, lows.index[-1]) if len(lows) else None

    # ---- structure (BOS / CHoCH) -----------------------------------------
    res["structure_label"] = None
    res["structure_bias"] = 0
    res["structure_level"] = None
    res["structure_date"] = None
    res["last_bos_bias"] = 0
    res["last_bos_level"] = None
    res["last_bos_date"] = None
    res["last_choch_bias"] = 0
    res["last_choch_level"] = None
    res["last_choch_date"] = None
    if bos is not None:
        ev = _last_event(bos, dates)
        if ev:
            res.update({
                "structure_label": ev["label"],
                "structure_bias": ev["bias"],
                "structure_level": ev["level"],
                "structure_date": ev["date"],
            })
        lb = _last_kind(bos, dates, "BOS")
        if lb:
            res.update({"last_bos_bias": lb["bias"], "last_bos_level": lb["level"],
                        "last_bos_date": lb["date"]})
        lc = _last_kind(bos, dates, "CHOCH")
        if lc:
            res.update({"last_choch_bias": lc["bias"], "last_choch_level": lc["level"],
                        "last_choch_date": lc["date"]})

    # ---- fair value gaps ---------------------------------------------------
    fz = _nearest_zone(fvg, "FVG", dates, close) if fvg is not None else _nearest_zone(None, "FVG", dates, close)
    res.update({
        "fvg_open_count": fz["bull"] + fz["bear"],
        "fvg_open_bull": fz["bull"],
        "fvg_open_bear": fz["bear"],
        "fvg_nearest_type": fz["nearest_type"],
        "fvg_nearest_side": fz["nearest_side"],
        "fvg_nearest_top": fz["nearest_top"],
        "fvg_nearest_bottom": fz["nearest_bottom"],
        "fvg_nearest_date": fz["nearest_date"],
        "fvg_nearest_distance_pct": fz["nearest_distance_pct"],
    })

    # ---- order blocks -------------------------------------------------------
    oz = _nearest_zone(ob, "OB", dates, close) if ob is not None else _nearest_zone(None, "OB", dates, close)
    res.update({
        "ob_open_count": oz["bull"] + oz["bear"],
        "ob_open_bull": oz["bull"],
        "ob_open_bear": oz["bear"],
        "ob_nearest_type": oz["nearest_type"],
        "ob_nearest_side": oz["nearest_side"],
        "ob_nearest_top": oz["nearest_top"],
        "ob_nearest_bottom": oz["nearest_bottom"],
        "ob_nearest_date": oz["nearest_date"],
        "ob_nearest_distance_pct": oz["nearest_distance_pct"],
    })

    # ---- liquidity -----------------------------------------------------------
    res.update({
        "liq_above_level": None,
        "liq_below_level": None,
        "liq_unswept_count": 0,
        "liq_swept_count": 0,
    })
    if liq is not None:
        has = liq["Liquidity"].notna()
        swept = liq["Swept"].fillna(0)
        unswept = liq[has & (swept == 0)]
        res["liq_unswept_count"] = int(len(unswept))
        res["liq_swept_count"] = int((has & (swept != 0)).sum())
        levels = unswept["Level"].dropna().astype(float)
        above = levels[levels > close]
        below = levels[levels < close]
        if len(above):
            res["liq_above_level"] = float(above.min())
        if len(below):
            res["liq_below_level"] = float(below.max())

    # ---- retracements ---------------------------------------------------------
    res.update({
        "retracement_direction": None,
        "retracement_current_pct": None,
        "retracement_deepest_pct": None,
    })
    if retr is not None:
        r = retr.dropna(subset=["Direction"])
        if len(r):
            last = r.iloc[-1]
            d = float(last["Direction"])
            res["retracement_direction"] = "bullish" if d > 0 else "bearish"
            res["retracement_current_pct"] = round(float(last["CurrentRetracement%"]), 2)
            res["retracement_deepest_pct"] = round(float(last["DeepestRetracement%"]), 2)

    return res


def signal_tags(ind: dict) -> list[str]:
    """Human-readable tags from an indicator summary."""
    if not ind or ind.get("error"):
        return []
    tags = []
    label = ind.get("structure_label")
    if label:
        tags.append(label.lower().replace(" ", "_"))
    if ind.get("fvg_open_bull"):
        tags.append(f"open_bull_fvg_x{ind['fvg_open_bull']}")
    if ind.get("fvg_open_bear"):
        tags.append(f"open_bear_fvg_x{ind['fvg_open_bear']}")
    if ind.get("ob_open_bull"):
        tags.append("active_bull_ob")
    if ind.get("ob_open_bear"):
        tags.append("active_bear_ob")
    if ind.get("liq_above_level") is not None:
        tags.append("buy_side_liquidity_above")
    if ind.get("liq_below_level") is not None:
        tags.append("sell_side_liquidity_below")
    return tags
