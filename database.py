from functools import lru_cache

from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.orm import declarative_base

from config import get_settings


@lru_cache
def database_engine() -> AsyncEngine:
    database_url = get_settings().database_url
    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    if database_url.startswith("postgresql://"):
        database_url = database_url.replace(
            "postgresql://",
            "postgresql+asyncpg://",
            1,
        )
    elif database_url.startswith("postgres://"):
        database_url = database_url.replace(
            "postgres://",
            "postgresql+asyncpg://",
            1,
        )

    if not database_url.startswith("postgresql+asyncpg://"):
        raise RuntimeError("DATABASE_URL must use the postgresql+asyncpg async driver")

    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        connect_args={"ssl": "require"},
    )


@lru_cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    # SQLAlchemy uses the project DATABASE_URL from the server environment only.
    # No public client or browser should receive this credential.
    database_url = make_url(get_settings().database_url)
    if database_url.drivername in {"postgres", "postgresql"}:
        database_url = database_url.set(drivername="postgresql+asyncpg")
    engine = create_async_engine(database_url, pool_pre_ping=True)
    return async_sessionmaker(engine, expire_on_commit=False)


base = declarative_base()


async def get_db_session():
    async with session_factory()() as session:
        yield session


async def dispose_database_engine() -> None:
    if database_engine.cache_info().currsize:
        await database_engine().dispose()
        database_engine.cache_clear()
        session_factory.cache_clear()