
import logging

import uvicorn
from fastapi import FastAPI, Request, status

from src.routes.routes import router
from src.utils.helper_utils import send_error_response


logger = logging.getLogger(__name__)

app = FastAPI(
    title="LabX API",
    version="1.0.0",
)

# Register API routes
app.include_router(router, prefix="/api/v1")


@app.exception_handler(Exception)
async def handle_unexpected_exception(request: Request, exc: Exception):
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


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8080,
        reload=True,
    )
