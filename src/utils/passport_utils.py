"""Founder Passport parsing, response mapping and workflow metadata helpers."""

from uuid import UUID

from fastapi import Request

from src.models.base import database_now
from src.models.passport_model import FounderPassport
from src.models.passport_schemas import (
    FounderPassportApplicationDetails,
    FounderPassportReadData,
    PassportSubmissionDetails,
)
from src.models.profile_model import User
from src.models.upload_model import PreparedUpload
from src.utils.api_errors import utc_now
from src.utils.dates import as_utc
from src.utils.request_utils import bounded_form, json_part
from src.validators.validator import evidence_parts, validate_passport_action


async def parse_passport_application(
    request: Request, owner: UUID
) -> tuple[
    str, FounderPassportApplicationDetails | None, PassportSubmissionDetails | None, list[PreparedUpload]
]:
    """Read all bounded multipart parts and close their handles before storage access."""
    async with bounded_form(
        request, {"type", "passport_details", "submission_details", "evidence_files"}
    ) as form:
        action = validate_passport_action(form.get("type"))
        details = await json_part(
            form, "passport_details", FounderPassportApplicationDetails, required=action == "submit"
        )
        confirmation = await json_part(
            form, "submission_details", PassportSubmissionDetails, required=action == "submit"
        )
        evidence = await evidence_parts(form, owner)
        return action, details, confirmation, evidence


def passport_view(
    user: User, passport: FounderPassport | None, projects: list[dict], files: list[dict]
) -> FounderPassportReadData:
    """Expose saved fields and newest-first history, keeping internal metadata private."""
    stored = (passport.application_details or {}) if passport else {}
    workflow = stored.get("_workflow", {})
    fields = set(FounderPassportApplicationDetails.model_fields) - {"evidence_file_references"}
    details = {key: value for key, value in stored.items() if key in fields | {"applicant_confirmation"}}
    if passport:
        details["evidence_files"] = files
    status = "not_applied"
    if passport:
        status = {
            "DRAFT": "draft",
            "PENDING": "submitted",
            "APPROVED": "approved",
            "REJECTED": "rejected",
            "REVOKED": "renewal_due",
        }[passport.application_status]
        if passport.application_status == "PENDING":
            if passport.interview_held_at:
                status = "interview_complete"
            elif passport.interview_at:
                status = "interview_scheduled"
            elif passport.admin_id:
                status = "under_review"
    issued = bool(passport and passport.is_issued and passport.application_status == "APPROVED")
    timeline = sorted(workflow.get("timeline", []), key=lambda event: event["timestamp"], reverse=True)
    draft_time = workflow.get("draft_saved_at")
    if not draft_time:
        draft_time = next(
            (event["timestamp"] for event in timeline if event["event"].startswith("DRAFT_")), None
        )
    return FounderPassportReadData(
        passport_information={
            "display_name": user.name,
            "user_name": user.username,
            "passport_issued": issued,
            "passport_number": None,
            "issued_at": as_utc(passport.issued_at) if issued else None,
        },
        application={
            "status": status,
            "cycle": passport.application_number if passport else 1,
            "details": details,
            "linked_project_options": [
                {"project_id": project["project_uuid"], "project_name": project["project_name"]}
                for project in projects
            ],
        },
        application_time={
            "draft_saved_at": draft_time,
            "submitted_at": workflow.get("submission_timestamp"),
            "timeline": timeline,
        },
    )


def record_event(passport: FounderPassport, details: dict, event: str, description: str) -> None:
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
