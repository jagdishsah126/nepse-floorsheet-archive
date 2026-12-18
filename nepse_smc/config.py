"""Paths and constants for the NEPSE SMC toolkit.

The repository root is inferred from this file's location, so every command
works no matter which directory you run it from.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(os.environ.get("NEPSE_ROOT", Path(__file__).resolve().parent.parent))

FLOORSHEET_DIR = ROOT / "Floorsheet"
SUMMARY_DIR = ROOT / "Summary"
DATA_DIR = Path(__file__).resolve().parent / "data"
REPORTS_DIR = Path(__file__).resolve().parent / "Reports"

# Committed daily OHLCV cache built from Floorsheet/.
CANDLES_FILE = DATA_DIR / "daily_candles.csv.gz"

# Indicator defaults.
DEFAULT_SWING_LENGTH = 10        # proxy/full-history mode
DEFAULT_EXACT_SWING_LENGTH = 5   # exact-OHLC mode has ~49 bars
DEFAULT_RANGE_PERCENT = 0.01     # liquidity clustering band

# Broker-flow defaults.
DEFAULT_FLOW_DAYS = 20
PERSISTENCE_RATIO = 0.6          # >=60% of a broker's active days on one side
MIN_ACTIVE_DAYS = 3              # ignore brokers active fewer days than this

# Screener defaults.
DEFAULT_MIN_TURNOVER = 5_000_000.0  # NPR over the flow window
SCORE_FLOW_WEIGHT = 0.60
SCORE_SMC_WEIGHT = 0.40
