import uuid
from datetime import datetime

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Shared standardized API error response."""

    status: int
    message: str
    error: str
    request_id: uuid.UUID
    timestamp: datetime
