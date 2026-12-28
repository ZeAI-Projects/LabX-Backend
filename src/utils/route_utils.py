"""Shared HTTP error boundary for query APIs with structured failure contracts."""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException

from src.utils.api_errors import (
    ApiError,
    FounderNotFound,
    QueryValidationError,
    query_contract,
    unexpected_error_response,
)


class QueryErrorRoute(APIRoute):
    """Keep unexpected query errors inside response middleware, including CORS."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        """Leave expected failures to the centralized application exception handlers."""
        handler = super().get_route_handler()

        async def handle(request: Request) -> Response:
            """Sanitize query failures before the middleware applies response headers."""
            if not query_contract(request):
                return await handler(request)
            try:
                return await handler(request)
            except (ApiError, FounderNotFound, QueryValidationError, RequestValidationError, HTTPException):
                raise
            except Exception as exc:
                return unexpected_error_response(request, exc)

        return handle
