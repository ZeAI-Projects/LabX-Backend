"""Behavioral coverage for the supplied OpenAPI contract and privacy boundaries."""

import json
import re
from datetime import datetime
from pathlib import Path
from uuid import uuid4

import jsonschema
import pytest
import yaml
from sqlalchemy import inspect, select

from database import base
from main import app
from src.models import profile_model
from src.models.profile_model import FounderPassport, User
from src.repository.profile_repository import ProfileRepository
from src.service.auth_service import AuthenticatedUser, get_current_user
from src.service.storage_service import MIB, StorageService
from src.utils.api_errors import ApiError


def parts(**values):
    """Encode named JSON parts as multipart text fields."""
    return [(key, (None, json.dumps(value), "application/json")) for key, value in values.items()]


def application(**overrides):
    """Return complete application details; project association is optional."""
    return {
        "legal_name": "Alex Morgan",
        "contact_email": "founder@example.org",
        "city": "Bengaluru",
        "country": "India",
        "founder_story": "Building a circular marketplace.",
        "portfolio_evidence_url": "https://example.org/portfolio",
        **overrides,
    }


def assert_contract(payload, schema_name):
    """Validate responses against the actual supplied YAML, including required keys."""
    contract = yaml.safe_load((Path(__file__).parents[1] / "docs/contracts/profile.yaml").read_text())

    def convert(value):
        if isinstance(value, list):
            return [convert(item) for item in value]
        if not isinstance(value, dict):
            return value
        nullable = value.get("nullable", False)
        result = {key: convert(item) for key, item in value.items() if key != "nullable"}
        return {"anyOf": [result, {"type": "null"}]} if nullable else result

    schema = {"$ref": f"#/components/schemas/{schema_name}", "components": convert(contract["components"])}
    jsonschema.Draft7Validator(schema, format_checker=jsonschema.FormatChecker()).validate(payload)


async def test_get_defaults_and_roadmap_aggregation(client, related, identity):
    response = await client.get("/api/v1/profiles")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert_contract(payload, "ConsolidatedProfileApiResponse")
    assert response.headers["x-request-id"] == payload["request_id"]
    profile = payload["data"]["profile"]
    assert profile["profile_type"] == "current_user"
    overview = profile["overview"]
    assert overview["kpis"] == {
        "projects_count": 1,
        "completed_missions": 1,
        "earned_badges": 1,
        "labx_points": 0,
    }
    assert overview["projects"][0]["project_uuid"] == str(related["roadmap"])
    assert overview["projects"][0]["domain"] == "Climate Tech"
    assert "missions" not in overview and "stages" not in overview
    passport = payload["data"]["founder_passport"]
    assert passport["passport_status"] == "NOT_STARTED"
    assert passport["founder_id"] == str(identity.id)
    assert passport["linked_project_options"][0]["project_id"] == str(related["roadmap"])


async def test_partial_updates_preserve_user_fields_images_and_passport(client, sessions, identity):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            profile={
                "display_name": "Original Name",
                "user_name": "original.name",
            },
            founder_passport={"draft_details": {"legal_name": "Alex Morgan"}},
        )
        + [("avatar_image", ("avatar.jpg", b"\xff\xd8\xffexample", "image/jpeg"))],
    )
    assert response.status_code == 200, response.text
    avatar = response.json()["data"]["profile"]["profile_details"]["avatar_url"]
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            profile={"user_name": "updated.name"},
        ),
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["profile"]["profile_details"]["display_name"] == "Original Name"
    assert data["profile"]["profile_details"]["user_name"] == "updated.name"
    assert data["profile"]["profile_details"]["email"] == identity.email
    assert data["profile"]["profile_details"]["avatar_url"] == avatar
    assert data["founder_passport"]["draft_details"]["legal_name"] == "Alex Morgan"
    assert data["founder_passport"]["passport_status"] == "DRAFT"
    assert_contract(response.json(), "ConsolidatedProfileApiResponse")
    async with sessions() as session:
        user = await session.get(User, identity.id)
        assert user.name == "Original Name"
        assert user.username == "updated.name"
        assert user.avatar_url == avatar
        assert user.modified_by == identity.id


