"""Compatibility and validation for the five routes supplied in the ZIP."""

from uuid import uuid4

import pytest
from sqlalchemy.exc import SQLAlchemyError

from src.models.employee_model import Employee
from src.repository import employee_repository


async def test_original_health_routes(client):
    assert (await client.get("/")).json() == "Congratulations, it's a web app!"
    assert (await client.get("/health")).json() == {
        "status_code": 200,
        "status_message": "healthy",
        "data": None,
    }


async def test_original_achievement_route(client, related):
    response = await client.get("/achievements")
    assert response.status_code == 200
    assert response.json()["data"][0]["achievement_name"] == "First Steps"
    assert "reward_points" in response.json()["data"][0]


async def test_employee_list_search_sort_and_detail(client, sessions):
    employee_id = uuid4()
    async with sessions.begin() as session:
        session.add(Employee(employee_id=employee_id, first_name="Alex", email="alex@example.org"))
        session.add(Employee(first_name="Zoe", email="zoe@example.org"))
    response = await client.get("/employee-details", params={"sort_by": "DESC", "limit": 1})
    assert response.status_code == 200
    assert response.json()["data"][0]["first_name"] == "Zoe"
    response = await client.get("/employee-details", params={"search": "alex"})
    assert len(response.json()["data"]) == 1
    response = await client.get(f"/employee-details/{employee_id}")
    assert response.status_code == 200
    assert response.json()["data"]["employee_id"] == str(employee_id)
    assert (await client.get(f"/employee-details/{uuid4()}")).status_code == 404
    assert (await client.get("/employee-details/not-a-uuid")).status_code == 422


@pytest.mark.parametrize(
    "query",
    ["page=bad", "page=0", "limit=-1", "limit=101", "sort_by=invalid", "sort_column=DROP", "unexpected=true"],
)
async def test_employee_bad_queries_are_client_errors(client, query):
    response = await client.get("/employee-details?" + query)
    assert response.status_code == 400
    assert response.json()["status_code"] == 400


async def test_employee_database_failure_does_not_leak_details(client, monkeypatch):
    async def fail(*args, **kwargs):
        raise SQLAlchemyError("private SQL and credentials")

    monkeypatch.setattr(employee_repository, "get_all_employees", fail)
    response = await client.get("/employee-details")
    assert response.status_code == 500
    assert "private SQL" not in response.text
