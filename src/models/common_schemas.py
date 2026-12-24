"""Shared validation rules and API envelopes."""

from datetime import datetime
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from src.utils.api_errors import utc_now

Count = Annotated[int, Field(ge=0)]
Percent = Annotated[int, Field(ge=0, le=100)]
BinaryFile = Annotated[str, Field(json_schema_extra={"format": "binary"})]


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    @model_validator(mode="after")
    def reject_disallowed_nulls(self):
        """Omission preserves a value; null is allowed only for clearable fields."""
        nullable = getattr(type(self), "nullable_fields", frozenset())
        for name in self.model_fields_set:
            if getattr(self, name) is None and name not in nullable:
                raise ValueError(f"{name} cannot be null")
        return self


class ResponseModel(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


DataType = TypeVar("DataType")


class ApiResponse(ResponseModel, Generic[DataType]):
    status: int
    message: str
    data: DataType
    request_id: UUID
    timestamp: datetime


class ErrorResponse(ResponseModel):
    status: int
    message: str
    error: str
    request_id: UUID
    timestamp: datetime


class ResponseMetadata(BaseModel):
    request_id: UUID
    timestamp: datetime = Field(default_factory=utc_now)


class ErrorDetail(BaseModel):
    field: str
    reason: str


class ErrorInfo(BaseModel):
    code: str
    details: list[ErrorDetail] = Field(default_factory=list)


class GeneralErrorResponse(ResponseMetadata):
    """String-status envelope used by the unified collection contracts."""

    status: Literal["error"] = "error"
    message: str
    error: ErrorInfo
