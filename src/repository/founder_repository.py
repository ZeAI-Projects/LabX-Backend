"""Shared founder identity, locking and owned-project queries."""

from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.passport_model import FounderPassport
from src.models.profile_model import User
from src.models.roadmap_model import Domain, Roadmap


async def lock_owner(database: AsyncSession, user_id: UUID) -> None:
    """Serialize updates, including concurrent creation before a user row exists."""
    if database.get_bind().dialect.name == "postgresql":
        lock_key = int.from_bytes(user_id.bytes[:8], "big", signed=True)
        await database.execute(
            text("SELECT pg_advisory_xact_lock(:lock_key)"),
            {"lock_key": lock_key},
        )
    await database.execute(select(User.id).where(User.id == user_id).with_for_update())


async def get_user(database: AsyncSession, user_id: UUID) -> User | None:
    """Load the account, including inactive accounts for access decisions."""
    return await database.get(User, user_id)


async def get_projects(database: AsyncSession, user_id: UUID) -> list[dict]:
    """Map active, founder-owned roadmaps to the contract's project summaries."""
    result = await database.execute(
        select(Roadmap, Domain.domain_name)
        .outerjoin(Domain, Roadmap.domain_id == Domain.id)
        .where(Roadmap.user_id == user_id, Roadmap.is_active.is_(True))
        .order_by(Roadmap.created_at.desc(), Roadmap.id.desc()),
    )
    return [
        {
            "project_uuid": str(roadmap.id),
            "project_name": roadmap.roadmap_name,
            "domain": domain,
            "description": roadmap.roadmap_description,
            "project_status": "ACTIVE",
        }
        for roadmap, domain in result
    ]


async def owns_project(database: AsyncSession, user_id: UUID, project_id: UUID) -> bool:
    """Check project ownership before accepting a passport association."""
    result = await database.scalar(
        select(Roadmap.id).where(
            Roadmap.id == project_id,
            Roadmap.user_id == user_id,
            Roadmap.is_active.is_(True),
        )
    )
    return result is not None


def add(database: AsyncSession, record: User | FounderPassport) -> None:
    """Stage a new record in the enclosing service transaction."""
    database.add(record)


async def flush(database: AsyncSession) -> None:
    """Check constraints and materialize defaults before constructing a response."""
    await database.flush()
