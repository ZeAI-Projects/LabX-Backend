from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import declarative_base

from config import get_settings


@lru_cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    engine = create_async_engine(
        get_settings().database_url,
        pool_pre_ping=True,
    )

    return async_sessionmaker(
        engine,
        expire_on_commit=False,
    )


base = declarative_base()


async def get_db_session():
    async with session_factory()() as session:
        yield session