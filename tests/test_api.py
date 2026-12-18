from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import func, select

from app import bootstrap
from app.models import Company, User

from conftest import TEST_PASSWORD


def test_health_and_openapi(client):
    assert client.get("/health").json() == {"status": "ok"}
    schema = client.get("/openapi.json").json()
    assert schema["components"]["securitySchemes"]["HTTPBearer"]["scheme"] == "bearer"


def test_login_and_token_validation(client, accounts, settings):
    assert client.get("/users/me").status_code == 401
    for login in ({"username": "owner", "password": "incorrect"}, {"username": "missing", "password": TEST_PASSWORD}):
        response = client.post("/auth/login", json=login)
        assert response.status_code == 401
        assert response.headers["WWW-Authenticate"] == "Bearer"

    response = client.post("/auth/login", json={"username": " OWNER ", "password": TEST_PASSWORD})
    assert response.status_code == 200
    token = response.json()["access_token"]
    profile = client.get("/users/me", headers={"Authorization": f"Bearer {token}"}).json()
    assert profile["username"] == "owner"
    assert {"hashed_password", "password"}.isdisjoint(profile)

    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": str(accounts["owner"].id), "iat": now - timedelta(hours=1), "exp": now - timedelta(minutes=1)},
        settings.jwt_secret.get_secret_value(), algorithm="HS256",
    )
    for invalid in (expired, f"invalid.{token}"):
        assert client.get("/users/me", headers={"Authorization": f"Bearer {invalid}"}).status_code == 401


def test_company_crud_and_validation(client, headers):
    admin = headers["admin"]
    assert client.get("/companies", headers=headers["owner"]).status_code == 403
    assert client.post("/companies", json={"name": "Example", "mode": "remote", "rating": 6}, headers=admin).status_code == 422
    response = client.post("/companies", json={"name": "  Second  ", "mode": "hybrid"}, headers=admin)
    assert response.status_code == 201
    company = response.json()
    assert company["name"] == "Second" and company["rating"] == 0
    path = f"/companies/{company['id']}"
    assert client.get(path, headers=admin).json() == company
    assert client.get("/companies?offset=1&limit=1", headers=admin).json() == [company]
    assert client.patch(path, json={"rating": 4}, headers=admin).json()["rating"] == 4
    assert client.patch(path, json={"name": None}, headers=admin).status_code == 422
    assert client.delete(path, headers=admin).status_code == 204
    assert client.get(path, headers=admin).status_code == 404


def test_user_crud_and_deactivation(client, accounts, headers):
    admin = headers["admin"]
    data = {
        "company_id": accounts["owner"].company_id, "username": "NEWUSER",
        "email": "NEWUSER@example.com", "first_name": "New", "last_name": "Tester", "password": TEST_PASSWORD,
    }
    assert client.post("/users", json=data, headers=headers["owner"]).status_code == 403
    invalid = client.post("/users", json={**data, "password": "tiny-secret"}, headers=admin)
    assert invalid.status_code == 422 and "tiny-secret" not in invalid.text
    assert client.post("/users", json={**data, "company_id": 9999}, headers=admin).status_code == 404
    response = client.post("/users", json=data, headers=admin)
    assert response.status_code == 201
    user = response.json()
    assert user["username"] == "newuser" and user["email"] == "newuser@example.com"
    assert {"hashed_password", "password"}.isdisjoint(user)
    path = f"/users/{user['id']}"
    assert client.get(path, headers=admin).json() == user
    assert user in client.get("/users", headers=admin).json()
    assert client.post("/users", json={**data, "username": "newuser"}, headers=admin).status_code == 409

    new_password = "replacement-password"
    assert client.patch(path, json={"password": new_password}, headers=admin).status_code == 200
    assert client.post("/auth/login", json={"username": "newuser", "password": TEST_PASSWORD}).status_code == 401
    login = client.post("/auth/login", json={"username": "newuser", "password": new_password})
    assert login.status_code == 200
    active_token = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.patch(path, json={"is_active": False}, headers=admin).status_code == 200
    assert client.get("/users/me", headers=active_token).status_code == 401
    assert client.post("/auth/login", json={"username": "newuser", "password": new_password}).status_code == 401
    assert client.delete(path, headers=admin).status_code == 204
    assert client.patch(f"/users/{accounts['admin'].id}", json={"is_admin": False}, headers=admin).status_code == 409


