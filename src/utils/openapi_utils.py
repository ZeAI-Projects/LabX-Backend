"""Reusable route documentation for manually parsed request bodies."""

from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi
from pydantic import BaseModel

from config import get_settings
from src.models.common_schemas import ErrorResponse
from src.models.passport_schemas import FounderPassportApplicationRequest
from src.models.profile_schemas import ProfileMultipartRequest, ProfileUpdateRequest

API_ERRORS = {status: {"model": ErrorResponse} for status in (400, 401, 403, 404, 409, 413, 422, 500, 503)}


def query_parameters(model: type[BaseModel]) -> list[dict]:
    """Document scalar/list query fields validated manually by a controller."""
    schema = model.model_json_schema()
    return [
        {
            "name": name,
            "in": "query",
            "required": name in schema.get("required", []),
            "description": field.get("description", ""),
            "schema": field,
        }
        for name, field in schema["properties"].items()
    ]


def request_body(multipart_model: str, json_parts: list[str], json_model: str | None = None) -> dict:
    """Describe supported transports without loading or modifying the source YAML at runtime."""
    content = {
        "multipart/form-data": {
            "schema": {"$ref": f"#/components/schemas/{multipart_model}"},
            "encoding": {part: {"contentType": "application/json"} for part in json_parts},
        }
    }
    if json_model:
        content["application/json"] = {"schema": {"$ref": f"#/components/schemas/{json_model}"}}
    return {"requestBody": {"required": True, "content": content}}


def configure_openapi(app: FastAPI) -> None:
    """Include manually parsed body models and reflect explicit local no-auth mode."""

    def custom_openapi() -> dict:
        """Generate and cache the public contract without contacting external services."""
        if app.openapi_schema is None:
            schema = get_openapi(title=app.title, version=app.version, routes=app.routes)
            for model in (ProfileUpdateRequest, ProfileMultipartRequest, FounderPassportApplicationRequest):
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
                    "Local development mode: requests use the existing founder identified by DEV_USER_ID."
                )
            app.openapi_schema = schema
        return app.openapi_schema

    app.openapi = custom_openapi
