import csv

import pytest

from nepse_archive import summary


HEADER = [
    "contractId",
    "stockSymbol",
    "buyerMemberId",
    "sellerMemberId",
    "contractQuantity",
    "contractRate",
    "contractAmount",
    "businessDate",
    "buyerBrokerName",
    "sellerBrokerName",
]


def make_floorsheet(path, rows):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=HEADER, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return path


def contract(cid, symbol, buyer, seller, qty, rate):
    return {
        "contractId": cid,
        "stockSymbol": symbol,
        "buyerMemberId": buyer,
        "sellerMemberId": seller,
        "contractQuantity": qty,
        "contractRate": rate,
        "contractAmount": f"{qty * rate:.2f}",
        "businessDate": "2026-01-01",
        "buyerBrokerName": f"Broker {buyer}",
        "sellerBrokerName": f"Broker {seller}",
    }


def test_normalise_broker_id():
    assert summary.normalise_broker_id(" 58 ") == "58"
    assert summary.normalise_broker_id("058") == "58"
    assert summary.normalise_broker_id("abc") == "abc"


def test_read_floorsheet_aggregates_both_sides(tmp_path):
    path = make_floorsheet(
        tmp_path / "2026-01-01.csv",
        [
            contract("1", "nimb", "58", "42", 10, 100),
            contract("2", "hathy", "42", "58", 5, 200),
        ],
    )
    buy, sell, names, stats, symbols = summary.read_floorsheet(path, "2026-01-01")

    assert stats["accepted"] == 2
    assert stats["turnover"] == pytest.approx(2000.0)
    assert stats["brokers"] == 2
    assert stats["symbols"] == 2
    assert buy[("58", "NIMB")] == [10, 1000.0, 1]
    assert sell[("58", "HATHY")] == [5, 1000.0, 1]
    assert names["58"].most_common(1)[0][0] == "Broker 58"


def test_duplicate_contract_ids_are_skipped(tmp_path):
    path = make_floorsheet(
        tmp_path / "2026-01-01.csv",
        [contract("1", "NIMB", "58", "42", 10, 100), contract("1", "NIMB", "58", "42", 10, 100)],
    )
    _, _, _, stats, _ = summary.read_floorsheet(path, None)
    assert stats["duplicate_ids"] == 1
    assert stats["accepted"] == 1


def test_build_rows_and_atomic_write(tmp_path):
    path = make_floorsheet(
        tmp_path / "2026-01-01.csv",
        [contract("1", "NIMB", "58", "42", 10, 100)],
    )
    buy, sell, raw_names, stats, _ = summary.read_floorsheet(path, "2026-01-01")
    names = summary.broker_names(raw_names)

    detail = summary.build_detail_rows(buy, sell, names, stats["date"])
    totals = summary.build_total_rows(buy, sell, names, stats["date"])
    # One row per broker per scrip (buy and sell sides are separate rows).
    assert len(detail) == 2
    buyer_row = next(row for row in detail if row["broker_id"] == "58")
    assert buyer_row["buy_qty"] == 10
    assert buyer_row["net_cash"] == "-1000.00"
    assert {row["broker_id"] for row in totals} == {"58", "42"}

    out = tmp_path / "nested" / "brokers.csv"
    summary.write_csv(out, summary.DETAIL_FIELDS, detail)
    assert out.is_file()
    assert not (tmp_path / "nested" / "brokers.csv.tmp").exists()
    with out.open(encoding="utf-8") as handle:
        assert csv.DictReader(handle).fieldnames == summary.DETAIL_FIELDS


def test_wrong_business_date_is_rejected(tmp_path):
    path = make_floorsheet(tmp_path / "2026-01-01.csv", [contract("1", "NIMB", "58", "42", 10, 100)])
    with pytest.raises(summary.DataError):
        summary.read_floorsheet(path, "2026-01-02")
