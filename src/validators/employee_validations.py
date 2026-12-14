"""Typed legacy list query validation, independent of HTTP response construction."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class EmployeeListParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    search: str | None = Field(default=None, max_length=200)
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=10, ge=1, le=100)
    sort_by: Literal["asc", "desc"] = "asc"
    sort_column: Literal["first_name", "last_name", "email", "salary", "joining_date", "is_active"] = (
        "first_name"
    )

    @field_validator("sort_by", "sort_column", mode="before")
    @classmethod
    def normalize_sort(cls, value):
        """Preserve the original case-insensitive sort parameter behavior."""
        return value.lower() if isinstance(value, str) else value
