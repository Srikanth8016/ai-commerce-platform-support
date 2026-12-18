"""Application configuration loaded from environment variables via Pydantic Settings."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlparse

from pydantic import BaseModel, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
DEFAULT_ENV_FILE = ROOT_DIR / ".env"

_PLACEHOLDER_PREFIXES = ("replace-with-", "changeme", "your-")


class DatabaseConfig(BaseModel):
    """Typed database connection and pool configuration."""

    url: SecretStr
    pool_size: int
    max_overflow: int
    pool_timeout: int
    pool_recycle: int
    echo: bool


class RedisConfig(BaseModel):
    """Typed Redis connection configuration."""

    url: SecretStr
    socket_timeout: float
    socket_connect_timeout: float
    health_check_interval: int


class CeleryConfig(BaseModel):
    """Typed Celery broker, backend, and execution configuration."""

    broker_url: SecretStr
    result_backend: SecretStr
    task_soft_time_limit: int
    task_time_limit: int
    task_always_eager: bool


class GroqConfig(BaseModel):
    """Typed Groq LLM provider configuration (backend-only)."""

    api_key: SecretStr | None
    default_model: str
    fast_model: str
    timeout_seconds: int
    max_retries: int
    max_tokens: int
    temperature: float


class AuthConfig(BaseModel):
    """Typed JWT and authentication security configuration."""

    secret_key: SecretStr | None
    algorithm: str
    issuer: str
    audience: str
    access_token_expire_minutes: int
    refresh_token_expire_days: int
    login_rate_limit_attempts: int
    login_rate_limit_window_seconds: int


class PaymentConfig(BaseModel):
    """Typed payment gateway and webhook security configuration."""

    provider: str
    environment: Literal["sandbox", "live"]
    api_key: SecretStr | None
    webhook_secret: SecretStr | None
    base_url: str
    timeout_seconds: float


class ShippingConfig(BaseModel):
    """Typed shipping carrier and webhook security configuration."""

    provider: str
    environment: Literal["sandbox", "live"]
    api_key: SecretStr | None
    webhook_secret: SecretStr | None
    base_url: str
    timeout_seconds: float


class Settings(BaseSettings):
    """Validated runtime settings for the backend and worker processes."""

    model_config = SettingsConfigDict(
        env_file=DEFAULT_ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Application
    APP_NAME: str = "AI Commerce & Customer Support Platform"
    APP_ENV: Literal["development", "testing", "staging", "production"] = "development"
    APP_DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = Field(default=8000, ge=1, le=65535)
    CORS_ORIGINS: Annotated[list[str], NoDecode] = Field(default_factory=list)

    # Security & Authentication
    SECRET_KEY: SecretStr | None = None
    JWT_ALGORITHM: str = "HS256"
    JWT_ISSUER: str = "ai-commerce-platform"
    JWT_AUDIENCE: str = "ai-commerce-platform-api"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1)
    AUTH_LOGIN_RATE_LIMIT_ATTEMPTS: int = Field(default=10, ge=1)
    AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = Field(default=60, ge=1)

    # Database (PostgreSQL 16 + asyncpg)
    DATABASE_URL: SecretStr
    DB_POOL_SIZE: int = Field(default=10, ge=1, le=100)
    DB_MAX_OVERFLOW: int = Field(default=20, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=300)
    DB_POOL_RECYCLE: int = Field(default=1800, ge=60)
    DB_ECHO: bool = False

    # Redis
    REDIS_URL: SecretStr
    REDIS_SOCKET_TIMEOUT: float = Field(default=5.0, gt=0)
    REDIS_SOCKET_CONNECT_TIMEOUT: float = Field(default=5.0, gt=0)
    REDIS_HEALTH_CHECK_INTERVAL: int = Field(default=30, ge=0)

    # Celery
    CELERY_BROKER_URL: SecretStr
    CELERY_RESULT_BACKEND: SecretStr
    CELERY_TASK_SOFT_TIME_LIMIT: int = Field(default=240, ge=1)
    CELERY_TASK_TIME_LIMIT: int = Field(default=300, ge=1)
    CELERY_TASK_ALWAYS_EAGER: bool = False

    # Groq (Backend-only LLM provider; Phase 3+)
    GROQ_API_KEY: SecretStr | None = None
    GROQ_DEFAULT_MODEL: str = "llama-3.3-70b-versatile"
    GROQ_FAST_MODEL: str = "llama-3.1-8b-instant"
    GROQ_TIMEOUT_SECONDS: int = Field(default=30, ge=1, le=300)
    GROQ_MAX_RETRIES: int = Field(default=2, ge=0, le=5)
    GROQ_MAX_TOKENS: int = Field(default=512, ge=1, le=8192)
    GROQ_TEMPERATURE: float = Field(default=0.2, ge=0.0, le=2.0)

    # Payments (Sandbox-first provider abstraction; Phase 3.5+)
    PAYMENT_PROVIDER: str = "sandbox"
    PAYMENT_ENVIRONMENT: Literal["sandbox", "live"] = "sandbox"
    PAYMENT_API_KEY: SecretStr | None = None
    PAYMENT_WEBHOOK_SECRET: SecretStr | None = None
    PAYMENT_BASE_URL: str = "https://sandbox.payments.local"
    PAYMENT_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0, le=120)

    # Shipping (Sandbox-first carrier abstraction; Phase 3.6+)
    SHIPPING_PROVIDER: str = "sandbox"
    SHIPPING_ENVIRONMENT: Literal["sandbox", "live"] = "sandbox"
    SHIPPING_API_KEY: SecretStr | None = None
    SHIPPING_WEBHOOK_SECRET: SecretStr | None = None
    SHIPPING_BASE_URL: str = "https://sandbox.shipping.local"
    SHIPPING_TIMEOUT_SECONDS: float = Field(default=15.0, gt=0, le=120)

    # Logging & Security Hardening (Phase 9.1)
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    LOG_FORMAT: Literal["json", "console"] = "json"
    MAX_REQUEST_BODY_BYTES: int = Field(
        default=16 * 1024 * 1024, ge=1024, le=100 * 1024 * 1024
    )
    METRICS_AUTH_TOKEN: SecretStr | None = None

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _parse_cors_origins(cls, value: object) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        if isinstance(value, list):
            return [str(origin).strip() for origin in value if str(origin).strip()]
        raise ValueError("CORS_ORIGINS must be a comma-separated string or list of strings.")

    @field_validator("API_V1_PREFIX")
    @classmethod
    def _validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'.")
        return cleaned.rstrip("/") or "/api/v1"

    @field_validator("DATABASE_URL")
    @classmethod
    def _validate_database_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use the 'postgresql+asyncpg://' driver scheme.")
        parsed = urlparse(raw)
        if not parsed.hostname or not parsed.path or parsed.path == "/":
            raise ValueError("DATABASE_URL must include a hostname and database name.")
        return SecretStr(raw)

    @field_validator("REDIS_URL", "CELERY_BROKER_URL", "CELERY_RESULT_BACKEND")
    @classmethod
    def _validate_redis_url(cls, value: SecretStr) -> SecretStr:
        raw = value.get_secret_value().strip()
        if not raw.startswith(("redis://", "rediss://")):
            raise ValueError("Redis and Celery URLs must use 'redis://' or 'rediss://'.")
        parsed = urlparse(raw)
        if not parsed.hostname:
            raise ValueError("Redis and Celery URLs must include a valid hostname.")
        return SecretStr(raw)

    @model_validator(mode="after")
    def _validate_cross_field_rules(self) -> "Settings":
        if self.CELERY_TASK_TIME_LIMIT < self.CELERY_TASK_SOFT_TIME_LIMIT:
            raise ValueError(
                "CELERY_TASK_TIME_LIMIT must be greater than or equal to "
                "CELERY_TASK_SOFT_TIME_LIMIT."
            )

        if self.PAYMENT_ENVIRONMENT == "live" and self.PAYMENT_PROVIDER == "sandbox":
            raise ValueError(
                "PAYMENT_PROVIDER='sandbox' cannot be used with PAYMENT_ENVIRONMENT='live'."
            )

        if self.PAYMENT_ENVIRONMENT == "live":
            if self.PAYMENT_API_KEY is None or self._is_placeholder(
                self.PAYMENT_API_KEY.get_secret_value()
            ):
                raise ValueError(
                    "A non-placeholder PAYMENT_API_KEY is required when PAYMENT_ENVIRONMENT='live'."
                )
            if self.PAYMENT_WEBHOOK_SECRET is None or self._is_placeholder(
                self.PAYMENT_WEBHOOK_SECRET.get_secret_value()
            ):
                raise ValueError(
                    "A non-placeholder PAYMENT_WEBHOOK_SECRET is required in live mode."
                )
            if not self.PAYMENT_BASE_URL.startswith("https://"):
                raise ValueError("PAYMENT_BASE_URL must use HTTPS when PAYMENT_ENVIRONMENT='live'.")

        if self.SHIPPING_ENVIRONMENT == "live" and self.SHIPPING_PROVIDER == "sandbox":
            raise ValueError(
                "SHIPPING_PROVIDER='sandbox' cannot be used with SHIPPING_ENVIRONMENT='live'."
            )

        if self.SHIPPING_ENVIRONMENT == "live":
            if self.SHIPPING_API_KEY is None or self._is_placeholder(
                self.SHIPPING_API_KEY.get_secret_value()
            ):
                raise ValueError(
                    "A non-placeholder SHIPPING_API_KEY is required when "
                    "SHIPPING_ENVIRONMENT='live'."
                )
            if self.SHIPPING_WEBHOOK_SECRET is None or self._is_placeholder(
                self.SHIPPING_WEBHOOK_SECRET.get_secret_value()
            ):
                raise ValueError(
                    "A non-placeholder SHIPPING_WEBHOOK_SECRET is required in live mode."
                )
            if not self.SHIPPING_BASE_URL.startswith("https://"):
                raise ValueError(
                    "SHIPPING_BASE_URL must use HTTPS when SHIPPING_ENVIRONMENT='live'."
                )

        if self.APP_ENV == "production":
            if self.APP_DEBUG:
                raise ValueError("APP_DEBUG must be false in production.")
            if self.SECRET_KEY is None or self._is_placeholder(
                self.SECRET_KEY.get_secret_value()
            ):
                raise ValueError("A non-placeholder SECRET_KEY is required in production.")
            if len(self.SECRET_KEY.get_secret_value().strip()) < 32:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters long in production."
                )
            if "*" in self.CORS_ORIGINS:
                raise ValueError("Wildcard '*' in CORS_ORIGINS is prohibited in production.")
            if self._is_placeholder(self.DATABASE_URL.get_secret_value()):
                raise ValueError("DATABASE_URL cannot contain placeholder values in production.")
            if self.PAYMENT_ENVIRONMENT == "sandbox":
                raise ValueError(
                    "PAYMENT_ENVIRONMENT cannot be 'sandbox' when APP_ENV='production'."
                )
            if self.SHIPPING_ENVIRONMENT == "sandbox":
                raise ValueError(
                    "SHIPPING_ENVIRONMENT cannot be 'sandbox' when APP_ENV='production'."
                )

        return self

    @staticmethod
    def _is_placeholder(value: str) -> bool:
        lowered = value.lower()
        return any(marker in lowered for marker in _PLACEHOLDER_PREFIXES)

    @property
    def database(self) -> DatabaseConfig:
        """Return grouped database configuration."""
        return DatabaseConfig(
            url=self.DATABASE_URL,
            pool_size=self.DB_POOL_SIZE,
            max_overflow=self.DB_MAX_OVERFLOW,
            pool_timeout=self.DB_POOL_TIMEOUT,
            pool_recycle=self.DB_POOL_RECYCLE,
            echo=self.DB_ECHO,
        )

    @property
    def redis(self) -> RedisConfig:
        """Return grouped Redis configuration."""
        return RedisConfig(
            url=self.REDIS_URL,
            socket_timeout=self.REDIS_SOCKET_TIMEOUT,
            socket_connect_timeout=self.REDIS_SOCKET_CONNECT_TIMEOUT,
            health_check_interval=self.REDIS_HEALTH_CHECK_INTERVAL,
        )

    @property
    def celery(self) -> CeleryConfig:
        """Return grouped Celery configuration."""
        return CeleryConfig(
            broker_url=self.CELERY_BROKER_URL,
            result_backend=self.CELERY_RESULT_BACKEND,
            task_soft_time_limit=self.CELERY_TASK_SOFT_TIME_LIMIT,
            task_time_limit=self.CELERY_TASK_TIME_LIMIT,
            task_always_eager=self.CELERY_TASK_ALWAYS_EAGER,
        )

    @property
    def groq(self) -> GroqConfig:
        """Return grouped Groq LLM configuration."""
        return GroqConfig(
            api_key=self.GROQ_API_KEY,
            default_model=self.GROQ_DEFAULT_MODEL,
            fast_model=self.GROQ_FAST_MODEL,
            timeout_seconds=self.GROQ_TIMEOUT_SECONDS,
            max_retries=self.GROQ_MAX_RETRIES,
            max_tokens=self.GROQ_MAX_TOKENS,
            temperature=self.GROQ_TEMPERATURE,
        )

    @property
    def auth(self) -> AuthConfig:
        """Return grouped authentication and JWT configuration."""
        return AuthConfig(
            secret_key=self.SECRET_KEY,
            algorithm=self.JWT_ALGORITHM,
            issuer=self.JWT_ISSUER,
            audience=self.JWT_AUDIENCE,
            access_token_expire_minutes=self.ACCESS_TOKEN_EXPIRE_MINUTES,
            refresh_token_expire_days=self.REFRESH_TOKEN_EXPIRE_DAYS,
            login_rate_limit_attempts=self.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS,
            login_rate_limit_window_seconds=self.AUTH_LOGIN_RATE_LIMIT_WINDOW_SECONDS,
        )

    @property
    def payment(self) -> PaymentConfig:
        """Return grouped payment provider configuration."""
        return PaymentConfig(
            provider=self.PAYMENT_PROVIDER,
            environment=self.PAYMENT_ENVIRONMENT,
            api_key=self.PAYMENT_API_KEY,
            webhook_secret=self.PAYMENT_WEBHOOK_SECRET,
            base_url=self.PAYMENT_BASE_URL,
            timeout_seconds=self.PAYMENT_TIMEOUT_SECONDS,
        )

    @property
    def shipping(self) -> ShippingConfig:
        """Return grouped shipping carrier configuration."""
        return ShippingConfig(
            provider=self.SHIPPING_PROVIDER,
            environment=self.SHIPPING_ENVIRONMENT,
            api_key=self.SHIPPING_API_KEY,
            webhook_secret=self.SHIPPING_WEBHOOK_SECRET,
            base_url=self.SHIPPING_BASE_URL,
            timeout_seconds=self.SHIPPING_TIMEOUT_SECONDS,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings loaded from environment variables."""
    return Settings()  # type: ignore[call-arg]
