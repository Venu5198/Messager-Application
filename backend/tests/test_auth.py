"""Tests for registration, login, credentials, duplicate usernames, sessions, and profile."""

from fastapi.testclient import TestClient

from backend.tests.helpers import auth_headers, register_user


def test_register_login_and_me(client: TestClient) -> None:
    reg = register_user(client, "alice", "Alice Smith", "password123")
    assert reg["user"]["username"] == "alice"
    assert reg["access_token"]

    me_res = client.get("/api/auth/me", headers=auth_headers(reg["access_token"]))
    assert me_res.status_code == 200
    assert me_res.json()["display_name"] == "Alice Smith"

    login_res = client.post("/api/auth/login", json={"username": "alice", "password": "password123"})
    assert login_res.status_code == 200
    assert login_res.json()["user"]["username"] == "alice"


def test_invalid_credentials_and_duplicate_username(client: TestClient) -> None:
    register_user(client, "bob", "Bob Jones", "correctpass")

    dup = client.post(
        "/api/auth/register",
        json={"username": "bob", "display_name": "Bob Two", "password": "anotherpass"},
    )
    assert dup.status_code == 409

    bad = client.post("/api/auth/login", json={"username": "bob", "password": "wrongpassword"})
    assert bad.status_code == 401


def test_logout_revokes_session(client: TestClient) -> None:
    reg = register_user(client, "carol", "Carol", "pass1234")
    token = reg["access_token"]
    # Clear client cookies to test explicit Bearer revocation cleanly
    client.cookies.clear()

    out = client.post("/api/auth/logout", headers=auth_headers(token))
    assert out.status_code == 200

    client.cookies.clear()
    me_after = client.get("/api/auth/me", headers=auth_headers(token))
    assert me_after.status_code == 401
