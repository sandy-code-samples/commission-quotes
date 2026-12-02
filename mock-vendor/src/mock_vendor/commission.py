"""Made-up pricing. The real vendor's formula is unknown; only the contract is agreed."""

from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum


class RiskBand(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"


BASE_RATES: dict[RiskBand, Decimal] = {
    RiskBand.LOW: Decimal("0.010"),
    RiskBand.MEDIUM: Decimal("0.015"),
    RiskBand.HIGH: Decimal("0.020"),
}
LONG_TERM_MONTHS = 60
LONG_TERM_LOADING = Decimal("0.0025")


def commission_rate(risk_band: RiskBand, term_in_months: int) -> Decimal:
    """Returns the rate as a fraction of the loan amount: 0.015 is 1.5%."""
    loading = LONG_TERM_LOADING if term_in_months > LONG_TERM_MONTHS else Decimal(0)
    return BASE_RATES[risk_band] + loading


def total_commission(loan_amount: Decimal, rate: Decimal) -> Decimal:
    """Returns the commission rounded to the nearest cent."""
    return (loan_amount * rate).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
