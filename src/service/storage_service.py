
"""Storage client and compensation for public avatars and private evidence."""

import logging
import re
from uuid import UUID

import httpx

from config import Settings, get_settings
from src.models.upload_model import PreparedUpload
from src.utils.api_errors import ApiError

logger = logging.getLogger(__name__)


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
        headers.update({
            "Content-Type": file.content_type,
            "x-upsert": "false",
        })

        bucket = (
            self.settings.passport_evidence_bucket
            if file.evidence
            else self.settings.profile_media_bucket
        )

        root = str(self.settings.supabase_url).rstrip("/")

        # Track before request so a timeout can be compensated safely.
        self.uploaded.append((bucket, file.object_path))

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.http_timeout_seconds
            ) as client:

                response = await client.post(
                    f"{root}/storage/v1/object/{bucket}/{file.object_path}",
                    headers=headers,
                    content=file.content,
                )

        except httpx.RequestError as exc:
            logger.exception(
                "SUPABASE STORAGE NETWORK ERROR | Bucket: %s | Path: %s",
                bucket,
                file.object_path,
            )
            raise ApiError(
                503,
                "File storage is unavailable."
            ) from exc

        if not response.is_success:
            logger.error(
                "SUPABASE STORAGE UPLOAD FAILED | "
                "Status: %s | Response: %s | Bucket: %s | Path: %s",
                response.status_code,
                response.text[:2000],
                bucket,
                file.object_path,
            )

            raise ApiError(
                503,
                "The file could not be stored."
            )

        logger.info(
            "SUPABASE STORAGE UPLOAD SUCCESS | Bucket: %s | Path: %s",
            bucket,
            file.object_path,
        )

        if file.evidence:
            return file.object_path

        return (
            f"{root}/storage/v1/object/public/"
            f"{bucket}/{file.object_path}"
        )

    async def rollback_uploads(self) -> None:
        """Delete only objects created by this failed operation."""

        if not self.uploaded:
            return

        root = str(self.settings.supabase_url).rstrip("/")

        async with httpx.AsyncClient(
            timeout=self.settings.http_timeout_seconds
        ) as client:

            for bucket, path in self.uploaded:
                try:
                    response = await client.request(
                        "DELETE",
                        f"{root}/storage/v1/object/{bucket}",
                        headers=self.headers(),
                        json={"prefixes": [path]},
                    )

                    if not response.is_success:
                        logger.error(
                            "SUPABASE STORAGE ROLLBACK FAILED | "
                            "Status: %s | Response: %s | Bucket: %s | Path: %s",
                            response.status_code,
                            response.text[:2000],
                            bucket,
                            path,
                        )
                    else:
                        logger.info(
                            "SUPABASE STORAGE ROLLBACK SUCCESS | "
                            "Bucket: %s | Path: %s",
                            bucket,
                            path,
                        )

                except httpx.RequestError:
                    logger.exception(
                        "SUPABASE STORAGE ROLLBACK NETWORK ERROR | "
                        "Bucket: %s | Path: %s",
                        bucket,
                        path,
                    )

    async def signed_evidence_url(
        self,
        reference: str,
        owner: UUID,
    ) -> str:
        """Sign an owner-scoped private file for five minutes."""

        if not re.fullmatch(
            re.escape(str(owner)) + r"/[A-Za-z0-9_-][A-Za-z0-9_.-]*",
            reference,
        ):
            raise ApiError(
                409,
                "Stored evidence reference is not valid for this founder."
            )

        root = str(self.settings.supabase_url).rstrip("/")
        bucket = self.settings.passport_evidence_bucket
        headers = self.headers()

        try:
            async with httpx.AsyncClient(
                timeout=self.settings.http_timeout_seconds
            ) as client:

                response = await client.post(
                    f"{root}/storage/v1/object/sign/{bucket}/{reference}",
                    headers=headers,
                    json={"expiresIn": 300},
                )

        except httpx.RequestError as exc:
            logger.exception(
                "SUPABASE SIGNED URL NETWORK ERROR | Reference: %s",
                reference,
            )
            raise ApiError(
                503,
                "File storage is unavailable."
            ) from exc

        if not response.is_success:
            logger.error(
                "SUPABASE SIGNED URL FAILED | "
                "Status: %s | Response: %s | Bucket: %s",
                response.status_code,
                response.text[:2000],
                bucket,
            )

            raise ApiError(
                503,
                "Evidence download links are unavailable."
            )

        try:
            signed = response.json()["signedURL"]

            if (
                not isinstance(signed, str)
                or not signed.startswith(f"/object/sign/{bucket}/")
            ):
                raise ValueError("Unexpected signed URL")

        except (ValueError, KeyError, TypeError) as exc:
            logger.exception(
                "INVALID SUPABASE SIGNED URL RESPONSE"
            )
            raise ApiError(
                503,
                "Evidence download links are unavailable."
            ) from exc

        return f"{root}/storage/v1{signed}"
