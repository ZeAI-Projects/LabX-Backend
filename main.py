"""ASGI application initialization: uvicorn main:app."""

import uvicorn
from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException

from config import get_settings
from src.routes.routes import router
from src.utils.api_errors import (
    ApiError,
    FounderNotFound,
    QueryValidationError,
    api_error_handler,
    founder_not_found_handler,
    http_error_handler,
    query_validation_error_handler,
    validation_error_handler,
)
from src.utils.openapi_utils import configure_openapi
from src.utils.request_utils import request_context


def create_app() -> FastAPI:
    """Build the app without database connections, migrations, or external requests."""
    app = FastAPI(title="LabX Profile, Founder Passport, Leaderboard & Filter APIs", version="1.3.0")
    app.include_router(router)
    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(FounderNotFound, founder_not_found_handler)
    app.add_exception_handler(QueryValidationError, query_validation_error_handler)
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
    app.middleware("http")(request_context)
    configure_openapi(app)
    return app


app = create_app()

if __name__ == "__main__":
    host = "0.0.0.0" if get_settings().auth_enabled else "127.0.0.1"
    uvicorn.run("main:app", host=host, port=8080, reload=True)
