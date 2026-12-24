"""Settings validation: required values, bounds, DSN construction, no leaks."""

from __future__ import annotations

import pytest
from sqlalchemy.engine import make_url

from app.config import ConfigError, Settings
from tests.support import make_settings


def test_defaults_are_applied() -> None:
    settings = make_settings()

    assert settings.service_name == "parcelproof-api"
    assert settings.version == "0.1.0"
    assert settings.environment == "test"
    assert settings.api_port == 8000
    assert settings.db_host == "127.0.0.1"
    assert settings.db_port == 59999
    assert settings.db_name == "parcelproof"
    assert settings.db_user == "parcelproof_app"
    assert settings.max_request_bytes == 1_048_576
    assert settings.db_connect_timeout_seconds == 3
    assert settings.log_level == "critical"


@pytest.mark.parametrize("missing", ["API_SESSION_SECRET", "API_CSRF_SECRET", "PARCELPROOF_APP_PASSWORD"])
def test_a_missing_required_setting_is_named_and_its_value_never_printed(missing: str) -> None:
    env = {
        "API_SESSION_SECRET": "s" * 48,
        "API_CSRF_SECRET": "c" * 48,
        "PARCELPROOF_APP_PASSWORD": "p" * 32,
    }
    del env[missing]

    with pytest.raises(ConfigError) as caught:
        Settings.from_env(env)

    message = str(caught.value)
    assert missing in message
    for value in ("s" * 48, "c" * 48, "p" * 32):
        assert value not in message


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("API_SESSION_SECRET", "too-short"),
        ("API_CSRF_SECRET", "short"),
        ("PARCELPROOF_APP_PASSWORD", ""),
        ("API_PORT", "0"),
        ("API_PORT", "70000"),
        ("API_PORT", "not-a-port"),
        ("POSTGRES_PORT", "-1"),
        ("PARCELPROOF_ENV", "production"),
        ("PARCELPROOF_LOG_LEVEL", "verbose"),
        ("PARCELPROOF_MAX_REQUEST_BYTES", "0"),
    ],
)
def test_invalid_settings_are_rejected_without_echoing_the_value(key: str, value: str) -> None:
    with pytest.raises(ConfigError) as caught:
        make_settings(**{key: value})

    message = str(caught.value)
    assert key in message
    if value and value not in {"0", "-1", "70000"}:
        assert value not in message


def test_empty_expected_revision_is_treated_as_unset() -> None:
    assert make_settings(PARCELPROOF_EXPECTED_SCHEMA_REVISION="").expected_schema_revision is None
    assert make_settings(PARCELPROOF_EXPECTED_SCHEMA_REVISION="0001_initial").expected_schema_revision == (
        "0001_initial"
    )


def test_database_url_escapes_special_characters_and_round_trips() -> None:
    secret = "p@ss:word/x%ing"
    settings = make_settings(PARCELPROOF_APP_PASSWORD=secret)

    rendered = settings.database_url().render_as_string(hide_password=False)

    assert "@" in rendered
    assert make_url(rendered).password == secret
    assert make_url(rendered).username == "parcelproof_app"
    assert make_url(rendered).database == "parcelproof"


def test_safe_database_url_hides_the_password() -> None:
    settings = make_settings(PARCELPROOF_APP_PASSWORD="do-not-print-me")

    safe = settings.safe_database_url()

    assert "do-not-print-me" not in safe
    assert "parcelproof_app" in safe
    assert safe.startswith("postgresql+psycopg://")


def test_secrets_are_not_exposed_by_repr() -> None:
    settings = make_settings(PARCELPROOF_APP_PASSWORD="repr-secret-value")

    assert "repr-secret-value" not in repr(settings)
    assert "repr-secret-value" not in str(settings)
    assert settings.db_password.get_secret_value() == "repr-secret-value"


def test_unrelated_environment_variables_are_ignored() -> None:
    settings = make_settings()
    polluted = Settings.from_env(
        {
            **dict(_base_env().items()),
            "PATH": "/usr/bin",
            "SOMETHING_ELSE": "value",
        }
    )

    assert polluted.model_dump() == settings.model_dump()


def _base_env() -> dict[str, str]:
    return {
        "PARCELPROOF_ENV": "test",
        "API_PORT": "8000",
        "POSTGRES_HOST": "127.0.0.1",
        "POSTGRES_PORT": "59999",
        "PARCELPROOF_DB_NAME": "parcelproof",
        "PARCELPROOF_APP_USER": "parcelproof_app",
        "PARCELPROOF_APP_PASSWORD": "unit-test-db-password",
        "API_SESSION_SECRET": "s" * 48,
        "API_CSRF_SECRET": "c" * 48,
        "PARCELPROOF_LOG_LEVEL": "critical",
    }
