"""The app as main.py wires it, calling the mock vendor over real HTTP."""

import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from typing import Any

import pytest
import uvicorn
from fastapi.testclient import TestClient
from mock_vendor.main import Settings
from mock_vendor.main import create_app as create_vendor_app

from main import create_app

API_KEY = "end-to-end-key"
BODY: dict[str, Any] = {"loanAmount": 250000.5, "loanTermInMonths": 72, "riskBand": "HIGH"}


@contextmanager
def running_vendor(
    error_rate: float = 0, slow_rate: float = 0, slow_seconds: float = 0
) -> Generator[str]:
    """Runs the mock vendor on a free port and gives its URL."""
    app = create_vendor_app(Settings(API_KEY, error_rate, slow_rate, slow_seconds))
    server = uvicorn.Server(uvicorn.Config(app, port=0, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while not server.started:
        assert time.monotonic() < deadline, "The mock vendor did not start"
        time.sleep(0.01)
    try:
        yield f"http://127.0.0.1:{server.servers[0].sockets[0].getsockname()[1]}"
    finally:
        server.should_exit = True
        thread.join()


@pytest.fixture
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    monkeypatch.setenv("VENDOR_API_KEY", API_KEY)
    monkeypatch.setenv("VENDOR_TIMEOUT_SECONDS", "5")
    monkeypatch.setenv("ALLOW_HTTP_VENDOR", "true")
    return monkeypatch


def post_quote(env: pytest.MonkeyPatch, vendor_url: str) -> tuple[int, dict[str, Any]]:
    env.setenv("VENDOR_API_URL", vendor_url)
    with TestClient(create_app()) as client:
        response = client.post("/api/quotes", json=BODY)
    return response.status_code, response.json()


def test_a_quote_comes_back_from_the_vendor(env: pytest.MonkeyPatch) -> None:
    with running_vendor() as url:
        status, quote = post_quote(env, url)

    assert status == 200
    assert quote["quoteId"]
    assert quote["commissionRate"] == 0.0225
    assert quote["totalCommission"] == 5625.01


def test_a_vendor_error_is_a_502(env: pytest.MonkeyPatch) -> None:
    with running_vendor(error_rate=1) as url:
        status, error = post_quote(env, url)

    assert (status, error["error"]) == (502, "QuoteFailed")


def test_every_line_about_a_request_has_the_id_staff_are_given(
    env: pytest.MonkeyPatch, logs: pytest.LogCaptureFixture
) -> None:
    with running_vendor(error_rate=1) as url:
        _, error = post_quote(env, url)

    lines = [
        (record.name, record.levelname, record.__dict__["request_id"])
        for record in logs.records
        if record.name.startswith("quotes.") or "/commission-quotes" in record.getMessage()
    ]
    request_id = error["requestId"]
    assert lines == [
        ("httpx2", "INFO", request_id),
        ("quotes.adapters.http_commission_quoter", "WARNING", request_id),
        ("httpx2", "INFO", request_id),
        ("quotes.adapters.routes", "ERROR", request_id),
    ]


def test_a_slow_vendor_is_a_504(env: pytest.MonkeyPatch) -> None:
    env.setenv("VENDOR_TIMEOUT_SECONDS", "0.2")
    with running_vendor(slow_rate=1, slow_seconds=1) as url:
        status, error = post_quote(env, url)

    assert (status, error["error"]) == (504, "QuoteTimedOut")


def test_a_wrong_api_key_is_our_fault_not_the_users(env: pytest.MonkeyPatch) -> None:
    env.setenv("VENDOR_API_KEY", "wrong")
    with running_vendor() as url:
        status, error = post_quote(env, url)

    assert (status, error["error"]) == (502, "QuoteFailed")
