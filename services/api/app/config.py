"""Validated application settings (B03).

Configuration comes from the process environment, which Compose fills from the
git-ignored `.env`. Two rules hold everywhere in this module:

* a message names the offending **key**, never its value;
* a secret is held in `SecretStr`, so it cannot leak through `repr`, a log line
  or a traceback frame.

`pydantic.BaseModel` is used directly rather than `pydantic-settings`: the
mapping is small and explicit, and it keeps the dependency set to what
`docs/ARCHITECTURE_REVIEW.md` §4.2 already pins.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator, model_validator
from sqlalchemy import URL

from app import __version__

SERVICE_NAME = "parcelproof-api"

#: Settings that must be supplied; there is no safe default for any of them.
REQUIRED_KEYS: tuple[str, ...] = (
    "API_SESSION_SECRET",
    "API_CSRF_SECRET",
    "PARCELPROOF_APP_PASSWORD",
)

#: Minimum length for the two 256-bit-class secrets.
MINIMUM_SECRET_LENGTH = 32

#: Environment key for every field, so error messages can use the key a caller
#: actually set rather than the internal attribute name.
FIELD_KEYS: dict[str, str] = {
    "environment": "PARCELPROOF_ENV",
    "api_port": "API_PORT",
    "db_host": "POSTGRES_HOST",
    "db_port": "POSTGRES_PORT",
    "db_name": "PARCELPROOF_DB_NAME",
    "db_user": "PARCELPROOF_APP_USER",
    "db_password": "PARCELPROOF_APP_PASSWORD",
    "session_secret": "API_SESSION_SECRET",
    "csrf_secret": "API_CSRF_SECRET",
    "expected_schema_revision": "PARCELPROOF_EXPECTED_SCHEMA_REVISION",
    "log_level": "PARCELPROOF_LOG_LEVEL",
    "max_request_bytes": "PARCELPROOF_MAX_REQUEST_BYTES",
    "db_connect_timeout_seconds": "PARCELPROOF_DB_CONNECT_TIMEOUT_SECONDS",
    "session_idle_minutes": "PARCELPROOF_SESSION_IDLE_MINUTES",
    "session_absolute_hours": "PARCELPROOF_SESSION_ABSOLUTE_HOURS",
    "allowed_origins": "API_ALLOWED_ORIGINS",
    "login_max_failures": "PARCELPROOF_LOGIN_MAX_FAILURES",
    "login_window_seconds": "PARCELPROOF_LOGIN_WINDOW_SECONDS",
    "login_lockout_seconds": "PARCELPROOF_LOGIN_LOCKOUT_SECONDS",
}


class ConfigError(RuntimeError):
    """The environment cannot produce valid settings.

    The message names keys and rules only. Values never appear in it.
    """


class Settings(BaseModel):
    """Immutable, validated runtime configuration."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    service_name: str = SERVICE_NAME
    version: str = __version__
    environment: Literal["sandbox", "test"] = "sandbox"
    api_port: int = Field(default=8000, ge=1, le=65535)
    db_host: str = Field(default="db", min_length=1)
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = Field(default="parcelproof", min_length=1)
    db_user: str = Field(default="parcelproof_app", min_length=1)
    db_password: SecretStr
    session_secret: SecretStr
    csrf_secret: SecretStr
    #: Empty until B04 ships migrations; readiness then enforces equality.
    expected_schema_revision: str | None = None
    log_level: Literal["critical", "error", "warning", "info", "debug"] = "info"
    max_request_bytes: int = Field(default=1_048_576, ge=1024)
    db_connect_timeout_seconds: int = Field(default=3, ge=1, le=60)

    #: Session lifetime (TDD section 9): 30 minutes idle, 8 hours absolute.
    session_idle_minutes: int = Field(default=30, ge=1, le=1440)
    session_absolute_hours: int = Field(default=8, ge=1, le=168)
    #: Browser origins allowed to send a mutation. B06 serves the desk on 8443.
    allowed_origins: tuple[str, ...] = ("https://localhost:8443",)
    #: Login throttling: failures inside the window trigger a temporary lockout.
    login_max_failures: int = Field(default=5, ge=1, le=100)
    login_window_seconds: int = Field(default=300, ge=1, le=3600)
    login_lockout_seconds: int = Field(default=60, ge=1, le=3600)

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        """Accept a comma-separated list, which is what an env var can hold."""
        if isinstance(value, str):
            return tuple(item.strip().rstrip("/") for item in value.split(",") if item.strip())
        return value

    @model_validator(mode="after")
    def _absolute_covers_idle(self) -> Settings:
        """An absolute expiry shorter than the idle window would never be reached."""
        if self.session_absolute_hours * 60 <= self.session_idle_minutes:
            raise ValueError("session_absolute_hours must exceed session_idle_minutes")
        return self

    # ---------------------------------------------------------------- builders

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> Settings:
        """Build settings from a mapping, raising `ConfigError` on any problem."""
        source: Mapping[str, str] = environ if environ is not None else os.environ

        missing = [key for key in REQUIRED_KEYS if not str(source.get(key, "")).strip()]
        if missing:
            raise ConfigError(f"Missing required setting(s): {', '.join(sorted(missing))}")

        for key in ("API_SESSION_SECRET", "API_CSRF_SECRET"):
            if len(str(source.get(key, "")).strip()) < MINIMUM_SECRET_LENGTH:
                raise ConfigError(f"{key} must be at least {MINIMUM_SECRET_LENGTH} characters")

        raw: dict[str, object] = {
            "db_password": source["PARCELPROOF_APP_PASSWORD"],
            "session_secret": source["API_SESSION_SECRET"],
            "csrf_secret": source["API_CSRF_SECRET"],
            "expected_schema_revision": str(source.get("PARCELPROOF_EXPECTED_SCHEMA_REVISION", "")).strip() or None,
        }
        derived = {"db_password", "session_secret", "csrf_secret", "expected_schema_revision"}
        for attribute, key in FIELD_KEYS.items():
            if attribute in derived:
                continue
            value = source.get(key)
            if value is not None and str(value).strip() != "":
                raw[attribute] = str(value).strip()

        try:
            return cls(**raw)  # type: ignore[arg-type]
        except ValidationError as error:
            raise ConfigError(_describe_validation_error(error)) from None

    @classmethod
    def for_contract_export(cls) -> Settings:
        """Placeholder settings used only to build the OpenAPI document.

        The values are fixed and are never used to open a connection, so the
        exported contract does not depend on the environment it was built in.
        """
        return cls(
            environment="test",
            db_password=SecretStr("contract-export-placeholder"),
            session_secret=SecretStr("c" * MINIMUM_SECRET_LENGTH),
            csrf_secret=SecretStr("c" * MINIMUM_SECRET_LENGTH),
            log_level="critical",
        )

    # ----------------------------------------------------------------- helpers

    def database_url(self) -> URL:
        """The SQLAlchemy URL, with the password included (never log this)."""
        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )

    def safe_database_url(self) -> str:
        """The same URL with the password replaced by `***`, safe to log."""
        return self.database_url().render_as_string(hide_password=True)


def _describe_validation_error(error: ValidationError) -> str:
    """Render a validation failure using key names and rule types only."""
    problems: list[str] = []
    for item in error.errors():
        location = item.get("loc") or ()
        field = str(location[0]) if location else "settings"
        key = FIELD_KEYS.get(field, field)
        problems.append(f"{key} ({item.get('type', 'invalid')})")
    return f"Invalid setting(s): {', '.join(problems)}"
