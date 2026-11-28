from conftest import create_test_app as create_app
from fastapi.testclient import TestClient

from app.core.config import Settings


def test_validation_error_omits_submitted_financial_input():
    client = TestClient(create_app(Settings(dev_auth_bypass_secret="qa")))
    response = client.post(
        "/api/v1/tax-cases",
        headers={"Authorization": "Bearer qa"},
        json={"inputs": {"gross_salary": "synthetic-private-value"}},
    )
    assert response.status_code == 422
    assert "synthetic-private-value" not in response.text
    assert response.json()["details"][0]["loc"][-1] == "gross_salary"


def test_rate_limit_response_keeps_request_context():
    client = TestClient(create_app(rate_limit_rpm=1))
    client.get("/api/v1/me")
    response = client.get("/api/v1/me", headers={"X-Request-ID": "qa-request"})
    assert response.status_code == 429
    assert response.json()["request_id"] == response.headers["X-Request-ID"] == "qa-request"
    assert response.headers["Cache-Control"] == "no-store"
