import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
import uvicorn
from fastapi import FastAPI, Request, status

from config import get_settings
from src.routes.routes import router
from src.utils.api_errors import ApiError, api_error_handler
from src.utils.helper_utils import send_error_response


logger = logging.getLogger(__name__)

app = FastAPI(
    title="LabX API",
    version="1.0.0",
)
app.include_router(router, prefix="/api/v1")
app.add_exception_handler(ApiError, api_error_handler)


@app.exception_handler(Exception)
async def handle_unexpected_exception(
    request: Request,
    exc: Exception,
) -> JSONResponse:
    """Return a consistent response for uncaught application exceptions."""
    logger.exception(
        "Unhandled exception while processing %s %s",
        request.method,
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return send_error_response(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        message="Internal Server Error",
        error="An unexpected error occurred",
        error_code="INTERNAL_SERVER_ERROR",
    )


def custom_openapi() -> dict[str, Any]:
    """Build the OpenAPI schema with the application's bearer-token schemes."""
    if app.openapi_schema is not None:
        return app.openapi_schema

    openapi_schema = get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )
    components = openapi_schema.setdefault("components", {})
    security_schemes = components.setdefault("securitySchemes", {})
    security_schemes.setdefault(
        "bearerAuth",
        {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Use the LabX access token returned at sign-in or token refresh.",
        },
    )
    security_schemes.setdefault(
        "refreshTokenAuth",
        {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "Use the LabX refresh token to obtain a new token pair.",
        },
    )
    if not get_settings().auth_enabled:
        for operations in openapi_schema.get("paths", {}).values():
            for operation in operations.values():
                if isinstance(operation, dict):
                    operation.pop("security", None)
        components.pop("securitySchemes", None)
    app.openapi_schema = openapi_schema
    return app.openapi_schema


app.openapi = custom_openapi


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
    )
