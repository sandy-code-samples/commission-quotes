"""Gets quotes from the vendor's Commission Quote API."""

import asyncio
import logging
import random
from decimal import Decimal
from typing import Annotated

import httpx2
from pydantic import BaseModel, Field, SecretStr, ValidationError

from quotes.application.ports import CommissionQuoter, QuoteFailed, QuoteTimedOut
from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import Loan

# Random, so requests that fail together do not all retry at the same moment.
MIN_RETRY_DELAY_SECONDS = 0.1
MAX_RETRY_DELAY_SECONDS = 0.5

logger = logging.getLogger(__name__)


class VendorQuote(BaseModel):
    """The vendor's response. Field names are its contract."""

    quoteId: Annotated[str, Field(min_length=1)]
    commissionRate: Annotated[Decimal, Field(ge=0)]
    totalCommission: Annotated[Decimal, Field(ge=0)]


class HttpCommissionQuoter(CommissionQuoter):
    """Retries once, and only when the vendor is unlikely to have processed the request.

    That is when we could not connect, or it responded with a 503. The contract has no
    idempotency key, so retrying after a timeout or any other failure could create a second
    quote. Whether to try again is then left to the user.
    """

    def __init__(
        self, client: httpx2.AsyncClient, api_key: SecretStr, timeout_seconds: float
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds

    async def quote(self, loan: Loan) -> CommissionQuote:
        response = await self._send(loan)

        if response.status_code in (401, 403):
            raise QuoteFailed(
                f"The vendor refused our API key ({response.status_code}). Check VENDOR_API_KEY."
            )
        if not response.is_success:
            raise QuoteFailed(f"The vendor responded with {response.status_code}")

        try:
            quote = VendorQuote.model_validate_json(response.content)
        except ValidationError as error:
            raise QuoteFailed("The vendor's response does not match the contract") from error
        return CommissionQuote(quote.quoteId, quote.commissionRate, quote.totalCommission)

    async def _send(self, loan: Loan) -> httpx2.Response:
        try:
            # Limits the whole exchange, including the retry. The client's own timeout, turned off
            # below, only limits each read, so a vendor sending a little at a time could hold the
            # request open.
            async with asyncio.timeout(self._timeout_seconds):
                return await self._post_with_retry(loan)
        except TimeoutError as error:
            raise QuoteTimedOut(
                f"The vendor did not respond within {self._timeout_seconds} seconds"
            ) from error
        except httpx2.HTTPError as error:
            raise QuoteFailed("Could not reach the vendor") from error

    async def _post_with_retry(self, loan: Loan) -> httpx2.Response:
        try:
            response = await self._post(loan)
            if response.status_code != 503:
                return response
            reason = "responded with 503"
        except httpx2.ConnectError:
            reason = "could not be reached"

        logger.warning("The vendor %s, retrying once", reason)
        await asyncio.sleep(random.uniform(MIN_RETRY_DELAY_SECONDS, MAX_RETRY_DELAY_SECONDS))
        return await self._post(loan)

    async def _post(self, loan: Loan) -> httpx2.Response:
        return await self._client.post(
            "/commission-quotes",
            headers={"api-key": self._api_key.get_secret_value()},
            timeout=None,
            json={
                # The contract uses JSON numbers. Amounts are limited to 15 digits, which a float
                # holds exactly enough to give the same amount back.
                "loanAmount": float(loan.amount),
                "loanTermInMonths": loan.term_in_months,
                "riskBand": loan.risk_band.value,
            },
        )