async def test_draft_only_preserves_profile_and_never_submits(client):
    await client.put("/api/v1/profiles", files=parts(profile={"display_name": "Keep this name"}))
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            founder_passport={
                "passport_details": None,
                "draft_details": {**application(), "applicant_confirmation": True},
            },
        ),
    )
    assert response.status_code == 200, response.text
    data = response.json()["data"]
    assert data["profile"]["profile_details"]["display_name"] == "Keep this name"
    assert data["founder_passport"]["completion_percent"] == 75
    assert data["founder_passport"]["missing_sections"] == ["review_submission"]
    assert data["founder_passport"]["submission_timestamp"] is None


async def test_submit_from_draft_and_reject_duplicate_or_reopening(client, sessions, identity, related):
    await client.put(
        "/api/v1/profiles",
        files=parts(
            founder_passport={
                "draft_details": {
                    **application(),
                    "linked_project_id": str(related["roadmap"]),
                }
            }
        ),
    )
    request_parts = parts(passport_details={}, submission_details={"applicant_confirmation": True})
    response = await client.post("/api/v1/founder-passport", files=request_parts)
    assert response.status_code == 202, response.text
    assert_contract(response.json(), "FounderPassportApiResponse")
    passport = response.json()["data"]
    assert passport["passport_status"] == "SUBMITTED"
    assert passport["review_status"] == "PENDING"
    assert passport["completion_percent"] == 100
    assert passport["submission_timestamp"]
    assert passport["draft_details"] is None
    async with sessions() as session:
        stored = await session.scalar(select(FounderPassport).where(FounderPassport.user_id == identity.id))
        assert stored.application_status == "PENDING"
        assert not (await session.get(User, identity.id)).has_founder_passport
    assert (await client.post("/api/v1/founder-passport", files=request_parts)).status_code == 409
    assert (
        await client.put(
            "/api/v1/profiles", files=parts(founder_passport={"draft_details": {"city": "Delhi"}})
        )
    ).status_code == 409
    assert (
        await client.put("/api/v1/profiles", files=parts(profile={"display_name": "Still editable"}))
    ).status_code == 200


async def test_direct_submission_and_external_privacy(client, related):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details=application(),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 202, response.text
    own_id = response.json()["data"]["founder_id"]
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        related["other"], "other@example.org", True
    )
    response = await client.get("/api/v1/profiles", params={"profile_id": own_id})
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "ConsolidatedProfileApiResponse")
    data = response.json()["data"]
    assert data["profile"]["profile_type"] == "external_user"
    assert data["profile"]["profile_details"]["email"] is None
    assert data["profile"]["overview"]["projects"] == []
    passport = data["founder_passport"]
    assert passport["passport_status"] == "NOT_STARTED"
    assert passport["passport_id"] is None
    assert passport["passport_details"] is None
    assert passport["timeline"] == []
    assert passport["submission_timestamp"] is None


async def test_cross_owner_project_rejected_and_profile_transaction_rolled_back(
    client, related, sessions, identity
):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            profile={"display_name": "Must roll back"},
            founder_passport={"draft_details": {"linked_project_id": str(related["other_roadmap"])}},
        ),
    )
    assert response.status_code == 403
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"
        assert (await session.scalars(select(FounderPassport))).all() == []


async def test_create_missing_profile_and_email_rules(client, sessions):
    new_user = AuthenticatedUser(uuid4(), "new@example.org", True)
    app.dependency_overrides[get_current_user] = lambda: new_user
    assert (await client.get("/api/v1/profiles")).status_code == 404
    response = await client.put(
        "/api/v1/profiles", files=parts(profile={"display_name": "New", "user_name": "new"})
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["profile"]["profile_details"]["user_uuid"] == str(new_user.id)
    response = await client.put("/api/v1/profiles", files=parts(profile={"email": "unverified@example.org"}))
    assert response.status_code == 403
    async with sessions() as session:
        assert (await session.get(User, new_user.id)).email == "new@example.org"


@pytest.mark.parametrize(
    "profile",
    [
        {"display_name": "x" * 81},
        {"display_name": None},
        {"skills": None},
        {"profile_type": "current_user"},
        {"role": "ADMIN"},
        {"has_founder_passport": True},
        {"social_links": {"site": "javascript:alert(1)"}},
        {"email": "invalid"},
    ],
)
async def test_profile_validation(client, profile):
    response = await client.put("/api/v1/profiles", files=parts(profile=profile))
    assert response.status_code == 422, response.text
    assert_contract(response.json(), "ErrorResponse")


@pytest.mark.parametrize("confirmation", [False, "true", 1, None])
async def test_explicit_boolean_confirmation_required(client, confirmation):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details=application(),
            submission_details={"applicant_confirmation": confirmation},
        ),
    )
    assert response.status_code == 422


