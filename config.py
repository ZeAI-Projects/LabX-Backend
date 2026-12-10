from functools import lru_cache

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    supabase_url: HttpUrl | None = None
    supabase_publishable_key: str = Field(default="", repr=False)
    supabase_service_role_key: str = Field(default="", repr=False)
    supabase_secret_key: str = Field(default="", repr=False)
    database_url: str = Field(default="", repr=False)
    frontend_origins: str = ""

    @property
    def storage_server_key(self) -> str:
        """Return the server-side key used by the Storage service."""
        return self.supabase_secret_key or self.supabase_service_role_key

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
