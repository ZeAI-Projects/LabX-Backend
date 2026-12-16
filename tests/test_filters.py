"""Filter contract, visibility, and real repository queries on isolated databases."""

from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
import yaml
from alembic import command
from alembic.config import Config
from jsonschema import Draft4Validator, FormatChecker
from sqlalchemy import text

from config import get_settings
from main import app
from src.models.filter_model import (
    Event,
    EventCategory,
    EventFormat,
    Guild,
    GuildUser,
    MemberType,
    RoadmapMember,
)
from src.models.leaderboard_schemas import LeaderboardQuery
from src.models.profile_model import User
from src.models.roadmap_model import Domain, Level, LevelProgress, Roadmap, Stage
from src.repository import filter_repository
from src.repository.leaderboard_repository import get_candidates
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.utils.api_errors import ApiError

CONTRACT = yaml.safe_load((Path(__file__).parents[1] / "openapi (3).yaml").read_text(encoding="utf-8"))


def validate_response(response, status=200):
    """Check the supplied contract and tracing headers on real HTTP responses."""
    assert response.status_code == status, response.text
    definition = CONTRACT["paths"]["/filter"]["get"]["responses"][str(status)]
    if "$ref" in definition:
        definition = CONTRACT["components"]["responses"][definition["$ref"].split("/")[-1]]
    schema = {**definition["content"]["application/json"]["schema"], "components": CONTRACT["components"]}
    payload = response.json()
    Draft4Validator(schema, format_checker=FormatChecker()).validate(payload)
    assert payload["status"] == ("success" if status == 200 else "error")
    assert UUID(payload["request_id"])
    assert response.headers["x-request-id"] == payload["request_id"]
    assert response.headers["cache-control"] == "no-store"
    assert datetime.fromisoformat(payload["timestamp"]).utcoffset() == timedelta(0)
    return payload.get("data", payload.get("error"))


