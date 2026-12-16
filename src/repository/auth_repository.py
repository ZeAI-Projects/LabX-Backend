import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.auth_model import User, UserRole

logger = logging.getLogger(__name__)


async def get_user_by_email(database: AsyncSession, email: str) -> User | None:
    try:
        result = await database.execute(select(User).where(User.email == email))
        return result.scalars().first()
    except Exception:
        logger.exception("Failed to fetch user by email")
        raise


async def get_user_by_id(database: AsyncSession, user_id: uuid.UUID) -> User | None:
    try:
        result = await database.execute(select(User).where(User.id == user_id))
        return result.scalars().first()
    except Exception:
        logger.exception("Failed to fetch user by ID")
        raise


async def username_exists(database: AsyncSession, username: str) -> bool:
    try:
        result = await database.execute(select(User.id).where(User.username == username))
        return result.scalar_one_or_none() is not None
    except Exception:
        logger.exception("Failed to check username availability")
        raise


async def create_user(
    database: AsyncSession,
    *,
    user_id: uuid.UUID,
    name: str,
    username: str,
    email: str,
    role: UserRole,
) -> User:
    try:
        user = User(
            id=user_id,
            name=name,
            username=username,
            email=email,
            role=role,
            is_verified=False,
            is_active=True,
        )
        database.add(user)
        await database.commit()
        await database.refresh(user)
        return user
    except Exception:
        logger.exception("Failed to create user")
        raise


async def update_otp_verification(
    database: AsyncSession,
    *,
    email: str,
    otp: str,
) -> User | None:
    try:
        user = await get_user_by_email(database, email)
        if user is None:
            return None
        user.otp_value = otp
        user.otp_at = datetime.now(timezone.utc)
        user.is_verified = True
        user.modified_at = datetime.now(timezone.utc)
        await database.commit()
        await database.refresh(user)
        return user
    except Exception:
        logger.exception("Failed to update OTP verification")
        raise


async def clear_password_recovery_state(
    database: AsyncSession,
    *,
    email: str,
) -> User | None:
    try:
        user = await get_user_by_email(database, email)
        if user is None:
            return None
        user.otp_value = None
        user.otp_at = None
        user.is_verified = False
        user.modified_at = datetime.now(timezone.utc)
        await database.commit()
        await database.refresh(user)
        return user
    except Exception:
        logger.exception("Failed to clear password recovery state")
        raise
