
"""Founder Passport draft and submission service."""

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
    validate_passport_action,
    validate_passport_submission,
    validate_retained_evidence,
)


# --------------------------------------------------
# FOUNDER PASSPORT
# --------------------------------------------------

async def get_current_passport(
    database: AsyncSession,
    user_id: UUID,
) -> FounderPassport | None:
    """
    Retrieve the current active Passport record.

    Historical records are retained. Ambiguous or inactive
    records require administrative reconciliation.
    """

    records = await passport_repository.get_passports(
        database,
        user_id,
    )

    active_records = [
        record
        for record in records
        if record.is_active
    ]

    if len(active_records) > 1:
        raise ApiError(
            409,
            "Multiple active Passport records require administrative reconciliation.",
        )

    if active_records:
        return active_records[0]

    if records:
        raise ApiError(
            409,
            "An inactive Passport record requires administrative reconciliation.",
        )

    return None


# --------------------------------------------------
# GET FOUNDER PASSPORT
# --------------------------------------------------

async def get_founder_passport(
    database: AsyncSession,
    identity: AuthenticatedUser,
    *,
    storage: StorageService | None = None,
) -> FounderPassportReadData:
    """
    Retrieve the authenticated founder's Passport information,
    application details, linked projects and evidence files.
    """

    storage = storage or StorageService()

    user = await require_founder(
        database,
        identity.id,
    )

    passport = await get_current_passport(
        database,
        user.id,
    )

    projects = await founder_repository.get_projects(
        database,
        user.id,
    )

    evidence_files = []

    if passport:
        workflow = (
            passport.application_details or {}
        ).get("_workflow", {})

        evidence_names = workflow.get(
            "evidence_names",
            {},
        )

        for reference in passport.document_urls or []:
            download_url = await storage.signed_evidence_url(
                reference,
                user.id,
            )

            evidence_files.append(
                {
                    "reference": reference,
                    "file_name": evidence_names.get(
                        reference,
                        reference.rsplit("/", 1)[-1],
                    ),
                    "download_url": download_url,
                }
            )

    return passport_view(
        user,
        passport,
        projects,
        evidence_files,
    )


# --------------------------------------------------
# SAVE FOUNDER PASSPORT
# --------------------------------------------------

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
    """
    Save a Passport draft or submit an application.

    Existing application IDs are preserved during updates.
    Database changes are performed within a transaction.
    Uploaded objects are rolled back if the transaction fails.
    """

    # Validate the action independently.
    validate_passport_action(action)

    # Convert submitted application details into a dictionary.
    patch = (
        application.model_dump(
            mode="json",
            exclude_unset=True,
        )
        if application is not None
        else {}
    )

    # Store explicit applicant confirmation.
    if confirmation is not None:
        patch["applicant_confirmation"] = (
            confirmation.applicant_confirmation
        )

    storage = storage or StorageService()

    try:
        async with database.begin():

            # Lock the founder row to prevent concurrent application creation.
            await founder_repository.lock_owner(
                database,
                identity.id,
            )

            user = await require_founder(
                database,
                identity.id,
            )

            passport = await get_current_passport(
                database,
                user.id,
            )

            # Prevent ordinary founder updates to issued or approved Passports.
            if user.has_founder_passport or (
                passport
                and (
                    passport.is_issued
                    or passport.application_status in {
                        "APPROVED",
                        "REVOKED",
                    }
                )
            ):
                raise ApiError(
                    409,
                    "Issued, approved or revoked Passports require administrative review.",
                )

            # Create the first application only when no record exists.
            if passport is None:
                passport = FounderPassport(
                    user_id=user.id,
                    application_number=1,
                    application_details={},
                    document_urls=[],
                    created_at=database_now(),
                    created_by=user.id,
                )

                founder_repository.add(
                    database,
                    passport,
                )

            # --------------------------------------------------
            # MERGE EXISTING AND REQUESTED APPLICATION DETAILS
            # --------------------------------------------------

            existing_details = (
                passport.application_details or {}
            )

            validation_details = {
                **existing_details,
                **patch,
            }

            # If evidence references are omitted or null,
            # existing Passport documents remain available.
            requested_references = patch.get(
                "evidence_file_references",
            )

            if requested_references is None:
                validation_details["evidence_file_references"] = list(
                    passport.document_urls or []
                )

            # --------------------------------------------------
            # VALIDATE COMPLETE SUBMISSION BEFORE UPLOADING
            # --------------------------------------------------

            validate_passport_submission(
                action,
                validation_details,
                confirmation,
                identity.email_verified,
                evidence,
            )

            # --------------------------------------------------
            # MERGE DETAILS AND PROCESS EVIDENCE
            # --------------------------------------------------

            details = await apply_passport_details(
                database,
                storage,
                passport,
                patch,
                evidence,
            )

            # --------------------------------------------------
            # UPDATE APPLICATION STATUS
            # --------------------------------------------------

            passport.application_status = (
                "DRAFT"
                if action == "draft"
                else "PENDING"
            )

            # Clear previous reviewer decisions when the founder
            # saves or resubmits an editable application.
            passport.admin_id = None
            passport.review_feedback = None
            passport.interview_at = None
            passport.interview_held_at = None
            passport.interview_status = None

            # --------------------------------------------------
            # RECORD APPLICATION WORKFLOW EVENT
            # --------------------------------------------------

            record_event(
                passport,
                details,
                (
                    "DRAFT_SAVED"
                    if action == "draft"
                    else "APPLICATION_SUBMITTED"
                ),
                (
                    "Founder Passport draft saved"
                    if action == "draft"
                    else "Founder Passport application submitted for review"
                ),
            )

            await founder_repository.flush(
                database,
            )

        return FounderPassportActionResult(
            user_id=identity.id,
        )

    except IntegrityError as exc:
        await storage.rollback_uploads()

        raise ApiError(
            409,
            "Passport changes conflict with an existing application.",
        ) from exc

    except Exception:
        await storage.rollback_uploads()
        raise