def test_task_lifecycle_filters_and_ownership(client, accounts, headers):
    owner = headers["owner"]
    other = headers["other"]
    admin = headers["admin"]
    other_id = accounts["other"].id
    assert client.post("/tasks", json={"summary": "Blocked", "user_id": other_id}, headers=owner).status_code == 403
    assert client.post("/tasks", json={"summary": "   ", "status": "invalid"}, headers=owner).status_code == 422
    response = client.post("/tasks", json={"summary": "First", "description": "Details"}, headers=owner)
    assert response.status_code == 201
    task = response.json()
    assert task["status"] == "todo" and task["priority"] == "medium"
    assert task["user_id"] == accounts["owner"].id
    assignee = client.post("/tasks", json={"summary": "Second", "priority": "high", "user_id": other_id}, headers=admin)
    assert assignee.status_code == 201 and assignee.json()["user_id"] == other_id
    path = f"/tasks/{task['id']}"

    assert client.get(path, headers=owner).json() == task
    assert client.get(path, headers=admin).json() == task
    assert client.get(path, headers=other).status_code == 404
    assert client.patch(path, json={"status": "done"}, headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.get("/tasks", headers=owner).json() == [task]
    assert client.get(f"/tasks?user_id={other_id}", headers=owner).status_code == 403
    assert client.get("/tasks?priority=high&offset=0&limit=1", headers=admin).json() == [assignee.json()]
    assert client.get("/tasks?offset=1&limit=1", headers=admin).json() == [assignee.json()]
    assert client.get("/tasks?limit=101", headers=admin).status_code == 422
    assert client.patch(path, json={}, headers=owner).status_code == 422
    assert client.patch(path, json={"user_id": other_id}, headers=owner).status_code == 422
    response = client.patch(path, json={"status": "done", "description": None}, headers=owner)
    assert response.status_code == 200
    assert response.json()["status"] == "done" and response.json()["description"] is None
    assert client.get("/tasks?status=done", headers=owner).json() == [response.json()]
    assert client.delete(path, headers=owner).status_code == 204
    assert client.get(path, headers=admin).status_code == 404


def test_delete_requires_removing_dependents(client, accounts, headers):
    admin = headers["admin"]
    owner = accounts["owner"]
    response = client.post("/tasks", json={"summary": "Dependent task"}, headers=headers["owner"])
    assert response.status_code == 201
    task_id = response.json()["id"]
    assert client.delete(f"/companies/{owner.company_id}", headers=admin).status_code == 409
    assert client.delete(f"/users/{owner.id}", headers=admin).status_code == 409
    assert client.delete(f"/tasks/{task_id}", headers=admin).status_code == 204
    assert client.delete(f"/users/{owner.id}", headers=admin).status_code == 204


def test_bootstrap_is_atomic(factory, client, monkeypatch):
    args = ["bootstrap", "--company", "Example", "--mode", "remote", "--email", "admin@example.com",
            "--username", "admin", "--first-name", "First", "--last-name", "Admin"]
    monkeypatch.setattr("sys.argv", args)
    monkeypatch.setattr(bootstrap, "getpass", lambda prompt: TEST_PASSWORD)
    monkeypatch.setattr(bootstrap, "session_factory", lambda: factory)
    bootstrap.main()
    with pytest.raises(SystemExit) as error:
        bootstrap.main()
    assert error.value.code == 2
    with factory() as session:
        assert session.scalar(select(func.count()).select_from(Company)) == 1
        assert session.scalar(select(func.count()).select_from(User)) == 1
    assert client.post("/auth/login", json={"username": "admin", "password": TEST_PASSWORD}).status_code == 200