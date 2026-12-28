"""API behavior against openapi (3).yaml and the unchanged ER 1.13."""

import base64
import json
import re
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from uuid import uuid4

import httpx
import jsonschema
import pytest
import yaml
from fastapi.responses import JSONResponse
from sqlalchemy import inspect, select

from config import Settings
from database import base, get_db_session
from main import app
from src.models.passport_model import FounderPassport
from src.models.profile_model import User
from src.models.roadmap_model import Level, LevelProgress, MissionSubmission, RoadmapDetail, Stage
from src.repository import founder_repository
from src.service import auth_service
from src.service.auth_service import get_current_user
from src.service.storage_service import StorageService
from src.utils.api_errors import ApiError
from src.utils import helper_utils
from src.routes import routes as api_routes
from src.validators.validator import MIB

PDF = ("evidence_files", ("evidence.pdf", b"%PDF-example", "application/pdf"))
JPEG = ("avatar_image", ("avatar.jpg", b"\xff\xd8\xffexample", "image/jpeg"))


def parts(**values):
    """Encode object parts as JSON, with the action as a plain form field."""
    return [
        (
            key,
            (
                None,
                value if key == "type" else json.dumps(value),
                "text/plain" if key == "type" else "application/json",
            ),
        )
        for key, value in values.items()
    ]


def application(**overrides):
    return {
        "legal_name": "Alex Morgan",
        "contact_email": "founder@example.org",
        "country": "India",
        "founder_story": "Building a circular marketplace.",
        **overrides,
    }


def submission(**overrides):
    return parts(
        type="submit",
        passport_details=application(**overrides),
        submission_details={"applicant_confirmation": True},
    ) + [PDF]


@lru_cache
def contract_components():
    contract = yaml.safe_load((Path(__file__).parents[1] / "openapi (3).yaml").read_text(encoding="utf-8"))

    def convert(value):
        if isinstance(value, list):
            return [convert(item) for item in value]
        if not isinstance(value, dict):
            return value
        result = {key: convert(item) for key, item in value.items() if key != "nullable"}
        return {"anyOf": [result, {"type": "null"}]} if value.get("nullable") else result

    return convert(contract["components"])


def assert_contract(payload, schema_name):
    schema = {"$ref": f"#/components/schemas/{schema_name}", "components": contract_components()}
    jsonschema.Draft7Validator(schema, format_checker=jsonschema.FormatChecker()).validate(payload)


async def test_profile_and_passport_defaults_match_unified_contract(client, related, identity):
    response = await client.get("/api/v1/profiles")
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "ProfileReadApiResponse")
    assert response.headers["x-request-id"] == response.json()["request_id"]
    assert response.headers["cache-control"] == "no-store"
    profile = response.json()["data"]
    assert "founder_passport" not in profile
    assert profile["profileType"] == "SELF"
    assert profile["profile_details"]["user_uuid"] == str(identity.id)
    assert profile["overview"]["kpi"] == {
        "projects_count": 1,
        "completed_missions": 1,
        "earned_badges": 1,
        "labx_points": 0,
    }
    assert profile["overview"]["project_progression"][0]["name"] == "GreenLoop"
    response = await client.get("/api/v1/founder-passport")
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "FounderPassportReadResponse")
    passport = response.json()["data"]
    assert passport["application"]["status"] == "not_applied"
    assert passport["application"]["details"] == {}
    assert passport["passport_information"]["passport_number"] is None
    assert passport["application_time"] == {"draft_saved_at": None, "submitted_at": None, "timeline": []}


