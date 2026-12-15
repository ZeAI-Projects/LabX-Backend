
from functools import lru_cache

from pydantic import Field, HttpUrl
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    # Supabase configuration
    supabase_url: HttpUrl = Field(
        default="http://127.0.0.1:54321"
    )

    supabase_publishable_key: str = Field(
        default="",
        repr=False
    )

    supabase_service_role_key: str = Field(
        default="",
        repr=False
    )

    supabase_secret_key: str = Field(
        default="",
        repr=False
    )

    # PostgreSQL database configuration
    database_url: str = Field(
        default="",
        repr=False
    )

    db_user: str = ""
    db_password: str = Field(
        default="",
        repr=False
    )
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "postgres"

    # Application configuration
    frontend_origins: str = ""
    app_env: str = "production"
    mock_auth_enabled: bool = False
    mock_user_id: str = ""

    def get_database_url(self) -> str:
        """
        Return a valid asynchronous PostgreSQL connection URL.

        DATABASE_URL takes priority over DB_* settings.
        """

        db_fields = {"db_user", "db_password", "db_host", "db_port", "db_name"}
        has_explicit_db_fields = bool(db_fields.intersection(self.model_fields_set))

        if self.database_url and not has_explicit_db_fields:
            url = self.database_url.strip()

            if url.startswith("postgres://"):
                url = url.replace(
                    "postgres://",
                    "postgresql+asyncpg://",
                    1
                )

            elif url.startswith("postgresql://"):
                url = url.replace(
                    "postgresql://",
                    "postgresql+asyncpg://",
                    1
                )

            return url

        if not all((
            self.db_user,
            self.db_password,
            self.db_host,
            self.db_name
        )):
            raise ValueError(
                "Database configuration is incomplete. "
                "Provide DATABASE_URL or valid DB_* settings."
            )

        return URL.create(
            "postgresql+asyncpg",
            username=self.db_user,
            password=self.db_password,
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        ).render_as_string(hide_password=False)

    @property
    def storage_server_key(self) -> str:
        """Return the server-side Supabase Storage key."""

        return (
            self.supabase_secret_key
            or self.supabase_service_role_key
        )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""

    return Settings()
