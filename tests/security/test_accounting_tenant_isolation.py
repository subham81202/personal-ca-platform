from __future__ import annotations

from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings


def test_cross_tenant_import_and_transaction_access_denied() -> None:
    client = TestClient(
        create_app(Settings(app_env="development", dev_auth_bypass_secret="test-secret"))
    )
    t1 = {"Authorization": "Bearer test-secret"}
    t2 = {"Authorization": "Bearer test-secret:tenant2"}

    csv_data = "date,amount,description,source_ref\n2026-04-30,100000.00,SALARY,REF-1\n"
    imp = client.post(
        "/api/v1/imports",
        headers=t1,
        json={"account_id": "acc-iso", "filename": "t1.csv", "csv_content": csv_data},
    )
    assert imp.status_code == 201
    import_id = imp.json()["id"]

    # Tenant 2 cannot inspect Tenant 1's import job
    assert client.get(f"/api/v1/imports/{import_id}", headers=t2).status_code == 403

    # Tenant 2 sees zero transactions
    t2_txs = client.get("/api/v1/transactions", headers=t2).json()
    assert t2_txs["total"] == 0

    # Tenant 2 cannot update Tenant 1's transaction
    t1_tx_id = client.get("/api/v1/transactions", headers=t1).json()["items"][0]["id"]
    assert (
        client.patch(
            f"/api/v1/transactions/{t1_tx_id}",
            headers=t2,
            json={"description": "tampered"},
        ).status_code
        == 403
    )