async def test_incomplete_application_has_no_side_effects(client, sessions):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details={"legal_name": "Alex"},
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 422
    async with sessions() as session:
        assert (await session.scalars(select(FounderPassport))).all() == []


async def test_bad_parts_and_query_parameters(client):
    assert (await client.get("/api/v1/profiles?unexpected=1")).status_code == 400
    assert (await client.get("/api/v1/profiles?profile_id=bad")).status_code == 422
    assert (await client.get(f"/api/v1/profiles?profile_id={uuid4()}")).status_code == 404
    assert (await client.put("/api/v1/profiles", json={"profile": {}})).status_code == 400
    assert (await client.put("/api/v1/profiles", files=[("profile", (None, "{"))])).status_code == 400
    assert (await client.put("/api/v1/profiles", files=parts(profile=None))).status_code == 422
    assert (await client.put("/api/v1/profiles", files=parts(profile={}) * 2)).status_code == 400
    assert (await client.put("/api/v1/profiles", files=parts(unknown={}))).status_code == 400
    assert (
        await client.post("/api/v1/founder-passport", files=parts(passport_details=application()))
    ).status_code == 422


async def test_json_blob_and_avatar_upload(client):
    response = await client.put(
        "/api/v1/profiles",
        files=[
            ("profile", ("profile.json", json.dumps({"display_name": "JSON Blob"}), "application/json")),
            ("avatar_image", ("avatar.png", b"\x89PNG\r\n\x1a\nexample", "image/png")),
        ],
    )
    assert response.status_code == 200, response.text
    assert response.json()["data"]["profile"]["profile_details"]["avatar_url"].startswith("https://")


async def test_evidence_upload_reuse_and_private_references(client, identity, storage):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(founder_passport={"draft_details": {}})
        + [
            ("evidence_files", ("../../story.pdf", b"%PDF-example", "application/pdf")),
        ],
    )
    assert response.status_code == 200, response.text
    reference = response.json()["data"]["founder_passport"]["draft_details"]["evidence_file_references"][0]
    assert reference.startswith(f"{identity.id}/") and ".." not in reference
    assert "http" not in reference
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details=application(portfolio_evidence_url=None, evidence_file_references=[reference]),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 202, response.text
    assert len(storage[0]) == 1


@pytest.mark.parametrize(
    "files",
    [
        [("x.pdf", b"%PDF-" + b"x" * MIB, "application/pdf")],
        [("x.pdf", b"%PDF-" + b"x" * (MIB - 5), "application/pdf")] * 3,
        [("x.pdf", b"%PDF-example", "application/pdf")] * 4,
        [("x.jpg", b"not an image", "image/jpeg")],
        [("x.exe", b"MZ", "application/octet-stream")],
    ],
)
async def test_upload_limits_and_types(client, files, storage):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(founder_passport={"draft_details": {}}) + [("evidence_files", file) for file in files],
    )
    assert response.status_code == 422, response.text
    assert not storage[0]


async def test_foreign_evidence_reference_rejected(client):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            founder_passport={
                "draft_details": {
                    "evidence_file_references": [f"{uuid4()}/private.pdf"],
                }
            }
        ),
    )
    assert response.status_code == 422


async def test_storage_compensated_when_submission_validation_fails(client, storage, sessions):
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details={"legal_name": "Alex"},
            submission_details={"applicant_confirmation": True},
        )
        + [("evidence_files", ("x.pdf", b"%PDF-example", "application/pdf"))],
    )
    assert response.status_code == 422
    assert not storage[0] and len(storage[1]) == 1
    async with sessions() as session:
        assert (await session.scalars(select(FounderPassport))).all() == []


async def test_storage_failure_rolls_back_profile(client, sessions, identity, monkeypatch):
    async def fail(service, file):
        raise ApiError(503, "File storage is unavailable.")

    monkeypatch.setattr(StorageService, "upload", fail)
    response = await client.put(
        "/api/v1/profiles",
        files=parts(profile={"display_name": "Not saved"})
        + [
            ("avatar_image", ("x.jpg", b"\xff\xd8\xffexample", "image/jpeg")),
        ],
    )
    assert response.status_code == 503
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"


