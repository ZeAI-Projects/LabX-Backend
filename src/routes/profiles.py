"""Profile routes from the unified OpenAPI, restricted to ER-backed editing."""

from fastapi import APIRouter

from src.controllers.profiles_controller import get_profile, put_profile
from src.models.common_schemas import ApiResponse
from src.models.profile_schemas import ProfileReadData
from src.routes.contracts import API_ERRORS, request_body

router = APIRouter(tags=["Profile"])
router.add_api_route(
    "/profiles",
    get_profile,
    methods=["GET"],
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Get own or another founder profile",
)
router.add_api_route(
    "/profiles",
    put_profile,
    methods=["PUT"],
    response_model=ApiResponse[ProfileReadData],
    responses=API_ERRORS,
    summary="Update the authenticated founder Profile",
    description="ER 1.13 supports display_name and avatar edits. Username and email are "
    "read-only. Fields without ER storage return 422. Passport drafts use POST /founder-passport.",
    openapi_extra=request_body("ProfileMultipartRequest", ["profile"], "ProfileUpdateRequest"),
)
