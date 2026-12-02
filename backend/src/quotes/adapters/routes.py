"""HTTP inbound adapter: parses requests, calls the use case, maps each result to a response."""

import logging
from decimal import Decimal
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from quotes.application.generate_quote import generate_quote
from quotes.application.ports import CommissionQuoter, QuoteFailed, QuoteTimedOut
from quotes.domain.commission_quote import CommissionQuote
from quotes.domain.loan import InvalidLoan, Loan, LoanProblem, RiskBand

logger = logging.getLogger(__name__)


class QuoteRequest(BaseModel):
    loanAmount: Annotated[Decimal, Field(max_digits=15, decimal_places=2)]
    loanTermInMonths: Annotated[int, Field(strict=True)]
    riskBand: RiskBand


class QuoteResponse(BaseModel):
    quoteId: str
    commissionRate: float
    totalCommission: float


class FieldProblem(BaseModel):
    field: str
    message: str


FIELD_PROBLEMS: dict[LoanProblem, FieldProblem] = {
    LoanProblem.AMOUNT_NOT_POSITIVE: FieldProblem(
        field="loanAmount", message="Must be more than $0"
    ),
    LoanProblem.TERM_NOT_POSITIVE: FieldProblem(
        field="loanTermInMonths", message="Must be at least 1 month"
    ),
}


class ErrorResponse(BaseModel):
    """The body of every error. Messages are safe to show to users."""

    error: str
    message: str
    fields: list[FieldProblem] = []
    requestId: str | None = None


def quote_router(quoter: CommissionQuoter) -> APIRouter:
    router = APIRouter(prefix="/api")

    @router.post(
        "/quotes",
        response_model=QuoteResponse,
        responses={
            422: {"model": ErrorResponse, "description": "The loan details are not valid"},
            502: {"model": ErrorResponse, "description": "The vendor could not give a quote"},
            504: {"model": ErrorResponse, "description": "The vendor took too long"},
        },
    )
    async def post_quote(body: QuoteRequest) -> QuoteResponse | JSONResponse:
        """Generates a commission quote for a loan."""
        loan = Loan(body.loanAmount, body.loanTermInMonths, body.riskBand)
        match await generate_quote(quoter, loan):
            case CommissionQuote() as quote:
                return QuoteResponse(
                    quoteId=quote.id,
                    commissionRate=float(quote.commission_rate),
                    totalCommission=float(quote.total_commission),
                )
            case InvalidLoan(problems):
                return _invalid_loan([FIELD_PROBLEMS[problem] for problem in problems])

    return router


def add_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _handle_malformed_request)
    app.add_exception_handler(QuoteFailed, _handle_quote_failed)
    app.add_exception_handler(Exception, _handle_unexpected_error)


def _handle_malformed_request(_: Request, exc: Exception) -> JSONResponse:
    # Replaces FastAPI's handler, which repeats the input and so fails on NaN and Infinity.
    assert isinstance(exc, RequestValidationError)
    return _invalid_loan(
        [
            FieldProblem(field=str(error["loc"][-1]), message=error["msg"])
            for error in exc.errors()
            if error["loc"][-1] in QuoteRequest.model_fields
        ]
    )


def _handle_quote_failed(_: Request, exc: Exception) -> JSONResponse:
    request_id = _log_failure("Quote failed", exc)
    if isinstance(exc, QuoteTimedOut):
        return _error(
            504,
            ErrorResponse(
                error="QuoteTimedOut",
                message="The quote service took too long to respond. Please try again.",
                requestId=request_id,
            ),
        )
    return _error(
        502,
        ErrorResponse(
            error="QuoteFailed",
            message="The quote service is not available right now. Please try again shortly.",
            requestId=request_id,
        ),
    )


def _handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    return _error(
        500,
        ErrorResponse(
            error="InternalError",
            message="Something went wrong. Please try again.",
            requestId=_log_failure("Unhandled error", exc),
        ),
    )


def _invalid_loan(fields: list[FieldProblem]) -> JSONResponse:
    return _error(
        422,
        ErrorResponse(
            error="InvalidLoan", message="Check the loan details and try again.", fields=fields
        ),
    )


def _log_failure(what: str, exc: Exception) -> str:
    """Logs the failure and returns the ID that finds it in the logs."""
    request_id = uuid4().hex
    logger.error("%s, request %s: %s", what, request_id, exc, exc_info=exc)
    return request_id


def _error(status_code: int, body: ErrorResponse) -> JSONResponse:
    return JSONResponse(status_code=status_code, content=body.model_dump())
