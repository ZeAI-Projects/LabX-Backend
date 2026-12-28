import uuid
from sqlalchemy import Boolean, ForeignKey, String, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class GuildUser(base):
    __tablename__ = "guild_users"
    __table_args__ = (UniqueConstraint("guild_id", "user_id", name="uq_guild_users_guild_user"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    guild_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("guilds.id"), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    guild_role: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'MEMBER'"))
    membership_status: Mapped[str] = mapped_column(String(25), nullable=False, server_default=text("'APPROVED'"))
    is_removed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
