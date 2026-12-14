import logging
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import employee_repository

logger = logging.getLogger(__name__)


async def get_employees(
    database: AsyncSession,
    search: str | None = None,
    offset: int = 0,
    limit: int = 10,
    sort_by: str = "asc",
    sort_column: str = "first_name",
):
    try:
        return await employee_repository.get_all_employees(
            database,
            search=search,
            offset=offset,
            limit=limit,
            sort_by=sort_by,
            sort_column=sort_column,
        )
    except Exception as exc:
        logger.exception("Failed to fetch employees")
        raise RuntimeError(f"Error fetching employees: {str(exc)}") from exc


async def get_employee_by_id(
    database: AsyncSession,
    employee_id: uuid.UUID
):
    try:
        return await employee_repository.get_employee_by_id(
            database,
            employee_id
        )
    except Exception as exc:
        logger.exception("Failed to fetch employee by ID")
        raise RuntimeError(f"Error fetching employee: {str(exc)}") from exc