# --------------------------------------------------
# APPLY PASSPORT DETAILS AND EVIDENCE
# --------------------------------------------------

async def apply_passport_details(
    database: AsyncSession,
    storage: StorageService,
    passport: FounderPassport,
    details: dict,
    uploads: list[PreparedUpload],
) -> dict:
    """
    Merge Passport application details and process evidence.

    Only previously uploaded, owner-held evidence references
    can be retained.
    """

    existing_details = passport.application_details or {}

    merged = {
        **existing_details,
        **details,
    }

    # --------------------------------------------------
    # LINKED PROJECT VALIDATION
    # --------------------------------------------------

    project_id = merged.get(
        "linked_project_id",
    )

    if project_id is not None:
        if not await founder_repository.owns_project(
            database,
            passport.user_id,
            UUID(str(project_id)),
        ):
            raise ApiError(
                403,
                "The linked project must be an active roadmap owned by you.",
            )

    # --------------------------------------------------
    # RETAINED EVIDENCE VALIDATION
    # --------------------------------------------------

    existing_references = list(
        passport.document_urls or []
    )

    # If references are omitted or null, preserve existing files.
    # An explicitly supplied empty list clears retained files.
    requested_references = details.get(
        "evidence_file_references",
    )

    retained_references = (
        list(requested_references)
        if requested_references is not None
        else existing_references
    )

    validate_retained_evidence(
        existing_references,
        retained_references,
        uploads,
    )

    # --------------------------------------------------
    # EVIDENCE METADATA
    # --------------------------------------------------

    workflow = dict(
        merged.get("_workflow", {}),
    )

    stored_sizes = workflow.get(
        "evidence_sizes",
        {},
    )

    stored_names = workflow.get(
        "evidence_names",
        {},
    )

    # Legacy files without stored size metadata are treated
    # conservatively as having reached the per-file size limit.
    evidence_sizes = {
        reference: stored_sizes.get(
            reference,
            MIB,
        )
        for reference in retained_references
    }

    evidence_names = {
        reference: name
        for reference, name in stored_names.items()
        if reference in retained_references
    }

    validate_evidence_size(
        list(evidence_sizes.values()),
        uploads,
    )

    # --------------------------------------------------
    # UPLOAD NEW EVIDENCE
    # --------------------------------------------------

    references = list(
        retained_references,
    )

    for file in uploads:
        reference = await storage.upload(
            file,
        )

        references.append(reference)

        evidence_sizes[reference] = len(
            file.content,
        )

        evidence_names[reference] = file.file_name

    # --------------------------------------------------
    # UPDATE STORED DETAILS
    # --------------------------------------------------

    workflow["evidence_sizes"] = evidence_sizes
    workflow["evidence_names"] = evidence_names

    merged["evidence_file_references"] = references
    merged["_workflow"] = workflow

    # Keep the database document_urls column synchronized
    # with the evidence references stored in application_details.
    passport.document_urls = references

    return merged
