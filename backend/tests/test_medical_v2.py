"""Cancer-Care 2.0 tests across structured rooms, proxy posting, help board, peer buddy, and cache headers."""

from datetime import timedelta

from fastapi.testclient import TestClient

from backend.app.utils import utc_now
from backend.tests.helpers import auth_headers


def _reg(client: TestClient, username: str, display_name: str, role: str, specialty: str | None = None) -> dict:
    res = client.post(
        "/api/auth/register",
        json={
            "username": username,
            "display_name": display_name,
            "password": "Password123!",
            "role": role,
            "specialty": specialty,
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_phase1_cache_headers_and_structured_care_rooms(client: TestClient) -> None:
    html_res = client.get("/")
    assert html_res.status_code == 200
    assert "no-store" in html_res.headers.get("cache-control", "")

    css_res = client.get("/css/style.css")
    assert css_res.status_code == 200
    assert "no-store" in css_res.headers.get("cache-control", "")

    pat = _reg(client, "claire_p", "Claire", "patient")
    cg = _reg(client, "mark_cg", "Mark", "caregiver", "Spouse")
    doc = _reg(client, "dr_kim", "Dr. Kim", "clinician", "Medical Oncology")
    peer = _reg(client, "sara_p", "Sara", "patient")

    p_hdr = auth_headers(pat["access_token"])
    c_hdr = auth_headers(cg["access_token"])
    d_hdr = auth_headers(doc["access_token"])
    s_hdr = auth_headers(peer["access_token"])

    circle = client.get("/api/care-circles/me", headers=p_hdr).json()[0]
    cid = circle["id"]
    clin_conv_id = circle["clinical_conversation_id"]
    fam_conv_id = circle["family_conversation_id"]
    assert clin_conv_id and fam_conv_id and clin_conv_id != fam_conv_id

    # Set same cancer type for Claire and Sara -> Peer Buddy matching
    client.patch(f"/api/care-circles/{cid}", json={"cancer_type": "Breast Cancer"}, headers=p_hdr)
    peer_cid = client.get("/api/care-circles/me", headers=s_hdr).json()[0]["id"]
    client.patch(f"/api/care-circles/{peer_cid}", json={"cancer_type": "Breast Cancer"}, headers=s_hdr)

    # Add Caregiver and Clinician
    client.post(f"/api/care-circles/{cid}/members", json={"user_id": cg["user"]["id"], "circle_role": "caregiver"}, headers=p_hdr)
    client.post(f"/api/care-circles/{cid}/members", json={"user_id": doc["user"]["id"], "circle_role": "clinician"}, headers=p_hdr)

    # Clinician is in Clinical Room, NOT in Family & Friends Room!
    assert client.get(f"/api/conversations/{clin_conv_id}", headers=d_hdr).status_code == 200
    assert client.get(f"/api/conversations/{clin_conv_id}", headers=d_hdr).json()["room_type"] == "clinical"
    assert client.get(f"/api/conversations/{fam_conv_id}", headers=d_hdr).status_code == 403
    assert client.get(f"/api/conversations/{fam_conv_id}", headers=c_hdr).json()["room_type"] == "family"

    # Peer Buddy discovery + 1:1 room
    buddies = client.get("/api/care-circles/peer-buddies", headers=p_hdr).json()
    matched = [b for b in buddies if b["user"]["id"] == peer["user"]["id"]]
    assert len(matched) == 1 and matched[0]["same_cancer_match"] is True
    buddy_conv = client.post(f"/api/care-circles/peer-buddy/{peer['user']['id']}", headers=p_hdr)
    assert buddy_conv.status_code == 200
    assert buddy_conv.json()["room_type"] == "peer_buddy"


def test_phase1_proxy_posting_status_broadcast_and_help_board(client: TestClient) -> None:
    pat = _reg(client, "leo_p", "Leo", "patient")
    cg = _reg(client, "ana_cg", "Ana", "caregiver", "Sister")
    doc = _reg(client, "dr_patel", "Dr. Patel", "clinician")

    p_hdr = auth_headers(pat["access_token"])
    c_hdr = auth_headers(cg["access_token"])
    d_hdr = auth_headers(doc["access_token"])

    circle = client.get("/api/care-circles/me", headers=p_hdr).json()[0]
    cid = circle["id"]
    clin_conv_id = circle["clinical_conversation_id"]

    client.post(f"/api/care-circles/{cid}/members", json={"user_id": cg["user"]["id"], "circle_role": "caregiver"}, headers=p_hdr)
    client.post(f"/api/care-circles/{cid}/members", json={"user_id": doc["user"]["id"], "circle_role": "clinician"}, headers=p_hdr)

    # Status broadcast banner
    st = client.patch(
        f"/api/care-circles/{cid}/status",
        json={"status_broadcast": "Resting after chemo today — texts welcome, no calls."},
        headers=p_hdr,
    )
    assert st.status_code == 200
    assert "Resting after chemo" in st.json()["status_broadcast"]

    # Caregiver Proxy Posting succeeds; Clinician Proxy Posting denied (403)
    proxy_msg = client.post(
        f"/api/conversations/{clin_conv_id}/messages",
        json={"content": "Leo slept 7 hours, slight nausea this morning.", "on_behalf_of_id": pat["user"]["id"]},
        headers=c_hdr,
    )
    assert proxy_msg.status_code == 201, proxy_msg.text
    assert proxy_msg.json()["on_behalf_of_id"] == pat["user"]["id"]
    assert proxy_msg.json()["on_behalf_of_name"] == "Leo"

    bad_proxy = client.post(
        f"/api/conversations/{clin_conv_id}/messages",
        json={"content": "Trying proxy", "on_behalf_of_id": pat["user"]["id"]},
        headers=d_hdr,
    )
    assert bad_proxy.status_code == 403

    # Help Request Board create -> claim -> complete
    hr = client.post(
        f"/api/care-circles/{cid}/help-requests",
        json={"title": "Need ride to Tuesday 9 AM scan", "category": "ride", "notes": "Gate 3 oncology entrance"},
        headers=p_hdr,
    )
    assert hr.status_code == 201
    hr_id = hr.json()["id"]
    claimed = client.post(f"/api/help-requests/{hr_id}/claim", headers=c_hdr).json()
    assert claimed["status"] == "claimed"
    assert claimed["claimed_by_name"] == "Ana"
    done = client.post(f"/api/help-requests/{hr_id}/complete", headers=p_hdr).json()
    assert done["status"] == "completed"


def test_phase2_activity_monitoring_nadir_watch_and_inline_quick_logs(client: TestClient) -> None:
    pat = _reg(client, "ravi_p", "Ravi", "patient")
    p_hdr = auth_headers(pat["access_token"])
    circle = client.get("/api/care-circles/me", headers=p_hdr).json()[0]
    cid = circle["id"]
    clin_conv_id = circle["clinical_conversation_id"]

    # Create cycle started 9 days ago -> Day 10 -> Nadir / Low-Immunity Watch (Days 7-14)
    start_9_days_ago = (utc_now() - timedelta(days=9)).isoformat()
    cy = client.post(
        f"/api/care-circles/{cid}/cycles",
        json={
            "modality": "chemotherapy",
            "regimen_name": "AC-T",
            "cycle_number": 2,
            "total_cycles": 4,
            "cycle_length_days": 21,
            "start_date": start_9_days_ago,
        },
        headers=p_hdr,
    )
    assert cy.status_code == 201
    assert cy.json()["cycle_day"] == 10

    # Add medication so inline med_taken quick log can claim it
    med = client.post(
        f"/api/care-circles/{cid}/medications",
        json={"name": "Dexamethasone", "dosage": "4 mg", "schedule_times": ["08:00"], "is_critical": True},
        headers=p_hdr,
    )
    assert med.status_code == 201

    # Log movement, nutrition, and sleep
    act = client.post(
        f"/api/care-circles/{cid}/activities",
        json={
            "water_ml": 500,
            "steps": 1800,
            "movement_minutes": 15,
            "nutrition_status": "small_snack",
            "sleep_hours": 7.5,
            "energy_score": 6,
        },
        headers=p_hdr,
    )
    assert act.status_code == 201

    # Inline Quick-Logs (+Water, +Med Taken, +Pain=7 -> AMBER + Comfort Tips)
    ql_w = client.post(
        f"/api/care-circles/{cid}/quick-log",
        json={"action": "water", "water_ml": 250, "conversation_id": clin_conv_id},
        headers=p_hdr,
    )
    assert ql_w.status_code == 200
    assert ql_w.json()["summary"]["water_ml_today"] == 750
    assert "750 / 2000 ml" in ql_w.json()["message"]["content"]

    ql_m = client.post(
        f"/api/care-circles/{cid}/quick-log",
        json={"action": "med_taken", "conversation_id": clin_conv_id},
        headers=p_hdr,
    )
    assert ql_m.status_code == 200
    assert "Dexamethasone" in ql_m.json()["message"]["content"]

    ql_p = client.post(
        f"/api/care-circles/{cid}/quick-log",
        json={"action": "pain", "pain_score": 7, "conversation_id": clin_conv_id},
        headers=p_hdr,
    )
    assert ql_p.status_code == 200
    assert "Triage: AMBER" in ql_p.json()["message"]["content"]
    assert ql_p.json()["comfort_tips"]["topic"] == "pain"

    # Daily Summary verifies Nadir watch, activity totals, and Verified Comfort Tips
    summary = client.get(f"/api/care-circles/{cid}/activities/summary", headers=p_hdr).json()
    assert summary["water_ml_today"] == 750
    assert summary["steps_today"] == 1800
    assert summary["movement_minutes_today"] == 15
    assert summary["sleep_hours_latest"] == 7.5
    assert summary["meals_logged_today"] == 1
    assert summary["cycle_phase"]["is_nadir_window"] is True
    assert "Nadir" in summary["cycle_phase"]["phase_label"]

    tips = client.get("/api/comfort-tips?topic=nausea", headers=p_hdr).json()
    assert tips["topic"] == "nausea" and len(tips["tips"]) >= 2


def test_phase3_question_packs_daily_checkin_er_card_visit_summary_and_chat_alert(client: TestClient) -> None:
    pat = _reg(client, "mei_p", "Mei", "patient")
    doc = _reg(client, "dr_chen", "Dr. Chen", "clinician", "Thoracic Oncology")
    p_hdr = auth_headers(pat["access_token"])
    d_hdr = auth_headers(doc["access_token"])

    circle = client.get("/api/care-circles/me", headers=p_hdr).json()[0]
    cid = circle["id"]
    clin_conv_id = circle["clinical_conversation_id"]

    client.patch(
        f"/api/care-circles/{cid}",
        json={
            "cancer_type": "Lung Cancer",
            "stage": "Stage III",
            "allergies": ["Penicillin"],
            "emergency_contact_name": "David Lin",
            "emergency_contact_phone": "+1-555-0199",
        },
        headers=p_hdr,
    )
    client.post(f"/api/care-circles/{cid}/members", json={"user_id": doc["user"]["id"], "circle_role": "clinician"}, headers=p_hdr)

    # Lung-specific question pack adapts automatically
    pack = client.get(f"/api/care-circles/{cid}/question-pack", headers=p_hdr).json()
    assert pack["pack_key"] == "lung"
    assert any("breathing" in q["prompt"].lower() for q in pack["questions"])

    # 1-min daily conversational check-in -> triggers symptom + activity + comfort tips
    checkin = client.post(
        f"/api/care-circles/{cid}/daily-checkin",
        json={
            "energy_score": 4,
            "fever_or_chills": False,
            "temperature_c": 37.1,
            "pain_score": 5,
            "nausea_score": 6,
            "neuropathy_score": 4,
            "nutrition_status": "small_snack",
            "water_ml": 400,
            "sleep_hours": 6.5,
        },
        headers=p_hdr,
    )
    assert checkin.status_code == 200
    assert checkin.json()["comfort_tips"]["topic"] == "nausea"

    # Typing chest pain in Clinical Room auto-creates RED Chat Safety Alert
    with client.websocket_connect(f"/ws?token={doc['access_token']}") as ws_doc:
        while ws_doc.receive_json()["event"] != "sync.complete":
            pass
        client.post(
            f"/api/conversations/{clin_conv_id}/messages",
            json={"content": "Having chest pain and trouble breathing since noon"},
            headers=p_hdr,
        )
        triage_evt = None
        for _ in range(6):
            e = ws_doc.receive_json()
            if e["event"] == "triage.alert":
                triage_evt = e
                break
        assert triage_evt is not None
        assert triage_evt["data"]["severity"] == "red"
        assert "Chat Safety Alert" in triage_evt["data"]["title"]

    # Digital ER Emergency Wallet Card
    er = client.get(f"/api/care-circles/{cid}/er-card", headers=p_hdr).json()
    assert er["cancer_type"] == "Lung Cancer"
    assert "Penicillin" in er["allergies"]
    assert er["emergency_contact_phone"] == "+1-555-0199"
    assert any("Dr. Chen" in c for c in er["oncologists"])

    # 28-day Doctor Visit Summary + Smart Questions
    vs = client.get(f"/api/care-circles/{cid}/visit-summary?days=28", headers=d_hdr).json()
    assert vs["symptom_checkins"] >= 1
    assert vs["red_alerts_count"] >= 1
    assert len(vs["suggested_questions"]) >= 3
    assert "Oncology Visit Summary" in vs["printable_markdown"]
