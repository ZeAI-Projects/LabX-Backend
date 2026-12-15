"""Founder Passport HTTP handlers."""

from fastapi import Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import passport_service
from src.service.auth_service import AuthenticatedUser
from src.utils.api_errors import envelope
from src.utils.passport_utils import parse_passport_application
from src.validators.validator import validate_query


async def get_founder_passport(
    request: Request,
    database: AsyncSession,
    identity: AuthenticatedUser,
) -> dict:
    """Read the authenticated founder's private application and Passport card."""
    validate_query(request.query_params, set())
    result = await passport_service.get_founder_passport(database, identity)
    # Only omit unsaved detail fields; nullable card/time fields remain present.
    payload = result.model_dump(mode="json")
    payload["application"]["details"] = result.application.details.model_dump(mode="json", exclude_unset=True)
    return envelope(request, 200, "Founder Passport retrieved successfully", payload)


async def post_founder_passport(
    request: Request,
    response: Response,
    database: AsyncSession,
    identity: AuthenticatedUser,
) -> dict:
    """Draft saves return 200; accepted submissions return 202."""
    validate_query(request.query_params, set())
    action, details, confirmation, evidence = await parse_passport_application(request, identity.id)
    result = await passport_service.save_founder_passport(
        database, identity, action, details, confirmation, evidence
    )
    response.status_code = 200 if action == "draft" else 202
    message = (
        "Founder Passport draft saved" if action == "draft" else "Founder Passport application submitted"
    )
    return envelope(request, response.status_code, message, result)
