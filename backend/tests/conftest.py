import logging
from collections.abc import Generator

import pytest

from quotes.adapters.request_id import RequestIdFilter


@pytest.fixture
def anyio_backend() -> str:
    """Runs tests marked anyio on asyncio, which is what the app uses."""
    return "asyncio"


@pytest.fixture
def logs(caplog: pytest.LogCaptureFixture) -> Generator[pytest.LogCaptureFixture]:
    """Captures what is logged, with request IDs added as they are in the app."""
    request_ids = RequestIdFilter()
    caplog.handler.addFilter(request_ids)
    with caplog.at_level(logging.INFO):
        yield caplog
    caplog.handler.removeFilter(request_ids)