@pytest.fixture
async def filter_records(sessions, identity):
    """Include inaccessible/inactive rows so accidental broad reads are detected."""
    keys = (
        "other outsider mentor retired tech art secret unused disabled role hidden_role "
        "owned second joined private peer mentor_roadmap retired_roadmap inactive inactive_domain removed "
        "discover build hidden_stage d1 d2 d3 b4 b5 b6 b7 hidden_level hidden_stage_level "
        "workshop hackathon hidden_category online in_person hybrid hidden_format"
    ).split()
    ids = {key: uuid4() for key in keys}
    async with sessions.begin() as session:
        user = await session.get(User, identity.id)
        user.assessment_completed = True
        for key in ("other", "outsider", "mentor", "retired"):
            session.add(User(
                id=ids[key], name=key.title(), username=key, email=f"{key}@example.org",
                role="MENTOR" if key == "mentor" else "FOUNDER", is_active=key != "retired",
            ))
        for order, key in enumerate(("tech", "art", "secret", "unused", "disabled"), 1):
            session.add(Domain(id=ids[key], domain_name=key.title(), display_order=order, is_active=key != "disabled"))
        session.add_all([
            MemberType(id=ids["role"], member_type_name="Founder"),
            MemberType(id=ids["hidden_role"], member_type_name="Hidden role", is_active=False),
            Stage(id=ids["discover"], stage_name="Discover", stage_order=1),
            Stage(id=ids["build"], stage_name="Build", stage_order=3),
            Stage(id=ids["hidden_stage"], stage_name="Grow", stage_order=5, is_active=False),
            EventCategory(id=ids["workshop"], category_name="Workshop", display_order=2),
            EventCategory(id=ids["hackathon"], category_name="Hackathon", display_order=1),
            EventCategory(id=ids["hidden_category"], category_name="Hidden category", display_order=3, is_active=False),
        ])
        for order, (key, label) in enumerate((
            ("online", "Online"), ("in_person", "In person"), ("hybrid", "Hybrid"), ("hidden_format", "Hidden"),
        ), 1):
            session.add(EventFormat(id=ids[key], format_name=label, display_order=order, is_active=key != "hidden_format"))
        await session.flush()
        for key, owner, domain in (
            ("owned", identity.id, "tech"), ("second", identity.id, "tech"),
            ("joined", ids["other"], "art"), ("private", ids["outsider"], "secret"),
            ("peer", ids["outsider"], "tech"), ("mentor_roadmap", ids["mentor"], "tech"),
            ("retired_roadmap", ids["retired"], "tech"), ("inactive", identity.id, "tech"),
            ("inactive_domain", identity.id, "disabled"), ("removed", ids["other"], "secret"),
        ):
            session.add(Roadmap(
                id=ids[key], user_id=owner, domain_id=ids[domain], roadmap_name=key,
                is_active=key != "inactive",
            ))
        for key, stage, number in (
            ("d1", "discover", 1), ("d2", "discover", 2), ("d3", "discover", 3),
            ("b4", "build", 4), ("b5", "build", 5), ("b6", "build", 6), ("b7", "build", 7),
            ("hidden_level", "build", 9), ("hidden_stage_level", "hidden_stage", 10),
        ):
            session.add(Level(id=ids[key], stage_id=ids[stage], level_order=number, is_active=key != "hidden_level"))
        await session.flush()
        session.add_all([
            RoadmapMember(roadmap_id=ids["joined"], user_id=identity.id, member_type_id=ids["role"]),
            RoadmapMember(roadmap_id=ids["removed"], user_id=identity.id, member_type_id=ids["role"], is_active=False),
        ])
        for roadmap, level, status in (
            ("owned", "d1", "IN_PROGRESS"), ("owned", "b4", "COMPLETED"),
            ("owned", "b6", "LOCKED"), ("owned", "hidden_level", "IN_PROGRESS"),
            ("owned", "hidden_stage_level", "IN_PROGRESS"), ("second", "d3", "COMPLETED"),
            ("joined", "b4", "IN_PROGRESS"), ("private", "b5", "IN_PROGRESS"),
            ("peer", "d2", "IN_PROGRESS"), ("inactive", "b6", "IN_PROGRESS"),
            ("inactive_domain", "b6", "IN_PROGRESS"), ("mentor_roadmap", "b7", "IN_PROGRESS"),
            ("retired_roadmap", "b7", "IN_PROGRESS"),
        ):
            session.add(LevelProgress(id=uuid4(), roadmap_id=ids[roadmap], level_id=ids[level], progress_status=status))
        session.add(LevelProgress(
            id=uuid4(), roadmap_id=ids["second"], level_id=ids["b7"], progress_status="IN_PROGRESS", is_active=False,
        ))
        for venue, status, active, category, event_format in (
            ("Bengaluru", "PUBLISHED", True, "workshop", "online"),
            ("Chennai", "PUBLISHED", True, "workshop", "online"),
            ("Chennai", "PUBLISHED", True, "workshop", "hybrid"),
            (None, "PUBLISHED", True, "workshop", "online"),
            ("   ", "PUBLISHED", True, "workshop", "online"),
            ("Draft secret", "DRAFT", True, "workshop", "online"),
            ("Inactive secret", "PUBLISHED", False, "workshop", "online"),
            ("Hidden category secret", "PUBLISHED", True, "hidden_category", "online"),
            ("Hidden format secret", "PUBLISHED", True, "workshop", "hidden_format"),
        ):
            session.add(Event(
                venue=venue, event_status=status, is_active=active,
                event_category_id=ids[category], event_format_id=ids[event_format],
            ))
    return ids


async def test_options_match_screenshots_and_contract(client, filter_records, identity):
    data = validate_response(await client.get("/api/v1/filter"))
    assert [item["status"] for item in data["my_roadmap_status"]] == [
        "Assessment Pending", "Roadmap Ready", "Roadmap Inprogress", "Roadmap Completed", "Abandoned",
    ]
    assert [item["label"] for item in data["achievements"]["categories"]] == [
        "Consistency", "Events", "General", "Missions", "Roadmap", "Social Interaction",
    ]
    assert data["achievements"]["sort_options"] == [
        {"value": "highest_progress", "label": "Highest progress"},
        {"value": "name_asc", "label": "Name A to Z"},
        {"value": "recently_earned", "label": "Recently earned"},
        {"value": "name_desc", "label": "Name Z to A"},
    ]
    events = data["events"]
    assert [item["value"] for item in events["categories"]] == ["Hackathon", "Workshop"]
    assert [item["value"] for item in events["formats"]] == ["Online", "In person", "Hybrid"]
    assert [item["value"] for item in events["locations"]] == ["Bengaluru", "Chennai"]
    assert [item["value"] for item in events["sort_options"]] == ["soonest_first", "latest_first"]
    assert events["eligibility"] == [{"value": "eligible_for_my_role", "label": "Eligible for my role"}]
    assert events["prizes_and_benefits"] == [{"value": "with_prizes_or_benefits", "label": "With prizes or benefits"}]
    assert [item["label"] for item in events["sponsorship"]] == ["Sponsored only", "Not sponsored"]
    assert [item["value"] for item in events["fee"]] == ["Free", "Paid"]
    assert set(data) == set(CONTRACT["components"]["schemas"]["FilterOptionsData"]["required"])
    for forbidden in ("All categories", "All stages", "All levels", "Any fee", "All domains", "All statuses"):
        assert forbidden not in str(data)


