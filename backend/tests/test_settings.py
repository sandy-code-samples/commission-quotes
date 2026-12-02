import pytest
from pydantic import ValidationError

from main import Settings, create_app

API_KEY = "the-secret-key"


@pytest.fixture(autouse=True)
def env(monkeypatch: pytest.MonkeyPatch) -> pytest.MonkeyPatch:
    """Valid production settings, for each test to change."""
    monkeypatch.setenv("VENDOR_API_URL", "https://vendor.example")
    monkeypatch.setenv("VENDOR_API_KEY", API_KEY)
    monkeypatch.delenv("VENDOR_TIMEOUT_SECONDS", raising=False)
    monkeypatch.delenv("ALLOW_HTTP_VENDOR", raising=False)
    return monkeypatch


def test_an_https_vendor_is_accepted() -> None:
    settings = Settings()

    assert str(settings.vendor_api_url) == "https://vendor.example/"
    assert settings.vendor_api_key.get_secret_value() == API_KEY
    assert settings.vendor_timeout_seconds == 5


def test_an_http_vendor_is_refused_by_default(env: pytest.MonkeyPatch) -> None:
    env.setenv("VENDOR_API_URL", "http://vendor.example")

    with pytest.raises(ValidationError, match="must use https"):
        create_app()


def test_an_http_vendor_can_be_allowed_for_local_use(env: pytest.MonkeyPatch) -> None:
    env.setenv("VENDOR_API_URL", "http://localhost:8001")
    env.setenv("ALLOW_HTTP_VENDOR", "true")

    assert Settings().vendor_api_url.scheme == "http"


@pytest.mark.parametrize("name", ["VENDOR_API_URL", "VENDOR_API_KEY"])
def test_the_app_does_not_start_without_its_vendor_settings(
    env: pytest.MonkeyPatch, name: str
) -> None:
    env.delenv(name)

    with pytest.raises(ValidationError, match=name.lower()):
        create_app()


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("VENDOR_API_URL", "https://"),
        ("VENDOR_API_URL", "ftp://vendor.example"),
        ("VENDOR_API_KEY", ""),
        ("VENDOR_TIMEOUT_SECONDS", "0"),
        ("VENDOR_TIMEOUT_SECONDS", "soon"),
    ],
)
def test_invalid_settings_are_refused(env: pytest.MonkeyPatch, name: str, value: str) -> None:
    env.setenv(name, value)

    with pytest.raises(ValidationError, match=name.lower()):
        Settings()


@pytest.mark.parametrize("url", [None, "http://vendor.example"])
def test_errors_about_other_settings_do_not_reveal_the_api_key(
    env: pytest.MonkeyPatch, url: str | None
) -> None:
    if url is None:
        env.delenv("VENDOR_API_URL")
    else:
        env.setenv("VENDOR_API_URL", url)

    with pytest.raises(ValidationError) as error:
        Settings()
    assert API_KEY not in str(error.value)


def test_printing_the_settings_does_not_reveal_the_api_key() -> None:
    assert API_KEY not in repr(Settings())
