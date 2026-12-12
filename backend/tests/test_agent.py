"""Tests for Personal AI Agent: provisioning, isolation, memories, tasks, permissions, approvals, and Grok routing."""

from fastapi.testclient import TestClient

from backend.app.services.agent.model_router import ModelReply, ModelRouter, ModelToolCall
from backend.tests.helpers import auth_headers, register_user


def test_agent_auto_provision_and_memory_isolation(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])

    # Profile auto-initialized on registration
    prof = client.get("/api/agent/profile", headers=a_hdr)
    assert prof.status_code == 200
    assert prof.json()["name"] == "My Assistant"

    # Update settings
    upd = client.patch("/api/agent/settings", json={"name": "Jarvis", "language": "English"}, headers=a_hdr)
    assert upd.status_code == 200
    assert upd.json()["name"] == "Jarvis"

    # Alice saves a memory; Bob cannot see or delete it
    mem = client.post(
        "/api/agent/memories",
        json={"memory_type": "preference", "content": "Prefer FastAPI over Flask"},
        headers=a_hdr,
    )
    assert mem.status_code == 201
    mem_id = mem.json()["id"]

    assert len(client.get("/api/agent/memories", headers=a_hdr).json()) == 1
    assert len(client.get("/api/agent/memories", headers=b_hdr).json()) == 0
    assert client.delete(f"/api/agent/memories/{mem_id}", headers=b_hdr).status_code == 404
    assert client.delete(f"/api/agent/memories/{mem_id}", headers=a_hdr).status_code == 200


def test_agent_deterministic_unread_tasks_and_search(client: TestClient) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    eve = register_user(client, "eve", "Eve")
    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])
    e_hdr = auth_headers(eve["access_token"])

    # Private chat between Alice and Bob
    conv_ab = client.post("/api/conversations", json={"type": "private", "member_ids": [bob["user"]["id"]]}, headers=a_hdr).json()["id"]
    client.post(f"/api/conversations/{conv_ab}/messages", json={"content": "Deployment starts at 5pm"}, headers=a_hdr)

    # Private chat between Alice and Eve (Bob must NEVER see this via his AI agent)
    conv_ae = client.post("/api/conversations", json={"type": "private", "member_ids": [eve["user"]["id"]]}, headers=a_hdr).json()["id"]
    client.post(f"/api/conversations/{conv_ae}/messages", json={"content": "Secret Eve only project"}, headers=e_hdr)

    # Bob asks his Personal AI to summarize unread messages
    unread_res = client.post("/api/agent/chat", json={"message": "Summarize my unread messages"}, headers=b_hdr)
    assert unread_res.status_code == 200
    assert "Deployment starts at 5pm" in unread_res.json()["reply"]
    assert "Secret Eve only project" not in unread_res.json()["reply"]

    # Bob searches across his messages — cannot see Alice-Eve message
    search_secret = client.post("/api/agent/chat", json={"message": "Search messages about Secret Eve"}, headers=b_hdr)
    assert search_secret.status_code == 200
    assert "Secret Eve only project" not in search_secret.json()["reply"]

    # Bob creates a reminder via natural prompt and lists pending tasks
    rem_res = client.post("/api/agent/chat", json={"message": "Remind me to call Priya tomorrow"}, headers=b_hdr)
    assert rem_res.status_code == 200
    assert "Priya" in rem_res.json()["reply"]

    tasks = client.get("/api/agent/tasks", headers=b_hdr).json()
    assert len(tasks) == 1
    assert "Priya" in tasks[0]["description"]


def test_agent_llm_tool_approval_and_permission_enforcement(client: TestClient, monkeypatch) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    a_hdr = auth_headers(alice["access_token"])
    b_hdr = auth_headers(bob["access_token"])

    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    # Mock ModelRouter to simulate Grok proposing send_message on round 1, then summarizing on round 2
    call_counter = {"n": 0}

    async def fake_complete(self, messages, *, tools=None, preferred_model=None):
        call_counter["n"] += 1
        if call_counter["n"] == 1:
            return ModelReply(
                content="",
                tool_calls=[
                    ModelToolCall(
                        id="call_send_1",
                        name="send_message",
                        arguments={"conversation_ref": conv_id, "content": "Running 10 minutes late!"},
                    )
                ],
                model_used="grok-3-mini",
            )
        return ModelReply(
            content="I have queued your message to Bob for approval.",
            tool_calls=[],
            model_used="grok-3-mini",
        )

    monkeypatch.setattr(ModelRouter, "is_llm_configured", lambda self: True)
    monkeypatch.setattr(ModelRouter, "complete", fake_complete)

    res = client.post(
        "/api/agent/chat",
        json={"message": "Tell Bob I am running 10 minutes late", "conversation_id": conv_id},
        headers=a_hdr,
    )
    assert res.status_code == 200
    data = res.json()
    assert len(data["pending_approvals"]) == 1
    exec_id = data["pending_approvals"][0]["id"]

    # Message must NOT be sent until approved
    msgs_before = client.get(f"/api/conversations/{conv_id}/messages", headers=a_hdr).json()["items"]
    assert len(msgs_before) == 0

    # Bob cannot approve Alice's pending execution
    assert client.post(f"/api/agent/executions/{exec_id}/approve", json={}, headers=b_hdr).status_code == 404

    # Alice approves -> message is actually persisted and visible in chat
    app_res = client.post(f"/api/agent/executions/{exec_id}/approve", json={}, headers=a_hdr)
    assert app_res.status_code == 200
    assert app_res.json()["status"] == "completed"

    msgs_after = client.get(f"/api/conversations/{conv_id}/messages", headers=a_hdr).json()["items"]
    assert len(msgs_after) == 1
    assert msgs_after[0]["content"] == "Running 10 minutes late!"

    # Disable search_messages permission and verify tool execution is denied
    client.patch("/api/agent/permissions", json={"search_messages": False}, headers=a_hdr)
    call_counter["n"] = 0

    async def fake_search_attempt(self, messages, *, tools=None, preferred_model=None):
        call_counter["n"] += 1
        if call_counter["n"] == 1:
            return ModelReply(
                content="",
                tool_calls=[ModelToolCall(id="call_s1", name="search_messages", arguments={"query": "late"})],
                model_used="grok-3-mini",
            )
        return ModelReply(content="Permission was denied.", tool_calls=[], model_used="grok-3-mini")

    monkeypatch.setattr(ModelRouter, "complete", fake_search_attempt)
    denied_res = client.post("/api/agent/chat", json={"message": "Search for late"}, headers=a_hdr)
    assert denied_res.status_code == 200
    assert denied_res.json()["executions"][0]["status"] == "failed"


