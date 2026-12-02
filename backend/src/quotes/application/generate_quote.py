"""A staff member generates a commission quote for a loan."""

from quotes.application.ports import CommissionQuoter
from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import InvalidLoan, Loan, check_loan


async def generate_quote(quoter: CommissionQuoter, loan: Loan) -> CommissionQuote | InvalidLoan:
    invalid = check_loan(loan)
    if invalid is not None:
        return invalid
    return await quoter.quote(loan)
