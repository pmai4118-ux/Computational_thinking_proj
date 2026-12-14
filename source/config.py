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
class EmailVerificationSettings:
    require_email_otp: bool = False
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = None
    smtp_use_tls: bool = True
    smtp_timeout_seconds: float = 15.0
    otp_ttl_minutes: int = 10
    otp_resend_cooldown_seconds: int = 60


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
    email_verification: EmailVerificationSettings = EmailVerificationSettings()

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


def _read_local_dotenv() -> dict[str, str]:
    """Read optional gitignored `.env` at checkout root without overriding process env vars."""
    dotenv_path = Path(__file__).resolve().parents[1] / ".env"
    if not dotenv_path.is_file():
        return {}
    parsed: dict[str, str] = {}
    try:
        raw_lines = dotenv_path.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return {}
    for line in raw_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        if key.startswith("export "):
            key = key[7:].strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        parsed[key] = value
    return parsed


def _parse_bool_flag(raw: str | None, *, variable_name: str) -> bool | None:
    if raw is None or not raw.strip():
        return None
    norm = raw.strip().casefold()
    if norm in {"1", "true", "yes", "on"}:
        return True
    if norm in {"0", "false", "no", "off"}:
        return False
    raise ConfigurationError(f"Set {variable_name} to true or false.")


def _parse_int_range(
    raw: str | None,
    *,
    default: int,
    minimum: int,
    maximum: int,
    variable_name: str,
) -> int:
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        raise ConfigurationError(
            f"Set {variable_name} to an integer between {minimum} and {maximum}."
        ) from None
    if not minimum <= value <= maximum:
        raise ConfigurationError(
            f"Set {variable_name} to an integer between {minimum} and {maximum}."
        )
    return value


def _load_email_verification_settings(env: Mapping[str, str]) -> EmailVerificationSettings:
    explicit_flag = _parse_bool_flag(
        env.get("AUTH_REQUIRE_EMAIL_OTP"),
        variable_name="AUTH_REQUIRE_EMAIL_OTP",
    )
    smtp_host = (env.get("SMTP_HOST") or "smtp.gmail.com").strip() or "smtp.gmail.com"
    smtp_port = _parse_int_range(
        env.get("SMTP_PORT"),
        default=587,
        minimum=1,
        maximum=65535,
        variable_name="SMTP_PORT",
    )
    smtp_username = (env.get("SMTP_USERNAME") or "").strip() or None
    smtp_password_raw = (env.get("SMTP_PASSWORD") or "").strip()
    smtp_password = SecretStr(smtp_password_raw) if smtp_password_raw else None
    smtp_from_email = (env.get("SMTP_FROM_EMAIL") or "").strip() or None
    use_tls_flag = _parse_bool_flag(env.get("SMTP_USE_TLS"), variable_name="SMTP_USE_TLS")
    smtp_use_tls = True if use_tls_flag is None else use_tls_flag
    smtp_timeout = _parse_timeout(
        env.get("SMTP_TIMEOUT_SECONDS"),
        default="10",
        variable_name="SMTP_TIMEOUT_SECONDS",
        max_seconds=60.0,
        allow_blank_default=True,
    )
    otp_ttl_minutes = _parse_int_range(
        env.get("EMAIL_OTP_TTL_MINUTES"),
        default=10,
        minimum=1,
        maximum=60,
        variable_name="EMAIL_OTP_TTL_MINUTES",
    )
    otp_resend_cooldown = _parse_int_range(
        env.get("EMAIL_OTP_RESEND_COOLDOWN_SECONDS"),
        default=60,
        minimum=5,
        maximum=600,
        variable_name="EMAIL_OTP_RESEND_COOLDOWN_SECONDS",
    )

    has_smtp_credentials = bool(smtp_username and smtp_password)
    if explicit_flag is True and not has_smtp_credentials:
        raise ConfigurationError(
            "AUTH_REQUIRE_EMAIL_OTP=true requires both SMTP_USERNAME and SMTP_PASSWORD."
        )
    require_email_otp = has_smtp_credentials if explicit_flag is None else explicit_flag

    return EmailVerificationSettings(
        require_email_otp=require_email_otp,
        smtp_host=smtp_host,
        smtp_port=smtp_port,
        smtp_username=smtp_username,
        smtp_password=smtp_password,
        smtp_from_email=smtp_from_email,
        smtp_use_tls=smtp_use_tls,
        smtp_timeout_seconds=smtp_timeout,
        otp_ttl_minutes=otp_ttl_minutes,
        otp_resend_cooldown_seconds=otp_resend_cooldown,
    )


def load_settings(variables: Mapping[str, str] | None = None) -> Settings:
    """Validate process environment settings without opening files or clients."""
    if variables is None:
        merged_env = _read_local_dotenv()
        merged_env.update(environ)
        env: Mapping[str, str] = merged_env
    else:
        env = variables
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

    email_verification = _load_email_verification_settings(env)

    if provider is ProviderMode.FIXTURE:
        return Settings(
            provider=provider,
            database_path=database_path,
            auth_secret_key=SecretStr(auth_secret_key) if auth_secret_key else None,
            demo_account_email=demo_account_email or None,
            demo_account_password=SecretStr(demo_account_password) if demo_account_password else None,
            email_verification=email_verification,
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
        email_verification=email_verification,
    )
