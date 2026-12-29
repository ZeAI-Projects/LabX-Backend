
"""Filter API controller."""

import logging
import uuid

from fastapi import Request
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.filter_schemas import FilterQuery, FilterResponse
from src.service import filter_service
from src.utils.api_errors import QueryValidationError
from src.validators.validator import (
    validate_filter_user,
    validate_scalar_parameters,
)

logger = logging.getLogger(__name__)


# =========================================================
# VALIDATE FILTER QUERY
# =========================================================

def validate_filter_query(
    request: Request,
) -> FilterQuery:
    """Parse and validate incoming Filter query parameters."""

    params = request.query_params

    validate_scalar_parameters(
        params,
        FilterQuery.model_fields,
        first_only=True,
    )

    payload: dict[str, object] = dict(params)

    if "domain" in params:
        payload["domain"] = params.getlist("domain")

    try:
        return FilterQuery.model_validate(payload)

    except ValidationError as exc:
        raise QueryValidationError(
            [
                {
                    "field": ".".join(
                        str(part) for part in issue["loc"]
                    ),
                    "reason": issue["msg"],
                }
                for issue in exc.errors(include_input=False)
            ]
        ) from exc


# =========================================================
# GET FILTER OPTIONS
# =========================================================

async def get_filter_options(
    request: Request,
    database: AsyncSession,
    user_id: uuid.UUID,
) -> FilterResponse:
    """Retrieve Filter options for the authenticated user."""

    # Validate incoming query parameters.
    query = validate_filter_query(request)

    # Validate requested user against authenticated identity.
    validate_filter_user(
        query.user_uuid,
        user_id,
    )

    # Execute Filter service.
    result = await filter_service.get_filter_options(
        database=database,
        user_id=user_id,
        query=query,
    )

    logger.info(
        "Filter options retrieved successfully. user_id=%s",
        user_id,
    )

    # Return Filter API response.
    return FilterResponse(
        request_id=request.state.request_id,
        data=result,
    )
