import logging
from uuid import uuid4

import uvicorn
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from starlette.exceptions import HTTPException

from config import get_settings
from src.models.profile_schemas import FounderPassportApplicationRequest, ProfileUpdateRequest
from src.routes.routes import profile_router, router
from src.utils.api_errors import (
    ApiError,
    api_error_handler,
    error_response,
    http_error_handler,
    validation_error_handler,
)

app = FastAPI(title="LabX Profile & Founder Passport APIs", version="1.0.0")
app.include_router(router)
app.include_router(profile_router)
app.add_exception_handler(ApiError, api_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(HTTPException, http_error_handler)

origins = [origin.strip() for origin in get_settings().frontend_origins.split(",") if origin.strip()]
if origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "PUT", "POST"],
        allow_headers=["Authorization", "Content-Type"],
        expose_headers=["X-Request-ID"],
    )


@app.middleware("http")
async def request_context(request: Request, call_next):
    """Attach trace IDs and return safe errors without leaking SQL or credentials."""
    request.state.request_id = uuid4()
    try:
        response = await call_next(request)
    except Exception as exc:
        logging.getLogger(__name__).error(
            "Request %s failed (%s)",
            request.state.request_id,
            type(exc).__name__,
        )
        response = error_response(request, 500, "An unexpected server error occurred.")
    response.headers["X-Request-ID"] = str(request.state.request_id)
    return response


def custom_openapi():
    """Include manually parsed multipart models in interactive API documentation."""
    if app.openapi_schema is None:
        schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
        for model in (ProfileUpdateRequest, FounderPassportApplicationRequest):
            definition = model.model_json_schema(ref_template="#/components/schemas/{model}")
            schema["components"]["schemas"].update(definition.pop("$defs", {}))
            schema["components"]["schemas"][model.__name__] = definition
        if not get_settings().auth_enabled:
            for path, operations in schema["paths"].items():
                if path.startswith("/api/v1/"):
                    for operation in operations.values():
                        if isinstance(operation, dict):
                            operation.pop("security", None)
            schema["components"].pop("securitySchemes", None)
            schema["info"]["description"] = (
                "Local development mode: no token is required. "
                "All profile requests use the configured DEV_USER_ID."
            )
        app.openapi_schema = schema
    return app.openapi_schema


app.openapi = custom_openapi


if __name__ == "__main__":
    host = "0.0.0.0" if get_settings().auth_enabled else "127.0.0.1"
    uvicorn.run("main:app", host=host, port=8080, reload=True)
