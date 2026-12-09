"""Profile editing and first-time Founder Passport application workflow."""

from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import FounderPassport, User, database_now
from src.models.profile_schemas import (
    ConsolidatedProfileResponse,
    FounderPassportApplicationDetails,
    FounderPassportData,
    FounderPassportDraftPayload,
    ProfileUpdateFields,
)
from src.repository.profile_repository import ProfileRepository
from src.service.auth_service import AuthenticatedUser
from src.service.profile_views import passport_sections, passport_view, profile_view
from src.service.storage_service import MIB, PreparedUpload, StorageService
from src.utils.api_errors import ApiError, utc_now


class ProfileService:
    """Coordinate account, profile, passport and storage changes as one operation."""

    def __init__(self, session: AsyncSession, storage: StorageService | None = None):
        self.session = session
        self.repository = ProfileRepository(session)
        self.storage = storage or StorageService()

    async def require_founder(self, user_id: UUID) -> User:
        """Restrict this contract to active founder accounts."""
        user = await self.repository.get_user(user_id)
        if user is None:
            raise ApiError(404, "Profile not found. Create it with PUT /profiles first.")
        if not user.is_active or user.role != "FOUNDER":
            raise ApiError(403, "An active founder account is required.")
        return user

    async def read(
        self, identity: AuthenticatedUser, profile_id: UUID | None = None
    ) -> ConsolidatedProfileResponse:
        """Read a founder's profile using an explicit owner/public field policy."""
        target_id = profile_id or identity.id
        # An absent local account may be created via PUT, but cannot browse other accounts.
        await self.require_founder(identity.id)
        user = await self.require_founder(target_id)
        return await self.render(user, target_id == identity.id)

    async def render(self, user: User, current: bool) -> ConsolidatedProfileResponse:
        """Load related records and build both response objects."""
        passports = await self.repository.get_passports(user.id)
        passport = next((item for item in passports if item.is_active), None)
        projects = await self.repository.get_projects(user.id) if current else []
        achievements = await self.repository.get_achievements(user.id) if current else []
        completed = await self.repository.completed_missions(user.id) if current else 0
        return ConsolidatedProfileResponse(
            profile=profile_view(user, current, projects, achievements, completed),
            founder_passport=passport_view(user, passport, current, projects),
        )

    async def editable_passport(self, user: User) -> FounderPassport:
        """Allow only the original draft; never reopen submitted or historical applications."""
        passports = await self.repository.get_passports(user.id)
        if user.has_founder_passport or any(
            item.application_status != "DRAFT" or not item.is_active or item.application_number != 1
            for item in passports
        ):
            raise ApiError(
                409, "A first-time application already exists; it cannot be edited or resubmitted here."
            )
        if passports:
            return passports[0]
        passport = FounderPassport(
            user_id=user.id,
            application_number=1,
            application_details={},
            document_urls=[],
            application_status="DRAFT",
            created_by=user.id,
        )
        self.repository.add(passport)
        return passport

    async def apply_profile(self, identity: AuthenticatedUser, patch: ProfileUpdateFields | None) -> User:
        """Create or partially edit the account while protecting identity and computed fields."""
        user = await self.repository.get_user(identity.id)
        changes = patch.model_dump(mode="json", exclude_unset=True) if patch else {}
        if "email" in changes and (
            not identity.email_verified or changes["email"].casefold() != (identity.email or "").casefold()
        ):
            raise ApiError(
                403, "Change and verify your email through authentication before updating the profile."
            )
        if user is None:
            if not changes.get("display_name") or not changes.get("user_name"):
                raise ApiError(422, "A new profile requires display_name and user_name.")
            if not identity.email or not identity.email_verified:
                raise ApiError(403, "Verify your account email before creating a profile.")
            user = User(
                id=identity.id,
                name=changes["display_name"],
                username=changes["user_name"],
                email=identity.email,
                role="FOUNDER",
                created_by=identity.id,
            )
            self.repository.add(user)
            await self.repository.flush()
        elif not user.is_active or user.role != "FOUNDER":
            raise ApiError(403, "An active founder account is required.")
        if patch is not None:
            account_fields = {"display_name": "name", "user_name": "username", "email": "email"}
            for field, value in changes.items():
                setattr(user, account_fields[field], value)
            user.modified_at = database_now()
            user.modified_by = identity.id
        return user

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
        sizes = {key: size for key, size in workflow.get("evidence_sizes", {}).items() if key in retained}
        if sum(sizes.values()) + sum(len(file.content) for file in uploads) > 2 * MIB:
            raise ApiError(422, "Combined evidence files may be at most 2 MiB.")
        references = list(retained)
        for file in uploads:
            reference = await self.storage.upload(file)
            references.append(reference)
            sizes[reference] = len(file.content)
        workflow["evidence_sizes"] = sizes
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
        details["_workflow"] = workflow
        passport.application_details = details
        passport.modified_at = database_now()
        passport.modified_by = passport.user_id

    async def update(
        self,
        identity: AuthenticatedUser,
        profile: ProfileUpdateFields | None,
        draft: FounderPassportDraftPayload | None,
        avatar: PreparedUpload | None = None,
        evidence: list[PreparedUpload] | None = None,
    ) -> ConsolidatedProfileResponse:
        """Atomically save profile fields and/or a draft, with storage compensation on failure."""
        try:
            async with self.session.begin():
                await self.repository.lock_owner(identity.id)
                user = await self.apply_profile(identity, profile)
                if draft is not None:
                    passport = await self.editable_passport(user)
                    patch = {}
                    for section in (draft.passport_details, draft.draft_details):
                        if section is not None:
                            patch.update(section.model_dump(mode="json", exclude_unset=True))
                    details = await self.apply_passport_details(passport, patch, evidence or [])
                    created = not passport.application_details
                    self.record_event(
                        passport,
                        details,
                        "DRAFT_CREATED" if created else "DRAFT_UPDATED",
                        "Founder Passport draft created" if created else "Founder Passport draft updated",
                    )
                if avatar:
                    user.avatar_url = await self.storage.upload(avatar)
                await self.repository.flush()
                result = await self.render(user, True)
            return result
        except IntegrityError as exc:
            await self.storage.rollback_uploads()
            raise ApiError(
                409, "The username, email, or application conflicts with an existing record."
            ) from exc
        except Exception:
            # Compensate uploads on every failed transaction, then preserve the original failure.
            await self.storage.rollback_uploads()
            raise

    async def submit(
        self,
        identity: AuthenticatedUser,
        application: FounderPassportApplicationDetails,
        evidence: list[PreparedUpload] | None = None,
    ) -> FounderPassportData:
        """Move a complete first-time application to the existing PENDING review queue."""
        try:
            async with self.session.begin():
                await self.repository.lock_owner(identity.id)
                user = await self.require_founder(identity.id)
                if not identity.email_verified:
                    raise ApiError(403, "Verify your account email before submitting an application.")
                passport = await self.editable_passport(user)
                patch = application.model_dump(mode="json", exclude_unset=True)
                patch["applicant_confirmation"] = True
                details = await self.apply_passport_details(passport, patch, evidence or [])
                missing = [key for key, complete in passport_sections(details, True).items() if not complete]
                if missing:
                    raise ApiError(422, "Incomplete application sections: " + ", ".join(missing))
                passport.application_status = "PENDING"
                self.record_event(
                    passport,
                    details,
                    "APPLICATION_SUBMITTED",
                    "Founder Passport application submitted for review",
                )
                await self.repository.flush()
                projects = await self.repository.get_projects(user.id)
                result = passport_view(user, passport, True, projects)
            return result
        except IntegrityError as exc:
            await self.storage.rollback_uploads()
            raise ApiError(409, "A first-time Founder Passport application already exists.") from exc
        except Exception:
            await self.storage.rollback_uploads()
            raise
