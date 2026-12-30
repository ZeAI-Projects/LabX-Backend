import enum
import uuid

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, text
from sqlalchemy.dialects.postgresql import ENUM, UUID
from sqlalchemy.orm import Mapped, mapped_column

from database import base
from src.models.base import ER_ENUM, database_now


class UserRole(str, enum.Enum):
    FOUNDER = "FOUNDER"
    MENTOR = "MENTOR"
    INVESTOR = "INVESTOR"


class VerificationStatus(str, enum.Enum):
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"


USER_ROLE_ENUM = ENUM(
    UserRole,
    name="user_role_enum",
    create_type=False,
    values_callable=lambda enum_type: [member.value for member in enum_type],
)


class User(base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("labx_points >= 0", name="ck_users_labx_points_nonnegative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    admin_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    username: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    role: Mapped[UserRole] = mapped_column(
        USER_ROLE_ENUM,
        nullable=False,
        server_default=text("'FOUNDER'"),
    )
    avatar_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_status: Mapped[str | None] = mapped_column(ER_ENUM, nullable=True)
    verified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    has_founder_passport: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    otp_value: Mapped[str | None] = mapped_column(String(10), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    otp_at: Mapped[object | None] = mapped_column(DateTime(timezone=True), nullable=True)
    labx_points: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("0"))
    assessment_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
    created_at: Mapped[object] = mapped_column(DateTime(timezone=False), default=database_now, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    modified_at: Mapped[object | None] = mapped_column(DateTime(timezone=False), nullable=True)
    modified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
 