"""Founder Passport HTTP handlers."""

from fastapi import Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db_session
from src.controllers.request_parsing import bounded_form, evidence_parts, json_part, validate_query
from src.models.passport_schemas import FounderPassportApplicationDetails, PassportSubmissionDetails
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.service.passport_service import PassportService
from src.utils.api_errors import ApiError, envelope


async def get_founder_passport(
    request: Request,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Read the authenticated founder's private application and Passport card."""
    validate_query(request, set())
    result = await PassportService(database).read(identity)
    # Only omit unsaved detail fields; nullable card/time fields remain present.
    payload = result.model_dump(mode="json")
    payload["application"]["details"] = result.application.details.model_dump(mode="json", exclude_unset=True)
    return envelope(request, 200, "Founder Passport retrieved successfully", payload)


async def post_founder_passport(
    request: Request,
    response: Response,
    identity: AuthenticatedUser = Depends(get_current_user),
    database: AsyncSession = Depends(get_db_session),
):
    """Draft saves return 200; accepted submissions return 202."""
    validate_query(request, set())
    async with bounded_form(
        request, {"type", "passport_details", "submission_details", "evidence_files"}
    ) as form:
        action = form.get("type")
        if action not in ("draft", "submit"):
            raise ApiError(422, "type must be draft or submit.")
        details = await json_part(
            form, "passport_details", FounderPassportApplicationDetails, required=action == "submit"
        )
        confirmation = await json_part(
            form, "submission_details", PassportSubmissionDetails, required=action == "submit"
        )
        evidence = await evidence_parts(form, identity.id)
        result = await PassportService(database).save(identity, action, details, confirmation, evidence)
    response.status_code = 200 if action == "draft" else 202
    message = (
        "Founder Passport draft saved" if action == "draft" else "Founder Passport application submitted"
    )
    return envelope(request, response.status_code, message, result)
