
from functools import lru_cache
from typing import Literal
import uuid

from pydantic import Field, HttpUrl, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Application environment
    app_env: str = "production"

    # Development mock authentication
    mock_auth_enabled: bool = False
    mock_user_id: uuid.UUID | None = None

    # Supabase configuration
    supabase_url: HttpUrl | None = None
    supabase_publishable_key: str = Field(default="", repr=False)
    supabase_service_role_key: str = Field(default="", repr=False)
    supabase_secret_key: str = Field(default="", repr=False)
    database_url: str = Field(repr=False)
    jwt_secret_key: str = Field(min_length=32, repr=False)
    jwt_algorithm: Literal["HS256", "HS384", "HS512"] = "HS256"
    access_token_expire_minutes: int = Field(default=30, gt=0)
    refresh_token_expire_minutes: int = Field(default=60, gt=0)
    frontend_origins: str = ""

    @model_validator(mode="after")
    def validate_jwt_secret_key_length(self) -> "Settings":
        minimum_key_bytes = {
            "HS256": 32,
            "HS384": 48,
            "HS512": 64,
        }[self.jwt_algorithm]
        if len(self.jwt_secret_key.encode("utf-8")) < minimum_key_bytes:
            raise ValueError(
                f"JWT secret key must be at least {minimum_key_bytes} bytes "
                f"for {self.jwt_algorithm}"
            )
        return self

    @property
    def storage_server_key(self) -> str:
        """Return the server-side key used by the Storage service."""
        return self.supabase_secret_key or self.supabase_service_role_key

    model_config = SettingsConfigDict(
        env_file=".env",
        extra="ignore",
        case_sensitive=False,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()
