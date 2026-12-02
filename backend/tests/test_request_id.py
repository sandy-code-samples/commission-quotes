import asyncio

import httpx2
import pytest
from fastapi import FastAPI

from quotes.adapters.request_id import RequestIdMiddleware, current_request_id

pytestmark = pytest.mark.anyio


async def test_requests_handled_at_the_same_time_keep_their_own_ids() -> None:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)
    everyone_is_here = asyncio.Barrier(3)

    @app.get("/")
    async def ids() -> tuple[str, str]:
        before = current_request_id()
        await everyone_is_here.wait()
        return before, current_request_id()

    transport = httpx2.ASGITransport(app=app)
    async with httpx2.AsyncClient(transport=transport, base_url="http://test") as client:
        responses = await asyncio.gather(*(client.get("/") for _ in range(3)))

    pairs = [response.json() for response in responses]
    assert all(before == after for before, after in pairs)
    assert len({before for before, _ in pairs}) == 3


async def test_there_is_no_id_outside_a_request() -> None:
    assert current_request_id() == "-"