async def test_roadmaps_are_user_scoped_while_domains_use_the_full_catalog(client, filter_records, identity):
    data = validate_response(await client.get("/api/v1/filter", params={"user_uuid": str(identity.id)}))
    ids = filter_records
    assert {item["roadmap_uuid"] for item in data["roadmap"]} == {str(ids[key]) for key in ("owned", "second", "joined")}
    assert {item["uuid"] for item in data["projects"]} == {item["roadmap_uuid"] for item in data["roadmap"]}
    assert {item["uuid"] for item in data["founders"]} == {str(identity.id), str(ids["other"])}
    assert [item["domain_name"] for item in data["domains"]] == ["Art", "Secret", "Tech", "Unused"]
    assert data["role"] == [{"uuid": str(ids["role"]), "role": "Founder"}]
    assert data["joined_member_status"] == [{"id": "member-status-approved", "status": "Approved"}]
    assert data["sent_request_status"] == []
    assert data["leaderboard"]["domains"] == [
        {"value": item["id"], "label": item["domain_name"]} for item in data["domains"]
    ]
    assert [item["stage"] for item in data["stages"]] == ["Discover", "Build"]
    assert [item["level"] for item in data["levels"]] == [f"Level {number}" for number in range(1, 8)]


async def test_omitting_user_keeps_roadmaps_empty_and_reuses_domain_catalog(
    client, filter_records, identity, monkeypatch,
):
    lookup = AsyncMock(wraps=filter_repository.get_domains)
    monkeypatch.setattr(filter_repository, "get_domains", lookup)
    data = validate_response(await client.get("/api/v1/filter"))
    lookup.assert_awaited_once()
    for field in ("roadmap", "projects", "founders", "joined_member_status"):
        assert data[field] == []
    assert [item["domain_name"] for item in data["domains"]] == ["Art", "Secret", "Tech", "Unused"]
    selected = validate_response(await client.get("/api/v1/filter", params={"user_uuid": str(identity.id)}))
    assert selected["roadmap"]
    for field in ("domains", "leaderboard", "events"):
        assert selected[field] == data[field]


async def test_roadmap_repository_without_user_skips_database():
    database = AsyncMock()
    assert await filter_repository.get_roadmaps(database) == []
    database.execute.assert_not_awaited()


@pytest.mark.parametrize("query,expected", [
    ("", [1, 2, 3, 4, 5]),
    ("?leaderboard_scope=domain", [1, 2, 3, 4, 5]),
    ("?stage=Build", [4, 5]),
    ("?stage=Discover", [1, 2, 3]),
    ("?leaderboard_scope=domain&stage=Build", [4, 5]),
    ("?stage=Grow", []),
])
async def test_levels_use_current_progress_scope_and_stage(client, filter_records, query, expected):
    baseline = validate_response(await client.get("/api/v1/filter"))
    selected = validate_response(await client.get("/api/v1/filter" + query))
    assert [option["value"] for option in selected["leaderboard"]["levels"]] == expected
    selected["leaderboard"]["levels"] = baseline["leaderboard"]["levels"]
    assert selected == baseline


@pytest.mark.parametrize("domain,expected", [("tech", [1, 2, 3]), ("art", [4]), ("secret", [5]), ("unused", [])])
async def test_domain_selection_works_in_both_scopes(client, filter_records, domain, expected):
    for scope in ("global", "domain"):
        data = validate_response(await client.get("/api/v1/filter", params={
            "leaderboard_scope": scope, "domain": str(filter_records[domain]),
        }))
        assert [option["value"] for option in data["leaderboard"]["levels"]] == expected


async def test_multiple_catalog_domains_match_any_selection(client, filter_records):
    data = validate_response(await client.get("/api/v1/filter", params=[
        ("leaderboard_scope", "domain"), ("domain", str(filter_records["tech"])),
        ("domain", str(filter_records["art"])),
    ]))
    assert [option["value"] for option in data["leaderboard"]["levels"]] == [1, 2, 3, 4]


