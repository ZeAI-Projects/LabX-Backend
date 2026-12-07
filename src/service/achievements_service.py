"""Business rules for listing and retrieving founder achievements."""

import math
from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime
from typing import Protocol
from uuid import UUID

from src.models.achievement_model import AchievementRecord, UserAchievementRecord
from src.models.achievement_schemas import (
    AchievementItem,
    AchievementKPI,
    Pagination,
)
from src.repository.achievements_repository import AchievementsRepository
from src.utils.achievements_errors import (
    AchievementDataUnavailableError,
    AchievementNotFoundError,
)
from src.validators.achievements_validations import (
    AchievementCategoryFilter,
    AchievementListQuery,
    AchievementSort,
    AchievementStatusFilter,
)


class ProgressProvider(Protocol):
    """Interface for founder-specific progress sourced from activity records."""

    def get_progress(
        self,
        founder_uuid: UUID,
        achievement_uuid: UUID,
        criteria: Mapping[str, object],
    ) -> float:
        """Return the verified current progress for an achievement."""


class UnavailableProgressProvider:
    """Fail closed until the existing progress activity schema is verified."""

    def get_progress(
        self,
        founder_uuid: UUID,
        achievement_uuid: UUID,
        criteria: Mapping[str, object],
    ) -> float:
        """Report that progress calculation has no verified data source."""
        raise AchievementDataUnavailableError(
            "Progress cannot be calculated until achievement criteria and "
            "activity relationships are verified."
        )


