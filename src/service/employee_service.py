import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from src.repository import employee_repository


async def get_employees(
    database: AsyncSession,
    search: str | None = None,
    offset: int = 0,
    limit: int = 10,
    sort_by: str = "asc",
    sort_column: str = "first_name",
):
    return await employee_repository.get_all_employees(
        database,
        search=search,
        offset=offset,
        limit=limit,
        sort_by=sort_by,
        sort_column=sort_column,
    )


async def get_employee_by_id(database: AsyncSession, employee_id: uuid.UUID):
    return await employee_repository.get_employee_by_id(database, employee_id)
