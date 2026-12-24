r"""GET Profile business-logic unit tests: no database, HTTP server or Supabase calls.

Run: .\.venv\Scripts\python.exe -m pytest tests/test_get_profile_unit.py -v
"""

from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, create_autospec
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.profile_model import Achievement, User
from src.repository import founder_repository, profile_repository
from src.service import profile_service
from src.utils.api_errors import ApiError


@pytest.fixture
def profile_unit(identity, monkeypatch):
    """Replace database queries with controlled asynchronous mock results."""
    owner = User(
        id=identity.id,
        name="Alex Morgan",
        username="alex",
        email=identity.email,
        role="FOUNDER",
        is_active=True,
        avatar_url=None,
        has_founder_passport=False,
        labx_points=0,
    )
    repository = SimpleNamespace()
    for module, names in (
        (founder_repository, ("get_user", "get_projects")),
        (profile_repository, ("get_achievements", "completed_missions", "project_progress")),
    ):
        for name in names:
            query = create_autospec(getattr(module, name))
            monkeypatch.setattr(module, name, query)
            setattr(repository, name, query)
    repository.get_user.return_value = owner
    repository.get_projects.return_value = []
    repository.get_achievements.return_value = []
    repository.completed_missions.return_value = 0
    repository.project_progress.return_value = {}

    database = Mock(spec=AsyncSession)
    return database, repository, owner


async def test_get_own_profile_returns_identity_and_empty_activity(profile_unit, identity):
    # Arrange: the fixture supplies an existing founder with no activity.
    database, repository, owner = profile_unit

    # Act: call the business logic used by GET /api/v1/profiles.
    result = await profile_service.get_profile(database, identity.id)

    # Assert: verify the result, including the private email in the owner view.
    assert result.profileType == "SELF"
    assert result.profile_details.user_uuid == owner.id
    assert result.profile_details.display_name == "Alex Morgan"
    assert result.profile_details.email == identity.email
    assert result.overview.kpi.model_dump() == {
        "projects_count": 0,
        "completed_missions": 0,
        "earned_badges": 0,
        "labx_points": 0,
    }
    assert result.overview.project_progression == []
    assert result.profile_details.profile_completion_percent is None
    repository.get_user.assert_awaited_once_with(database, identity.id)


async def test_get_profile_reports_totals_and_only_two_newest_projects(profile_unit, identity):
    database, repository, owner = profile_unit
    owner.labx_points = 120
    project_ids = [uuid4() for _ in range(3)]
    repository.get_projects.return_value = [
        {"project_uuid": str(project_id), "project_name": f"Project {index}", "domain": "Climate Tech"}
        for index, project_id in enumerate(project_ids)
    ]
    repository.project_progress.return_value = {
        project_id: {"stage": "Discover", "level": 1, "approved_missions": 2, "completed_percentage": 50}
        for project_id in project_ids[:2]
    }
    awarded_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    achievement = Achievement(id=uuid4(), achievement_name="First Steps", description="First milestone")
    repository.get_achievements.return_value = [(achievement, awarded_at)]
    repository.completed_missions.return_value = 4

    result = await profile_service.get_profile(database, identity.id)

    assert result.overview.kpi.model_dump() == {
        "projects_count": 3,
        "completed_missions": 4,
        "earned_badges": 1,
        "labx_points": 120,
    }
    assert [project.project_uuid for project in result.overview.project_progression] == project_ids[:2]
    assert result.overview.project_progression[0].completed_percentage == 50
    assert result.overview.achievements.earned_achievements[0].achievement_id == achievement.id
    assert result.overview.achievements.earned_achievements[0].earned_at == awarded_at


@pytest.mark.parametrize("select_own_id", [False, True], ids=["another-founder", "explicit-own-id"])
async def test_selected_profile_redacts_private_fields(profile_unit, identity, select_own_id):
    database, repository, owner = profile_unit
    target_id = identity.id if select_own_id else uuid4()
    target = User(
        id=target_id,
        name="Public Founder",
        username="public",
        email="private@example.org",
        role="FOUNDER",
        is_active=True,
        has_founder_passport=True,
        labx_points=999,
    )
    repository.get_user.side_effect = [owner, target]

    result = await profile_service.get_profile(database, identity.id, profile_id=target_id)

    assert result.profileType == "OTHER"
    assert result.profile_details.user_uuid == target_id
    assert result.profile_details.email is None
    assert result.profile_details.has_founder_passport is True
    assert all(value is None for value in result.overview.kpi.model_dump().values())
    assert result.overview.project_progression == []
    assert result.overview.achievements.earned_achievements == []
    repository.get_projects.assert_not_awaited()
    repository.get_achievements.assert_not_awaited()
    repository.completed_missions.assert_not_awaited()


async def test_missing_signed_in_founder_returns_404(profile_unit, identity):
    database, repository, _ = profile_unit
    repository.get_user.return_value = None

    with pytest.raises(ApiError) as error:
        await profile_service.get_profile(database, identity.id)

    assert error.value.status == 404
    repository.get_projects.assert_not_awaited()


async def test_missing_selected_founder_returns_404(profile_unit, identity):
    database, repository, owner = profile_unit
    repository.get_user.side_effect = [owner, None]

    with pytest.raises(ApiError) as error:
        await profile_service.get_profile(database, identity.id, profile_id=uuid4())

    assert error.value.status == 404


@pytest.mark.parametrize("role,is_active", [("FOUNDER", False), ("MENTOR", True), ("INVESTOR", True)])
async def test_inactive_or_nonfounder_caller_returns_403(profile_unit, identity, role, is_active):
    database, repository, owner = profile_unit
    owner.role, owner.is_active = role, is_active

    with pytest.raises(ApiError) as error:
        await profile_service.get_profile(database, identity.id)

    assert error.value.status == 403
    repository.get_projects.assert_not_awaited()


async def test_inactive_selected_founder_returns_403(profile_unit, identity):
    database, repository, owner = profile_unit
    target = User(id=uuid4(), role="FOUNDER", is_active=False)
    repository.get_user.side_effect = [owner, target]

    with pytest.raises(ApiError) as error:
        await profile_service.get_profile(database, identity.id, profile_id=target.id)

    assert error.value.status == 403