async def test_progress_uses_er_relationships(client, related, sessions, identity):
    stage, level, mission = uuid4(), uuid4(), uuid4()
    async with sessions.begin() as session:
        session.add(Stage(id=stage, stage_name="Discover", stage_order=1))
        await session.flush()
        session.add(Level(id=level, stage_id=stage, level_order=2))
        await session.flush()
        session.add_all(
            [
                LevelProgress(
                    id=uuid4(), roadmap_id=related["roadmap"], level_id=level, progress_status="IN_PROGRESS"
                ),
                RoadmapDetail(id=uuid4(), roadmap_id=related["roadmap"], mission_id=mission),
                RoadmapDetail(id=uuid4(), roadmap_id=related["roadmap"], mission_id=uuid4()),
                MissionSubmission(
                    id=uuid4(),
                    roadmap_id=related["roadmap"],
                    mission_id=mission,
                    user_id=identity.id,
                    ai_assessment_status="APPROVED",
                ),
            ]
        )
    response = await client.get("/api/v1/profiles")
    assert_contract(response.json(), "ProfileReadApiResponse")
    progress = response.json()["data"]["overview"]["project_progression"][0]
    assert (
        progress["stage"],
        progress["level"],
        progress["approved_missions"],
        progress["completed_percentage"],
    ) == (
        "Discover",
        2,
        1,
        50,
    )


async def test_json_and_multipart_updates_preserve_identity_and_passport(client, sessions, identity):
    assert (await client.post("/api/v1/founder-passport", files=parts(type="draft"))).status_code == 200
    response = await client.put(
        "/api/v1/profiles", files=parts(profile={"display_name": "New Name"}) + [JPEG]
    )
    assert response.status_code == 200, response.text
    avatar = response.json()["data"]["profile_details"]["avatar_url"]
    response = await client.put("/api/v1/profiles", json={"profile": {"display_name": "Changed Again"}})
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "ProfileReadApiResponse")
    details = response.json()["data"]["profile_details"]
    assert details["user_name"] == "alex" and details["email"] == identity.email
    assert details["avatar_url"] == avatar
    async with sessions() as session:
        passport = await session.scalar(select(FounderPassport))
        assert passport.application_status == "DRAFT"


async def test_json_avatar_upload_removal_and_omission(client, storage):
    content = b"\xff\xd8\xffexample"
    avatar = {
        "name": "avatar.jpg",
        "type": "image/jpeg",
        "size": len(content),
        "dataUrl": "data:image/jpeg;base64," + base64.b64encode(content).decode(),
    }
    response = await client.put("/api/v1/profiles", json={"profile": {"avatar": avatar}})
    assert response.status_code == 200, response.text
    assert response.json()["data"]["profile_details"]["avatar_url"].startswith("https://")
    assert len(storage[0]) == 1
    response = await client.put("/api/v1/profiles", json={"profile": {}})
    assert response.json()["data"]["profile_details"]["avatar_url"] is not None
    response = await client.put("/api/v1/profiles", json={"profile": {"avatar": None}})
    assert response.json()["data"]["profile_details"]["avatar_url"] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("user_name", "other"),
        ("email", "other@example.org"),
        ("bio", "Biography"),
        ("location", {"city": "Chennai"}),
        ("skills", ["Python"]),
        ("interests", []),
        ("goals", "Build"),
        ("education", "Degree"),
        ("professional_background", "Engineer"),
        ("banner", None),
        ("fundraising_status", "raising"),
        ("public_email", "public@example.org"),
        ("external_portfolios_url", []),
        ("collaboration_availability", "Open to collaboration"),
        ("social_links", {}),
        ("role", "ADMIN"),
    ],
)
@pytest.mark.parametrize("transport", ["json", "multipart"])
async def test_unsupported_and_readonly_edits_rejected_atomically(
    client, sessions, identity, field, value, transport
):
    payload = {"profile": {"display_name": "Must not save", field: value}}
    kwargs = {"json": payload} if transport == "json" else {"files": parts(**payload)}
    response = await client.put("/api/v1/profiles", **kwargs)
    assert response.status_code == 422, response.text
    assert "ER 1.13" in response.json()["error"]
    assert_contract(response.json(), "ErrorResponse")
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"profile": None},
        {"profile": {"display_name": None}},
        {"profile": {"display_name": " "}},
        {"profile": {"display_name": "x" * 81}},
        {"profile": {}, "founder_passport": {}},
        {"profile": {"avatar": {}}},
    ],
)
async def test_profile_validation(client, payload):
    assert (await client.put("/api/v1/profiles", json=payload)).status_code == 422


