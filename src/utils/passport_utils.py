
"""Founder Passport request parsing, response mapping and workflow helpers."""

import logging
from uuid import UUID

from fastapi import Request

from src.models.base import database_now
from src.models.passport_model import FounderPassport
from src.models.passport_schemas import (
    FounderPassportApplicationDetails,
    FounderPassportReadData,
    PassportSubmissionDetails,
    PassportTimelineEvent,
)
from src.models.profile_model import User
from src.models.upload_model import PreparedUpload
from src.utils.api_errors import utc_now
from src.utils.dates import as_utc
from src.utils.request_utils import bounded_form, json_part
from src.validators.validator import (
    evidence_parts,
    validate_passport_action,
)


logger = logging.getLogger(__name__)


# =========================================================
# FOUNDER PASSPORT REQUEST PARSING
# =========================================================

async def parse_passport_application(
    request: Request,
    owner: UUID,
) -> tuple[
    str,
    FounderPassportApplicationDetails | None,
    PassportSubmissionDetails | None,
    list[PreparedUpload],
]:
    """
    Parse and validate Founder Passport multipart request data.

    Supported fields:
        type
        passport_details
        submission_details
        evidence_files
    """

    async with bounded_form(
        request,
        {
            "type",
            "passport_details",
            "submission_details",
            "evidence_files",
        },
    ) as form:

        action = validate_passport_action(
            form.get("type"),
        )

        application_details = await json_part(
            form,
            "passport_details",
            FounderPassportApplicationDetails,
            required=action == "submit",
        )

        submission_details = await json_part(
            form,
            "submission_details",
            PassportSubmissionDetails,
            required=action == "submit",
        )

        evidence_files = await evidence_parts(
            form,
            owner,
        )

        return (
            action,
            application_details,
            submission_details,
            evidence_files,
        )


# =========================================================
# FOUNDER PASSPORT RESPONSE MAPPING
# =========================================================

def passport_view(
    user: User,
    passport: FounderPassport | None,
    projects: list[dict],
    files: list[dict],
) -> FounderPassportReadData:
    """
    Construct the Founder Passport response.

    Internal workflow information and storage references
    are not exposed as application detail fields.
    """

    stored_details = (
        passport.application_details or {}
        if passport
        else {}
    )

    workflow = stored_details.get(
        "_workflow",
        {},
    )

    allowed_fields = (
        set(FounderPassportApplicationDetails.model_fields)
        - {"evidence_file_references"}
    )

    application_details = {
        key: value
        for key, value in stored_details.items()
        if key in allowed_fields | {"applicant_confirmation"}
    }

    # Return evidence metadata separately from storage references.
    if passport:
        application_details["evidence_files"] = files

    # --------------------------------------------------
    # APPLICATION STATUS MAPPING
    # --------------------------------------------------

    application_status = "not_applied"

    if passport:
        status_mapping = {
            "DRAFT": "draft",
            "PENDING": "submitted",
            "APPROVED": "approved",
            "REJECTED": "rejected",
            "REVOKED": "renewal_due",
        }

        application_status = status_mapping.get(
            passport.application_status,
            "not_applied",
        )

        if passport.application_status == "PENDING":

            if passport.interview_held_at:
                application_status = "interview_complete"

            elif passport.interview_at:
                application_status = "interview_scheduled"

            elif passport.admin_id:
                application_status = "under_review"

    # --------------------------------------------------
    # PASSPORT ISSUANCE
    # --------------------------------------------------

    passport_issued = bool(
        passport
        and passport.is_issued
        and passport.application_status == "APPROVED"
    )

    # --------------------------------------------------
    # TIMELINE VALIDATION
    # --------------------------------------------------

    valid_events = []

    for event in workflow.get("timeline", []):
        try:
            valid_events.append(
                PassportTimelineEvent.model_validate(event)
            )

        except Exception:
            logger.warning(
                "Ignoring malformed Founder Passport timeline event."
            )

    timeline = sorted(
        valid_events,
        key=lambda event: event.timestamp,
        reverse=True,
    )

    # --------------------------------------------------
    # DRAFT SAVED TIMESTAMP
    # --------------------------------------------------

    draft_saved_at = workflow.get(
        "draft_saved_at",
    )

    if not draft_saved_at:
        draft_saved_at = next(
            (
                event.timestamp
                for event in timeline
                if event.event == "DRAFT_SAVED"
            ),
            None,
        )

    # --------------------------------------------------
    # SUBMITTED TIMESTAMP
    # --------------------------------------------------

    submitted_at = workflow.get(
        "submitted_at",
    )

    # Compatibility with older stored workflow data.
    if not submitted_at:
        submitted_at = workflow.get(
            "submission_timestamp",
        )

    if not submitted_at:
        submitted_at = next(
            (
                event.timestamp
                for event in timeline
                if event.event == "APPLICATION_SUBMITTED"
            ),
            None,
        )

    # --------------------------------------------------
    # RESPONSE
    # --------------------------------------------------

    return FounderPassportReadData(
        passport_information={
            "display_name": user.name,
            "user_name": user.username,
            "passport_issued": passport_issued,
            "passport_number": None,
            "issued_at": (
                as_utc(passport.issued_at)
                if passport_issued
                else None
            ),
        },

        application={
            "status": application_status,
            "cycle": (
                passport.application_number
                if passport
                else 1
            ),
            "details": application_details,

            "linked_project_options": [
                {
                    "project_id": project["project_uuid"],
                    "project_name": project["project_name"],
                }
                for project in projects
            ],
        },

        application_time={
            "draft_saved_at": draft_saved_at,
            "submitted_at": submitted_at,
            "timeline": timeline,
        },
    )


# =========================================================
# FOUNDER PASSPORT WORKFLOW
# =========================================================

def record_event(
    passport: FounderPassport,
    details: dict,
    event: str,
    description: str,
) -> None:
    """
    Record a Passport workflow event.

    Stores timeline data in application_details._workflow.
    Updates the database audit timestamps.
    """

    workflow = dict(
        details.get("_workflow", {}),
    )

    current_timestamp = utc_now()

    timestamp_string = current_timestamp.isoformat()

    timeline = [
        *workflow.get("timeline", []),
        {
            "event": event,
            "description": description,
            "status": "COMPLETED",
            "timestamp": timestamp_string,
        },
    ]

    workflow["timeline"] = timeline

    if event == "APPLICATION_SUBMITTED":
        workflow["submitted_at"] = timestamp_string

    elif event == "DRAFT_SAVED":
        workflow["draft_saved_at"] = timestamp_string

    details["_workflow"] = workflow

    passport.application_details = details
    passport.modified_at = database_now()
    passport.modified_by = passport.user_id