class AchievementsService:
    """Coordinate repository reads and apply achievement business rules."""

    def __init__(
        self,
        repository: AchievementsRepository,
        progress_provider: ProgressProvider,
    ) -> None:
        """Initialize service dependencies."""
        self._repository = repository
        self._progress_provider = progress_provider

    def list_achievements(
        self,
        founder_uuid: UUID,
        query: AchievementListQuery,
    ) -> tuple[AchievementKPI, list[AchievementItem], Pagination]:
        """Filter, sort, and paginate one founder's achievement records."""
        records, awards = self._repository.get_founder_achievements(founder_uuid)
        awards_by_id = self._awards_by_achievement(awards)
        earned_ids = set(awards_by_id)
        kpi = self._build_kpi(records, earned_ids)
        items = [
            self._to_item(
                founder_uuid,
                record,
                awards_by_id.get(record.achievement_uuid),
            )
            for record in records
        ]
        filtered_items = self._filter_items(items, query)
        sorted_items = self._sort_items(filtered_items, query.sort)

        total_count = len(sorted_items)
        start = (query.page - 1) * query.limit
        page_items = sorted_items[start : start + query.limit]
        pagination = Pagination(
            page=query.page,
            limit=query.limit,
            total_count=total_count,
            total_pages=math.ceil(total_count / query.limit) if total_count else 0,
        )
        return kpi, page_items, pagination

    def get_achievement(
        self,
        founder_uuid: UUID,
        achievement_uuid: UUID,
    ) -> AchievementItem:
        """Return an active achievement and its founder-specific progress."""
        records, awards = self._repository.get_founder_achievements(founder_uuid)
        record_by_id = {record.achievement_uuid: record for record in records}
        record = record_by_id.get(achievement_uuid)
        if record is None:
            raise AchievementNotFoundError

        awards_by_id = self._awards_by_achievement(awards)
        return self._to_item(
            founder_uuid,
            record,
            awards_by_id.get(achievement_uuid),
        )

    def _to_item(
        self,
        founder_uuid: UUID,
        record: AchievementRecord,
        award: UserAchievementRecord | None,
    ) -> AchievementItem:
        """Map one database record and verified progress to the API schema."""
        criteria = record.criteria
        category = criteria.get("category")
        requirement = criteria.get("achievement_requirement")
        target = criteria.get("target_progress")
        unit = criteria.get("progress_unit")
        if not isinstance(category, str) or not isinstance(requirement, str):
            raise AchievementDataUnavailableError(
                "Achievement criteria is missing the documented category or "
                "achievement_requirement value."
            )
        if not isinstance(target, (int, float)) or isinstance(target, bool) or target <= 0:
            raise AchievementDataUnavailableError(
                "Achievement criteria is missing a positive target_progress value."
            )
        if not isinstance(unit, str):
            raise AchievementDataUnavailableError(
                "Achievement criteria is missing the progress_unit value."
            )

        current_progress = self._progress_provider.get_progress(
            founder_uuid,
            record.achievement_uuid,
            criteria,
        )
        if current_progress < 0:
            raise AchievementDataUnavailableError(
                "Achievement progress cannot be negative."
            )
        progress_percentage = min(current_progress / target * 100, 100)
        return AchievementItem(
            achievement_uuid=record.achievement_uuid,
            achievement_name=record.achievement_name,
            description=record.description,
            status="Earned" if award is not None else "Unearned",
            achievement_requirement=requirement,
            current_progress=current_progress,
            target_progress=float(target),
            progress_percentage=progress_percentage,
            progress_unit=unit,
            earned_at=award.awarded_at if award is not None else None,
            category=category,
        )

    @staticmethod
    def _awards_by_achievement(
        awards: list[UserAchievementRecord],
    ) -> dict[UUID, UserAchievementRecord]:
        """Choose the latest active award timestamp per achievement."""
        grouped: dict[UUID, list[UserAchievementRecord]] = defaultdict(list)
        for award in awards:
            grouped[award.achievement_uuid].append(award)
        return {
            achievement_uuid: max(
                achievement_awards,
                key=lambda award: (
                    award.awarded_at is not None,
                    award.awarded_at.timestamp() if award.awarded_at else 0,
                ),
            )
            for achievement_uuid, achievement_awards in grouped.items()
        }

    @staticmethod
    def _build_kpi(
        records: list[AchievementRecord],
        earned_ids: set[UUID],
    ) -> AchievementKPI:
        """Calculate founder totals from active achievements and award links."""
        earned_records = [
            record for record in records if record.achievement_uuid in earned_ids
        ]
        return AchievementKPI(
            labx_points=sum(record.reward_points for record in earned_records),
            total_earned_badges=len(earned_records),
            total_unearned_badges=len(records) - len(earned_records),
        )

    @staticmethod
    def _filter_items(
        items: list[AchievementItem],
        query: AchievementListQuery,
    ) -> list[AchievementItem]:
        """Apply documented status, category, and substring filters."""
        filtered_items = items
        if query.status == AchievementStatusFilter.EARNED:
            filtered_items = [item for item in filtered_items if item.status == "Earned"]
        elif query.status == AchievementStatusFilter.UNEARNED:
            filtered_items = [
                item for item in filtered_items if item.status == "Unearned"
            ]
        if query.category is not None:
            filtered_items = [
                item for item in filtered_items if item.category == query.category.value
            ]
        if query.search:
            search_term = query.search.casefold()
            filtered_items = [
                item
                for item in filtered_items
                if search_term in item.achievement_name.casefold()
                or search_term in item.description.casefold()
            ]
        return filtered_items

    @staticmethod
    def _sort_items(
        items: list[AchievementItem],
        sort: AchievementSort | None,
    ) -> list[AchievementItem]:
        """Apply documented ordering with deterministic tie-breaks."""
        if sort == AchievementSort.NAME_ASC:
            return sorted(items, key=lambda item: item.achievement_name.casefold())
        if sort == AchievementSort.NAME_DESC:
            return sorted(
                items,
                key=lambda item: item.achievement_name.casefold(),
                reverse=True,
            )
        if sort == AchievementSort.RECENTLY_EARNED:
            by_name = sorted(
                items,
                key=lambda item: item.achievement_name.casefold(),
            )
            return sorted(
                by_name,
                key=lambda item: (
                    item.earned_at is not None,
                    item.earned_at.timestamp() if item.earned_at else 0,
                ),
                reverse=True,
            )
        if sort == AchievementSort.HIGHEST_PROGRESS:
            return sorted(
                items,
                key=lambda item: (
                    item.progress_percentage,
                    item.achievement_name.casefold(),
                ),
                reverse=True,
            )
        return items
