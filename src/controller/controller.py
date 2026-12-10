import uuid

from fastapi import Request, status
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.service import service
from src.utils.helper_utils import utc_timestamp
from src.validators.dashboard_validator import normalize_founder_id


async def get_dashboard(request: Request, database: AsyncSession) -> JSONResponse:
    """Handle the Dashboard HTTP request and build the API response."""
    user_id = normalize_founder_id(request.headers.get("x-user-id"))
    dashboard = await service.get_dashboard(database, user_id)
    if not dashboard:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": status.HTTP_200_OK,
                "message": "Dashboard retrieved successfully",
                "data": {
                    "user": None,
                    "metrics": [],
                    "project_progress": [],
                    "achievements": [],
                    "events": [],
                    "recent_activity": [],
                },
                "request_id": str(uuid.uuid4()),
                "timestamp": utc_timestamp(),
            },
        )

    user = dashboard["user"]
    assessment_completed = bool(user["assessment_completed"])
    progress = []
    for item in dashboard["project_progress"]:
        progress.append(
            {
                "project_id": str(item["project_id"]),
                "project_name": item["project_name"],
                "assessment_completed": assessment_completed,
                "roadmap_ready": bool(item["roadmap_ready"]),
                "progress_percentage": float(item["progress_percentage"] or 0),
            }
        )

    achievements = [
        {
            "achievement_id": str(item["achievement_id"]),
            "name": item["name"],
            "description": item["description"],
            "earned": bool(item["earned"]),
        }
        for item in dashboard["achievements"]
    ]

    events = [
        {
            "event_id": str(item["event_id"]),
            "title": item["title"],
            "start_date": item["start_date"].isoformat().replace("+00:00", "Z")
            if hasattr(item["start_date"], "isoformat")
            else str(item["start_date"]),
            "registration_status": str(item["registration_status"]).lower(),
        }
        for item in dashboard["events"]
    ]

    recent_activity = [
        {
            "activity_id": str(item["activity_id"]),
            "title": item["title"],
            "activity_type": str(item["activity_type"]).lower().replace(" ", "_"),
            "created_at": item["created_at"].isoformat().replace("+00:00", "Z")
            if hasattr(item["created_at"], "isoformat")
            else str(item["created_at"]),
        }
        for item in dashboard["recent_activity"]
    ]

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": status.HTTP_200_OK,
            "message": "Dashboard retrieved successfully",
            "data": {
                "user": {
                    "user_id": str(user["id"]),
                    "full_name": user["name"],
                    "role": str(user["role"]).lower(),
                },
                "metrics": [
                    {
                        "key": "labx_points",
                        "title": "LabX Points",
                        "value": str(user["labx_points"]),
                        "description": "Total points earned",
                    }
                ],
                "project_progress": progress,
                "achievements": achievements,
                "events": events,
                "recent_activity": recent_activity,
            },
            "request_id": str(uuid.uuid4()),
            "timestamp": utc_timestamp(),
        },
    )
