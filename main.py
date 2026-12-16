import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from sqlalchemy.exc import DBAPIError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse
import uvicorn

from src.routes.routes import router
from src.utils.helper_utils import (
    get_or_create_request_id,
    log_sanitized_exception,
    send_api_response,
)


logger = logging.getLogger(__name__)
app = FastAPI()
app.include_router(router, prefix="/api/v1")


def _operation_name(request: Request) -> str:
    """Return the registered route name or a safe fallback."""
    route = request.scope.get("route")
    return getattr(route, "name", "unmatched route")


@app.exception_handler(RequestValidationError)
async def request_validation_error_handler(
    request: Request,
    _exc: RequestValidationError,
) -> JSONResponse:
    """Return the existing sanitized 400 response for request validation errors."""
    request_id = get_or_create_request_id(request)
    logger.warning(
        "Request validation failed operation=%s error_count=%d request_id=%s",
        _operation_name(request),
        len(_exc.errors()),
        request_id,
    )
    return send_api_response(
        status_code=400,
        message="Bad Request",
        error="Invalid request parameters.",
    )


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(
    request: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    """Map HTTP exceptions to the existing public response contract."""
    request_id = get_or_create_request_id(request)
    logger.info(
        "HTTP request rejected operation=%s status_code=%d request_id=%s",
        _operation_name(request),
        exc.status_code,
        request_id,
    )
    if exc.status_code == 405:
        return send_api_response(
            status_code=400,
            message="Bad Request",
            error="Invalid HTTP method.",
        )
    if exc.status_code == 404:
        return send_api_response(
            status_code=404,
            message="Not Found",
            error="The requested resource was not found.",
        )
    if exc.status_code in (401, 429, 500):
        return send_api_response(
            status_code=exc.status_code,
            message={
                401: "Unauthorized",
                429: "Too Many Requests",
                500: "Internal Server Error",
            }[exc.status_code],
            error="The request could not be completed.",
        )
    return send_api_response(
        status_code=400,
        message="Bad Request",
        error="The request could not be completed.",
    )


@app.exception_handler(DBAPIError)
async def database_error_handler(
    request: Request,
    exc: DBAPIError,
) -> JSONResponse:
    """Log database failures safely and return a sanitized 500 response."""
    request_id = get_or_create_request_id(request)
    log_sanitized_exception(
        logger, f"Database operation {_operation_name(request)}", request_id, exc
    )
    return send_api_response(
        status_code=500,
        message="Internal Server Error",
        error="A database failure prevented the request from being completed.",
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Log unexpected failures and return a sanitized 500 response."""
    request_id = get_or_create_request_id(request)
    log_sanitized_exception(
        logger, f"Application operation {_operation_name(request)}", request_id, exc
    )
    return send_api_response(
        status_code=500,
        message="Internal Server Error",
        error="An unexpected internal error occurred.",
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)