async def test_domain_catalog_does_not_depend_on_assessment(client, sessions, identity, filter_records):
    async with sessions.begin() as session:
        (await session.get(User, identity.id)).assessment_completed = False
    data = validate_response(await client.get("/api/v1/filter?leaderboard_scope=domain"))
    assert [item["label"] for item in data["leaderboard"]["domains"]] == ["Art", "Secret", "Tech", "Unused"]
    assert [item["value"] for item in data["leaderboard"]["levels"]] == [1, 2, 3, 4, 5]
    assert data["roadmap"] == []


async def test_empty_data_keeps_fixed_choices_and_empty_record_lists(client, identity):
    data = validate_response(await client.get("/api/v1/filter", params={"user_uuid": str(identity.id)}))
    for field in ("roadmap", "domains", "projects", "role", "founders", "stages", "levels", "joined_member_status"):
        assert data[field] == []
    assert data["leaderboard"]["levels"] == data["leaderboard"]["domains"] == []
    assert data["events"]["locations"] == data["events"]["categories"] == data["events"]["formats"] == []
    assert len(data["my_roadmap_status"]) == 5
    assert len(data["achievements"]["categories"]) == 6


@pytest.mark.parametrize("query,field", [
    ("?stage=Unknown", "stage"), ("?stage=", "stage"), ("?leaderboard_scope=unknown", "leaderboard_scope"),
    ("?domain=invalid", "domain"), ("?domain=", "domain"), ("?user_uuid=invalid", "user_uuid"),
    ("?search=someone", "search"), ("?stage=Build&stage=Discover", "stage"),
    ("?filter_event_schema=legacy", "filter_event_schema"),
    ("?leaderboard_scope=global&leaderboard_scope=domain", "leaderboard_scope"),
])
async def test_invalid_queries_return_400(client, query, field):
    error = validate_response(await client.get("/api/v1/filter" + query), 400)
    assert error["code"] == "INVALID_QUERY_PARAMETER"
    assert error["details"][0]["field"].split(".")[0] == field


async def test_identity_mismatch_and_unknown_inactive_or_duplicate_domains(client, filter_records):
    ids = filter_records
    cases = [
        [("user_uuid", str(ids["other"]))],
        [("domain", str(uuid4()))],
        [("domain", str(ids["disabled"]))],
        [("domain", str(ids["tech"])), ("domain", str(ids["tech"]))],
        [("domain", str(ids["tech"])), ("domain", "{" + str(ids["tech"]).upper() + "}")],
        [("user_uuid", str(ids["other"])), ("user_uuid", str(ids["other"]))],
    ]
    for params in cases:
        validate_response(await client.get("/api/v1/filter", params=params), 400)


async def test_invalid_domain_fails_before_roadmap_or_other_catalog_reads(client, filter_records, monkeypatch):
    roadmaps = AsyncMock(side_effect=AssertionError("Invalid domain must stop further reads"))
    roles = AsyncMock(side_effect=AssertionError("Invalid domain must stop further reads"))
    monkeypatch.setattr(filter_repository, "get_roadmaps", roadmaps)
    monkeypatch.setattr(filter_repository, "get_roles", roles)
    error = validate_response(await client.get("/api/v1/filter", params={"domain": str(uuid4())}), 400)
    assert error["details"][0]["field"] == "domain"
    roadmaps.assert_not_awaited()
    roles.assert_not_awaited()


@pytest.mark.parametrize("account", ["unknown", "inactive", "mentor"])
async def test_active_founder_required(client, sessions, identity, account):
    if account == "unknown":
        app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(uuid4(), None)
    else:
        async with sessions.begin() as session:
            user = await session.get(User, identity.id)
            if account == "inactive":
                user.is_active = False
            else:
                user.role = "MENTOR"
    response = await client.get("/api/v1/filter")
    assert validate_response(response, 401)["code"] == "UNAUTHORIZED"
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("upstream_status,expected", [(401, 401), (403, 401), (503, 500)])
async def test_missing_auth_and_upstream_errors(client, upstream_status, expected):
    app.dependency_overrides.pop(get_current_user)
    validate_response(await client.get("/api/v1/filter"), 401)

    async def unavailable():
        raise ApiError(upstream_status, "private provider diagnostics")

    app.dependency_overrides[get_current_user] = unavailable
    response = await client.get("/api/v1/filter")
    validate_response(response, expected)
    assert "private" not in response.text


