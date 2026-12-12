"""Tests for attachment upload, authorized download, unauthorized access, and voice metadata."""

from fastapi.testclient import TestClient

from backend.tests.helpers import auth_headers, register_user


def test_attachment_upload_download_and_authz(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    eve = register_user(client, "eve", "Eve")

    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])
    e_hdr = auth_headers(eve["access_token"])

    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    # Upload text file
    up_res = client.post(
        "/api/attachments",
        data={"conversation_id": conv_id, "kind": "attachment"},
        files={"file": ("notes.txt", b"LAN Messenger test attachment", "text/plain")},
        headers=a_hdr,
    )
    assert up_res.status_code == 201
    att = up_res.json()
    assert att["original_filename"] == "notes.txt"

    # Link to message
    msg_res = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "See file", "message_type": "media", "attachment_ids": [att["id"]]},
        headers=a_hdr,
    )
    assert msg_res.status_code == 201
    assert len(msg_res.json()["attachments"]) == 1

    # Bob (member) can download; Eve (non-member) gets 403
    client.cookies.clear()
    dl_bob = client.get(f"/api/attachments/{att['id']}", headers=b_hdr)
    assert dl_bob.status_code == 200
    assert dl_bob.content == b"LAN Messenger test attachment"

    client.cookies.clear()
    dl_eve = client.get(f"/api/attachments/{att['id']}", headers=e_hdr)
    assert dl_eve.status_code == 403

    # Blocked executable file extension rejected
    bad_up = client.post(
        "/api/attachments",
        data={"conversation_id": conv_id, "kind": "attachment"},
        files={"file": ("payload.exe", b"MZ", "application/octet-stream")},
        headers=a_hdr,
    )
    assert bad_up.status_code == 400

    # Voice upload
    voice_up = client.post(
        "/api/attachments",
        data={"conversation_id": conv_id, "kind": "voice", "duration_seconds": "3.4"},
        files={"file": ("voice.webm", b"WEBM_AUDIO_BYTES", "audio/webm")},
        headers=a_hdr,
    )
    assert voice_up.status_code == 201
    assert voice_up.json()["kind"] == "voice"
    assert voice_up.json()["duration_seconds"] == 3.4
