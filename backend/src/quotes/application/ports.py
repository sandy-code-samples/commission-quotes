"""What generating a quote needs from the outside world."""

from typing import Protocol

from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import Loan


class QuoteFailed(Exception):
    """No quote could be obtained. The message is for our logs, not for users."""


class QuoteTimedOut(QuoteFailed):
    """No quote arrived in time. One may still have been created."""


class CommissionQuoter(Protocol):
    """Works out the commission on a loan."""

    async def quote(self, loan: Loan) -> CommissionQuote:
        """Raises QuoteFailed, or QuoteTimedOut, when there is no quote to return."""
        ...
