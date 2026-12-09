"""Database operations for profiles, founder-owned roadmaps and passports."""

from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import (
    Achievement,
    Domain,
    FounderPassport,
    MissionSubmission,
    Roadmap,
    User,
    UserAchievement,
)


class ProfileRepository:
    """Keep SQL and transaction serialization outside the service layer."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def lock_owner(self, user_id: UUID) -> None:
        """Serialize updates, including concurrent creation before a user row exists."""
        if self.session.get_bind().dialect.name == "postgresql":
            lock_key = int.from_bytes(user_id.bytes[:8], "big", signed=True)
            await self.session.execute(
                text("SELECT pg_advisory_xact_lock(:lock_key)"),
                {"lock_key": lock_key},
            )
        await self.session.execute(select(User.id).where(User.id == user_id).with_for_update())

    async def get_user(self, user_id: UUID) -> User | None:
        """Load the account, including inactive accounts for access decisions."""
        return await self.session.get(User, user_id)

    async def get_passports(self, user_id: UUID) -> list[FounderPassport]:
        """Include historical applications so first-time submission cannot be repeated."""
        result = await self.session.scalars(
            select(FounderPassport)
            .where(FounderPassport.user_id == user_id)
            .order_by(FounderPassport.application_number.desc()),
        )
        return list(result)

    async def get_projects(self, user_id: UUID) -> list[dict]:
        """Map active, founder-owned roadmaps to the contract's project summaries."""
        result = await self.session.execute(
            select(Roadmap, Domain.domain_name)
            .outerjoin(Domain, Roadmap.domain_id == Domain.id)
            .where(Roadmap.user_id == user_id, Roadmap.is_active.is_(True))
            .order_by(Roadmap.created_at, Roadmap.id),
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

    async def owns_project(self, user_id: UUID, project_id: UUID) -> bool:
        """Check project ownership before accepting a passport association."""
        result = await self.session.scalar(
            select(Roadmap.id).where(
                Roadmap.id == project_id,
                Roadmap.user_id == user_id,
                Roadmap.is_active.is_(True),
            )
        )
        return result is not None

    async def get_achievements(self, user_id: UUID) -> list:
        """Fetch badge details and awards in a single join."""
        result = await self.session.execute(
            select(Achievement, UserAchievement.awarded_at)
            .join(UserAchievement, UserAchievement.achievement_id == Achievement.id)
            .where(
                UserAchievement.user_id == user_id,
                UserAchievement.is_active.is_(True),
                Achievement.is_active.is_(True),
            )
            .order_by(UserAchievement.awarded_at.desc()),
        )
        return list(result)

    async def completed_missions(self, user_id: UUID) -> int:
        """Count approved mission submissions without loading roadmap structures."""
        return (
            await self.session.scalar(
                select(func.count(MissionSubmission.id)).where(
                    MissionSubmission.user_id == user_id,
                    MissionSubmission.is_active.is_(True),
                    MissionSubmission.ai_assessment_status == "APPROVED",
                )
            )
            or 0
        )

    def add(self, record: User | FounderPassport) -> None:
        """Stage a new record in the enclosing service transaction."""
        self.session.add(record)

    async def flush(self) -> None:
        """Check constraints and materialize defaults before constructing a response."""
        await self.session.flush()
