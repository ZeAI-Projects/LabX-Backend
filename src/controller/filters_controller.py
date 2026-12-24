
"""Filter API controller."""

import logging
import uuid

from fastapi import Request
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.filter_schemas import FilterQuery, FilterResponse
from src.service import filter_service
from src.service.auth_service import AuthenticatedUser
from src.utils.api_errors import QueryValidationError
from src.validators.validator import (
    validate_filter_user,
    validate_scalar_parameters,
)


logger = logging.getLogger(__name__)


# =========================================================
# TEMPORARY MOCK IDENTITY - LOCAL TESTING ONLY
# =========================================================

MOCK_USER_ID = uuid.UUID(
    "31b3e1f7-b781-49d9-9139-8bc18d336eaa"
)

MOCK_USER_EMAIL = "developer@example.org"

MOCK_IDENTITY = AuthenticatedUser(
    id=MOCK_USER_ID,
    email=MOCK_USER_EMAIL,
    email_verified=True,
)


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
) -> FilterResponse:
    """Retrieve Filter options using temporary mock authentication."""

    # Validate incoming query parameters.
    query = validate_filter_query(request)

    # Validate the requested user against mock identity.
    validate_filter_user(
        query.user_uuid,
        MOCK_IDENTITY.id,
    )

    # Execute Filter service.
    result = await filter_service.get_filter_options(
        database=database,
        user_id=MOCK_IDENTITY.id,
        query=query,
    )

    logger.info(
        "Filter options retrieved successfully. user_id=%s",
        MOCK_IDENTITY.id,
    )

    # Return Filter API response.
    return FilterResponse(
        request_id=request.state.request_id,
        data=result,
    )
