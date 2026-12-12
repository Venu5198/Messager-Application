"""Tests for WebSocket auth, real-time messaging, receipts, reconnection, and offline sync."""

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from backend.tests.helpers import auth_headers, register_user


def test_websocket_auth_rejection(client: TestClient) -> None:
    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/ws?token=invalid-token-value") as ws:
            ws.receive_json()


def test_websocket_realtime_offline_sync_and_reconnect(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")

    a_hdr = auth_headers(alice["access_token"])
    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    # Bob is offline when Alice sends a message
    offline_msg = client.post(
        f"/api/conversations/{conv_id}/messages",
        json={"content": "While you were offline"},
        headers=a_hdr,
    ).json()

    # Bob connects via WebSocket -> receives missed offline message + sync.complete
    with client.websocket_connect(f"/ws?token={bob['access_token']}") as bob_ws:
        received_events = []
        for _ in range(5):
            evt = bob_ws.receive_json()
            received_events.append(evt)
            if evt["event"] == "sync.complete":
                break

        created_msgs = [e["data"] for e in received_events if e["event"] == "message.created"]
        assert any(m["id"] == offline_msg["id"] for m in created_msgs)

        # Bob acknowledges delivery & read via WebSocket
        bob_ws.send_json({"event": "message.delivered", "data": {"message_id": offline_msg["id"]}})
        bob_ws.send_json(
            {"event": "message.read", "data": {"conversation_id": conv_id, "last_read_message_id": offline_msg["id"]}}
        )

        # Alice connects and sends a live message while Bob is online
        with client.websocket_connect(f"/ws?token={alice['access_token']}") as alice_ws:
            # Drain Alice's sync.complete
            while True:
                e = alice_ws.receive_json()
                if e["event"] == "sync.complete":
                    break

            live_msg = client.post(
                f"/api/conversations/{conv_id}/messages",
                json={"content": "Live message"},
                headers=a_hdr,
            ).json()

            # Bob receives live message on WS
            bob_got_live = False
            for _ in range(10):
                evt = bob_ws.receive_json()
                if evt["event"] == "message.created" and evt["data"]["id"] == live_msg["id"]:
                    bob_got_live = True
                    break
            assert bob_got_live

    # Reconnection test: Bob reconnects and remains authorized
    with client.websocket_connect(f"/ws?token={bob['access_token']}") as bob_ws2:
        bob_ws2.send_json({"event": "ping", "data": {}})
        seen_pong = False
        for _ in range(5):
            evt = bob_ws2.receive_json()
            if evt["event"] == "pong":
                seen_pong = True
                break
        assert seen_pong
