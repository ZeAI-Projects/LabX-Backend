from fastapi import status

from src.utils.helper_utils import send_response


VALID_SORT_COLUMNS = {
    "first_name",
    "last_name",
    "email",
    "salary",
    "joining_date",
    "is_active",
}


def validate_employee_list_params(page: int, limit: int, sort_by: str, sort_column: str):
    try:
        if page < 1:
            return send_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                status_message="page must be greater than or equal to 1",
                data=None,
            )

        if limit < 1:
            return send_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                status_message="limit must be greater than or equal to 1",
                data=None,
            )

        if sort_by.lower() not in {"asc", "desc"}:
            return send_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                status_message="sort_by must be 'asc' or 'desc'",
                data=None,
            )

        if sort_column.lower() not in VALID_SORT_COLUMNS:
            return send_response(
                status_code=status.HTTP_400_BAD_REQUEST,
                status_message="Invalid sort_column",
                data=None,
            )

        return None
    except Exception as exc:
        print(f"Validation error: {str(exc)}")
        return send_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            status_message=f"Validation error: {str(exc)}",
            data=None,
        )
