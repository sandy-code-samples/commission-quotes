import time
from typing import Any

import pytest
from fastapi.testclient import TestClient

from mock_vendor.main import Settings, create_app

API_KEY = "test-key"
HEADERS = {"api-key": API_KEY}
LOAN: dict[str, Any] = {"loanAmount": 250000, "loanTermInMonths": 48, "riskBand": "MEDIUM"}


def client(error_rate: float = 0, slow_rate: float = 0, slow_seconds: float = 0) -> TestClient:
    return TestClient(create_app(Settings(API_KEY, error_rate, slow_rate, slow_seconds)))


def test_returns_a_quote_in_the_agreed_contract() -> None:
    response = client().post("/commission-quotes", json=LOAN, headers=HEADERS)

    assert response.status_code == 200
    quote = response.json()
    assert set(quote) == {"quoteId", "commissionRate", "totalCommission"}
    assert quote["quoteId"]
    assert quote["commissionRate"] == 0.015
    assert quote["totalCommission"] == 3750


def test_each_quote_has_its_own_id() -> None:
    api = client()
    first = api.post("/commission-quotes", json=LOAN, headers=HEADERS).json()
    second = api.post("/commission-quotes", json=LOAN, headers=HEADERS).json()

    assert first["quoteId"] != second["quoteId"]


@pytest.mark.parametrize("headers", [{}, {"api-key": ""}, {"api-key": "wrong"}])
def test_a_missing_or_wrong_api_key_is_rejected(headers: dict[str, str]) -> None:
    response = client().post("/commission-quotes", json=LOAN, headers=headers)

    assert response.status_code == 401


def test_the_api_key_is_checked_before_the_loan_details() -> None:
    assert client().post("/commission-quotes", json={}).status_code == 401


@pytest.mark.parametrize(
    "change",
    [
        {"loanAmount": 0},
        {"loanAmount": -1},
        {"loanAmount": 100.001},
        {"loanAmount": "lots"},
        {"loanTermInMonths": 0},
        {"loanTermInMonths": 12.5},
        {"riskBand": "EXTREME"},
        {"riskBand": None},
    ],
)
def test_invalid_loan_details_are_rejected(change: dict[str, Any]) -> None:
    response = client().post("/commission-quotes", json=LOAN | change, headers=HEADERS)

    assert response.status_code == 422


@pytest.mark.parametrize("amount", ["NaN", "Infinity", "1e999"])
def test_amounts_that_are_not_finite_are_rejected(amount: str) -> None:
    body = f'{{"loanAmount": {amount}, "loanTermInMonths": 48, "riskBand": "LOW"}}'

    response = client().post(
        "/commission-quotes", content=body, headers=HEADERS | {"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "loanAmount"]


def test_a_simulated_error_is_a_503() -> None:
    response = client(error_rate=1).post("/commission-quotes", json=LOAN, headers=HEADERS)

    assert response.status_code == 503


def test_a_slow_response_still_returns_a_quote() -> None:
    api = client(slow_rate=1, slow_seconds=0.1)

    started = time.monotonic()
    response = api.post("/commission-quotes", json=LOAN, headers=HEADERS)

    assert time.monotonic() - started >= 0.1
    assert response.status_code == 200


def test_errors_are_occasional_at_the_default_rate() -> None:
    api = client(error_rate=0.2)

    statuses = {
        api.post("/commission-quotes", json=LOAN, headers=HEADERS).status_code for _ in range(200)
    }

    assert statuses == {200, 503}


def test_the_app_does_not_start_without_an_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("API_KEY", raising=False)

    with pytest.raises(ValueError, match="API_KEY"):
        create_app()


@pytest.mark.parametrize(("error_rate", "slow_rate"), [(-0.1, 0), (0, -0.1), (0.6, 0.6)])
def test_impossible_failure_rates_are_refused(error_rate: float, slow_rate: float) -> None:
    with pytest.raises(ValueError, match="ERROR_RATE"):
        Settings(API_KEY, error_rate, slow_rate)
