"""Tests for polls, scheduled messages, avatar uploads, wallpapers, and WebRTC call signaling."""

from datetime import timedelta

from bson import ObjectId
from fastapi.testclient import TestClient
from pymongo import MongoClient

from backend.app.config import get_settings
from backend.app.main import create_app
from backend.app.utils import utc_now
from backend.tests.helpers import auth_headers, register_user


def test_polls_create_vote_and_permissions(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    eve = register_user(client, "eve", "Eve")
    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])
    e_hdr = auth_headers(eve["access_token"])

    grp_id = client.post(
        "/api/conversations",
        json={"type": "group", "name": "Poll Team", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    poll_msg = client.post(
        f"/api/conversations/{grp_id}/polls",
        json={"question": "Lunch spot?", "options": ["Tacos", "Pizza", "Sushi"], "allow_multiple": False},
        headers=a_hdr,
    )
    assert poll_msg.status_code == 201
    msg_id = poll_msg.json()["id"]
    assert poll_msg.json()["message_type"] == "poll"
    assert len(poll_msg.json()["poll"]["options"]) == 3

    # Non-member cannot vote
    assert client.post(f"/api/messages/{msg_id}/vote", json={"option_index": 0}, headers=e_hdr).status_code == 403

    # Bob votes option 0, then switches to option 1 (single choice)
    v1 = client.post(f"/api/messages/{msg_id}/vote", json={"option_index": 0}, headers=b_hdr).json()
    assert v1["poll"]["options"][0]["count"] == 1
    assert v1["poll"]["options"][0]["voted_by_me"] is True

    v2 = client.post(f"/api/messages/{msg_id}/vote", json={"option_index": 1}, headers=b_hdr).json()
    assert v2["poll"]["options"][0]["count"] == 0
    assert v2["poll"]["options"][1]["count"] == 1
    assert v2["poll"]["total_votes"] == 1


def test_scheduled_messages_lifecycle(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])

    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    # Reject past schedule
    past = (utc_now() - timedelta(minutes=5)).isoformat()
    assert (
        client.post(
            f"/api/conversations/{conv_id}/schedule",
            json={"content": "Too late", "scheduled_for": past},
            headers=a_hdr,
        ).status_code
        == 400
    )

    future = (utc_now() + timedelta(minutes=30)).isoformat()
    sched = client.post(
        f"/api/conversations/{conv_id}/schedule",
        json={"content": "Scheduled hello", "scheduled_for": future},
        headers=a_hdr,
    )
    assert sched.status_code == 201
    sched_id = sched.json()["id"]

    assert len(client.get(f"/api/conversations/{conv_id}/scheduled", headers=a_hdr).json()) == 1
    assert client.delete(f"/api/scheduled-messages/{sched_id}", headers=b_hdr).status_code == 404
    assert client.delete(f"/api/scheduled-messages/{sched_id}", headers=a_hdr).status_code == 200
    assert len(client.get(f"/api/conversations/{conv_id}/scheduled", headers=a_hdr).json()) == 0


def test_scheduled_message_background_delivery() -> None:
    get_settings.cache_clear()
    s = get_settings()
    mc = MongoClient(s.mongodb_url)
    mc.drop_database(s.mongodb_database)

    with TestClient(create_app()) as c1:
        alice = register_user(c1, "alice", "Alice")
        bob = register_user(c1, "bob", "Bob")
        a_hdr = auth_headers(alice["access_token"])
        conv_id = c1.post(
            "/api/conversations",
            json={"type": "private", "member_ids": [bob["user"]["id"]]},
            headers=a_hdr,
        ).json()["id"]
        sched_id = c1.post(
            f"/api/conversations/{conv_id}/schedule",
            json={"content": "Auto delivered!", "scheduled_for": (utc_now() + timedelta(minutes=10)).isoformat()},
            headers=a_hdr,
        ).json()["id"]

    mc[s.mongodb_database]["scheduled_messages"].update_one(
        {"_id": ObjectId(sched_id)},
        {"$set": {"scheduled_for": utc_now() - timedelta(seconds=2)}},
    )
    mc.close()

    with TestClient(create_app()) as c2:
        import time

        time.sleep(0.3)
        msgs = c2.get(f"/api/conversations/{conv_id}/messages", headers=a_hdr).json()["items"]
        assert any(m["content"] == "Auto delivered!" for m in msgs)


def test_avatar_upload_and_chat_wallpaper(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    a_hdr = auth_headers(alice["access_token"])

    # Reject non-image avatar
    bad = client.post(
        "/api/users/me/avatar",
        files={"file": ("script.txt", b"not an image", "text/plain")},
        headers=a_hdr,
    )
    assert bad.status_code == 415

    # Upload valid PNG bytes
    png_bytes = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"
    up = client.post(
        "/api/users/me/avatar",
        files={"file": ("me.png", png_bytes, "image/png")},
        headers=a_hdr,
    )
    assert up.status_code == 200
    avatar_url = up.json()["avatar"]
    assert avatar_url.startswith(f"/api/users/{alice['user']['id']}/avatar")

    dl = client.get(avatar_url, headers=a_hdr)
    assert dl.status_code == 200
    assert dl.content == png_bytes

    # Update wallpaper
    wp = client.patch("/api/users/me", json={"chat_wallpaper": "aurora"}, headers=a_hdr)
    assert wp.status_code == 200
    assert wp.json()["chat_wallpaper"] == "aurora"

    bad_wp = client.patch("/api/users/me", json={"chat_wallpaper": "invalid_wp"}, headers=a_hdr)
    assert bad_wp.status_code == 400


def test_webrtc_call_signaling_relay(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    eve = register_user(client, "eve", "Eve")
    a_hdr = auth_headers(alice["access_token"])

    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    with client.websocket_connect(f"/ws?token={alice['access_token']}") as ws_a, client.websocket_connect(
        f"/ws?token={bob['access_token']}"
    ) as ws_b, client.websocket_connect(f"/ws?token={eve['access_token']}") as ws_e:
        for sock in (ws_a, ws_b, ws_e):
            while sock.receive_json()["event"] != "sync.complete":
                pass

        # Eve (non-member) cannot send call.offer into Alice-Bob chat
        ws_e.send_json({"event": "call.offer", "data": {"conversation_id": conv_id, "media_type": "audio", "sdp": {}}})
        err_evt = ws_e.receive_json()
        assert err_evt["event"] == "error"

        # Alice sends call.offer -> Bob receives it
        ws_a.send_json(
            {
                "event": "call.offer",
                "data": {"conversation_id": conv_id, "media_type": "video", "sdp": {"type": "offer", "sdp": "v=0"}},
            }
        )
        offer_evt = None
        for _ in range(5):
            e = ws_b.receive_json()
            if e["event"] == "call.offer":
                offer_evt = e
                break
        assert offer_evt is not None
        assert offer_evt["data"]["from_user_id"] == alice["user"]["id"]
        assert offer_evt["data"]["media_type"] == "video"

        # Bob sends call.answer -> Alice receives it
        ws_b.send_json(
            {
                "event": "call.answer",
                "data": {"conversation_id": conv_id, "sdp": {"type": "answer", "sdp": "v=0"}},
            }
        )
        ans_evt = None
        for _ in range(5):
            e = ws_a.receive_json()
            if e["event"] == "call.answer":
                ans_evt = e
                break
        assert ans_evt is not None
        assert ans_evt["data"]["from_user_id"] == bob["user"]["id"]

    # Calling an offline recipient returns immediate call.reject with reason="offline"
    with client.websocket_connect(f"/ws?token={alice['access_token']}") as ws_a2:
        while ws_a2.receive_json()["event"] != "sync.complete":
            pass
        ws_a2.send_json(
            {
                "event": "call.offer",
                "data": {"conversation_id": conv_id, "media_type": "audio", "sdp": {"type": "offer", "sdp": "v=0"}},
            }
        )
        rej_evt = ws_a2.receive_json()
        assert rej_evt["event"] == "call.reject"
        assert rej_evt["data"]["reason"] == "offline"
