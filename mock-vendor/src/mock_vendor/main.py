"""A mock of the vendor's Commission Quote API, including its failures."""

import asyncio
import os
import random
import secrets
from dataclasses import dataclass
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field

from mock_vendor.commission import RiskBand, commission_rate, total_commission


@dataclass(frozen=True)
class Settings:
    api_key: str
    error_rate: float = 0.2
    slow_rate: float = 0.1
    slow_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not self.api_key:
            raise ValueError("API_KEY must be set")
        if self.error_rate < 0 or self.slow_rate < 0 or self.error_rate + self.slow_rate > 1:
            raise ValueError("ERROR_RATE and SLOW_RATE must not be negative or add up to over 1")


# Field names are the vendor's contract, so they are camelCase here.
class QuoteRequest(BaseModel):
    loanAmount: Annotated[Decimal, Field(gt=0, max_digits=15, decimal_places=2)]
    loanTermInMonths: Annotated[int, Field(gt=0, strict=True)]
    riskBand: RiskBand


class QuoteResponse(BaseModel):
    quoteId: str
    commissionRate: float
    totalCommission: float


def create_app(settings: Settings | None = None) -> FastAPI:
    """Builds the app. Settings come from the environment unless a test passes them in."""
    config = settings or _settings_from_environment()
    api_key_header = APIKeyHeader(name="api-key", auto_error=False)

    def require_api_key(api_key: Annotated[str | None, Depends(api_key_header)]) -> None:
        # Constant-time comparison, so response times do not reveal how much of a key is right.
        if api_key is None or not secrets.compare_digest(api_key.encode(), config.api_key.encode()):
            raise HTTPException(status_code=401, detail="Missing or invalid API key")

    app = FastAPI(title="Mock Commission Quote API")
    app.add_exception_handler(RequestValidationError, _reject_invalid_request)

    @app.post("/commission-quotes", dependencies=[Depends(require_api_key)])
    async def create_quote(request: QuoteRequest) -> QuoteResponse:
        await _simulate_network_conditions(config)

        rate = commission_rate(request.riskBand, request.loanTermInMonths)
        return QuoteResponse(
            quoteId=str(uuid4()),
            commissionRate=float(rate),
            totalCommission=float(total_commission(request.loanAmount, rate)),
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


async def _reject_invalid_request(_: Request, exc: Exception) -> JSONResponse:
    """Says what is wrong without repeating the input.

    FastAPI's own handler repeats it, which fails with a 500 for NaN and Infinity because they
    are not valid JSON.
    """
    assert isinstance(exc, RequestValidationError)
    errors = [{"loc": error["loc"], "msg": error["msg"]} for error in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


async def _simulate_network_conditions(config: Settings) -> None:
    """Randomly fails the request, delays it, or lets it through."""
    roll = random.random()
    if roll < config.error_rate:
        raise HTTPException(status_code=503, detail="Service temporarily unavailable")
    if roll < config.error_rate + config.slow_rate:
        await asyncio.sleep(config.slow_seconds)


def _settings_from_environment() -> Settings:
    return Settings(
        api_key=os.environ.get("API_KEY", ""),
        error_rate=float(os.environ.get("ERROR_RATE", "0.2")),
        slow_rate=float(os.environ.get("SLOW_RATE", "0.1")),
        slow_seconds=float(os.environ.get("SLOW_SECONDS", "10")),
    )
