"""Gets quotes from the vendor's Commission Quote API."""

import asyncio
from decimal import Decimal
from typing import Annotated

import httpx2
from pydantic import BaseModel, Field, SecretStr, ValidationError

from quotes.application.ports import CommissionQuoter, QuoteFailed, QuoteTimedOut
from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import Loan


class VendorQuote(BaseModel):
    """The vendor's response. Field names are its contract."""

    quoteId: Annotated[str, Field(min_length=1)]
    commissionRate: Annotated[Decimal, Field(ge=0)]
    totalCommission: Annotated[Decimal, Field(ge=0)]


class HttpCommissionQuoter(CommissionQuoter):
    """Makes one attempt per quote.

    The contract has no idempotency key, so retrying a request that timed out could create a
    second quote. Whether to try again is left to the user.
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
            # Limits the whole exchange. The client's own timeout, turned off below, only limits
            # each read, so a vendor sending a little at a time could hold the request open.
            async with asyncio.timeout(self._timeout_seconds):
                return await self._client.post(
                    "/commission-quotes",
                    headers={"api-key": self._api_key.get_secret_value()},
                    timeout=None,
                    json={
                        # The contract uses JSON numbers. Amounts are limited to 15 digits, which
                        # a float holds exactly enough to give the same amount back.
                        "loanAmount": float(loan.amount),
                        "loanTermInMonths": loan.term_in_months,
                        "riskBand": loan.risk_band.value,
                    },
                )
        except TimeoutError as error:
            raise QuoteTimedOut(
                f"The vendor did not respond within {self._timeout_seconds} seconds"
            ) from error
        except httpx2.HTTPError as error:
            raise QuoteFailed("Could not reach the vendor") from error
