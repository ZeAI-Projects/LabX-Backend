"""Reusable route documentation for manually parsed request bodies."""

from src.models.common_schemas import ErrorResponse

API_ERRORS = {status: {"model": ErrorResponse} for status in (400, 401, 403, 404, 409, 413, 422, 500, 503)}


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
