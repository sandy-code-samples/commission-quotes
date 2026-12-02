from decimal import Decimal

import pytest

from mock_vendor.commission import RiskBand, commission_rate, total_commission


@pytest.mark.parametrize(
    ("risk_band", "term_in_months", "expected"),
    [
        (RiskBand.LOW, 60, "0.010"),
        (RiskBand.MEDIUM, 60, "0.015"),
        (RiskBand.HIGH, 60, "0.020"),
        (RiskBand.LOW, 61, "0.0125"),
    ],
)
def test_rate_depends_on_risk_band_and_term(
    risk_band: RiskBand, term_in_months: int, expected: str
) -> None:
    assert commission_rate(risk_band, term_in_months) == Decimal(expected)


def test_total_is_rounded_half_up_to_the_cent() -> None:
    assert total_commission(Decimal("100.50"), Decimal("0.010")) == Decimal("1.01")