def test_agent_resolves_user_id_and_placeholder_and_logs_tool_errors(client: TestClient, monkeypatch) -> None:
    alice = register_user(client, "alice", "Alice")
    bob = register_user(client, "bob", "Bob")
    a_hdr = auth_headers(alice["access_token"])

    conv_id = client.post(
        "/api/conversations",
        json={"type": "private", "member_ids": [bob["user"]["id"]]},
        headers=a_hdr,
    ).json()["id"]

    # Case 1: LLM passes "<conversation_id>" placeholder to draft_message with active conversation_id
    step = {"n": 0}

    async def fake_placeholder_draft(self, messages, *, tools=None, preferred_model=None):
        step["n"] += 1
        if step["n"] == 1:
            return ModelReply(
                content="",
                tool_calls=[
                    ModelToolCall(
                        id="call_d1",
                        name="draft_message",
                        arguments={"conversation_ref": "<conversation_id>", "draft_text": "Sure, share the details!"},
                    )
                ],
                model_used="openai/gpt-oss-20b",
            )
        return ModelReply(content="Draft ready.", tool_calls=[], model_used="openai/gpt-oss-20b")

    monkeypatch.setattr(ModelRouter, "is_llm_configured", lambda self: True)
    monkeypatch.setattr(ModelRouter, "complete", fake_placeholder_draft)

    draft_res = client.post(
        "/api/agent/chat",
        json={"message": "can you create draft reply", "conversation_id": conv_id},
        headers=a_hdr,
    )
    assert draft_res.status_code == 200
    assert draft_res.json()["suggested_draft"]["conversation_id"] == conv_id
    assert draft_res.json()["executions"][0]["status"] == "completed"

    # Case 2: LLM passes Bob's user_id to send_message -> resolved to private conv_id and works on Approve
    step["n"] = 0

    async def fake_userid_send(self, messages, *, tools=None, preferred_model=None):
        step["n"] += 1
        if step["n"] == 1:
            return ModelReply(
                content="",
                tool_calls=[
                    ModelToolCall(
                        id="call_s1",
                        name="send_message",
                        arguments={"conversation_ref": bob["user"]["id"], "content": "Hello via user_id"},
                    )
                ],
                model_used="openai/gpt-oss-20b",
            )
        return ModelReply(content="Queued for approval.", tool_calls=[], model_used="openai/gpt-oss-20b")

    monkeypatch.setattr(ModelRouter, "complete", fake_userid_send)
    send_res = client.post("/api/agent/chat", json={"message": "send hi to Bob"}, headers=a_hdr)
    assert send_res.status_code == 200
    ex_id = send_res.json()["pending_approvals"][0]["id"]
    assert client.post(f"/api/agent/executions/{ex_id}/approve", json={}, headers=a_hdr).status_code == 200
    msgs = client.get(f"/api/conversations/{conv_id}/messages", headers=a_hdr).json()["items"]
    assert any(m["content"] == "Hello via user_id" for m in msgs)

    # Case 3: Non-existent conversation_ref records status='failed' (never 'completed')
    step["n"] = 0

    async def fake_missing_conv(self, messages, *, tools=None, preferred_model=None):
        step["n"] += 1
        if step["n"] == 1:
            return ModelReply(
                content="",
                tool_calls=[
                    ModelToolCall(
                        id="call_d2",
                        name="draft_message",
                        arguments={"conversation_ref": "nonexistent_person", "draft_text": "Hi"},
                    )
                ],
                model_used="openai/gpt-oss-20b",
            )
        return ModelReply(content="Could not find conversation.", tool_calls=[], model_used="openai/gpt-oss-20b")

    monkeypatch.setattr(ModelRouter, "complete", fake_missing_conv)
    err_res = client.post("/api/agent/chat", json={"message": "draft to nobody"}, headers=a_hdr)
    assert err_res.status_code == 200
    assert err_res.json()["executions"][0]["status"] == "failed"
    assert err_res.json()["executions"][0]["error_message"] is not None

