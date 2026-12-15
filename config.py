
from functools import lru_cache
import uuid

from pydantic import Field, HttpUrl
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

    # Database configuration
    database_url: str = Field(default="", repr=False)

    # Frontend configuration
    frontend_origins: str = ""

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
