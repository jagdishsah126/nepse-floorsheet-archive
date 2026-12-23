import csv
import io

from nepse_archive import summary, verify


def csv_text(fields, rows):
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


FLOORSHEET = csv_text(
    set(summary.REQUIRED_COLUMNS) | {"tradeBookId", "stockId", "tradeTime", "securityName"},
    [
        {
            "contractId": "1",
            "stockSymbol": "NIMB",
            "buyerMemberId": "58",
            "sellerMemberId": "42",
            "contractQuantity": "10",
            "contractRate": "100",
            "contractAmount": "1000.00",
            "businessDate": "2026-01-01",
            "buyerBrokerName": "Broker 58",
            "sellerBrokerName": "Broker 42",
            "tradeBookId": "",
            "stockId": "",
            "tradeTime": "",
            "securityName": "Nimbus",
        }
    ],
)

BROKERS = csv_text(
    summary.DETAIL_FIELDS,
    [
        {
            "business_date": "2026-01-01",
            "broker_id": "58",
            "broker_name": "Broker 58",
            "stock_symbol": "NIMB",
            "buy_qty": 10,
            "buy_amount": "1000.00",
            "buy_vwap": "100.00",
            "sell_qty": 0,
            "sell_amount": "0.00",
            "sell_vwap": "",
            "net_qty": 10,
            "net_cash": "-1000.00",
            "gross_turnover": "1000.00",
            "contracts": 1,
        },
        {
            "business_date": "2026-01-01",
            "broker_id": "42",
            "broker_name": "Broker 42",
            "stock_symbol": "NIMB",
            "buy_qty": 0,
            "buy_amount": "0.00",
            "buy_vwap": "",
            "sell_qty": 10,
            "sell_amount": "1000.00",
            "sell_vwap": "100.00",
            "net_qty": -10,
            "net_cash": "1000.00",
            "gross_turnover": "1000.00",
            "contracts": 1,
        },
    ],
)

TOTALS = csv_text(
    summary.TOTAL_FIELDS,
    [
        {
            "business_date": "2026-01-01",
            "broker_id": "58",
            "broker_name": "Broker 58",
            "buy_qty": 10,
            "buy_amount": "1000.00",
            "sell_qty": 0,
            "sell_amount": "0.00",
            "net_cash": "-1000.00",
            "gross_turnover": "1000.00",
            "scrips_traded": 1,
            "contracts": 1,
        },
        {
            "business_date": "2026-01-01",
            "broker_id": "42",
            "broker_name": "Broker 42",
            "buy_qty": 0,
            "buy_amount": "0.00",
            "sell_qty": 10,
            "sell_amount": "1000.00",
            "net_cash": "1000.00",
            "gross_turnover": "1000.00",
            "scrips_traded": 1,
            "contracts": 1,
        },
    ],
)


def test_step2_reconciles_synthetic_day(monkeypatch):
    files = {
        "Floorsheet/2026-01-01.csv": FLOORSHEET,
        "Summary/2026-01-01_brokers.csv": BROKERS,
        "Summary/2026-01-01_broker_totals.csv": TOTALS,
    }
    monkeypatch.setattr(verify, "read_repo_csv", lambda path: files.get(path))

    result = verify.verify_summary_against_floorsheet("2026-01-01")
    assert result["errors"] == []
    assert result["passed"] is True
    assert result["floorsheet_rows"] == 1
    assert result["summary_brokers_rows"] == 2
    assert result["summary_totals_rows"] == 2


def test_step2_reports_missing_summary(monkeypatch):
    monkeypatch.setattr(
        verify,
        "read_repo_csv",
        lambda path: FLOORSHEET if path.startswith("Floorsheet/") else None,
    )
    result = verify.verify_summary_against_floorsheet("2026-01-01")
    assert result["passed"] is False
    assert any("missing" in error for error in result["errors"])


def test_markdown_summary_includes_step_results():
    text = verify.generate_markdown_summary(
        "2",
        [],
        [
            {
                "date": "2026-01-01",
                "step": 2,
                "passed": True,
                "floorsheet_rows": 1,
                "summary_brokers_rows": 2,
                "summary_totals_rows": 2,
                "errors": [],
            }
        ],
    )
    assert "Step 2" in text
    assert "✅ PASS" in text
