from __future__ import annotations

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings

SAMPLE_CSV = """date,amount,description,source_ref,category
2026-04-30,125000.00,NEFT SALARY APRIL 2026,SAL-2026-04,Salary Credit
2026-05-05,-28000.00,RENT MAY 2026,RENT-2026-05,Rent Paid
2026-05-15,not-a-number,BAD ROW,ERR-1,
2026-06-30,4850.50,SAVINGS INTEREST,INT-Q1,
"""


def _make_client() -> TestClient:
    return TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="test-secret"))
    )


def test_csv_import_idempotency_categorize_reconcile_and_cashflow() -> None:
    client = _make_client()
    headers = {"Authorization": "Bearer test-secret"}

    # First import: 3 valid rows, 1 bad row
    r1 = client.post(
        "/api/v1/imports",
        headers=headers,
        json={"account_id": "acc-1", "filename": "stmt.csv", "csv_content": SAMPLE_CSV},
    )
    assert r1.status_code == 201
    b1 = r1.json()
    assert b1["imported_count"] == 3
    assert b1["duplicate_count"] == 0
    assert b1["error_count"] == 1

    # Re-importing same CSV is idempotent (3 duplicates skipped)
    r2 = client.post(
        "/api/v1/imports",
        headers=headers,
        json={"account_id": "acc-1", "filename": "stmt.csv", "csv_content": SAMPLE_CSV},
    )
    assert r2.status_code == 201
    assert r2.json()["imported_count"] == 0
    assert r2.json()["duplicate_count"] == 3

    # Cash-flow report uses exact Decimal arithmetic
    cf = client.get("/api/v1/reports/cashflow", headers=headers).json()
    assert cf["total_inflow"] == "129850.50"
    assert cf["total_outflow"] == "28000.00"
    assert cf["net_cash_flow"] == "101850.50"
    assert cf["uncategorized_count"] == 1

    # Categorize the uncategorized savings interest transaction
    txs = client.get("/api/v1/transactions", headers=headers).json()["items"]
    uncat = next(t for t in txs if t["category_id"] is None)
    cats = client.get("/api/v1/categories", headers=headers).json()
    interest_cat = next(c for c in cats if c["name"] == "Bank Interest")

    cat_resp = client.post(
        f"/api/v1/transactions/{uncat['id']}/categorize",
        headers=headers,
        json={"category_id": interest_cat["id"]},
    )
    assert cat_resp.status_code == 200
    assert cat_resp.json()["category_name"] == "Bank Interest"

    # Reconcile period -> all 3 matched, 0 uncategorized
    rec = client.post(
        "/api/v1/reconciliations",
        headers=headers,
        json={"account_id": "acc-1", "period_start": "2026-04-01", "period_end": "2027-03-31"},
    )
    assert rec.status_code == 201
    assert rec.json()["status"] == "completed"
    assert rec.json()["matched_count"] == 3
    assert rec.json()["uncategorized_count"] == 0
