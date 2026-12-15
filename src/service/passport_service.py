"""Transactional Founder Passport draft and submission workflow."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.passport_model import FounderPassport
from src.models.passport_schemas import (
    FounderPassportActionResult,
    FounderPassportApplicationDetails,
    FounderPassportReadData,
    PassportSubmissionDetails,
)
from src.models.upload_model import PreparedUpload
from src.repository import founder_repository, passport_repository
from src.service.auth_service import AuthenticatedUser
from src.service.founder_service import require_founder
from src.service.storage_service import StorageService
from src.utils.api_errors import ApiError
from src.utils.passport_utils import passport_view, record_event
from src.validators.validator import (
    MIB,
    validate_evidence_size,
    validate_passport_submission,
    validate_retained_evidence,
)


async def get_current_passport(database: AsyncSession, user_id: UUID) -> FounderPassport | None:
    """Select the existing record without silently discarding historical applications."""
    records = await passport_repository.get_passports(database, user_id)
    active = [record for record in records if record.is_active]
    if len(active) > 1:
        raise ApiError(409, "Multiple active Passport records require administrative reconciliation.")
    if active:
        return active[0]
    if records:
        raise ApiError(409, "An inactive Passport record requires administrative reconciliation.")
    return None


async def get_founder_passport(
    database: AsyncSession, identity: AuthenticatedUser, *, storage: StorageService | None = None
) -> FounderPassportReadData:
    """Return private application details only for the authenticated founder."""
    storage = storage or StorageService()
    user = await require_founder(database, identity.id)
    passport = await get_current_passport(database, user.id)
    projects = await founder_repository.get_projects(database, user.id)
    files = []
    if passport:
        workflow = (passport.application_details or {}).get("_workflow", {})
        names = workflow.get("evidence_names", {})
        for reference in passport.document_urls or []:
            url = await storage.signed_evidence_url(reference, user.id)
            files.append(
                {
                    "reference": reference,
                    "file_name": names.get(reference, reference.rsplit("/", 1)[-1]),
                    "download_url": url,
                }
            )
    return passport_view(user, passport, projects, files)


async def save_founder_passport(
    database: AsyncSession,
    identity: AuthenticatedUser,
    action: str,
    application: FounderPassportApplicationDetails | None,
    confirmation: PassportSubmissionDetails | None,
    evidence: list[PreparedUpload],
    *,
    storage: StorageService | None = None,
) -> FounderPassportActionResult:
    """Serialize insert/update per founder, preserving the existing application ID."""
    patch = application.model_dump(mode="json", exclude_unset=True) if application else {}
    validate_passport_submission(action, patch, confirmation, identity.email_verified, evidence)
    if confirmation:
        patch["applicant_confirmation"] = confirmation.applicant_confirmation
    storage = storage or StorageService()
    try:
        async with database.begin():
            await founder_repository.lock_owner(database, identity.id)
            user = await require_founder(database, identity.id)
            passport = await get_current_passport(database, user.id)
            if user.has_founder_passport or (
                passport and (passport.is_issued or passport.application_status in {"APPROVED", "REVOKED"})
            ):
                raise ApiError(409, "Issued, approved or revoked Passports require administrative review.")
            if passport is None:
                passport = FounderPassport(
                    user_id=user.id,
                    application_number=1,
                    application_details={},
                    document_urls=[],
                    created_by=user.id,
                )
                founder_repository.add(database, passport)
            details = await apply_passport_details(database, storage, passport, patch, evidence)
            passport.application_status = "DRAFT" if action == "draft" else "PENDING"
            # Resubmitting restarts review; stale reviewer decisions must not survive it.
            passport.admin_id = None
            passport.review_feedback = None
            passport.interview_at = None
            passport.interview_held_at = None
            passport.interview_status = None
            record_event(
                passport,
                details,
                "DRAFT_SAVED" if action == "draft" else "APPLICATION_SUBMITTED",
                "Founder Passport draft saved"
                if action == "draft"
                else "Founder Passport application submitted for review",
            )
            await founder_repository.flush(database)
        return FounderPassportActionResult(user_id=identity.id)
    except IntegrityError as exc:
        await storage.rollback_uploads()
        raise ApiError(409, "Passport changes conflict with an existing application.") from exc
    except Exception:
        await storage.rollback_uploads()
        raise


async def apply_passport_details(
    database: AsyncSession,
    storage: StorageService,
    passport: FounderPassport,
    details: dict,
    uploads: list[PreparedUpload],
) -> dict:
    """Merge a draft and permit only retained, owner-held evidence references."""
    merged = {**(passport.application_details or {}), **details}
    project_id = merged.get("linked_project_id")
    if project_id and not await founder_repository.owns_project(database, passport.user_id, UUID(project_id)):
        raise ApiError(403, "The linked project must be an active roadmap owned by you.")
    existing = passport.document_urls or []
    retained = details.get("evidence_file_references", existing)
    validate_retained_evidence(existing, retained, uploads)
    workflow = dict(merged.get("_workflow", {}))
    # Legacy files without metadata conservatively count as the maximum per-file size.
    sizes = {key: workflow.get("evidence_sizes", {}).get(key, MIB) for key in retained}
    names = {key: value for key, value in workflow.get("evidence_names", {}).items() if key in retained}
    validate_evidence_size(list(sizes.values()), uploads)
    references = list(retained)
    for file in uploads:
        reference = await storage.upload(file)
        references.append(reference)
        sizes[reference] = len(file.content)
        names[reference] = file.file_name
    workflow["evidence_sizes"] = sizes
    workflow["evidence_names"] = names
    merged["evidence_file_references"] = references
    merged["_workflow"] = workflow
    passport.document_urls = references
    return merged
