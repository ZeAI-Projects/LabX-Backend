from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
import uvicorn

from src.controllers.events_controller import events_error
from src.routes.routes import api_v1_router, router
from src.utils.helper_utils import validation_error_details


app = FastAPI()
app.include_router(router)
app.include_router(api_v1_router, prefix="/api/v1")


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    request: Request,
    exc: RequestValidationError,
):
    return events_error(
        status_code=422,
        message="Request validation failed",
        code="VALIDATION_ERROR",
        details=validation_error_details(exc.errors()),
    )


if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8080, reload=True)