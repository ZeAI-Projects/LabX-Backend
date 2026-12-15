from functools import lru_cache
from typing import Literal
from uuid import UUID

from pydantic import EmailStr, Field, HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    app_env: Literal["development", "test", "production"] = "production"
    auth_enabled: bool = True
    dev_user_id: UUID | None = None
    dev_user_email: EmailStr | None = None
    supabase_url: HttpUrl | None = None
    supabase_publishable_key: str = Field(default="", repr=False)
    supabase_service_role_key: str = Field(default="", repr=False)
    supabase_secret_key: str = Field(default="", repr=False)
    database_url: str = Field(default="", repr=False)
    db_user: str = ""
    db_password: str = Field(default="", repr=False)
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = ""
    frontend_origins: str = ""
    profile_media_bucket: str = "profile-media"
    passport_evidence_bucket: str = "passport-evidence"
    http_timeout_seconds: float = Field(default=15, gt=0)
    filter_event_schema: Literal["er113", "legacy"] = "er113"

    @model_validator(mode="after")
    def validate_development_identity(self) -> "Settings":
        """Require an explicit local identity when authentication is disabled."""
        if not self.auth_enabled:
            if self.app_env not in {"development", "test"}:
                raise ValueError("AUTH_ENABLED=false requires APP_ENV=development or test")
            if self.dev_user_id is None or self.dev_user_email is None:
                raise ValueError("Set DEV_USER_ID and DEV_USER_EMAIL when authentication is disabled")
        return self

    @model_validator(mode="after")
    def configure_database(self) -> "Settings":
        """Accept the existing DB_* environment or an explicit async database URL."""
        if not self.database_url and self.db_user and self.db_name:
            self.database_url = URL.create(
                "postgresql+asyncpg",
                username=self.db_user,
                password=self.db_password,
                host=self.db_host,
                port=self.db_port,
                database=self.db_name,
            ).render_as_string(hide_password=False)
        if self.database_url.startswith(("postgres://", "postgresql://")):
            self.database_url = "postgresql+asyncpg://" + self.database_url.split("://", 1)[1]
        return self

    @property
    def storage_server_key(self) -> str:
        """Return the server-side key used by the Storage service."""
        return self.supabase_secret_key or self.supabase_service_role_key

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
