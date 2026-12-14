import logging
import uuid

from fastapi import Request, status
from pydantic import ValidationError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.employee_schemas import EmployeeResponse
from src.service import employee_service
from src.utils.helper_utils import send_response
from src.validators.employee_validations import EmployeeListParams


async def get_employee_details(request: Request, database: AsyncSession):
    try:
        query_params = dict(request.query_params)

        params = EmployeeListParams.model_validate(query_params)
        search, page, limit = params.search, params.page, params.limit
        sort_by, sort_column = params.sort_by, params.sort_column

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
            EmployeeResponse.model_validate(employee).model_dump(mode="json") for employee in employees
        ]
        return send_response(
            status_code=status.HTTP_200_OK,
            status_message="Employees fetched successfully",
            data=serialized_employees,
        )
    except ValidationError:
        return send_response(status_code=400, status_message="Invalid employee query parameters", data=None)
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).error("Employee query failed (%s)", type(exc).__name__)
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message="Failed to fetch employees",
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
    except SQLAlchemyError as exc:
        logging.getLogger(__name__).error("Employee query failed (%s)", type(exc).__name__)
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message="Failed to fetch employees",
            data=None,
        )
