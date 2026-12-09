from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
import logging
import uuid

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import declarative_base

from config import get_settings
from src.utils.helper_utils import get_or_create_request_id

logger = logging.getLogger(__name__)


@lru_cache
def session_factory() -> async_sessionmaker[AsyncSession]:
    """Create and cache the async database session factory."""
    # SQLAlchemy uses the project DATABASE_URL from the server environment only.
    # No public client or browser should receive this credential.
    engine = create_async_engine(get_settings().database_url, pool_pre_ping=True)
    return async_sessionmaker(engine, expire_on_commit=False)


base = declarative_base()


def get_session_request_id(session: AsyncSession) -> uuid.UUID:
    """Return the UUID associated with a session, creating one if needed."""
    request_id = session.info.get("request_id")
    if not isinstance(request_id, uuid.UUID):
        request_id = uuid.uuid4()
        session.info["request_id"] = request_id
    return request_id


async def rollback_session(
    session: AsyncSession,
    *,
    operation: str,
    request_id: uuid.UUID,
    original_exception: BaseException | None = None,
) -> bool:
    """Roll back an open transaction and report whether cleanup succeeded."""
    if not session.in_transaction():
        return True
    try:
        await session.rollback()
    except BaseException as rollback_error:
        logger.error(
            "Database rollback failed operation=%s request_id=%s "
            "original_exception_type=%s rollback_exception_type=%s",
            operation,
            request_id,
            type(original_exception).__name__ if original_exception else "None",
            type(rollback_error).__name__,
        )
        if original_exception is None and not isinstance(rollback_error, Exception):
            raise
        return False
    return True


@asynccontextmanager
async def transactional_session(
    session: AsyncSession,
    *,
    operation: str,
) -> AsyncGenerator[None, None]:
    """Commit a successful operation and roll back failures."""
    request_id = session.info.get("request_id")
    transaction = session.begin()
    await transaction.start()
    try:
        yield
    except BaseException as original_error:
        try:
            await transaction.rollback()
        except BaseException as rollback_error:
            logger.error(
                "Transaction rollback failed operation=%s request_id=%s "
                "original_exception_type=%s rollback_exception_type=%s",
                operation,
                request_id,
                type(original_error).__name__,
                type(rollback_error).__name__,
            )
        raise
    else:
        try:
            await transaction.commit()
        except BaseException as commit_error:
            try:
                await transaction.rollback()
            except BaseException as rollback_error:
                logger.error(
                    "Transaction commit and rollback failed operation=%s "
                    "request_id=%s "
                    "commit_exception_type=%s rollback_exception_type=%s",
                    operation,
                    request_id,
                    type(commit_error).__name__,
                    type(rollback_error).__name__,
                )
            raise


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """Yield a request-scoped session and safely clean up its transaction."""
    request_id = get_or_create_request_id(request)
    session = session_factory()()
    session.info["request_id"] = request_id
    primary_exception: BaseException | None = None
    try:
        try:
            yield session
        except BaseException as original_error:
            primary_exception = original_error
            await rollback_session(
                session,
                operation="database session request cleanup",
                request_id=request_id,
                original_exception=original_error,
            )
            raise
        else:
            if session.in_transaction():
                if not await rollback_session(
                    session,
                    operation="database session normal cleanup",
                    request_id=request_id,
                ):
                    raise RuntimeError("Database session cleanup failed.")
    except BaseException as exc:
        if primary_exception is None:
            primary_exception = exc
        raise
    finally:
        try:
            await session.close()
        except BaseException as close_error:
            logger.error(
                "Database session close failed request_id=%s "
                "primary_exception_type=%s close_exception_type=%s",
                request_id,
                type(primary_exception).__name__ if primary_exception else "None",
                type(close_error).__name__,
            )
            if primary_exception is None:
                raise RuntimeError("Database session cleanup failed.") from None