async def test_database_failure_compensates_uploaded_files_and_hides_details(client, monkeypatch, storage):
    async def fail(repository, user_id):
        raise RuntimeError("postgresql://secret-password@private-host")

    monkeypatch.setattr(ProfileRepository, "get_achievements", fail)
    response = await client.put(
        "/api/v1/profiles",
        files=parts(profile={})
        + [
            ("avatar_image", ("x.jpg", b"\xff\xd8\xffexample", "image/jpeg")),
        ],
    )
    assert response.status_code == 500
    assert "secret-password" not in response.text
    assert not storage[0] and len(storage[1]) == 1
    assert_contract(response.json(), "ErrorResponse")


async def test_existing_rejected_application_cannot_be_submitted_as_first_time(client, sessions, identity):
    async with sessions.begin() as session:
        session.add(FounderPassport(user_id=identity.id, application_status="REJECTED", application_number=1))
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details=application(),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 409


async def test_inactive_or_nonfounder_accounts_forbidden(client, sessions, identity):
    async with sessions.begin() as session:
        user = await session.get(User, identity.id)
        user.role = "MENTOR"
    assert (await client.get("/api/v1/profiles")).status_code == 403
    assert (
        await client.put("/api/v1/profiles", files=parts(profile={"display_name": "No"}))
    ).status_code == 403


async def test_unique_username_conflict(client, related, sessions, identity):
    response = await client.put("/api/v1/profiles", files=parts(profile={"user_name": "other"}))
    assert response.status_code == 409
    async with sessions() as session:
        assert (await session.get(User, identity.id)).username == "alex"


async def test_missing_bearer_token_is_unauthorized(client):
    app.dependency_overrides.pop(get_current_user)
    response = await client.get("/api/v1/profiles")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert_contract(response.json(), "ErrorResponse")


async def test_generated_openapi_resolves_all_references(client):
    response = await client.get("/openapi.json")
    assert response.status_code == 200
    document = response.json()

    def check(value):
        if isinstance(value, list):
            for item in value:
                check(item)
        elif isinstance(value, dict):
            if "$ref" in value:
                target = document
                for segment in value["$ref"].removeprefix("#/").split("/"):
                    target = target[segment]
            for item in value.values():
                check(item)

    check(document)
    assert document["paths"]["/api/v1/profiles"]["put"]["security"] == [{"BearerAuth": []}]
    assert "get" not in document["paths"]["/api/v1/founder-passport"]
    assert set(document["components"]["schemas"]["ProfileUpdateFields"]["properties"]) == {
        "display_name",
        "user_name",
        "email",
    }
    assert "banner_image" not in document["components"]["schemas"]["ProfileUpdateRequest"]["properties"]


def test_profile_models_use_only_tables_and_columns_from_the_er():
    diagram = (Path(__file__).parents[1] / "docs/contracts/Labx ER 1.11.puml").read_text()
    entities = dict(re.findall(r"entity (\w+)\s*\{(.*?)\n\s*\}", diagram, re.DOTALL))
    for model in vars(profile_model).values():
        if isinstance(model, type) and issubclass(model, base) and hasattr(model, "__table__"):
            table = model.__table__
            assert table.name in entities
            columns = set(re.findall(r"^\s*(\w+)\s*:", entities[table.name], re.MULTILINE))
            assert set(table.columns.keys()) <= columns


async def test_get_uses_existing_er_and_returns_empty_values_for_unmapped_fields(client, sessions):
    async with sessions.kw["bind"].connect() as connection:
        tables = await connection.run_sync(lambda sync: inspect(sync).get_table_names())
        assert "user_profiles" not in tables and "profiles" not in tables
    response = await client.get("/api/v1/profiles")
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "ConsolidatedProfileApiResponse")
    profile = response.json()["data"]["profile"]
    details = profile["profile_details"]
    for field in ("bio", "banner_url", "collaboration_availability", "profile_completion_percent"):
        assert details[field] is None
    assert details["location"] == {"city": None, "state": None, "country": None}
    assert details["social_links"] == {}
    for field in ("skills", "interests", "external_portfolios_url"):
        assert profile["overview"][field] == []
    for field in ("goals", "professional_background", "education"):
        assert profile["overview"][field] is None


