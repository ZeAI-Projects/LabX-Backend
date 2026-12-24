
"""Leaderboard scope, ranking rules and overview metrics."""

from datetime import datetime, timezone
from fractions import Fraction
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_schemas import (
    FilteredLeaderboard,
    Founder,
    LeaderboardItem,
    LeaderboardKpi,
    LeaderboardOverview,
    LeaderboardQuery,
    LeaderboardRankings,
    PulseItem,
)
from src.repository import leaderboard_repository as repository
from src.repository.leaderboard_repository import Activity, Candidate
from src.utils.api_errors import FounderNotFound, InvalidDomain


# =========================================================
# LABX PULSE RANKING
# =========================================================

def _rank_pulse(
    candidates: list[Candidate],
    activity: dict[UUID, Activity],
) -> None:
    """Rank founders using three equally weighted normalized metrics."""

    metrics = {
        row.id: (
            row.points,
            activity[row.id].current_streak_days,
            activity[row.id].completed_missions,
        )
        for row in candidates
    }

    bounds = [
        (min(values), max(values))
        for values in zip(*metrics.values())
    ]

    def sort_key(row: Candidate) -> tuple[Fraction, str, UUID]:
        """Use exact arithmetic and deterministic tie-breaking."""

        score = sum(
            (
                Fraction(value - low, high - low)
                for value, (low, high) in zip(
                    metrics[row.id],
                    bounds,
                )
                if high > low
            ),
            start=Fraction(0),
        )

        return (
            -(score / 3),
            row.name.lower(),
            row.id,
        )

    candidates.sort(key=sort_key)


# =========================================================
# BUILD LEADERBOARD ITEM
# =========================================================

def _make_item(
    row: Candidate,
    rank: int,
    user_id: UUID,
    activity: Activity | None,
) -> LeaderboardItem:
    """Build a leaderboard item with optional Pulse metrics."""

    item = LeaderboardItem(
        rank=rank,
        global_rank=row.global_rank,
        founder=Founder(
            id=row.id,
            name=row.name,
            username=row.username,
        ),
        domain=row.domain,
        stage=row.stage,
        level=row.level,
        points=row.points,
        is_current_user=row.id == user_id,
    )

    if activity is None:
        return item

    return PulseItem(
        **item.model_dump(),
        current_streak_days=activity.current_streak_days,
        completed_missions=activity.completed_missions,
    )


# =========================================================
# GET LEADERBOARD
# =========================================================

async def get_leaderboard(
    database: AsyncSession,
    user_id: UUID,
    query: LeaderboardQuery,
) -> LeaderboardOverview | FilteredLeaderboard:
    """
    Build the requested leaderboard and its overview metrics.

    Responsibilities:
    - Validate the requesting founder.
    - Validate requested domains.
    - Determine leaderboard scope.
    - Fetch ranked candidates.
    - Calculate LabX Pulse rankings when requested.
    - Build response items and KPI metrics.
    """

    # -----------------------------------------------------
    # GET VIEWER
    # -----------------------------------------------------

    viewer = await repository.get_viewer(
        database,
        user_id,
    )

    if viewer is None:
        raise FounderNotFound

    # -----------------------------------------------------
    # VALIDATE DOMAIN FILTER
    # -----------------------------------------------------

    if query.domain and not set(query.domain).issubset(
        viewer.domains
    ):
        raise InvalidDomain

    # -----------------------------------------------------
    # DETERMINE LEADERBOARD SCOPE
    # -----------------------------------------------------

    domains = query.domain

    if domains is None and query.leaderboard_scope == "domain":
        domains = viewer.domains

    # -----------------------------------------------------
    # FETCH LEADERBOARD CANDIDATES
    # -----------------------------------------------------

    candidates: list[Candidate] = []

    if domains != [] and (
        query.level is None or query.level <= 32767
    ):
        candidates = await repository.get_candidates(
            database,
            query,
            domains,
        )

    # -----------------------------------------------------
    # CALCULATE LABX PULSE
    # -----------------------------------------------------

    activity: dict[UUID, Activity] = {}

    if candidates and query.type == "labx_pulse":

        activity = await repository.get_activity(
            database,
            [row.id for row in candidates],
            datetime.now(timezone.utc).date(),
        )

        for row in candidates:
            activity.setdefault(
                row.id,
                Activity(),
            )

        _rank_pulse(
            candidates,
            activity,
        )

    # -----------------------------------------------------
    # BUILD RESPONSE ITEMS
    # -----------------------------------------------------

    items = [
        _make_item(
            row=row,
            rank=rank,
            user_id=user_id,
            activity=activity.get(row.id),
        )
        for rank, row in enumerate(
            candidates,
            start=1,
        )
    ]

    rankings = LeaderboardRankings(
        items=items,
        total_items=len(items),
    )

    # -----------------------------------------------------
    # FILTERED LEADERBOARD RESPONSE
    # -----------------------------------------------------

    if query.is_filtered:
        return FilteredLeaderboard(
            rankings=rankings,
        )

    # -----------------------------------------------------
    # LEADERBOARD OVERVIEW RESPONSE
    # -----------------------------------------------------

    return LeaderboardOverview(
        rankings=rankings,
        kpi=LeaderboardKpi(
            ranked_founders=len(items),
            current_rank=next(
                (
                    item.rank
                    for item in items
                    if item.is_current_user
                ),
                None,
            ),
            leading_labx_score=max(
                (
                    item.points
                    for item in items
                ),
                default=0,
            ),
            your_labx_points=viewer.points,
        ),
    )
