"""Authentication and authorization tests."""
from __future__ import annotations


def test_register_login_flow(client):
    response = client.post("/api/auth/register", json={
        "full_name": "Flow User",
        "email": "flowuser@example.com",
        "password": "Password123",
    })
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["role"] == "user"

    login = client.post("/api/auth/login", json={
        "email": "flowuser@example.com", "password": "Password123",
    })
    assert login.status_code == 200
    assert login.json()["access_token"]


def test_register_duplicate_email(client):
    payload = {
        "full_name": "Dup User", "email": "dup@example.com", "password": "Password123",
    }
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_weak_password_rejected(client):
    response = client.post("/api/auth/register", json={
        "full_name": "Weak User", "email": "weak@example.com", "password": "short",
    })
    assert response.status_code == 422


def test_login_wrong_password(client):
    response = client.post("/api/auth/login", json={
        "email": "flowuser@example.com", "password": "WrongPass123",
    })
    assert response.status_code == 401


def test_invalid_token_rejected(client):
    response = client.get(
        "/api/users/profile", headers={"Authorization": "Bearer garbage.token.here"}
    )
    assert response.status_code == 401


def test_protected_route_requires_auth(client):
    assert client.get("/api/users/profile").status_code in (401, 403)


def test_profile_roundtrip(client, auth_headers):
    response = client.get("/api/users/profile", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["email"]

    updated = client.put("/api/users/profile", headers=auth_headers, json={
        "technical_skills": ["Python", "SQL"],
        "preferred_roles": ["Backend Developer"],
        "work_mode_preference": "remote",
    })
    assert updated.status_code == 200
    assert "Python" in updated.json()["technical_skills"]


def test_admin_endpoints_forbidden_for_user(client, auth_headers):
    response = client.get("/api/admin/users", headers=auth_headers)
    assert response.status_code == 403


def test_forgot_password_never_reveals_account(client):
    response = client.post("/api/auth/forgot-password",
                           json={"email": "nobody@example.com"})
    assert response.status_code == 200