@pytest.mark.parametrize(
    "field,value",
    [
        ("bio", "Cannot save"),
        ("skills", ["React"]),
        ("location", {"city": "Bengaluru"}),
        ("interests", []),
        ("goals", "Launch"),
        ("education", "BTech"),
        ("professional_background", "Developer"),
        ("collaboration_availability", "Available"),
        ("social_links", {}),
        ("external_portfolios_url", []),
        ("banner_url", "https://example.org/banner.jpg"),
    ],
)
async def test_fields_without_er_storage_are_rejected_atomically(client, sessions, identity, field, value):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            profile={"display_name": "Must not save", field: value},
            founder_passport={"draft_details": {"legal_name": "Must not save"}},
        ),
    )
    assert response.status_code == 422
    assert field in response.json()["error"]
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"
        assert (await session.scalars(select(FounderPassport))).all() == []


async def test_banner_is_rejected_without_saving_profile_or_uploading(client, sessions, identity, storage):
    response = await client.put(
        "/api/v1/profiles",
        files=parts(profile={"display_name": "Must not save"})
        + [
            ("avatar_image", ("avatar.png", b"\x89PNG\r\n\x1a\nexample", "image/png")),
            ("banner_image", ("banner.png", b"\x89PNG\r\n\x1a\nexample", "image/png")),
        ],
    )
    assert response.status_code == 422
    assert "banner_image" in response.json()["error"]
    assert not storage[0]
    async with sessions() as session:
        assert (await session.get(User, identity.id)).name == "Alex Morgan"


async def test_issued_passport_preview_is_public_but_review_stays_private(
    client, related, sessions, identity
):
    async with sessions.begin() as session:
        user = await session.get(User, identity.id)
        user.has_founder_passport = True
        user.verification_status = "APPROVED"
        session.add(
            FounderPassport(
                user_id=identity.id,
                application_status="APPROVED",
                is_issued=True,
                issued_at=datetime(2026, 12, 1),
                review_feedback="Private reviewer comments",
                application_details=application(),
            )
        )
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(
        related["other"], "other@example.org", True
    )
    response = await client.get("/api/v1/profiles", params={"profile_id": str(identity.id)})
    assert response.status_code == 200, response.text
    assert_contract(response.json(), "ConsolidatedProfileApiResponse")
    passport = response.json()["data"]["founder_passport"]
    assert passport["passport_issued"] is True
    assert passport["passport_status"] == "APPROVED"
    assert passport["issued_at"]
    assert passport["review_details"]["comments"] == []
    assert passport["passport_details"] is None


async def test_evidence_size_limit_applies_across_draft_saves(client, storage):
    file = ("evidence_files", ("x.pdf", b"%PDF-" + b"x" * (MIB - 5), "application/pdf"))
    draft = parts(founder_passport={"draft_details": {}})
    assert (await client.put("/api/v1/profiles", files=draft + [file, file])).status_code == 200
    response = await client.put("/api/v1/profiles", files=draft + [file])
    assert response.status_code == 422
    assert len(storage[0]) == 2
    response = await client.put(
        "/api/v1/profiles",
        files=parts(
            founder_passport={"draft_details": {"evidence_file_references": []}},
        ),
    )
    assert response.status_code == 200
    assert response.json()["data"]["founder_passport"]["draft_details"]["evidence_file_references"] == []


async def test_unverified_identity_cannot_submit(client, identity):
    app.dependency_overrides[get_current_user] = lambda: AuthenticatedUser(identity.id, identity.email, False)
    response = await client.post(
        "/api/v1/founder-passport",
        files=parts(
            passport_details=application(),
            submission_details={"applicant_confirmation": True},
        ),
    )
    assert response.status_code == 403


async def test_total_multipart_body_limit(client):
    response = await client.put(
        "/api/v1/profiles",
        content=b"x" * (13 * MIB + 1),
        headers={"Content-Type": "multipart/form-data; boundary=test"},
    )
    assert response.status_code == 413


async def test_files_require_matching_json_parts(client):
    image = ("avatar_image", ("x.jpg", b"\xff\xd8\xffexample", "image/jpeg"))
    evidence = ("evidence_files", ("x.pdf", b"%PDF-example", "application/pdf"))
    assert (await client.put("/api/v1/profiles", files=[image])).status_code == 422
    assert (
        await client.put("/api/v1/profiles", files=parts(founder_passport={}) + [image])
    ).status_code == 422
    assert (await client.put("/api/v1/profiles", files=parts(profile={}) + [evidence])).status_code == 422
