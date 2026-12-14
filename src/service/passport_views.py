"""Founder Passport read mapping; no HTTP or database operations."""

from src.models.passport_model import FounderPassport
from src.models.passport_schemas import FounderPassportApplicationDetails, FounderPassportReadData
from src.models.profile_model import User
from src.utils.dates import as_utc


def passport_view(user: User, passport: FounderPassport | None, projects: list[dict], files: list[dict]):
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
