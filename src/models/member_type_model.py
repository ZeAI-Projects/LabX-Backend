import uuid
from sqlalchemy import Boolean, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base
from src.models.base import database_now
from sqlalchemy import DateTime

class MemberType(base):
    __tablename__ = "member_types"
    __table_args__ = (UniqueConstraint("member_type_name", name="uq_member_types_name"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    member_type_name: Mapped[str] = mapped_column(String(100), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), server_default=text("NOW()"), nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
