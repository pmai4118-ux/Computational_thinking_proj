"""Read server settings at the composition boundary."""

from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum
from math import isfinite
from os import environ
from pathlib import Path
import re

from pydantic import SecretStr

DEFAULT_ANTIGRAVITY_MODEL = "gemini-4-hydrogen-medium"
DEFAULT_ANTIGRAVITY_EXECUTABLE = "agy"
DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS = 120.0
_MODEL_SLUG_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,119}$")


class ConfigurationError(ValueError):
    """A server setting needs to be corrected before startup."""


class ProviderMode(StrEnum):
    FIXTURE = "fixture"
    ANTIGRAVITY = "antigravity"


@dataclass(frozen=True, slots=True)
class GeminiLimits:
    input_bytes: int = 250_000
    response_bytes: int = 1_000_000
    output_tokens: int = 4096
    request_budget: int = 120
    max_retries: int = 1

    def __post_init__(self) -> None:
        for field in fields(self):
            value = getattr(self, field.name)
            minimum = 0 if field.name in {"max_retries", "request_budget"} else 1
            maximum = 1 if field.name == "max_retries" else 2**31 - 1
            if type(value) is not int or not minimum <= value <= maximum:
                raise ConfigurationError(f"Invalid GEMINI_{field.name.upper()} limit.")

    @classmethod
    def from_env(cls, env: Mapping[str, str]) -> "GeminiLimits":
        values = {}
        for field in fields(cls):
            key = f"GEMINI_{field.name.upper()}"
            if key in env:
                try:
                    values[field.name] = int(env[key])
                except ValueError:
                    raise ConfigurationError(f"Set {key} to an integer.") from None
        return cls(**values)


@dataclass(frozen=True, slots=True)
class Settings:
    provider: ProviderMode
    database_path: Path
    gemini_timeout_seconds: float = 30.0
    antigravity_model: str | None = None
    antigravity_timeout_seconds: float = DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS
    antigravity_executable: str = DEFAULT_ANTIGRAVITY_EXECUTABLE
    auth_secret_key: SecretStr | None = None
    gemini_limits: GeminiLimits = GeminiLimits()
    demo_account_email: str | None = None
    demo_account_password: SecretStr | None = None

    @property
    def demo_label(self) -> str | None:
        return "Dữ liệu minh họa" if self.provider is ProviderMode.FIXTURE else None


def _database_file(value: str) -> Path:
    invalid_path = "Set DATABASE_PATH to a SQLite file path, such as .local/interview.sqlite3."
    path = Path(value)
    # Path drops trailing separators and "." components that denote a directory.
    last_component = value.replace("\\", "/").rsplit("/", 1)[-1]
    if last_component in {"", ".", ".."} or "\0" in value or not path.name or path.is_reserved():
        raise ConfigurationError(invalid_path)

    try:
        target = path.resolve()
        is_directory = target.is_dir()
    except (OSError, RuntimeError, ValueError):
        raise ConfigurationError(invalid_path) from None
    if is_directory:
        raise ConfigurationError(invalid_path)

    checkout = Path(__file__).resolve().parents[1]
    if target.is_relative_to(checkout):
        parts = target.relative_to(checkout).parts
        in_private_dir = len(parts) > 1 and parts[0] == ".local"
        if not in_private_dir and not target.name.endswith(".sqlite3"):
            raise ConfigurationError(
                "Set DATABASE_PATH inside the checkout to a file under .local/ "
                "or use a filename ending in .sqlite3."
            )
    return path


def _parse_timeout(
    raw_value: str | None,
    *,
    default: str,
    variable_name: str,
    max_seconds: float | None = None,
    allow_blank_default: bool = False,
) -> float:
    stripped = default if raw_value is None else raw_value.strip()
    text = (stripped or default) if allow_blank_default else stripped
    if text.lower() in {"true", "false"}:
        raise ConfigurationError(f"Set {variable_name} to a finite number of seconds.")
    try:
        value = float(text)
    except ValueError:
        raise ConfigurationError(
            f"Set {variable_name} to a finite number greater than zero."
        ) from None
    if not isfinite(value) or value <= 0 or (max_seconds is not None and value > max_seconds):
        bounds = f"between 1 and {int(max_seconds)}" if max_seconds is not None else "greater than zero"
        raise ConfigurationError(f"Set {variable_name} to a finite number {bounds}.")
    return value


def load_settings(variables: Mapping[str, str] | None = None) -> Settings:
    """Validate process environment settings without opening files or clients."""
    env = environ if variables is None else variables
    try:
        provider = ProviderMode(env.get("EVALUATION_PROVIDER", "antigravity").strip())
    except ValueError:
        raise ConfigurationError(
            "Set EVALUATION_PROVIDER to antigravity or fixture."
        ) from None

    database_path = _database_file(env.get("DATABASE_PATH", ".local/interview.sqlite3").strip())
    auth_secret_key = env.get("AUTH_SECRET_KEY", "").strip()
    if auth_secret_key and len(auth_secret_key.encode("utf-8")) < 32:
        raise ConfigurationError("AUTH_SECRET_KEY must contain at least 32 bytes.")

    demo_account_email = env.get("DEMO_ACCOUNT_EMAIL", "").strip()
    demo_account_password = env.get("DEMO_ACCOUNT_PASSWORD", "")
    if bool(demo_account_email) != bool(demo_account_password):
        raise ConfigurationError(
            "Set both DEMO_ACCOUNT_EMAIL and DEMO_ACCOUNT_PASSWORD, or leave both unset."
        )
    if demo_account_email and provider is not ProviderMode.FIXTURE:
        raise ConfigurationError("The shared demo account is available only in fixture mode.")

    if provider is ProviderMode.FIXTURE:
        return Settings(
            provider=provider,
            database_path=database_path,
            auth_secret_key=SecretStr(auth_secret_key) if auth_secret_key else None,
            demo_account_email=demo_account_email or None,
            demo_account_password=SecretStr(demo_account_password) if demo_account_password else None,
        )

    ag_model = env.get("ANTIGRAVITY_MODEL", "").strip() or DEFAULT_ANTIGRAVITY_MODEL
    if not _MODEL_SLUG_PATTERN.fullmatch(ag_model):
        raise ConfigurationError(
            "Set ANTIGRAVITY_MODEL to a valid model slug from 'agy models' "
            "(e.g. gemini-4-hydrogen-medium) without the 'models/' prefix."
        )
    ag_timeout = _parse_timeout(
        env.get("ANTIGRAVITY_TIMEOUT_SECONDS"),
        default=str(int(DEFAULT_ANTIGRAVITY_TIMEOUT_SECONDS)),
        variable_name="ANTIGRAVITY_TIMEOUT_SECONDS",
        max_seconds=300.0,
        allow_blank_default=True,
    )
    if ag_timeout < 1.0:
        raise ConfigurationError(
            "Set ANTIGRAVITY_TIMEOUT_SECONDS to a finite number between 1 and 300."
        )
    ag_executable = (
        env.get("ANTIGRAVITY_EXECUTABLE", "").strip() or DEFAULT_ANTIGRAVITY_EXECUTABLE
    )
    if "\0" in ag_executable:
        raise ConfigurationError("Set ANTIGRAVITY_EXECUTABLE to a valid CLI executable name or path.")
    return Settings(
        provider=provider,
        database_path=database_path,
        gemini_limits=GeminiLimits.from_env(env),
        antigravity_model=ag_model,
        antigravity_timeout_seconds=ag_timeout,
        antigravity_executable=ag_executable,
        auth_secret_key=SecretStr(auth_secret_key) if auth_secret_key else None,
    )
