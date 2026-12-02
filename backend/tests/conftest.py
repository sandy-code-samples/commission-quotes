import pytest


@pytest.fixture
def anyio_backend() -> str:
    """Runs tests marked anyio on asyncio, which is what the app uses."""
    return "asyncio"
