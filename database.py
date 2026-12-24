"""Database connections, shared ORM metadata and async session dependency."""

from collections.abc import AsyncIterator
from functools import lru_cache

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from config import get_settings


@lru_cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    # SQLAlchemy uses the project DATABASE_URL from the server environment only.
    # No public client or browser should receive this credential.
    database_url = get_settings().database_url
    if not database_url:
        raise RuntimeError("Configure DATABASE_URL or the DB_* environment variables")
    engine = create_async_engine(database_url, pool_pre_ping=True, hide_parameters=True)
    return async_sessionmaker(engine, expire_on_commit=False)


base = declarative_base()


async def get_db_session() -> AsyncIterator[AsyncSession]:
    async with session_factory()() as session:
        yield session
