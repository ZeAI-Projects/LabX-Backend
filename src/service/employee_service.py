import uuid

from sqlalchemy.orm import Session

from src.repository import employee_repository


def get_employees(
    database: Session,
    search: str | None = None,
    offset: int = 0,
    limit: int = 10,
    sort_by: str = "asc",
    sort_column: str = "first_name",
):
    try:
        return employee_repository.get_all_employees(
            database,
            search=search,
            offset=offset,
            limit=limit,
            sort_by=sort_by,
            sort_column=sort_column,
        )
    except Exception as exc:
        print(f"Service error: {str(exc)}")
        raise RuntimeError(f"Error fetching employees: {str(exc)}") from exc


def get_employee_by_id(
    database: Session,
    employee_id: uuid.UUID
):
    try:
        return employee_repository.get_employee_by_id(
            database,
            employee_id
        )
    except Exception as exc:
        print(f"Service error: {str(exc)}")
        raise RuntimeError(f"Error fetching employee: {str(exc)}") from exc