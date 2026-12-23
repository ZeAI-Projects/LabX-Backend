
"""Founder Passport API controller."""

import logging
import uuid

from fastapi import Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.service.auth_service import AuthenticatedUser
from src.service import passport_service
from src.utils.api_errors import envelope
from src.utils.passport_utils import parse_passport_application
from src.validators.validator import validate_query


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
# GET FOUNDER PASSPORT
# =========================================================

async def get_founder_passport(
    request: Request,
    database: AsyncSession,
) -> dict:

    validate_query(request.query_params, set())

    result = await passport_service.get_founder_passport(
        database=database,
        identity=MOCK_IDENTITY,
    )

    payload = result.model_dump(mode="json")

    payload["application"]["details"] = (
        result.application.details.model_dump(
            mode="json",
            exclude_unset=True,
        )
    )

    logger.info(
        "Founder Passport retrieved successfully. user_id=%s",
        MOCK_USER_ID,
    )

    return envelope(
        request,
        status.HTTP_200_OK,
        "Founder Passport retrieved successfully",
        payload,
    )


# =========================================================
# POST FOUNDER PASSPORT
# =========================================================

async def post_founder_passport(
    request: Request,
    response: Response,
    database: AsyncSession,
) -> dict:

    validate_query(request.query_params, set())

    # Parse multipart form data.
    action, details, confirmation, evidence = (
        await parse_passport_application(
            request=request,
            owner=MOCK_USER_ID,
        )
    )

    # Execute Passport service.
    result = await passport_service.save_founder_passport(
        database=database,
        identity=MOCK_IDENTITY,
        action=action,
        application=details,
        confirmation=confirmation,
        evidence=evidence,
    )

    if action == "draft":
        response_status = status.HTTP_200_OK
        message = "Founder Passport draft saved"
    else:
        response_status = status.HTTP_202_ACCEPTED
        message = "Founder Passport application submitted"

    response.status_code = response_status

    logger.info(
        "Founder Passport %s successfully. user_id=%s",
        action,
        MOCK_USER_ID,
    )

    return envelope(
        request,
        response_status,
        message,
        result,
    )
