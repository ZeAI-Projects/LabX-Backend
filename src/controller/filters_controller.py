"""Filter HTTP handling; dependencies and validation errors are shared."""

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.filter_schemas import FilterQuery, FilterResponse
from src.service import filter_service
from src.service.auth_service import AuthenticatedUser


async def get_filter_options(
    request: Request,
    database: AsyncSession,
    user: AuthenticatedUser,
    query: FilterQuery,
) -> FilterResponse:
    """Return the verified founder's requested filter data."""
    result = await filter_service.get_filter_options(database, user.id, query)
    return FilterResponse(request_id=request.state.request_id, data=result)
