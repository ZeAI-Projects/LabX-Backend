"""Additional read-only ER 1.13 projection needed by the Pulse leaderboard."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from database.database import base


class UserQuest(base):
    """An active nonblank quest response supplies activity on its creation date."""

    __tablename__ = "user_quests"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True)
    user_uuid: Mapped[UUID] = mapped_column(Uuid)
    user_quest_description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