async def test_draft_submit_and_resave_preserve_one_record(client, sessions, identity):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="draft",
            passport_details={"legal_name": "Alex"},
            submission_details={"applicant_confirmation": False},
        )
        + [PDF],
    )
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "FounderPassportApiResponse")
    assert response.json()["data"] == {"user_id": str(identity.id)}
    async with sessions() as session:
        passport_id = (await session.scalar(select(FounderPassport))).id
    response = await client.get("/api/v1/founder-passport")
    assert_contract(response.json(), "FounderPassportReadResponse")
    data = response.json()["data"]
    reference = data["application"]["details"]["evidence_files"][0]["reference"]
    assert reference.startswith(str(identity.id) + "/")
    assert data["application"]["details"]["evidence_files"][0]["file_name"] == "evidence.pdf"
    assert data["application"]["details"]["applicant_confirmation"] is False
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="submit",
            passport_details=application(evidence_file_references=[reference]),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 202, response.text
    assert_contract(response.json(), "FounderPassportApiResponse")
    # The new contract explicitly upserts existing submissions and drafts.
    assert (await client.post("/api/v1/founder-passport", files=submission())).status_code == 202
    assert (await client.post("/api/v1/founder-passport", files=parts(type="draft"))).status_code == 200
    response = await client.get("/api/v1/founder-passport")
    assert_contract(response.json(), "FounderPassportReadResponse")
    data = response.json()["data"]
    timeline = data["application_time"]["timeline"]
    assert data["application"]["status"] == "draft"
    assert len(timeline) == 4
    assert timeline[0]["event"] == "DRAFT_SAVED"
    assert [event["timestamp"] for event in timeline] == sorted(
        [event["timestamp"] for event in timeline],
        reverse=True,
    )
    async with sessions() as session:
        records = list(await session.scalars(select(FounderPassport)))
        assert len(records) == 1 and records[0].id == passport_id
        assert (await session.get(User, identity.id)).has_founder_passport is False


async def test_optional_city_and_url_not_required_for_submission(client):
    response = await client.post("/api/v1/founder-passport", files=submission())
    assert response.status_code == 202, response.text
    response = await client.get("/api/v1/founder-passport")
    assert response.json()["data"]["application"]["status"] == "submitted"


async def test_public_profile_and_passport_selector_privacy(client, related, identity):
    for target in (related["other"], identity.id):
        response = await client.get(f"/api/v1/profiles/{target}")
        assert_contract(response.json(), "ProfileReadApiResponse")
        data = response.json()["data"]
        assert data["profileType"] == "OTHER"
        assert data["profile_details"]["email"] is None
        assert data["overview"]["project_progression"] == []
        assert all(value is None for value in data["overview"]["kpi"].values())
        assert "founder_passport" not in data
    response = await client.get("/api/v1/founder-passport", params={"profile_id": str(related["other"])})
    assert response.status_code == 400


@pytest.mark.parametrize("confirmation", [False, "true", 1, None])
async def test_submission_requires_explicit_true_boolean(client, sessions, confirmation):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="submit",
            passport_details=application(),
            submission_details={"applicant_confirmation": confirmation},
        )
        + [PDF],
    )
    assert response.status_code == 422
    async with sessions() as session:
        assert await session.scalar(select(FounderPassport)) is None


async def test_submission_requires_file_and_complete_request(client, sessions, storage):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="submit",
            passport_details=application(portfolio_evidence_url="https://example.org/portfolio"),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 422
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="submit",
            passport_details={"legal_name": "Incomplete"},
            submission_details={"applicant_confirmation": True},
        )
        + [PDF],
    )
    assert response.status_code == 422
    assert storage[0] == {}
    async with sessions() as session:
        assert await session.scalar(select(FounderPassport)) is None


