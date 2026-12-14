import logging
import uuid

from fastapi import Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.schemas import EmployeeResponse
from src.service import employee_service
from src.utils.helper_utils import send_response
from src.validators.employee_validations import validate_employee_list_params

logger = logging.getLogger(__name__)


async def get_employee_details(request: Request, database: AsyncSession):
    try:
        query_params = dict(request.query_params)

        search = query_params.get("search")
        page = int(query_params.get("page", 1))
        limit = int(query_params.get("limit", 10))
        sort_by = query_params.get("sort_by", "asc")
        sort_column = query_params.get("sort_column", "first_name")

        validation_error = validate_employee_list_params(page, limit, sort_by, sort_column)
        if validation_error is not None:
            return validation_error

        offset = (page - 1) * limit
        employees = await employee_service.get_employees(
            database,
            search=search,
            offset=offset,
            limit=limit,
            sort_by=sort_by,
            sort_column=sort_column,
        )

        serialized_employees = [
            EmployeeResponse.model_validate(employee).model_dump(mode="json")
            for employee in employees
        ]
        print(f"Fetched {len(employees)} employees from the database.")
        return send_response(
            status_code=status.HTTP_200_OK,
            status_message="Employees fetched successfully",
            data=serialized_employees,
        )
    except Exception as exc:
        logger.exception("Failed to fetch employee details")
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message=f"Internal server error: {str(exc)}",
            data=None,
        )


async def get_employee_detail_by_id(employee_id: uuid.UUID, database: AsyncSession):
    try:
        employee = await employee_service.get_employee_by_id(database, employee_id)

        if employee is None:
            return send_response(
                status_code=status.HTTP_404_NOT_FOUND,
                status_message="Employee not found",
                data=None,
            )

        serialized_employee = EmployeeResponse.model_validate(employee).model_dump(mode="json")
        return send_response(
            status_code=status.HTTP_200_OK,
            status_message="Employee fetched successfully",
            data=serialized_employee,
        )
    except Exception as exc:
        logger.exception("Failed to fetch employee by ID")
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message=f"Internal server error: {str(exc)}",
            data=None,
        )