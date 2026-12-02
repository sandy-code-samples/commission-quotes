"""Composition root: reads configuration, creates the adapters and wires them to the use case."""

import logging
import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import httpx2
from fastapi import FastAPI

from quotes.adapters.http_commission_quoter import HttpCommissionQuoter
from quotes.adapters.routes import add_error_handlers, quote_router


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")

    client = httpx2.AsyncClient(base_url=_required("VENDOR_API_URL"))
    quoter = HttpCommissionQuoter(
        client,
        api_key=_required("VENDOR_API_KEY"),
        timeout_seconds=float(os.environ.get("VENDOR_TIMEOUT_SECONDS", "5")),
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        async with client:
            yield

    app = FastAPI(title="Commission quotes", lifespan=lifespan)
    app.include_router(quote_router(quoter))
    add_error_handlers(app)
    return app


def _required(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"{name} must be set")
    return value
