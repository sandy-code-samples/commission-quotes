import json
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from examples import LOAN, FakeCommissionQuoter
from quotes.adapters.request_id import RequestIdMiddleware
from quotes.adapters.routes import add_error_handlers, quote_router
from quotes.application.ports import QuoteFailed, QuoteTimedOut

BODY: dict[str, Any] = {"loanAmount": 250000, "loanTermInMonths": 48, "riskBand": "MEDIUM"}


def client(quoter: FakeCommissionQuoter) -> TestClient:
    app = FastAPI()
    app.include_router(quote_router(quoter))
    add_error_handlers(app)
    app.add_middleware(RequestIdMiddleware)
    return TestClient(app, raise_server_exceptions=False)


def test_returns_the_quote() -> None:
    quoter = FakeCommissionQuoter()

    response = client(quoter).post("/api/quotes", json=BODY)

    assert response.status_code == 200
    assert response.json() == {
        "quoteId": "quote-1",
        "commissionRate": 0.015,
        "totalCommission": 3750,
    }
    assert quoter.loans == [LOAN]


def test_an_invalid_loan_says_what_is_wrong_with_each_field() -> None:
    response = client(FakeCommissionQuoter()).post(
        "/api/quotes", json=BODY | {"loanAmount": 0, "loanTermInMonths": -1}
    )

    assert response.status_code == 422
    assert response.json()["error"] == "InvalidLoan"
    assert response.json()["fields"] == [
        {"field": "loanAmount", "message": "Must be more than $0"},
        {"field": "loanTermInMonths", "message": "Must be at least 1 month"},
    ]


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("loanAmount", "lots"),
        ("loanAmount", 1000.001),
        ("loanAmount", None),
        ("loanAmount", True),
        ("loanAmount", float("nan")),
        ("loanAmount", float("inf")),
        ("loanTermInMonths", 12.5),
        ("loanTermInMonths", "12"),
        ("loanTermInMonths", True),
        ("riskBand", "EXTREME"),
        ("riskBand", "low"),
    ],
)
def test_a_malformed_field_is_named_and_never_sent_on(field: str, value: object) -> None:
    quoter = FakeCommissionQuoter()

    response = client(quoter).post(
        "/api/quotes",
        content=json.dumps(BODY | {field: value}),
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert [problem["field"] for problem in response.json()["fields"]] == [field]
    assert quoter.loans == []


def test_missing_fields_are_all_named() -> None:
    response = client(FakeCommissionQuoter()).post("/api/quotes", json={})

    assert response.status_code == 422
    assert {p["field"] for p in response.json()["fields"]} == set(BODY)


def test_a_body_that_is_not_json_is_refused() -> None:
    response = client(FakeCommissionQuoter()).post(
        "/api/quotes", content="{bad", headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["error"] == "InvalidLoan"


@pytest.mark.parametrize(
    ("failure", "status", "error"),
    [
        (QuoteTimedOut("internal detail"), 504, "QuoteTimedOut"),
        (QuoteFailed("internal detail"), 502, "QuoteFailed"),
        (RuntimeError("internal detail"), 500, "InternalError"),
    ],
)
def test_failures_are_logged_in_full_but_not_shown_to_the_user(
    failure: Exception, status: int, error: str, logs: pytest.LogCaptureFixture
) -> None:
    response = client(FakeCommissionQuoter(failure)).post("/api/quotes", json=BODY)

    assert response.status_code == status
    assert response.json()["error"] == error
    assert response.json()["message"]
    assert "internal detail" not in response.text
    [record] = [record for record in logs.records if record.levelname == "ERROR"]
    assert "internal detail" in record.getMessage()
    assert record.__dict__["request_id"] == response.json()["requestId"]
