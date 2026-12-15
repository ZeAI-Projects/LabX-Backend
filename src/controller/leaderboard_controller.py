"""Leaderboard HTTP handling; dependencies and validation errors are shared."""

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.leaderboard_schemas import LeaderboardQuery, LeaderboardResponse
from src.service import leaderboard_service
from src.service.auth_service import AuthenticatedUser


async def get_leaderboard(
    request: Request,
    database: AsyncSession,
    user: AuthenticatedUser,
    query: LeaderboardQuery,
) -> LeaderboardResponse:
    """Return the verified founder's requested leaderboard data."""
    result = await leaderboard_service.get_leaderboard(database, user.id, query)
    return LeaderboardResponse(request_id=request.state.request_id, data=result)
