import uuid
from sqlalchemy import Boolean, CheckConstraint, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class Achievement(base):
    __tablename__ = "achievements"
    __table_args__ = (
        UniqueConstraint("achievement_name", name="uq_achievements_name"),
        CheckConstraint("reward_points >= 0", name="ck_achievements_reward_points_nonnegative"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    achievement_name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    badge_icon_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    criteria: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'"))
    reward_points: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
