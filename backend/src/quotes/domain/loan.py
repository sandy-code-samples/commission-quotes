"""Loan details and what makes them valid."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum


class RiskBand(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


@dataclass(frozen=True)
class Loan:
    amount: Decimal
    term_in_months: int
    risk_band: RiskBand


class LoanProblem(StrEnum):
    AMOUNT_NOT_POSITIVE = "AmountNotPositive"
    TERM_NOT_POSITIVE = "TermNotPositive"


@dataclass(frozen=True)
class InvalidLoan:
    problems: tuple[LoanProblem, ...]


def check_loan(loan: Loan) -> InvalidLoan | None:
    """Returns everything wrong with the loan, or None when it can be quoted."""
    checks = (
        (LoanProblem.AMOUNT_NOT_POSITIVE, loan.amount <= 0),
        (LoanProblem.TERM_NOT_POSITIVE, loan.term_in_months <= 0),
    )
    problems = tuple(problem for problem, applies in checks if applies)
    return InvalidLoan(problems) if problems else None
