"""Tests for persistence across server restarts, cursor pagination, group membership, upload limits, and frontend routes."""

import time
from datetime import timedelta

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import MongoClient

from backend.app.config import get_settings
from backend.app.main import create_app
from backend.app.utils import utc_now
from backend.tests.helpers import auth_headers, register_user


def _reset_test_db() -> None:
    get_settings.cache_clear()
    s = get_settings()
    mc = MongoClient(s.mongodb_url)
    mc.drop_database(s.mongodb_database)
    mc.close()


def test_persistence_across_server_restart() -> None:
    _reset_test_db()
    with TestClient(create_app()) as client1:
        alice = register_user(client1, "alice", "Alice")
        bob = register_user(client1, "bob", "Bob")
        a_hdr = auth_headers(alice["access_token"])

        conv_id = client1.post(
            "/api/conversations",
            json={"type": "private", "member_ids": [bob["user"]["id"]]},
            headers=a_hdr,
        ).json()["id"]
        sent = client1.post(
            f"/api/conversations/{conv_id}/messages",
            json={"content": "Persisted across restart"},
            headers=a_hdr,
        ).json()

    # Simulate restarting the FastAPI server (new app instance against same MongoDB without dropping DB)
    with TestClient(create_app()) as client2:
        msgs = client2.get(f"/api/conversations/{conv_id}/messages", headers=a_hdr).json()["items"]
        assert any(m["id"] == sent["id"] and m["content"] == "Persisted across restart" for m in msgs)


def test_cursor_pagination_and_group_membership(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    carol = register_user(client, "carol", "Carol")

    a_hdr = auth_headers(alice["access_token"])
    c_hdr = auth_headers(carol["access_token"])

    grp = client.post(
        "/api/conversations",
        json={"type": "group", "name": "LAN Team", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()
    grp_id = grp["id"]

    # Send 5 messages
    ids = []
    for i in range(5):
        m = client.post(
            f"/api/conversations/{grp_id}/messages",
            json={"content": f"Message {i}"},
            headers=a_hdr,
        ).json()
        ids.append(m["id"])

    page1 = client.get(f"/api/conversations/{grp_id}/messages?limit=3", headers=a_hdr).json()
    assert len(page1["items"]) == 3
    assert page1["has_more"] is True
    assert page1["next_cursor"] is not None

    page2 = client.get(
        f"/api/conversations/{grp_id}/messages?limit=3&before={page1['next_cursor']}",
        headers=a_hdr,
    ).json()
    assert len(page2["items"]) == 2
    assert page2["has_more"] is False
    combined = [m["id"] for m in page2["items"]] + [m["id"] for m in page1["items"]]
    assert combined == ids

    # Add Carol, verify access, then remove Carol and verify 403
    assert client.post(f"/api/conversations/{grp_id}/members", json={"user_id": carol["user"]["id"]}, headers=a_hdr).status_code == 200
    assert client.get(f"/api/conversations/{grp_id}/messages", headers=c_hdr).status_code == 200
    assert client.delete(f"/api/conversations/{grp_id}/members/{carol['user']['id']}", headers=a_hdr).status_code == 200
    assert client.get(f"/api/conversations/{grp_id}/messages", headers=c_hdr).status_code == 403


def test_upload_size_limit_and_health_and_frontend(client: TestClient, monkeypatch) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["mongodb"] == "connected"
    assert client.get("/").status_code == 200
    assert client.get("/login").status_code == 200
    assert client.get("/welcome").status_code == 200

    alice = register_user(client, "alice", "Alice")
    a_hdr = auth_headers(alice["access_token"])

    settings = get_settings()
    monkeypatch.setattr(settings, "max_upload_size", 16)
    res = client.post(
        "/api/attachments",
        data={"kind": "attachment"},
        files={"file": ("big.txt", b"0123456789abcdef_extra", "text/plain")},
        headers=a_hdr,
    )
    assert res.status_code == 413


def test_background_expiration_purges_attachment_files() -> None:
    _reset_test_db()
    with TestClient(create_app()) as c1:
        alice = register_user(c1, "alice", "Alice")
        bob = register_user(c1, "bob", "Bob")
        a_hdr = auth_headers(alice["access_token"])

        conv_id = c1.post(
            "/api/conversations",
            json={"type": "private", "member_ids": [bob["user"]["id"]]},
            headers=a_hdr,
        ).json()["id"]
        c1.patch(f"/api/conversations/{conv_id}/settings", json={"disappearing_seconds": 10}, headers=a_hdr)

        up = c1.post(
            "/api/attachments",
            data={"conversation_id": conv_id, "kind": "attachment"},
            files={"file": ("secret.txt", b"temp content", "text/plain")},
            headers=a_hdr,
        ).json()

        msg = c1.post(
            f"/api/conversations/{conv_id}/messages",
            json={"content": "Expires soon", "message_type": "media", "attachment_ids": [up["id"]]},
            headers=a_hdr,
        ).json()

    # Backdate expires_at directly, then start server so initial expiration cleanup iteration runs
    s = get_settings()
    mc = MongoClient(s.mongodb_url)
    mc[s.mongodb_database]["messages"].update_one(
        {"_id": ObjectId(msg["id"])},
        {"$set": {"expires_at": utc_now() - timedelta(seconds=5)}},
    )
    mc.close()

    with TestClient(create_app()) as c2:
        time.sleep(0.3)
        dl = c2.get(f"/api/attachments/{up['id']}", headers=a_hdr)
        assert dl.status_code == 404