async def test_development_auth_uses_configured_founder(client, identity, monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("AUTH_ENABLED", "false")
    monkeypatch.setenv("DEV_USER_ID", str(identity.id))
    monkeypatch.setenv("DEV_USER_EMAIL", identity.email)
    get_settings.cache_clear()
    app.dependency_overrides.pop(get_current_user)
    validate_response(await client.get("/api/v1/filter"))
    assert "security" not in app.openapi()["paths"]["/api/v1/filter"]["get"]


async def test_database_failure_is_not_an_empty_success(client, monkeypatch):
    async def failure(*args):
        raise RuntimeError("private SQL parameters")

    monkeypatch.setattr(filter_repository, "get_domains", failure)
    response = await client.get("/api/v1/filter")
    assert validate_response(response, 500)["code"] == "INTERNAL_SERVER_ERROR"
    assert "private" not in response.text


async def test_private_event_locations_require_active_approved_membership(client, sessions, identity, filter_records):
    async with sessions.begin() as session:
        for name, visibility, status, removed, active in (
            ("Public venue", "PUBLIC", None, False, True),
            ("Member venue", "PRIVATE", "APPROVED", False, True),
            ("Pending secret", "PRIVATE", "PENDING", False, True),
            ("Removed secret", "PRIVATE", "APPROVED", True, True),
            ("Inactive secret", "PRIVATE", "APPROVED", False, False),
            ("Private secret", "PRIVATE", None, False, True),
        ):
            guild = Guild(visibility=visibility, is_active=active)
            session.add(guild)
            await session.flush()
            session.add(Event(
                guild_id=guild.id, event_category_id=filter_records["workshop"],
                venue=name, event_status="PUBLISHED",
            ))
            if status:
                session.add(GuildUser(
                    guild_id=guild.id, user_id=identity.id, membership_status=status, is_removed=removed,
                ))
    data = validate_response(await client.get("/api/v1/filter"))
    assert {item["value"] for item in data["events"]["locations"]} == {
        "Bengaluru", "Chennai", "Public venue", "Member venue",
    }


async def test_level_options_each_match_existing_postgres_leaderboard(sessions, filter_records):
    if sessions.kw["bind"].dialect.name != "postgresql":
        pytest.skip("Existing leaderboard SQL requires PostgreSQL")
    async with sessions() as session:
        await session.execute(text("CREATE TYPE filter_progress_state AS ENUM ('LOCKED', 'IN_PROGRESS', 'COMPLETED')"))
        await session.execute(text(
            "ALTER TABLE level_progress ALTER COLUMN progress_status TYPE filter_progress_state "
            "USING progress_status::filter_progress_state"
        ))
        for domains in (None, [filter_records["tech"]], [filter_records["art"]]):
            for stage in (None, "Discover", "Build"):
                values = await filter_repository.get_leaderboard_levels(session, domains, stage)
                for level in range(1, 11):
                    matches = await get_candidates(session, LeaderboardQuery(stage=stage, level=level), domains)
                    assert (level in values) == bool(matches)


async def test_compatibility_check_detects_missing_catalog_without_creating_it(sessions):
    config = Config(str(Path(__file__).parents[1] / "alembic.ini"))

    def migrate(connection):
        config.attributes["connection"] = connection
        command.upgrade(config, "0003_leaderboard_compatibility")
        connection.execute(text("ALTER TABLE event_formats RENAME COLUMN format_name TO missing_name"))
        with pytest.raises(RuntimeError, match="missing column event_formats.format_name"):
            command.upgrade(config, "head")

    async with sessions.kw["bind"].begin() as connection:
        await connection.run_sync(migrate)


def test_openapi_documents_query_defaults_errors_and_security():
    operation = app.openapi()["paths"]["/api/v1/filter"]["get"]
    assert operation["operationId"] == "getFilterOptions"
    assert set(operation["responses"]) == {"200", "400", "401", "500"}
    parameters = {parameter["name"]: parameter for parameter in operation["parameters"]}
    assert set(parameters) == {"user_uuid", "leaderboard_scope", "domain", "stage"}
    assert parameters["leaderboard_scope"]["schema"]["default"] == "global"
    assert operation["security"] == [{"BearerAuth": []}]


async def test_event_choices_are_valid_listing_values_and_support_clearing(client):
    data = validate_response(await client.get("/api/v1/filter"))
    properties = CONTRACT["components"]["schemas"]["EventsEventFilters"]["properties"]
    for option_field, request_field in (
        ("sort_options", "sort_by"), ("eligibility", "eligibility"), ("fee", "fee"),
        ("prizes_and_benefits", "prizes_and_benefits"), ("sponsorship", "sponsorship"),
    ):
        schema = dict(properties[request_field])
        if schema.pop("nullable", False):
            schema["type"] = [schema["type"], "null"]
            Draft4Validator(schema).validate(None)
        for option in data["events"][option_field]:
            Draft4Validator(schema).validate(option["value"])
