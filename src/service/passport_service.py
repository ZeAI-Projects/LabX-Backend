"""Transactional Founder Passport draft and submission workflow."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.base import database_now
from src.models.passport_model import FounderPassport
from src.models.passport_schemas import (
    FounderPassportActionResult,
    FounderPassportApplicationDetails,
    FounderPassportReadData,
    PassportSubmissionDetails,
)
from src.repository.passport_repository import PassportRepository
from src.service.auth_service import AuthenticatedUser
from src.service.founder_service import require_founder
from src.service.passport_views import passport_view
from src.service.storage_service import MIB, PreparedUpload, StorageService
from src.utils.api_errors import ApiError, utc_now


class PassportService:
    def __init__(self, session: AsyncSession, storage: StorageService | None = None):
        self.session = session
        self.repository = PassportRepository(session)
        self.storage = storage or StorageService()

    async def current_passport(self, user_id: UUID) -> FounderPassport | None:
        """Select the existing record without silently discarding historical applications."""
        records = await self.repository.get_passports(user_id)
        active = [record for record in records if record.is_active]
        if len(active) > 1:
            raise ApiError(409, "Multiple active Passport records require administrative reconciliation.")
        if active:
            return active[0]
        if records:
            raise ApiError(409, "An inactive Passport record requires administrative reconciliation.")
        return None

    async def read(self, identity: AuthenticatedUser) -> FounderPassportReadData:
        """Return private application details only for the authenticated founder."""
        user = await require_founder(self.repository, identity.id)
        passport = await self.current_passport(user.id)
        projects = await self.repository.get_projects(user.id)
        files = []
        if passport:
            workflow = (passport.application_details or {}).get("_workflow", {})
            names = workflow.get("evidence_names", {})
            for reference in passport.document_urls or []:
                url = await self.storage.signed_evidence_url(reference, user.id)
                files.append(
                    {
                        "reference": reference,
                        "file_name": names.get(reference, reference.rsplit("/", 1)[-1]),
                        "download_url": url,
                    }
                )
        return passport_view(user, passport, projects, files)

    async def save(
        self,
        identity: AuthenticatedUser,
        action: str,
        application: FounderPassportApplicationDetails | None,
        confirmation: PassportSubmissionDetails | None,
        evidence: list[PreparedUpload],
    ) -> FounderPassportActionResult:
        """Serialize insert/update per founder, preserving the existing application ID."""
        if action not in {"draft", "submit"}:
            raise ApiError(422, "type must be draft or submit.")
        patch = application.model_dump(mode="json", exclude_unset=True) if application else {}
        if action == "submit":
            if not identity.email_verified:
                raise ApiError(403, "Verify your account email before submitting an application.")
            required = ("legal_name", "contact_email", "country", "founder_story")
            missing = [field for field in required if not patch.get(field)]
            if missing or not confirmation or confirmation.applicant_confirmation is not True:
                raise ApiError(
                    422,
                    "Submission requires legal_name, contact_email, country, founder_story "
                    "and explicit applicant confirmation.",
                )
            if not evidence and not patch.get("evidence_file_references"):
                raise ApiError(422, "Submission requires at least one uploaded or retained evidence file.")
        if confirmation:
            patch["applicant_confirmation"] = confirmation.applicant_confirmation
        try:
            async with self.session.begin():
                await self.repository.lock_owner(identity.id)
                user = await require_founder(self.repository, identity.id)
                passport = await self.current_passport(user.id)
                if user.has_founder_passport or (
                    passport
                    and (passport.is_issued or passport.application_status in {"APPROVED", "REVOKED"})
                ):
                    raise ApiError(
                        409, "Issued, approved or revoked Passports require administrative review."
                    )
                if passport is None:
                    passport = FounderPassport(
                        user_id=user.id,
                        application_number=1,
                        application_details={},
                        document_urls=[],
                        created_by=user.id,
                    )
                    self.repository.add(passport)
                details = await self.apply_passport_details(passport, patch, evidence)
                passport.application_status = "DRAFT" if action == "draft" else "PENDING"
                # Resubmitting restarts review; stale reviewer decisions must not survive it.
                passport.admin_id = None
                passport.review_feedback = None
                passport.interview_at = None
                passport.interview_held_at = None
                passport.interview_status = None
                self.record_event(
                    passport,
                    details,
                    "DRAFT_SAVED" if action == "draft" else "APPLICATION_SUBMITTED",
                    "Founder Passport draft saved"
                    if action == "draft"
                    else "Founder Passport application submitted for review",
                )
                await self.repository.flush()
            return FounderPassportActionResult(user_id=identity.id)
        except IntegrityError as exc:
            await self.storage.rollback_uploads()
            raise ApiError(409, "Passport changes conflict with an existing application.") from exc
        except Exception:
            await self.storage.rollback_uploads()
            raise

    async def apply_passport_details(
        self,
        passport: FounderPassport,
        details: dict,
        uploads: list[PreparedUpload],
    ) -> dict:
        """Merge a draft and permit only retained, owner-held evidence references."""
        merged = {**(passport.application_details or {}), **details}
        project_id = merged.get("linked_project_id")
        if project_id and not await self.repository.owns_project(passport.user_id, UUID(project_id)):
            raise ApiError(403, "The linked project must be an active roadmap owned by you.")
        existing = passport.document_urls or []
        retained = details.get("evidence_file_references", existing)
        if len(retained) != len(set(retained)) or any(reference not in existing for reference in retained):
            raise ApiError(
                422, "Evidence references must come from this passport's previously uploaded files."
            )
        if len(retained) + len(uploads) > 3:
            raise ApiError(422, "A passport may contain at most three evidence files.")
        workflow = dict(merged.get("_workflow", {}))
        # Legacy files without metadata conservatively count as the maximum per-file size.
        sizes = {key: workflow.get("evidence_sizes", {}).get(key, MIB) for key in retained}
        names = {key: value for key, value in workflow.get("evidence_names", {}).items() if key in retained}
        if sum(sizes.values()) + sum(len(file.content) for file in uploads) > 2 * MIB:
            raise ApiError(422, "Combined evidence files may be at most 2 MiB.")
        references = list(retained)
        for file in uploads:
            reference = await self.storage.upload(file)
            references.append(reference)
            sizes[reference] = len(file.content)
            names[reference] = file.file_name
        workflow["evidence_sizes"] = sizes
        workflow["evidence_names"] = names
        merged["evidence_file_references"] = references
        merged["_workflow"] = workflow
        passport.document_urls = references
        return merged

    def record_event(self, passport: FounderPassport, details: dict, event: str, description: str) -> None:
        """Persist submission time and timeline inside the ER's application JSON."""
        workflow = dict(details.get("_workflow", {}))
        now = utc_now().isoformat()
        workflow["timeline"] = [
            *workflow.get("timeline", []),
            {
                "event": event,
                "description": description,
                "status": "COMPLETED",
                "timestamp": now,
            },
        ]
        if event == "APPLICATION_SUBMITTED":
            workflow["submission_timestamp"] = now
        else:
            workflow["draft_saved_at"] = now
        details["_workflow"] = workflow
        passport.application_details = details
        passport.modified_at = database_now()
        passport.modified_by = passport.user_id