async def test_cross_owner_project_and_evidence_rejected(client, related, sessions, storage):
    response = await client.post(
        "/api/v1/founder-passport", files=submission(linked_project_id=str(related["other_roadmap"]))
    )
    assert response.status_code == 403
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            type="draft",
            passport_details={"evidence_file_references": [f"{related['other']}/private.pdf"]},
        ),
    )
    assert response.status_code == 422
    async with sessions() as session:
        assert await session.scalar(select(FounderPassport)) is None
    assert storage[0] == {}


@pytest.mark.parametrize(
    "field,value",
    [
        ("legal_name", "x" * 121),
        ("country", "x" * 101),
        ("city", "x" * 101),
        ("founder_story", "x" * 3001),
        ("contact_email", "invalid"),
        ("evidence_file_references", ["a", "a"]),
        ("application_status", "APPROVED"),
        ("_workflow", {}),
    ],
)
async def test_passport_field_validation(client, field, value):
    response = await client.post(
        "/api/v1/founder-passport", files=parts(type="draft", passport_details={field: value})
    )
    assert response.status_code == 422


@pytest.mark.parametrize(
    "files",
    [
        [("avatar_image", ("avatar.jpg", b"\xff\xd8\xff" + b"x" * (MIB // 2), "image/jpeg"))],
        [("avatar_image", ("avatar.jpg", b"fake", "image/jpeg"))],
        [("avatar_image", ("avatar.svg", b"<svg/>", "image/svg+xml"))],
        [("banner_image", ("banner.jpg", b"\xff\xd8\xff", "image/jpeg"))],
    ],
)
async def test_image_limits_and_unsupported_banner(client, storage, files):
    response = await client.put("/api/v1/profiles", files=parts(profile={}) + files)
    assert response.status_code == 422
    assert storage[0] == {}


async def test_combined_evidence_limits_apply_across_saves(client, storage):
    large = ("evidence_files", ("file.pdf", b"%PDF-" + b"x" * (MIB - 5), "application/pdf"))
    response = await client.post("/api/v1/founder-passport", files=parts(type="draft") + [large, large])
    assert response.status_code == 200, response.text
    response = await client.post("/api/v1/founder-passport", files=parts(type="draft") + [PDF])
    assert response.status_code == 422
    assert len(storage[0]) == 2
    response = await client.post("/api/v1/founder-passport", files=parts(type="draft") + [PDF] * 4)
    assert response.status_code == 422


async def test_storage_failure_rolls_back_profile(client, sessions, identity, monkeypatch):
    async def fail(service, file):
        raise ApiError(503, "Storage unavailable")

    monkeypatch.setattr(StorageService, "upload", fail)
    response = await client.put(
        "/api/v1/profiles", files=parts(profile={"display_name": "Do not save"}) + [JPEG]
    )
    assert response.status_code == 503
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"


@pytest.mark.parametrize("route", ["profile", "passport"])
async def test_database_failure_compensates_uploads_and_hides_details(client, monkeypatch, storage, route):
    async def fail(repository):
        raise RuntimeError("private database password SQL diagnostic")

    monkeypatch.setattr(founder_repository, "flush", fail)
    if route == "profile":
        response = await client.put("/api/v1/profiles", files=parts(profile={}) + [JPEG])
    else:
        response = await client.post("/api/v1/founder-passport", files=submission())
    assert response.status_code == 500
    assert_contract(response.json(), "ErrorResponse")
    assert "private database" not in response.text
    assert storage[0] == {} and len(storage[1]) == 1


@pytest.mark.parametrize("status", ["APPROVED", "REVOKED"])
async def test_protected_passports_not_overwritten(client, sessions, identity, status):
    async with sessions.begin() as session:
        session.add(FounderPassport(user_id=identity.id, application_status=status))
    assert (await client.post("/api/v1/founder-passport", files=submission())).status_code == 409


async def test_rejected_application_can_be_resubmitted_in_place(client, sessions, identity):
    async with sessions.begin() as session:
        passport = FounderPassport(
            user_id=identity.id, application_status="REJECTED", review_feedback="Old review"
        )
        session.add(passport)
    response = await client.post("/api/v1/founder-passport", files=submission())
    assert response.status_code == 202
    async with sessions() as session:
        saved = await session.get(FounderPassport, passport.id)
        assert saved.application_status == "PENDING" and saved.review_feedback is None


async def test_multiple_active_records_require_reconciliation(client, sessions, identity):
    async with sessions.begin() as session:
        session.add_all(
            [FounderPassport(user_id=identity.id, application_number=number) for number in (1, 2)]
        )
    assert (await client.post("/api/v1/founder-passport", files=parts(type="draft"))).status_code == 409
    assert (await client.get("/api/v1/founder-passport")).status_code == 409


async def test_profile_uses_user_id_from_verified_access_token(identity, monkeypatch):
    settings = Settings(_env_file=None, jwt_secret_key="test-secret-key-" * 3)
    monkeypatch.setattr(auth_service, "get_settings", lambda: settings)
    monkeypatch.setattr(helper_utils, "get_settings", lambda: settings)
    captured_user_ids = []

    async def capture_controller_user_id(request, database, user_id, profile_id=None):
        captured_user_ids.append(user_id)
        return JSONResponse({"user_id": str(user_id)})

    monkeypatch.setattr(
        api_routes.profiles_controller,
        "get_profile",
        capture_controller_user_id,
    )
    monkeypatch.setitem(app.dependency_overrides, get_db_session, lambda: None)
    monkeypatch.delitem(app.dependency_overrides, get_current_user, raising=False)
    token = helper_utils.get_jwt(
        {"user_id": str(identity.id)},
        timedelta(minutes=5),
        "access",
    )

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app),
        base_url="http://test",
    ) as client:
        response = await client.get(
            "/api/v1/profiles",
            headers={"Authorization": f"Bearer {token}"},
        )
        missing_token = await client.get("/api/v1/profiles")

    assert response.status_code == 200, response.text
    assert captured_user_ids == [identity.id]
    assert response.json()["user_id"] == str(identity.id)
    assert missing_token.status_code == 401


async def test_unknown_account_is_not_created_by_profile_editor(client):
    app.dependency_overrides[get_current_user] = lambda: uuid4()
    assert (
        await client.put("/api/v1/profiles", json={"profile": {"display_name": "New"}})
    ).status_code == 404


@pytest.mark.parametrize("role,active", [("MENTOR", True), ("FOUNDER", False)])
async def test_founder_access_required(client, sessions, identity, role, active):
    async with sessions.begin() as session:
        user = await session.get(User, identity.id)
        user.role, user.is_active = role, active
    assert (await client.get("/api/v1/profiles")).status_code == 403
    assert (await client.get("/api/v1/founder-passport")).status_code == 403


async def test_unverified_identity_cannot_submit(client, sessions, identity):
    async with sessions.begin() as session:
        user = await session.get(User, identity.id)
        user.is_verified = False
    assert (await client.post("/api/v1/founder-passport", files=submission())).status_code == 403


async def test_missing_token_rejected_for_all_feature_routes(client):
    app.dependency_overrides.pop(get_current_user)
    for method, path in [
        ("get", "/profiles"),
        ("put", "/profiles"),
        ("get", "/founder-passport"),
        ("post", "/founder-passport"),
    ]:
        response = await getattr(client, method)("/api/v1" + path)
        assert response.status_code == 401
        assert_contract(response.json(), "ErrorResponse")


async def test_achievement_routes_reject_missing_token(client):
    app.dependency_overrides.pop(get_current_user)
    for path in ("/achievements", f"/achievements/{uuid4()}"):
        response = await client.get("/api/v1" + path)
        assert response.status_code == 401


async def test_malformed_bodies_and_query_parameters(client):
    assert (
        await client.put("/api/v1/profiles", content="broken", headers={"content-type": "application/json"})
    ).status_code == 400
    assert (await client.put("/api/v1/profiles", json=[])).status_code == 422
    assert (await client.put("/api/v1/profiles", files=[("profile", (None, "bad"))])).status_code == 400
    assert (await client.put("/api/v1/profiles", files=parts(profile={}) * 2)).status_code == 400
    assert (await client.get("/api/v1/profiles?profile_id=bad")).status_code == 400
    assert (await client.get("/api/v1/profiles/not-a-uuid")).status_code == 422
    assert (await client.get("/api/v1/profiles?unknown=x")).status_code == 400
    assert (
        await client.post("/api/v1/founder-passport", files=parts(passport_details={}))
    ).status_code == 422
    assert (await client.post("/api/v1/founder-passport", files=parts(type="draft") * 2)).status_code == 400


async def test_bounded_requests_and_image_size_mismatch(client):
    response = await client.put(
        "/api/v1/profiles", content=b"x" * (MIB + 1), headers={"content-type": "application/json"}
    )
    assert response.status_code == 413
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(type="draft")
        + [
            ("evidence_files", ("large.pdf", b"x" * (4 * MIB), "application/pdf")),
        ],
    )
    assert response.status_code == 413
    avatar = {"name": "a.jpg", "type": "image/jpeg", "size": 20, "dataUrl": "data:image/jpeg;base64,/9j/"}
    assert (await client.put("/api/v1/profiles", json={"profile": {"avatar": avatar}})).status_code == 422


async def test_json_blob_parts_supported(client):
    response = await client.put(
        "/api/v1/profiles",
        files=[
            ("profile", ("profile.json", json.dumps({"display_name": "Blob Upload"}), "application/json")),
        ],
    )
    assert response.status_code == 200


async def test_generated_openapi_resolves_references_and_exposes_only_scoped_routes(client):
    schema = (await client.get("/openapi.json")).json()
    assert set(schema["paths"]) == {
        "/",
        "/health",
        "/achievements",
        "/employee-details",
        "/employee-details/{employee_id}",
        "/api/v1/profiles",
        "/api/v1/founder-passport",
        "/api/v1/leaderboard",
        "/api/v1/filter",
    }
    assert set(schema["paths"]["/api/v1/founder-passport"]) == {"get", "post"}
    assert set(schema["paths"]["/api/v1/profiles"]["put"]["requestBody"]["content"]) == {
        "application/json",
        "multipart/form-data",
    }

    def check(value):
        if isinstance(value, dict):
            if "$ref" in value:
                target = schema
                for key in value["$ref"].removeprefix("#/").split("/"):
                    target = target[key]
            for nested in value.values():
                check(nested)
        elif isinstance(value, list):
            for nested in value:
                check(nested)

    check(schema)


def test_models_use_only_er_113_columns():
    diagram = (Path(__file__).parents[1] / "Labx ER 1.13.puml").read_text()
    for table in base.metadata.tables.values():
        if table.name == "employees":  # The archive's standalone legacy demo table.
            continue
        section = re.search(r"entity\s+" + table.name + r"\s*\{(.*?)\n\s*\}", diagram, re.S).group(1)
        columns = set(re.findall(r"^\s*(\w+)\s*:", section, re.M))
        assert set(table.columns.keys()) <= columns, table.name


async def test_no_profile_extension_tables_created(sessions):
    async with sessions.kw["bind"].connect() as connection:
        tables = await connection.run_sync(lambda conn: inspect(conn).get_table_names())
    assert "profiles" not in tables and "user_profiles" not in tables
