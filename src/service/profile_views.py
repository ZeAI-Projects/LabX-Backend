"""Map persisted ER records to the public Profile/Founder Passport contract."""

from datetime import datetime, timezone

from src.models.profile_model import FounderPassport, User
from src.models.profile_schemas import (
    FounderPassportData,
    FounderPassportDataFields,
    ProfileSection,
)

PASSPORT_FIELDS = frozenset(FounderPassportDataFields.model_fields)


def as_utc(value: datetime | None) -> datetime | None:
    """Interpret ER timestamps as UTC and retain explicit offsets."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def passport_sections(details: dict, submitted: bool = False) -> dict[str, bool]:
    """Define four completion sections; a complete unsubmitted draft reaches 75%."""
    return {
        "identity": all(details.get(key) for key in ("legal_name", "contact_email", "city", "country")),
        "founder_story": bool(details.get("founder_story")),
        "evidence": bool(details.get("portfolio_evidence_url") or details.get("evidence_file_references")),
        "review_submission": submitted and details.get("applicant_confirmation") is True,
    }


def profile_view(
    user: User,
    current: bool,
    projects: list[dict],
    achievements: list,
    completed_missions: int,
) -> ProfileSection:
    """Allowlist public identity fields and keep full details available to the owner."""
    details = {
        "user_uuid": user.id,
        "display_name": user.name,
        "role": user.role.title(),
        "user_name": user.username,
        "avatar_url": user.avatar_url,
        "has_founder_passport": user.has_founder_passport,
    }
    overview = {}
    if current:
        details["email"] = user.email
        # Fields without an ER source retain the contract's null/empty defaults.
        earned = [
            {
                "achievement_id": str(achievement.id),
                "achievement_name": achievement.achievement_name,
                "description": achievement.description or "",
                "icon_url": achievement.badge_icon_url,
                "earned_at": as_utc(awarded_at),
            }
            for achievement, awarded_at in achievements
        ]
        overview.update(
            {
                "kpis": {
                    "projects_count": len(projects),
                    "completed_missions": completed_missions,
                    "earned_badges": len(earned),
                    "labx_points": user.labx_points,
                },
                "projects": projects,
                "project_progression": projects,
                "achievements": {"total_achievements": len(earned), "earned_achievements": earned},
            }
        )
    return ProfileSection(
        profile_type="current_user" if current else "external_user",
        profile_details=details,
        overview=overview,
    )


def passport_view(
    user: User,
    passport: FounderPassport | None,
    current: bool,
    projects: list[dict],
) -> FounderPassportData:
    """Return a stable default and prevent application/reviewer data leaking to others."""
    issued = bool(passport and passport.is_issued and passport.application_status == "APPROVED")
    # Only an issued passport is public. Draft/rejection state is private.
    status = "APPROVED" if issued else "NOT_STARTED"
    if current and passport:
        status = "SUBMITTED" if passport.application_status == "PENDING" else passport.application_status
    preview = {
        "display_name": user.name,
        "user_name": user.username,
        "avatar_url": user.avatar_url,
        "passport_status": status,
        "passport_issued": issued,
        "issued_at": as_utc(passport.issued_at) if issued else None,
    }
    response = FounderPassportData(
        founder_id=str(user.id),
        passport_status=status,
        passport_preview=preview,
        passport_issued=issued,
        issued_at=preview["issued_at"],
    )
    if not current:
        return response
    response.identity_verified = user.verification_status == "APPROVED"
    response.linked_project_options = [
        {"project_id": project["project_uuid"], "project_name": project["project_name"]}
        for project in projects
    ]
    if passport is None:
        response.missing_sections = list(passport_sections({}))
        return response
    details = {
        key: value for key, value in (passport.application_details or {}).items() if key in PASSPORT_FIELDS
    }
    details["evidence_file_references"] = passport.document_urls or []
    workflow = (passport.application_details or {}).get("_workflow", {})
    submitted = passport.application_status != "DRAFT"
    sections = passport_sections(details, submitted)
    response.passport_id = str(passport.id)
    response.draft_status = None if submitted else "SAVED"
    response.submission_status = "SUBMITTED" if submitted else "NOT_SUBMITTED"
    response.submission_timestamp = workflow.get("submission_timestamp") if submitted else None
    response.review_status = passport.application_status if submitted else "NOT_SUBMITTED"
    response.completion_percent = sum(sections.values()) * 25
    response.missing_sections = [key for key, complete in sections.items() if not complete]
    response.passport_details = details if submitted else None
    response.draft_details = None if submitted else details
    response.timeline = workflow.get("timeline", [])
    reviewed = passport.application_status in {"APPROVED", "REJECTED", "REVOKED"}
    response.review_details = {
        "reviewed_by": str(passport.admin_id) if passport.admin_id else None,
        "reviewed_at": as_utc(passport.modified_at) if reviewed else None,
        "comments": [passport.review_feedback] if passport.review_feedback else [],
    }
    # Validate assignments as well as initialization before returning to the controller.
    return FounderPassportData.model_validate(response.model_dump())
