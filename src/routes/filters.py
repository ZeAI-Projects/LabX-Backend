"""Filter option operation from the unified OpenAPI contract."""

from fastapi import APIRouter

from src.controllers.filters_controller import FilterRoute, get_filter_options
from src.models.common_schemas import GeneralErrorResponse
from src.models.filter_schemas import FilterResponse

router = APIRouter(tags=["Filters"], route_class=FilterRoute)
router.add_api_route(
    "/filter", get_filter_options, methods=["GET"],
    operation_id="getFilterOptions", summary="Get selectable filter and project options",
    response_model=FilterResponse,
    description=(
        "Return permitted dropdown choices for Roadmap, Leaderboard, Events and Achievements, "
        "plus shared project/profile selectors. Scope, domain and stage only narrow leaderboard levels. "
        "The interface supplies all/clear choices; dates and search belong to listing requests."
    ),
    openapi_extra={"responses": {"422": None}},
    responses={
        400: {"model": GeneralErrorResponse, "description": "Invalid request or query parameter."},
        401: {"model": GeneralErrorResponse, "description": "Authentication is missing or invalid."},
        500: {"model": GeneralErrorResponse, "description": "Unexpected server error."},
    },
)
