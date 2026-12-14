"""Leaderboard operation from the unified OpenAPI contract."""

from fastapi import APIRouter

from src.controllers.leaderboard_controller import LeaderboardRoute, get_leaderboard
from src.models.leaderboard_schemas import LeaderboardError, LeaderboardResponse

router = APIRouter(tags=["Leaderboard"], route_class=LeaderboardRoute)
router.add_api_route(
    "/leaderboard",
    get_leaderboard,
    methods=["GET"],
    operation_id="getLeaderboard",
    summary="Get LabX or LabX Pulse founder rankings",
    response_model=LeaderboardResponse,
    # This route translates query validation failures to the specified 400.
    openapi_extra={"responses": {"422": None}},
    responses={
        400: {"model": LeaderboardError, "description": "Invalid request or query parameter."},
        401: {"model": LeaderboardError, "description": "Authentication is missing or invalid."},
        500: {"model": LeaderboardError, "description": "Unexpected server error."},
    },
)
