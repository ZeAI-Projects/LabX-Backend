import uuid
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class EmployeeResponse(BaseModel):
    employee_id: uuid.UUID
    first_name: str
    last_name: str | None
    email: str
    salary: Decimal | None
    joining_date: date | None
    is_active: bool

    model_config = ConfigDict(from_attributes=True)
