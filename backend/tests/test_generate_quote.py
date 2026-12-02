from dataclasses import replace

import pytest

from examples import LOAN, QUOTE, FakeCommissionQuoter
from quotes.application.generate_quote import generate_quote
from quotes.domain.loan import InvalidLoan

pytestmark = pytest.mark.anyio


async def test_a_valid_loan_is_quoted() -> None:
    quoter = FakeCommissionQuoter()

    result = await generate_quote(quoter, LOAN)

    assert result == QUOTE
    assert quoter.loans == [LOAN]


async def test_an_invalid_loan_is_never_sent_to_the_quoter() -> None:
    quoter = FakeCommissionQuoter()

    result = await generate_quote(quoter, replace(LOAN, term_in_months=0))

    assert isinstance(result, InvalidLoan)
    assert quoter.loans == []
