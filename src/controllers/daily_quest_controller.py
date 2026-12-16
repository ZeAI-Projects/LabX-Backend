
import uuid
from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.daily_quest_schemas import (
    DailyQuestCompletionRequest,
    DailyQuestCompletionResponse,
    DailyQuestListResponse,
)
from src.services import daily_quest_service
from src.utils.helper_utils import utc_timestamp


# Development mock user ID
MOCK_USER_ID = uuid.UUID("31b3e1f7-b781-49d9-9139-8bc18d336eaa")


async def get_daily_quests(
    database: AsyncSession,
) -> JSONResponse:
    """Build the Daily Quest list response from service data."""

    quests: list[dict[str, Any]] = (
        await daily_quest_service.list_daily_quests(database)
    )

    response = DailyQuestListResponse(
        status=200,
        message="Daily quests retrieved",
        data={"quests": quests},
        request_id=uuid.uuid4(),
        timestamp=utc_timestamp(),
    )

    return JSONResponse(
        status_code=200,
        content=jsonable_encoder(response),
    )


async def submit_daily_quest(
    database: AsyncSession,
    request: DailyQuestCompletionRequest,
) -> JSONResponse:
    """Submit a founder's answer and build the accepted response envelope."""

    await daily_quest_service.submit_daily_quest(
        database=database,
        user_id=MOCK_USER_ID,
        quest_uuid=request.quest_uuid,
        quest_description=request.quest_description,
    )

    response = DailyQuestCompletionResponse(
        status=200,
        message="Quest response accepted.",
        data={},
        request_id=uuid.uuid4(),
        timestamp=utc_timestamp(),
    )

    return JSONResponse(
        status_code=200,
        content=jsonable_encoder(response),
    )
