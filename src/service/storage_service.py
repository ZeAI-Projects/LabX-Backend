"""Bounded uploads to public profile media and private passport evidence buckets."""

import logging
from dataclasses import dataclass
from uuid import UUID, uuid4

import httpx
from starlette.datastructures import UploadFile

from config import Settings, get_settings
from src.utils.api_errors import ApiError

logger = logging.getLogger(__name__)
MIB = 1024 * 1024
FILE_SIGNATURES = {
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
    "application/pdf": (b"%PDF-", ".pdf"),
}


@dataclass(frozen=True)
class PreparedUpload:
    """Validated bytes with a server-assigned storage path."""

    content: bytes
    content_type: str
    object_path: str
    evidence: bool


async def prepare_upload(file: UploadFile, owner: UUID, evidence: bool) -> PreparedUpload:
    """Limit bytes and inspect the file signature independently of its filename."""
    allowed = (
        FILE_SIGNATURES
        if evidence
        else {key: value for key, value in FILE_SIGNATURES.items() if key.startswith("image/")}
    )
    if file.content_type not in allowed:
        raise ApiError(422, "Unsupported file type. Use JPEG/PNG images or PDF evidence.")
    limit = MIB if evidence else 5 * MIB
    content = await file.read(limit + 1)
    if len(content) > limit:
        raise ApiError(422, "Evidence files may be at most 1 MiB; profile images at most 5 MiB.")
    signature, extension = allowed[file.content_type]
    if not content.startswith(signature):
        raise ApiError(422, "The file contents do not match its declared type.")
    return PreparedUpload(content, file.content_type, f"{owner}/{uuid4()}{extension}", evidence)


class StorageService:
    """Track new uploads so failed database transactions can compensate safely."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self.uploaded: list[tuple[str, str]] = []

    def headers(self) -> dict[str, str]:
        """Keep elevated storage credentials exclusively on the server."""
        key = self.settings.storage_server_key
        if not key or not self.settings.supabase_url:
            raise ApiError(503, "File storage is not configured.")
        headers = {"apikey": key}
        if not key.startswith("sb_secret_"):
            headers["Authorization"] = f"Bearer {key}"
        return headers

    async def upload(self, file: PreparedUpload) -> str:
        """Return an opaque evidence reference or a public profile-image URL."""
        headers = self.headers()
        headers.update({"Content-Type": file.content_type, "x-upsert": "false"})
        bucket = (
            self.settings.passport_evidence_bucket if file.evidence else self.settings.profile_media_bucket
        )
        root = str(self.settings.supabase_url).rstrip("/")
        # Track before the request: a timeout can occur after the server stored the object.
        self.uploaded.append((bucket, file.object_path))
        try:
            async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
                response = await client.post(
                    f"{root}/storage/v1/object/{bucket}/{file.object_path}",
                    headers=headers,
                    content=file.content,
                )
        except httpx.RequestError as exc:
            raise ApiError(503, "File storage is unavailable.") from exc
        if not response.is_success:
            raise ApiError(503, "The file could not be stored.")
        if file.evidence:
            return file.object_path
        return f"{root}/storage/v1/object/public/{bucket}/{file.object_path}"

    async def rollback_uploads(self) -> None:
        """Delete only objects created by this failed operation; retain older files."""
        if not self.uploaded:
            return
        root = str(self.settings.supabase_url).rstrip("/")
        async with httpx.AsyncClient(timeout=self.settings.http_timeout_seconds) as client:
            for bucket, path in self.uploaded:
                try:
                    response = await client.request(
                        "DELETE",
                        f"{root}/storage/v1/object/{bucket}",
                        headers=self.headers(),
                        json={"prefixes": [path]},
                    )
                    if not response.is_success:
                        logger.error("Upload rollback failed for generated object %s", path)
                except httpx.RequestError:
                    logger.error("Storage unavailable during upload rollback for %s", path)
