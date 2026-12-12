"""Shared test helper functions for registering users and creating conversations."""

from fastapi.testclient import TestClient


def register_user(client: TestClient, username: str, display_name: str, password: str = "secret123") -> dict:
    res = client.post(
        "/api/auth/register",
        json={"username": username, "display_name": display_name, "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
