"""Example values and a fake quoter shared by the tests."""

from decimal import Decimal

from quotes.application.ports import CommissionQuoter
from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import Loan, RiskBand

LOAN = Loan(amount=Decimal("250000"), term_in_months=48, risk_band=RiskBand.MEDIUM)
QUOTE = CommissionQuote(
    id="quote-1", commission_rate=Decimal("0.015"), total_commission=Decimal("3750.00")
)


class FakeCommissionQuoter(CommissionQuoter):
    """Gives the same result every time and remembers the loans it was asked about."""

    def __init__(self, result: CommissionQuote | Exception = QUOTE) -> None:
        self.result = result
        self.loans: list[Loan] = []

    async def quote(self, loan: Loan) -> CommissionQuote:
        self.loans.append(loan)
        if isinstance(self.result, Exception):
            raise self.result
        return self.result
