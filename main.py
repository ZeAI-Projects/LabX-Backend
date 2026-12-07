from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.utils import get_openapi
from fastapi.responses import JSONResponse
import uvicorn

from src.routes.routes import router
from src.utils.achievements_errors import (
    AuthenticationRequiredError,
    build_error_response,
)


app = FastAPI()
app.include_router(router)


def build_openapi_schema() -> dict[str, object]:
    """Build OpenAPI without FastAPI's 422s for translated Achievements errors."""
    if app.openapi_schema:
        return app.openapi_schema
    schema = get_openapi(
        title=app.title,
        version=app.version,
        routes=app.routes,
    )
    for path, methods in schema.get("paths", {}).items():
        if path.startswith("/api/v1/achievements"):
            for operation in methods.values():
                operation.get("responses", {}).pop("422", None)
    app.openapi_schema = schema
    return schema


app.openapi = build_openapi_schema


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request,
    exception: RequestValidationError,
) -> JSONResponse:
    """Format invalid Achievements query and path parameters as Swagger 400s."""
    if request.url.path.startswith("/api/v1/achievements"):
        return build_error_response(
            request=request,
            status_code=400,
            error="Invalid query parameters",
            message="Bad Request",
            error_code="BAD_REQUEST",
        )
    return JSONResponse(
        status_code=422,
        content={"detail": exception.errors()},
    )


@app.exception_handler(AuthenticationRequiredError)
async def handle_missing_founder_authentication(
    request: Request,
    exception: AuthenticationRequiredError,
) -> JSONResponse:
    """Return a Swagger-shaped 401 when founder authentication is unavailable."""
    return build_error_response(
        request=request,
        status_code=401,
        error="Authentication is required or the token is invalid.",
        message="Unauthorized",
        error_code="UNAUTHORIZED",
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)