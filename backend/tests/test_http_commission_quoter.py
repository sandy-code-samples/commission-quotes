import asyncio
import json
from collections.abc import Callable, Coroutine
from decimal import Decimal

import httpx2
import pytest
from pydantic import SecretStr

from examples import LOAN, QUOTE
from quotes.adapters import http_commission_quoter
from quotes.adapters.http_commission_quoter import HttpCommissionQuoter
from quotes.application.ports import QuoteFailed, QuoteTimedOut

pytestmark = pytest.mark.anyio

API_KEY = "the-secret-key"
VENDOR_QUOTE = {"quoteId": "quote-1", "commissionRate": 0.015, "totalCommission": 3750.0}


type Vendor = (
    Callable[[httpx2.Request], httpx2.Response]
    | Callable[[httpx2.Request], Coroutine[None, None, httpx2.Response]]
)


@pytest.fixture(autouse=True)
def no_retry_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(http_commission_quoter, "MIN_RETRY_DELAY_SECONDS", 0)
    monkeypatch.setattr(http_commission_quoter, "MAX_RETRY_DELAY_SECONDS", 0)


def quoter(vendor: Vendor, timeout_seconds: float = 5) -> HttpCommissionQuoter:
    client = httpx2.AsyncClient(
        transport=httpx2.MockTransport(vendor), base_url="https://vendor.example"
    )
    return HttpCommissionQuoter(client, SecretStr(API_KEY), timeout_seconds)


async def test_sends_the_loan_and_api_key_and_returns_the_quote() -> None:
    requests: list[httpx2.Request] = []

    def vendor(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=VENDOR_QUOTE)

    assert await quoter(vendor).quote(LOAN) == QUOTE

    [request] = requests
    assert request.method == "POST"
    assert request.url == "https://vendor.example/commission-quotes"
    assert request.headers["api-key"] == API_KEY
    assert json.loads(request.content) == {
        "loanAmount": 250000,
        "loanTermInMonths": 48,
        "riskBand": "MEDIUM",
    }


async def test_decimal_values_are_read_exactly() -> None:
    body = VENDOR_QUOTE | {"commissionRate": 0.0125, "totalCommission": 1234567.89}

    quote = await quoter(lambda _: httpx2.Response(200, json=body)).quote(LOAN)

    assert quote.commission_rate == Decimal("0.0125")
    assert quote.total_commission == Decimal("1234567.89")


class ScriptedVendor:
    """Gives each result in turn, so a test fails if there are more requests than results."""

    def __init__(self, *results: httpx2.Response | Exception) -> None:
        self.results = list(results)

    def __call__(self, _: httpx2.Request) -> httpx2.Response:
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


@pytest.mark.parametrize("first", [httpx2.Response(503), httpx2.ConnectError("Connection refused")])
async def test_a_request_the_vendor_did_not_process_is_retried(
    first: httpx2.Response | Exception,
) -> None:
    vendor = ScriptedVendor(first, httpx2.Response(200, json=VENDOR_QUOTE))

    assert await quoter(vendor).quote(LOAN) == QUOTE
    assert vendor.results == []


@pytest.mark.parametrize(
    ("second", "message"),
    [(httpx2.Response(503), "503"), (httpx2.ConnectError("Connection refused"), "reach")],
)
async def test_there_is_only_one_retry(second: httpx2.Response | Exception, message: str) -> None:
    vendor = ScriptedVendor(httpx2.Response(503), second, httpx2.Response(200, json=VENDOR_QUOTE))

    with pytest.raises(QuoteFailed, match=message):
        await quoter(vendor).quote(LOAN)
    assert len(vendor.results) == 1


@pytest.mark.parametrize(
    "result",
    [
        *(httpx2.Response(status) for status in (302, 400, 401, 422, 429, 500, 502, 504)),
        httpx2.ReadError("Connection lost after sending"),
        httpx2.RemoteProtocolError("Server disconnected"),
    ],
    ids=str,
)
async def test_a_request_the_vendor_may_have_processed_is_not_retried(
    result: httpx2.Response | Exception,
) -> None:
    vendor = ScriptedVendor(result, httpx2.Response(200, json=VENDOR_QUOTE))

    with pytest.raises(QuoteFailed):
        await quoter(vendor).quote(LOAN)
    assert len(vendor.results) == 1


async def test_a_timeout_is_not_retried() -> None:
    calls = 0

    async def vendor(_: httpx2.Request) -> httpx2.Response:
        nonlocal calls
        calls += 1
        await asyncio.sleep(10)
        return httpx2.Response(200, json=VENDOR_QUOTE)

    with pytest.raises(QuoteTimedOut):
        await quoter(vendor, timeout_seconds=0.1).quote(LOAN)
    assert calls == 1


async def test_the_retry_shares_the_time_limit_with_the_first_attempt() -> None:
    async def vendor(_: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(0.15)
        return httpx2.Response(503)

    # Each attempt is within the limit, but together they are not.
    with pytest.raises(QuoteTimedOut):
        await quoter(vendor, timeout_seconds=0.2).quote(LOAN)


@pytest.mark.parametrize("status", [401, 403])
async def test_a_refused_api_key_is_reported_without_revealing_it(status: int) -> None:
    with pytest.raises(QuoteFailed, match="VENDOR_API_KEY") as failure:
        await quoter(lambda _: httpx2.Response(status)).quote(LOAN)
    assert API_KEY not in str(failure.value)


@pytest.mark.parametrize(
    "body",
    [
        "",
        "<html>Maintenance</html>",
        "{}",
        json.dumps(VENDOR_QUOTE | {"quoteId": ""}),
        json.dumps(VENDOR_QUOTE | {"commissionRate": None}),
        json.dumps(VENDOR_QUOTE | {"totalCommission": -1}),
        json.dumps(VENDOR_QUOTE | {"totalCommission": float("nan")}),
    ],
)
async def test_a_response_that_breaks_the_contract_is_a_failure(body: str) -> None:
    with pytest.raises(QuoteFailed, match="contract"):
        await quoter(lambda _: httpx2.Response(200, text=body)).quote(LOAN)


async def test_a_vendor_that_keeps_sending_slowly_still_times_out() -> None:
    """Each read is quick, so only a limit on the whole exchange stops this."""

    async def drip(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Length: 1000\r\n\r\n")
        try:
            while True:
                writer.write(b" ")
                await writer.drain()
                await asyncio.sleep(0.02)
        except ConnectionError:
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(drip, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with httpx2.AsyncClient(base_url=f"http://127.0.0.1:{port}") as client:
        with pytest.raises(QuoteTimedOut):
            await HttpCommissionQuoter(client, SecretStr(API_KEY), timeout_seconds=0.2).quote(LOAN)
    server.close()
