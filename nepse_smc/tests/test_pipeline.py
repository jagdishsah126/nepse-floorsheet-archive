from pathlib import Path
import tempfile
import unittest

import numpy as np
import pandas as pd

from nepse_smc.broker_flow import (
    broker_ranking,
    broker_scrip_table,
    flow_summary,
    load_broker_window,
    load_brokers,
)
from nepse_smc.candles import candles_from_file, build_candles

try:
    from nepse_smc.indicators import compute_indicators, signal_tags
    HAVE_SMC = True
except ImportError:
    HAVE_SMC = False


FL_HEADER = "contractId,stockSymbol,buyerMemberId,sellerMemberId,contractQuantity,contractRate,contractAmount,businessDate,tradeBookId,stockId,buyerBrokerName,sellerBrokerName,tradeTime,securityName\n"


def _write_floorsheet(path: Path, rows):
    # rows: (symbol, qty, rate, tradeTime)
    lines = [FL_HEADER.strip()]
    for i, (sym, qty, rate, t) in enumerate(rows):
        amt = qty * rate
        lines.append(f"C{i},{sym},1,2,{qty},{rate},{amt},2026-01-01,0,0,B1,B2,{t},{sym} Ltd")
    path.write_text("\n".join(lines) + "\n")


class CandleTests(unittest.TestCase):
    def test_exact_day_ohlc_from_timestamps(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "2026-01-01.csv"
            _write_floorsheet(p, [
                ("AAA", 10, 100.0, "2026-01-01T10:00:00"),
                ("AAA", 30, 102.0, "2026-01-01T15:00:00"),
                ("AAA", 20, 105.0, "2026-01-01T11:00:00"),
            ])
            c = candles_from_file(p)
            row = c[c["symbol"] == "AAA"].iloc[0]
            self.assertEqual(row["open"], 100.0)      # first by tradeTime, not file order
            self.assertEqual(row["close"], 102.0)     # last by tradeTime
            self.assertEqual(row["high"], 105.0)
            self.assertEqual(row["low"], 100.0)
            self.assertEqual(row["volume"], 60)
            self.assertAlmostEqual(row["turnover"], 1000 + 3060 + 2100)
            self.assertAlmostEqual(row["vwap"], 6160 / 60)
            self.assertTrue(bool(row["close_exact"]))

    def test_backfilled_day_uses_vwap_and_prev_close(self):
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            _write_floorsheet(d / "2026-01-01.csv", [
                ("AAA", 10, 100.0, "2026-01-01T10:00:00"),
                ("AAA", 30, 102.0, "2026-01-01T15:00:00"),
            ])
            _write_floorsheet(d / "2026-01-02.csv", [
                ("AAA", 5, 110.0, ""),
                ("AAA", 5, 120.0, ""),
                ("BBB", 2, 50.0, ""),
            ])
            df = build_candles(floorsheet_dir=d)
            a2 = df[(df["symbol"] == "AAA") & (df["date"] == "2026-01-02")].iloc[0]
            self.assertFalse(bool(a2["close_exact"]))
            self.assertAlmostEqual(a2["close"], 115.0)   # VWAP proxy
            self.assertEqual(a2["open"], 102.0)          # previous close
            self.assertEqual(a2["high"], 120.0)
            self.assertEqual(a2["low"], 110.0)
            self.assertEqual(a2["volume"], 10)
            b = df[df["symbol"] == "BBB"].iloc[0]
            self.assertFalse(bool(b["close_exact"]))
            self.assertAlmostEqual(b["open"], b["close"])  # no prev close -> vwap


def _broker_df():
    rows = []
    days = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05"]
    for d in days:
        # B1 persistent buyer +150, B2 persistent seller -100
        rows.append(dict(business_date=d, broker_id=1, broker_name="Buyer One", stock_symbol="XYZ",
                         buy_qty=150, buy_amount=15000.0, sell_qty=0, sell_amount=0.0,
                         net_qty=150, net_cash=-15000.0, gross_turnover=15000.0, contracts=2))
        rows.append(dict(business_date=d, broker_id=2, broker_name="Seller Two", stock_symbol="XYZ",
                         buy_qty=0, buy_amount=0.0, sell_qty=100, sell_amount=10000.0,
                         net_qty=-100, net_cash=10000.0, gross_turnover=10000.0, contracts=1))
        # B3 one-off seller of 50 only on the last day (not persistent)
        if d == days[-1]:
            rows.append(dict(business_date=d, broker_id=3, broker_name="Oneoff Three", stock_symbol="XYZ",
                             buy_qty=0, buy_amount=0.0, sell_qty=50, sell_amount=5000.0,
                             net_qty=-50, net_cash=5000.0, gross_turnover=5000.0, contracts=1))
    return pd.DataFrame(rows)


class BrokerFlowTests(unittest.TestCase):
    def test_persistence_flags_and_score(self):
        bs = _broker_df()
        t = broker_scrip_table(bs)
        flags = t.set_index("broker_name")[["is_persistent_buyer", "is_persistent_seller"]]
        self.assertTrue(bool(flags.loc["Buyer One", "is_persistent_buyer"]))
        self.assertFalse(bool(flags.loc["Buyer One", "is_persistent_seller"]))
        self.assertTrue(bool(flags.loc["Seller Two", "is_persistent_seller"]))
        self.assertFalse(bool(flags.loc["Oneoff Three", "is_persistent_seller"]))  # only 1 active day

        fs = flow_summary(bs)
        row = fs.iloc[0]
        self.assertEqual(row["stock_symbol"], "XYZ")
        self.assertEqual(int(row["persistent_buyers"]), 1)
        self.assertEqual(int(row["persistent_sellers"]), 1)
        # pb = 150*5 = 750, ps = 100*5 = 500 -> 50 + 50*(250/1250) = 60
        self.assertAlmostEqual(float(row["accumulation_score"]), 60.0, places=2)
        self.assertEqual(row["top_accumulator"], "Buyer One")
        self.assertEqual(row["top_distributor"], "Seller Two")
        self.assertEqual(float(row["volume"]), 750.0)
        self.assertEqual(int(row["days"]), 5)

    def test_broker_ranking(self):
        r = broker_ranking(_broker_df())
        top = r.iloc[0]
        self.assertEqual(top["broker_id"], 1)
        self.assertEqual(float(top["net_qty"]), 750.0)

    def test_unknown_broker_rows_are_dropped_and_window_skips_them(self):
        cols = ["business_date", "broker_id", "broker_name", "stock_symbol",
                "buy_qty", "buy_amount", "sell_qty", "sell_amount",
                "net_qty", "net_cash", "gross_turnover", "contracts"]
        with tempfile.TemporaryDirectory() as td:
            df = _broker_df()
            for day, g in df.groupby("business_date"):
                g[cols].to_csv(Path(td) / f"{day}_brokers.csv", index=False)
            # 2026-01-06 has only an unknown-broker row (blank broker_id/name)
            unknown = pd.DataFrame([{
                "business_date": "2026-01-06", "broker_id": np.nan, "broker_name": np.nan,
                "stock_symbol": "XYZ", "buy_qty": 999, "buy_amount": 99900.0,
                "sell_qty": 999, "sell_amount": 99900.0, "net_qty": 0, "net_cash": 0.0,
                "gross_turnover": 199800.0, "contracts": 5,
            }])[cols]
            unknown.to_csv(Path(td) / "2026-01-06_brokers.csv", index=False)

            loaded = load_brokers("2026-01-01", "2026-01-06", summary_dir=td)
            self.assertEqual(sorted(loaded["business_date"].unique()),
                             ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05"])
            self.assertEqual(str(loaded["broker_id"].dtype), "int64")

            cal = ["2026-01-01", "2026-01-02", "2026-01-03", "2026-01-04", "2026-01-05", "2026-01-06"]
            brokers, start, end, window, excluded = load_broker_window(cal, end="2026-01-06", days=3, summary_dir=td)
            self.assertEqual(end, "2026-01-06")
            self.assertEqual(window, ["2026-01-03", "2026-01-04", "2026-01-05"])
            self.assertEqual(start, "2026-01-03")
            self.assertEqual(excluded, ["2026-01-06"])
            self.assertTrue((brokers["business_date"] >= start).all())
            self.assertFalse((brokers["business_date"] == "2026-01-06").any())
            self.assertTrue(brokers["broker_id"].notna().all())


@unittest.skipUnless(HAVE_SMC, "smartmoneyconcepts not installed")
class IndicatorTests(unittest.TestCase):
    def _uptrend_with_gap(self):
        # 40 bars rising with a clear bullish FVG left unmitigated.
        rows = []
        price = 100.0
        for i in range(40):
            o = price
            c = price + 0.5
            rows.append((o, c + 0.4, o - 0.4, c, 1000))
            price = c
        df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"])
        # make a gap bar: middle candle strongly up and next low above prior high
        df.loc[20, ["open", "high", "low", "close"]] = [110.0, 114.0, 109.8, 113.8]
        df.loc[21, ["open", "high", "low", "close"]] = [114.5, 118.0, 114.2, 117.5]
        df.loc[22, ["open", "high", "low", "close"]] = [118.0, 121.0, 117.9, 120.5]
        # keep everything after above the gap
        for i in range(23, 40):
            base = 121.0 + (i - 23) * 0.6
            df.loc[i, ["open", "high", "low", "close"]] = [base, base + 0.8, base - 0.2, base + 0.5]
        df["date"] = [f"2026-02-{i+1:02d}" if i < 28 else f"2026-03-{i-27:02d}" for i in range(40)]
        return df

    def test_compute_indicators_runs_and_finds_fvg(self):
        df = self._uptrend_with_gap()
        ind = compute_indicators(df, swing_length=3)
        self.assertNotIn("error", ind)
        self.assertEqual(ind["bars"], 40)
        for key in ["structure_label", "structure_bias", "fvg_open_bull", "ob_open_bull",
                    "liq_above_level", "retracement_current_pct", "last_swing_high_level"]:
            self.assertIn(key, ind)
        self.assertGreaterEqual(ind["fvg_open_bull"], 1)
        self.assertIsInstance(signal_tags(ind), list)
        self.assertGreaterEqual(ind["structure_bias"], 0)

    def test_too_few_bars_returns_error(self):
        df = pd.DataFrame({"open": [1, 2], "high": [2, 3], "low": [0.5, 1.5], "close": [1.5, 2.5], "volume": [1, 1]})
        ind = compute_indicators(df)
        self.assertIn("error", ind)


if __name__ == "__main__":
    unittest.main()
