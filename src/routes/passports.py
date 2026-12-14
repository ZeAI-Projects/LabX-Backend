"""Founder Passport read and upsert routes."""

from fastapi import APIRouter

from src.controllers.passports_controller import get_founder_passport, post_founder_passport
from src.models.common_schemas import ApiResponse
from src.models.passport_schemas import FounderPassportActionResult, FounderPassportReadData
from src.routes.contracts import API_ERRORS, request_body

router = APIRouter(tags=["Founder Passport"])
router.add_api_route(
    "/founder-passport",
    get_founder_passport,
    methods=["GET"],
    response_model=ApiResponse[FounderPassportReadData],
    responses=API_ERRORS,
    response_model_exclude_unset=True,
    operation_id="getFounderPassport",
    summary="Get the signed-in founder's Passport and application",
)
router.add_api_route(
    "/founder-passport",
    post_founder_passport,
    methods=["POST"],
    response_model=ApiResponse[FounderPassportActionResult],
    responses={**API_ERRORS, 202: {"model": ApiResponse[FounderPassportActionResult]}},
    operation_id="saveFounderPassport",
    summary="Save a draft or submit a Founder Passport",
    description="Send type as a plain multipart field. Drafts may be partial. Submissions require "
    "passport_details with legal_name, contact_email, country and founder_story; "
    "submission_details.applicant_confirmation must be true, and at least one new or retained "
    "evidence file is required. Existing draft, pending and rejected records are updated in place. "
    "Approved, issued, revoked or ambiguous historical records return 409.",
    openapi_extra=request_body(
        "FounderPassportApplicationRequest", ["passport_details", "submission_details"]
    ),
)
