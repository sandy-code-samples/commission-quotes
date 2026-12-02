from dataclasses import replace
from decimal import Decimal

import pytest

from examples import LOAN
from quotes.domain.loan import InvalidLoan, LoanProblem, check_loan


def test_the_smallest_amount_and_term_are_valid() -> None:
    assert check_loan(replace(LOAN, amount=Decimal("0.01"), term_in_months=1)) is None


@pytest.mark.parametrize("amount", ["0", "-0.01", "-250000"])
def test_an_amount_that_is_not_positive_is_invalid(amount: str) -> None:
    result = check_loan(replace(LOAN, amount=Decimal(amount)))

    assert result == InvalidLoan((LoanProblem.AMOUNT_NOT_POSITIVE,))


@pytest.mark.parametrize("term", [0, -12])
def test_a_term_that_is_not_positive_is_invalid(term: int) -> None:
    result = check_loan(replace(LOAN, term_in_months=term))

    assert result == InvalidLoan((LoanProblem.TERM_NOT_POSITIVE,))


def test_every_problem_is_reported_not_just_the_first() -> None:
    result = check_loan(replace(LOAN, amount=Decimal(0), term_in_months=0))

    assert result == InvalidLoan((LoanProblem.AMOUNT_NOT_POSITIVE, LoanProblem.TERM_NOT_POSITIVE))
