"""Database access for existing Achievements tables."""

import logging
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID

from sqlalchemy import MetaData, Table, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from src.models.achievement_model import AchievementRecord, UserAchievementRecord
from src.utils.achievements_errors import AchievementRepositoryError

logger = logging.getLogger(__name__)

_ACHIEVEMENT_COLUMNS = {
    "id",
    "achievement_name",
    "description",
    "criteria",
    "reward_points",
    "is_active",
}
_USER_ACHIEVEMENT_COLUMNS = {
    "user_id",
    "achievement_id",
    "awarded_at",
    "is_active",
}


class AchievementsRepository:
    """Reflect and query the existing public schema without creating tables."""

    def __init__(self, database: Session) -> None:
        """Store the request-scoped database session."""
        self._database = database

    def get_founder_achievements(
        self,
        founder_uuid: UUID,
    ) -> tuple[list[AchievementRecord], list[UserAchievementRecord]]:
        """Read active achievements and awards belonging to the founder."""
        try:
            bind = self._database.get_bind()
            metadata = MetaData()
            achievements = Table(
                "achievements",
                metadata,
                schema="public",
                autoload_with=bind,
            )
            user_achievements = Table(
                "user_achievements",
                metadata,
                schema="public",
                autoload_with=bind,
            )
            self._require_columns(
                achievements,
                _ACHIEVEMENT_COLUMNS,
                "public.achievements",
            )
            self._require_columns(
                user_achievements,
                _USER_ACHIEVEMENT_COLUMNS,
                "public.user_achievements",
            )

            achievement_rows = self._database.execute(
                select(achievements).where(achievements.c.is_active.is_(True))
            ).mappings()
            award_rows = self._database.execute(
                select(
                    user_achievements.c.achievement_id,
                    user_achievements.c.awarded_at,
                ).where(
                    user_achievements.c.user_id == founder_uuid,
                    user_achievements.c.is_active.is_(True),
                )
            ).mappings()

            records = [self._achievement_record(row) for row in achievement_rows]
            awards = [self._user_achievement_record(row) for row in award_rows]
            return records, awards
        except AchievementRepositoryError:
            raise
        except (SQLAlchemyError, KeyError, TypeError, ValueError) as error:
            logger.exception("Could not read the public Achievements schema")
            raise AchievementRepositoryError(
                "Achievement data is unavailable from the configured database."
            ) from error

    @staticmethod
    def _require_columns(table: Table, expected: set[str], table_name: str) -> None:
        """Ensure reflected tables have the documented columns."""
        missing = expected.difference(table.c.keys())
        if missing:
            raise AchievementRepositoryError(
                f"{table_name} is missing required columns: {', '.join(sorted(missing))}"
            )

    @staticmethod
    def _achievement_record(row: Mapping[str, Any]) -> AchievementRecord:
        """Convert a reflected row into a typed record."""
        criteria = row["criteria"]
        if not isinstance(criteria, Mapping):
            raise AchievementRepositoryError(
                "Achievement criteria must be a JSON object."
            )
        try:
            reward_points = Decimal(str(row["reward_points"] or 0))
        except InvalidOperation as error:
            raise AchievementRepositoryError(
                "Achievement reward_points must be numeric."
            ) from error
        if reward_points != reward_points.to_integral_value():
            raise AchievementRepositoryError(
                "Achievement reward_points must be an integer."
            )

        return AchievementRecord(
            achievement_uuid=UUID(str(row["id"])),
            achievement_name=str(row["achievement_name"]),
            description=str(row["description"]),
            criteria=dict(criteria),
            reward_points=int(reward_points),
        )

    @staticmethod
    def _user_achievement_record(
        row: Mapping[str, Any],
    ) -> UserAchievementRecord:
        """Convert an award relationship row into a typed record."""
        return UserAchievementRecord(
            achievement_uuid=UUID(str(row["achievement_id"])),
            awarded_at=row["awarded_at"],
        )
