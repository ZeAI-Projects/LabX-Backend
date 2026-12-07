"""Focused API and service tests using repository fixtures only."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Integer,
    JSON,
    MetaData,
    String,
    Table,
    Uuid,
    create_engine,
    event,
)
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from main import app
from src.controllers.achievements_controller import (
    get_achievements_service,
    get_authenticated_founder_id,
)
from src.models.achievement_model import AchievementRecord, UserAchievementRecord
from src.repository.achievements_repository import AchievementsRepository
from src.service.achievements_service import AchievementsService
from src.service.achievements_service import UnavailableProgressProvider
from src.utils.achievements_errors import (
    AchievementDataUnavailableError,
    AchievementRepositoryError,
)
from src.validators.achievements_validations import AchievementListQuery

FOUNDER_UUID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")
EARNED_UUID = UUID("bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb")
UNEARNED_UUID = UUID("cccccccc-cccc-4ccc-8ccc-cccccccccccc")
THIRD_UUID = UUID("dddddddd-dddd-4ddd-8ddd-dddddddddddd")
EARNED_AT = datetime(2026, 12, 3, 10, 30, tzinfo=timezone.utc)


class FixtureRepository:
    """Return isolated achievement data to the business service."""

    def __init__(self) -> None:
        self.records = [
            AchievementRecord(
                EARNED_UUID,
                "Event Explorer",
                "Learn and connect through recorded event participation.",
                {
                    "category": "Events",
                    "achievement_requirement": "Attend 10 events",
                    "target_progress": 10,
                    "progress_unit": "participation records",
                },
                100,
            ),
            AchievementRecord(
                UNEARNED_UUID,
                "General Builder",
                "Build a project.",
                {
                    "category": "General",
                    "achievement_requirement": "Build 5 projects",
                    "target_progress": 5,
                    "progress_unit": "projects",
                },
                50,
            ),
            AchievementRecord(
                THIRD_UUID,
                "Community Connector",
                "Connect with the LabX community.",
                {
                    "category": "Social Interaction",
                    "achievement_requirement": "Make 5 connections",
                    "target_progress": 5,
                    "progress_unit": "connections",
                },
                75,
            ),
        ]
        self.awards = [UserAchievementRecord(EARNED_UUID, EARNED_AT)]
        self.should_fail = False

    def get_founder_achievements(
        self,
        founder_uuid: UUID,
    ) -> tuple[list[AchievementRecord], list[UserAchievementRecord]]:
        """Return fixtures or simulate a safe database failure."""
        if self.should_fail:
            raise AchievementRepositoryError("fixture database unavailable")
        return self.records, self.awards


class FixtureProgressProvider:
    """Provide deterministic progress for unit tests."""

    progress = {
        EARNED_UUID: 10.0,
        UNEARNED_UUID: 2.0,
        THIRD_UUID: 0.0,
    }

    def get_progress(
        self,
        founder_uuid: UUID,
        achievement_uuid: UUID,
        criteria: dict[str, object],
    ) -> float:
        """Return the fixture progress value."""
        return self.progress[achievement_uuid]


@pytest.fixture
def fixture_repository() -> FixtureRepository:
    """Create a clean in-memory repository fixture."""
    return FixtureRepository()


@pytest.fixture
def service(fixture_repository: FixtureRepository) -> AchievementsService:
    """Build the service with isolated repository and progress fixtures."""
    return AchievementsService(fixture_repository, FixtureProgressProvider())  # type: ignore[arg-type]


@pytest.fixture
def client(service: AchievementsService) -> TestClient:
    """Create a test client with mock service and authenticated founder."""
    app.dependency_overrides[get_achievements_service] = lambda: service
    app.dependency_overrides[get_authenticated_founder_id] = lambda: FOUNDER_UUID
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def test_list_response_contract_and_kpis(client: TestClient) -> None:
    """List response contains required envelope, KPI, and pagination fields."""
    response = client.get("/api/v1/achievements")

    assert response.status_code == 200
    body = response.json()
    assert set(body) == {"status", "msg", "data", "request_id", "timestamp"}
    assert body["status"] == 200
    assert body["msg"] == "success"
    assert body["data"]["kpi"] == {
        "labx_points": 100,
        "total_earned_badges": 1,
        "total_unearned_badges": 2,
    }
    assert body["data"]["pagination"] == {
        "page": 1,
        "limit": 10,
        "total_count": 3,
        "total_pages": 1,
    }
    assert UUID(body["request_id"])
    assert body["data"]["achievements"][0]["category"] == "Events"


def test_list_empty_search_returns_zero_results(client: TestClient) -> None:
    """Unmatched searches preserve a valid empty pagination envelope."""
    response = client.get("/api/v1/achievements?search=not-a-real-achievement")

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["achievements"] == []
    assert data["pagination"]["total_count"] == 0
    assert data["pagination"]["total_pages"] == 0


@pytest.mark.parametrize(
    ("query", "expected_names"),
    [
        ("status=Earned", ["Event Explorer"]),
        ("status=Unearned", ["General Builder", "Community Connector"]),
        ("category=Events", ["Event Explorer"]),
        ("search=recorded", ["Event Explorer"]),
        ("search=community", ["Community Connector"]),
        ("sort=name_asc", ["Community Connector", "Event Explorer", "General Builder"]),
        ("sort=name_desc", ["General Builder", "Event Explorer", "Community Connector"]),
        ("sort=highest_progress", ["Event Explorer", "General Builder", "Community Connector"]),
        ("sort=recently_earned", ["Event Explorer", "Community Connector", "General Builder"]),
        ("page=2&limit=1", ["General Builder"]),
    ],
)
def test_list_filters_sorting_search_and_pagination(
    client: TestClient,
    query: str,
    expected_names: list[str],
) -> None:
    """List endpoint applies supported filters, search, ordering, and paging."""
    response = client.get(f"/api/v1/achievements?{query}")

    assert response.status_code == 200
    actual_names = [
        item["achievement_name"]
        for item in response.json()["data"]["achievements"]
    ]
    assert actual_names == expected_names


def test_detail_returns_founder_scoped_progress(client: TestClient) -> None:
    """Detail endpoint returns status, progress, and earned timestamp."""
    response = client.get(f"/api/v1/achievements/{EARNED_UUID}")

    assert response.status_code == 200
    item = response.json()["data"]
    assert item["status"] == "Earned"
    assert item["current_progress"] == 10
    assert item["progress_percentage"] == 100
    assert item["earned_at"] == EARNED_AT.isoformat().replace("+00:00", "Z")


def test_detail_for_unknown_achievement_returns_contract_404(client: TestClient) -> None:
    """Unknown achievement IDs produce the documented not-found envelope."""
    response = client.get(f"/api/v1/achievements/{uuid4()}")

    assert response.status_code == 404
    assert response.json()["error_code"] == "NOT_FOUND"


@pytest.mark.parametrize(
    "query",
    [
        "status=invalid",
        "category=invalid",
        "sort=invalid",
        "page=0",
        "limit=0",
    ],
)
def test_invalid_query_parameters_return_400(
    client: TestClient,
    query: str,
) -> None:
    """Invalid documented filters are returned as 400 rather than 422."""
    response = client.get(f"/api/v1/achievements?{query}")

    assert response.status_code == 400
    assert response.json()["error_code"] == "BAD_REQUEST"


def test_invalid_uuid_returns_400(client: TestClient) -> None:
    """Malformed detail UUIDs use the Swagger bad-request schema."""
    response = client.get("/api/v1/achievements/not-a-uuid")

    assert response.status_code == 400
    assert response.json()["error_code"] == "BAD_REQUEST"


def test_missing_founder_authentication_returns_401(
    service: AchievementsService,
) -> None:
    """Requests without the existing auth integration fail closed."""
    app.dependency_overrides[get_achievements_service] = lambda: service
    app.dependency_overrides.pop(get_authenticated_founder_id, None)
    with TestClient(app) as test_client:
        response = test_client.get("/api/v1/achievements")
    app.dependency_overrides.clear()

    assert response.status_code == 401
    assert response.json()["error_code"] == "UNAUTHORIZED"


def test_repository_error_returns_safe_500(
    client: TestClient,
    fixture_repository: FixtureRepository,
) -> None:
    """Repository failures do not expose internal exception messages."""
    fixture_repository.should_fail = True
    response = client.get("/api/v1/achievements")

    assert response.status_code == 500
    assert response.json()["error_code"] == "INTERNAL_SERVER_ERROR"
    assert "fixture database unavailable" not in response.text


def test_progress_without_verified_source_fails_closed(
    fixture_repository: FixtureRepository,
) -> None:
    """No progress values are fabricated when activity data is unavailable."""
    service = AchievementsService(
        fixture_repository,  # type: ignore[arg-type]
        UnavailableProgressProvider(),
    )

    with pytest.raises(AchievementDataUnavailableError):
        service.list_achievements(FOUNDER_UUID, AchievementListQuery())


def test_empty_repository_returns_zero_totals() -> None:
    """Empty results have zero counts and zero total pages."""
    repository = FixtureRepository()
    repository.records = []
    service = AchievementsService(repository, FixtureProgressProvider())  # type: ignore[arg-type]

    kpi, achievements, pagination = service.list_achievements(
        FOUNDER_UUID,
        AchievementListQuery(),
    )

    assert kpi.labx_points == 0
    assert kpi.total_earned_badges == 0
    assert kpi.total_unearned_badges == 0
    assert achievements == []
    assert pagination.total_pages == 0


def test_repository_reads_reflected_schema_and_founder_awards() -> None:
    """Repository reflection reads existing-style tables without ORM creation."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
    )
    event.listen(
        engine,
        "connect",
        lambda connection, _: connection.execute(
            "ATTACH DATABASE ':memory:' AS public"
        ),
    )
    metadata = MetaData()
    achievements_table = Table(
        "achievements",
        metadata,
        Column("id", Uuid(as_uuid=True), primary_key=True),
        Column("achievement_name", String, nullable=False),
        Column("description", String, nullable=False),
        Column("badge_icon_url", String),
        Column("criteria", JSON, nullable=False),
        Column("reward_points", Integer, nullable=False),
        Column("is_active", Boolean, nullable=False),
        schema="public",
    )
    user_achievements_table = Table(
        "user_achievements",
        metadata,
        Column("id", Uuid(as_uuid=True), primary_key=True),
        Column("user_id", Uuid(as_uuid=True), nullable=False),
        Column("achievement_id", Uuid(as_uuid=True), nullable=False),
        Column("awarded_at", DateTime(timezone=True)),
        Column("is_active", Boolean, nullable=False),
        schema="public",
    )
    metadata.create_all(engine)
    with engine.begin() as connection:
        connection.execute(
            achievements_table.insert(),
            {
                "id": EARNED_UUID,
                "achievement_name": "Event Explorer",
                "description": "Participate in events.",
                "criteria": {
                    "category": "Events",
                    "achievement_requirement": "Attend events",
                    "target_progress": 3,
                    "progress_unit": "events",
                },
                "reward_points": 100,
                "is_active": True,
            },
        )
        connection.execute(
            user_achievements_table.insert(),
            {
                "id": uuid4(),
                "user_id": FOUNDER_UUID,
                "achievement_id": EARNED_UUID,
                "awarded_at": EARNED_AT,
                "is_active": True,
            },
        )
        connection.execute(
            user_achievements_table.insert(),
            {
                "id": uuid4(),
                "user_id": uuid4(),
                "achievement_id": EARNED_UUID,
                "awarded_at": EARNED_AT,
                "is_active": True,
            },
        )

    with Session(engine) as database:
        records, awards = AchievementsRepository(database).get_founder_achievements(
            FOUNDER_UUID
        )

    assert len(records) == 1
    assert records[0].achievement_uuid == EARNED_UUID
    assert records[0].criteria["target_progress"] == 3
    assert len(awards) == 1
    assert awards[0].achievement_uuid == EARNED_UUID
    engine.dispose()

