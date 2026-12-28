import uuid
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Numeric, String, Text, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from database import base

class RubricMatrix(base):
    __tablename__ = "rubric_matrix"
    __table_args__ = (
        CheckConstraint("max_score = 100", name="ck_rubric_matrix_max_score"),
        CheckConstraint("weight_percentage BETWEEN 0 AND 100", name="ck_rubric_matrix_weight"),
    )
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    rubric_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("rubrics.id"), nullable=False)
    criterion_name: Mapped[str] = mapped_column(String(150), nullable=False)
    criterion_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    max_score: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False, server_default=text("100"))
    weight_percentage: Mapped[float] = mapped_column(Numeric(5, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("TRUE"))
