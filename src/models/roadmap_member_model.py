import uuid
from sqlalchemy import Boolean, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class RoadmapMember(base):
    __tablename__ = "roadmap_members"
    __table_args__ = (
        UniqueConstraint("roadmap_id", "user_id", name="uq_roadmap_members_roadmap_user"),
        UniqueConstraint("id", "roadmap_id", name="uq_roadmap_members_id_roadmap"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    roadmap_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("roadmaps.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    member_type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("member_types.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
