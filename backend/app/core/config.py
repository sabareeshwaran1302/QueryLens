import base64
import hashlib
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_FALLBACK_JWT = "dev-only-ephemeral-jwt-secret-change-in-production-0000"
# Stable local-only key so credentials encrypted during development stay readable after a restart.
_DEV_FALLBACK_FERNET = base64.urlsafe_b64encode(
    hashlib.sha256(b"querylens-local-dev-fallback-key").digest()
).decode()


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")

    app_name: str = "QueryLens"
    app_version: str = "1.0.0"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:5173,http://localhost:3000"

    jwt_secret_key: str = Field(default=_DEV_FALLBACK_JWT)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    encryption_keys: str = Field(default=_DEV_FALLBACK_FERNET)

    database_url: str = Field(
        default="postgresql+psycopg://querylens:querylens_dev_password@localhost:5432/querylens_app"
    )
    redis_url: str = Field(default="redis://localhost:6379/0")
    celery_broker_url: str = Field(default="redis://localhost:6379/0")
    celery_result_backend: str = Field(default="redis://localhost:6379/1")
    monitoring_poll_interval_seconds: int = 60

    ssrf_allow_private_networks: bool = True
    ssrf_blocked_cidrs: str = "169.254.169.254/32,169.254.0.0/16,100.64.0.0/10"
    monitor_connect_timeout_seconds: int = 5
    monitor_statement_timeout_ms: int = 5000
    analyzer_explain_timeout_ms: int = 5000
    analyzer_analyze_timeout_ms: int = 3000
    analyzer_max_sql_length: int = 20000

    rate_limit_auth_per_minute: int = 20
    rate_limit_api_per_minute: int = 180
    reports_dir: str = "./reports_storage"

    @field_validator("environment")
    @classmethod
    def validate_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"development", "test", "staging", "production"}:
            raise ValueError("environment must be development, test, staging, or production")
        return normalized

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment == "production":
            if (
                not self.jwt_secret_key
                or self.jwt_secret_key == _DEV_FALLBACK_JWT
                or "replace-with" in self.jwt_secret_key
                or len(self.jwt_secret_key) < 32
            ):
                raise ValueError("JWT_SECRET_KEY must be set to a strong >=32 char secret in production")
            if not self.encryption_keys or "replace-with" in self.encryption_keys:
                raise ValueError("ENCRYPTION_KEYS must be configured with valid Fernet keys in production")
        return self

    @property
    def cors_origin_list(self) -> List[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def encryption_key_list(self) -> List[str]:
        return [key.strip() for key in self.encryption_keys.split(",") if key.strip()]

    @property
    def blocked_cidr_list(self) -> List[str]:
        return [cidr.strip() for cidr in self.ssrf_blocked_cidrs.split(",") if cidr.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
