import uuid
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class MissionsPercentageSplit(base):
    __tablename__ = "missions_percentage_splits"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "mission_id", "member_type_id", name="uq_missions_percentage_split"),
        CheckConstraint("percentage IS NULL OR percentage BETWEEN 0 AND 100", name="ck_missions_percentage_split"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roadmaps.id"), nullable=False)
    mission_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("missions.id"), nullable=False)
    member_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("member_types.id"), nullable=False)
    percentage: Mapped[float | None] = mapped_column(Numeric(5, 2), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
