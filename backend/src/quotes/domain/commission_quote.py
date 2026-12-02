"""The commission quoted for a loan."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class CommissionQuote:
    id: str
    # A fraction of the loan amount: 0.015 is 1.5%.
    commission_rate: Decimal
    total_commission: Decimal
