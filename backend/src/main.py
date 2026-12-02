"""Composition root: reads configuration, creates the adapters and wires them to the use case."""

import logging
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated, Self

import httpx2
from fastapi import FastAPI
from pydantic import Field, HttpUrl, PositiveFloat, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from quotes.adapters.http_commission_quoter import HttpCommissionQuoter
from quotes.adapters.request_id import RequestIdFilter, RequestIdMiddleware
from quotes.adapters.routes import add_error_handlers, quote_router


class Settings(BaseSettings):
    """Read from environment variables of the same names, in capitals."""

    # Otherwise an error about any setting prints them all, including the API key.
    model_config = SettingsConfigDict(hide_input_in_errors=True)

    vendor_api_url: HttpUrl
    vendor_api_key: Annotated[SecretStr, Field(min_length=1)]
    vendor_timeout_seconds: PositiveFloat = 5
    allow_http_vendor: bool = False

    @model_validator(mode="after")
    def require_https(self) -> Self:
        """Plain HTTP would send our API key unencrypted."""
        if self.vendor_api_url.scheme != "https" and not self.allow_http_vendor:
            raise ValueError(
                "VENDOR_API_URL must use https. For local use, set ALLOW_HTTP_VENDOR=true"
            )
        return self


def create_app() -> FastAPI:
    _set_up_logging()

    settings = Settings()
    client = httpx2.AsyncClient(base_url=str(settings.vendor_api_url))
    quoter = HttpCommissionQuoter(
        client,
        api_key=settings.vendor_api_key,
        timeout_seconds=settings.vendor_timeout_seconds,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        async with client:
            yield

    app = FastAPI(title="Commission quotes", lifespan=lifespan)
    app.include_router(quote_router(quoter))
    add_error_handlers(app)
    app.add_middleware(RequestIdMiddleware)
    return app


def _set_up_logging() -> None:
    handler = logging.StreamHandler()
    handler.addFilter(RequestIdFilter())
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(request_id)s] %(name)s %(message)s",
        handlers=[handler],
    )
