"""Validate Filter requests and wrap service results in the HTTP contract."""

from fastapi import Request
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.filter_schemas import FilterQuery, FilterResponse
from src.service import filter_service
from src.service.auth_service import AuthenticatedUser
from src.utils.api_errors import QueryValidationError
from src.validators.validator import validate_filter_user, validate_scalar_parameters


def validate_filter_query(request: Request) -> FilterQuery:
    """Parse the query payload and return validated Filter parameters."""
    params = request.query_params
    validate_scalar_parameters(params, FilterQuery.model_fields, first_only=True)
    payload: dict[str, object] = dict(params)
    if "domain" in params:
        payload["domain"] = params.getlist("domain")
    try:
        return FilterQuery.model_validate(payload)
    except ValidationError as exc:
        raise QueryValidationError([
            {"field": ".".join(str(part) for part in issue["loc"]), "reason": issue["msg"]}
            for issue in exc.errors(include_input=False)
        ]) from exc


async def get_filter_options(
    request: Request,
    database: AsyncSession,
    user: AuthenticatedUser,
) -> FilterResponse:
    """Validate the incoming request, call the service, and build the response."""
    query = validate_filter_query(request)
    validate_filter_user(query.user_uuid, user.id)
    result = await filter_service.get_filter_options(database=database, user_id=user.id, query=query)
    return FilterResponse(request_id=request.state.request_id, data=result)
