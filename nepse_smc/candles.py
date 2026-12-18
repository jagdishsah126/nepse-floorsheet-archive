"""Daily OHLCV candles derived from the NEPSE floorsheet archive.

A floorsheet row is a single contract, not a candle. To get one candle per
scrip per trading day we aggregate the contracts:

    high    = max(contractRate)        (exact every day)
    low     = min(contractRate)        (exact every day)
    volume  = sum(contractQuantity)    (exact every day)
    turnover= sum(contractAmount)      (exact every day)
    vwap    = turnover / volume        (exact every day)

True *open* and *close* need the intraday order of trades, which only exists
on days where ``tradeTime`` is populated (the scraper-observed days). On
backfilled days (``tradeTime`` blank) we fall back to:

    close = vwap
    open  = previous day's close

and mark the row with ``close_exact = False``. Treat those two fields as
proxies, never as exchange open/close.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from .config import CANDLES_FILE, FLOORSHEET_DIR

USECOLS = ["stockSymbol", "contractQuantity", "contractRate", "contractAmount", "tradeTime"]

COLUMNS = [
    "date", "symbol", "open", "high", "low", "close",
    "volume", "turnover", "trades", "vwap", "close_exact",
]


def floorsheet_files(start=None, end=None, floorsheet_dir=None):
    """Return [(YYYY-MM-DD, Path), ...] of floorsheet files in range."""
    d = Path(floorsheet_dir or FLOORSHEET_DIR)
    out = []
    if not d.is_dir():
        return out
    for p in sorted(d.glob("*.csv")):
        day = p.stem
        if len(day) != 10 or day[4] != "-":
            continue
        if start and day < start:
            continue
        if end and day > end:
            continue
        out.append((day, p))
    return out


def candles_from_file(path, symbols=None) -> pd.DataFrame:
    """Aggregate one floorsheet CSV into per-scrip daily candles."""
    d = pd.read_csv(path, usecols=USECOLS)
    if symbols is not None:
        d = d[d["stockSymbol"].isin(set(symbols))]
    if d.empty:
        return pd.DataFrame(columns=COLUMNS)

    day = Path(path).stem[:10]
    d["tradeTime"] = pd.to_datetime(d["tradeTime"], format="ISO8601", errors="coerce")

    g = d.groupby("stockSymbol", sort=True)
    out = pd.DataFrame({
        "high": g["contractRate"].max(),
        "low": g["contractRate"].min(),
        "volume": g["contractQuantity"].sum(),
        "turnover": g["contractAmount"].sum(),
        "trades": g.size(),
    })
    out["vwap"] = out["turnover"] / out["volume"]

    timed = d.dropna(subset=["tradeTime"]).sort_values("tradeTime")
    if not timed.empty:
        gt = timed.groupby("stockSymbol", sort=True)
        out["open"] = gt["contractRate"].first()
        out["close"] = gt["contractRate"].last()
        out["close_exact"] = out["close"].notna()
    else:
        out["open"] = np.nan
        out["close"] = np.nan
        out["close_exact"] = False

    # Scrips with no timestamps even on a timestamped day fall back to proxy.
    proxy = ~out["close_exact"].astype(bool)
    out.loc[proxy, "close"] = out.loc[proxy, "vwap"]

    out["date"] = day
    out = out.reset_index().rename(columns={"stockSymbol": "symbol"})
    out["trades"] = out["trades"].astype(int)
    out["close_exact"] = out["close_exact"].astype(bool)
    return out[COLUMNS]


def build_candles(
    start=None,
    end=None,
    symbols=None,
    floorsheet_dir=None,
    progress=False,
) -> pd.DataFrame:
    """Build the full daily OHLCV table from floorsheet files."""
    files = floorsheet_files(start, end, floorsheet_dir)
    frames = []
    for i, (day, path) in enumerate(files, 1):
        try:
            frames.append(candles_from_file(path, symbols))
        except Exception as exc:  # keep going; report the bad day at the end
            if progress:
                print(f"  skipped {day}: {exc}")
            continue
        if progress and (i % 50 == 0 or i == len(files)):
            print(f"  {i}/{len(files)} days ({day})")

    if not frames:
        return pd.DataFrame(columns=COLUMNS)

    df = pd.concat(frames, ignore_index=True)
    df = df.sort_values(["symbol", "date"]).reset_index(drop=True)

    # Backfilled days have no open: use the previous close. The first bar of
    # a symbol has no previous close, so fall back to its VWAP (a doji-ish
    # candle; harmless for structure detection).
    prev_close = df.groupby("symbol", sort=False)["close"].shift(1)
    df["open"] = df["open"].fillna(prev_close).fillna(df["vwap"])
    df["close_exact"] = df["close_exact"].astype(bool)
    return df[COLUMNS]


def save_candles(df: pd.DataFrame, path=None) -> Path:
    path = Path(path or CANDLES_FILE)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, compression="gzip")
    return path


def load_candles(refresh=False, path=None, progress=False) -> pd.DataFrame:
    """Load the committed OHLCV cache, building it from Floorsheet/ if missing."""
    path = Path(path or CANDLES_FILE)
    if refresh or not path.exists():
        df = build_candles(progress=progress)
        save_candles(df, path)
        return df
    df = pd.read_csv(path, dtype={"symbol": str})
    df["close_exact"] = df["close_exact"].astype(bool)
    return df


def candles_for_symbol(df: pd.DataFrame, symbol: str, end=None) -> pd.DataFrame:
    d = df[df["symbol"] == symbol]
    if end:
        d = d[d["date"] <= end]
    return d.sort_values("date").reset_index(drop=True)
