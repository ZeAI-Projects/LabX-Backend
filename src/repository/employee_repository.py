import logging
import uuid

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee_model import Employee

logger = logging.getLogger(__name__)


async def get_all_employees(
    database: AsyncSession,
    search: str | None = None,
    offset: int = 0,
    limit: int = 10,
    sort_by: str = "asc",
    sort_column: str = "first_name",
) -> list[Employee]:
    try:
        query = select(Employee)

        if search:
            search_value = f"%{search}%"
            query = query.where(
                or_(
                    Employee.first_name.ilike(search_value),
                    Employee.last_name.ilike(search_value),
                    Employee.email.ilike(search_value),
                )
            )

        sort_map = {
            "first_name": Employee.first_name,
            "last_name": Employee.last_name,
            "email": Employee.email,
            "salary": Employee.salary,
            "joining_date": Employee.joining_date,
            "is_active": Employee.is_active,
        }

        column = sort_map.get(sort_column.lower(), Employee.first_name)
        query = query.order_by(column.asc() if sort_by.lower() == "asc" else column.desc())

        query = query.offset(offset).limit(limit)
        result = await database.execute(query)
        return result.scalars().all()
    except Exception as exc:
        logger.exception("Failed to fetch employees")
        raise RuntimeError(f"Repository error while fetching employees: {str(exc)}") from exc


async def get_employee_by_id(
    database: AsyncSession,
    employee_id: uuid.UUID
) -> Employee | None:
    try:
        query = select(Employee).where(Employee.employee_id == employee_id)
        result = await database.execute(query)
        return result.scalars().first()
    except Exception as exc:
        logger.exception("Failed to fetch employee by ID")
        raise RuntimeError(f"Repository error while fetching employee: {str(exc)}") from exc