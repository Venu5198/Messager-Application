# OncoCircle AI — Cancer-Care & Clinical Messenger (v2.0)

**OncoCircle AI** is a local-first, privacy-focused oncology Care Circle and real-time clinical messaging platform built with **FastAPI**, **MongoDB + Beanie ODM (PyMongo AsyncMongoClient)**, **WebSockets**, **Docker Compose**, and an **Apple Health / Linear Minimalist Vanilla JS** web interface — plus a per-user **OncoGuide AI** clinical assistant.

Operates on a local Windows/Linux/macOS computer over LAN or Wi-Fi with zero mandatory cloud messaging dependencies.

> Complete step-by-step walkthrough & real-world Care Circle scenario: [docs/APPLICATION_GUIDE.md](docs/APPLICATION_GUIDE.md)

---

## Screenshots (Cancer-Care 2.0)

|                     Today & Activity Bento HUD                      |                     Structured Care Rooms & Help Board                     |
| :-----------------------------------------------------------------: | :------------------------------------------------------------------------: |
| ![Today & Activity HUD](docs/screenshots/v2_01_today_activity.png) | ![Care Rooms & Help Board](docs/screenshots/v2_02_care_rooms_help_board.png) |

|                     Vault, ER Card & Lab Translator                      |                Role-Based Sign Up                |              Mobile Big-Tap Neuropathy Mode              |
| :----------------------------------------------------------------------: | :----------------------------------------------: | :------------------------------------------------------: |
| ![Vault & ER Emergency Card](docs/screenshots/v2_03_vault_er.png) | ![Role Setup](docs/screenshots/onco_guide_01_register_roles.png) | ![Mobile Big Tap](docs/screenshots/v2_04_mobile_big_tap.png) |

---

## Key Oncology & Messaging Capabilities

1. **4-Space Apple Health / Linear Workspace:**
   - **Today & Activity:** Hydration progress ring (`+250 ml` / `+500 ml`), steps/sleep/nutrition tracker, Treatment Cycle & Immunity **Nadir Watch (Days 7–14)** ring, Triage & SOS queue, **1-Min Cancer Check-In** with cancer-specific question packs, medication checklist, and **Verified Comfort Tips**.
   - **Care Rooms:** Automatic room separation into **Clinical Room**, **Family & Friends Room**, and 1-on-1 **Peer Buddy Chat**, with **Status Broadcast Banners**, **Caregiver Proxy Posting** (`on_behalf_of_id`), inline chat quick-logs (`+250ml Water`, `+ Took Med`, `+ Pain 1-10`, **Voice-to-Text Dictation**), and **Family Help Request Board** (`ride`, `meal`, `groceries`, `errand`).
   - **Vault & ER:** Printable/copyable **Digital ER Emergency Card** (with live Nadir alert badge, allergies, meds, contacts), **28-Day Doctor Visit Summary** with smart appointment questions, and **Lab & Pathology Report Translator Vault** (CBC/CMP/pathology/imaging upload + plain-English biomarker summary with strict *"No Diagnosis"* guardrails).
   - **OncoGuide AI:** Per-user clinical & messaging assistant backed by 6 MongoDB collections (`user_agents`, `agent_memories`, `agent_sessions`, `agent_tasks`, `agent_executions`, `agent_permissions`) supporting tool calls with human approval gates.
2. **Real-Time Red-Flag Safety Engine & Emergency SOS:**
   - Deterministic clinical triage monitors check-ins and live Clinical Room chat messages for neutropenic fever (`>= 38.0°C / 100.4°F`), chest pain, breathing trouble, or bleeding and raises instant WebSocket RED/AMBER alerts + top SOS banner + 1-tap encrypted P2P video consult.
3. **Neuropathy & Low-Fatigue Accessibility:**
   - **Big Tap** mode enlarges touch targets (`>= 48px`) and sliders for patients experiencing chemo neuropathy, paired with hands-free **Dictate** voice-to-text and persistent light/dark themes.
4. **Full Core Messaging Suite (18/18 Operations):**
   - Private & group chats, edit, delete-for-me, delete-for-everyone, reply, forward, copy, Telegram-style emoji reactions, star, pin, search, mark unread, delivery/read info, encrypted media/voice uploads (up to 100 MB), disappearing messages, and 1:1 WebRTC voice/video calling.

---

## Architecture Overview

- **Modular Monolith** under `backend/app/`:
  - `api/` — Auth, users, conversations, messages, attachments, reactions, search, OncoGuide agent, and oncology modules (`care_circles`, `care_pack`, `activities`, `symptoms`, `treatments`, `reports`, `sos`)
  - `services/medical/` — `CareCircleService`, `ActivityService`, `CarePackService`, `TriageService`, `TreatmentService`, `ReportService`, `ComfortService`, `HelpService`, `AuditService`
  - `services/agent/` — `AgentManager`, `Orchestrator`, `MemoryManager`, `ContextManager`, `ToolRegistry` (`14` controlled oncology + messaging tools)
  - `models/` — MongoDB Beanie ODM documents (`AsyncMongoClient`, no Motor) with explicit PHI audit logging
  - `websocket/` — Real-time event delivery (`sos.triggered`, `triage.alert`, `activity.updated`, `circle.status_updated`, `message.*`, WebRTC call signaling)
- **Frontend** under `frontend/`:
  - Mobile-first HTML5/CSS3/Vanilla JS (`index.html`, `login.html`), smooth iOS spring animations (`medical.css`, `style.css`), light/dark themes, and zero-build deployment.
- **Storage** under `storage/`:
  - Uploaded attachments, voice notes, and lab/pathology PDFs stored outside static directories behind authenticated membership & consent checks.

---

## Setup & Running Locally

### Option 1: Full Stack via Docker Compose (Recommended: MongoDB + Backend + HTTPS Proxy)

Ensure `.env` exists (copy `.env.example` to `.env`, set a strong random `SECRET_KEY`, optional `LAN_IP` for HTTPS certificate SAN, and optional `GROK_API_KEY` for LLM responses):

```powershell
docker compose up -d --build
docker compose ps
```

### Option 2: MongoDB Directly on Host + Python Uvicorn

- **Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
.\scripts\run_windows.ps1
```

- **Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
chmod +x scripts/run_linux.sh
./scripts/run_linux.sh
```

**Stop:** Press `Ctrl + C` (or `docker compose down`). All users, conversations, Care Circles, check-ins, and reports persist in MongoDB and `./storage/`.

---

## Connecting from Desktop & Android over LAN

1. **Find your host computer's LAN IP:**
   - Windows: `ipconfig` or `.\.venv\Scripts\python.exe scripts\get_lan_ip.py`
   - Linux/macOS: `hostname -I` or `ipconfig getifaddr en0`
2. **Allow ports in Windows Firewall (PowerShell as Administrator):**

   ```powershell
   New-NetFirewallRule -DisplayName "OncoCircle HTTP 8000" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private
   New-NetFirewallRule -DisplayName "OncoCircle HTTPS 8443" -Direction Inbound -LocalPort 8443 -Protocol TCP -Action Allow -Profile Private
   ```
3. **Open in Browser:**
   - **Host Desktop:** `http://localhost:8000` (or `https://localhost:8443`)
   - **Android Chrome / Other LAN Devices:** `https://<HOST_LAN_IP>:8443` (HTTPS is required for microphone/voice dictation & WebRTC calls) or `http://<HOST_LAN_IP>:8000`
4. **Optional Trusted HTTPS via Cloudflare Quick Tunnel:**

   ```powershell
   cloudflared tunnel --url http://localhost:8000
   ```

---

## Security & Scaling Notes

1. **No-Diagnosis Guardrails:** OncoGuide AI, Comfort Tips, and Lab Report translations always include clinical disclaimers and never replace an oncologist's medical advice or modify prescribed dosages.
2. **PHI Consent & Audit Trail:** Caregivers only see labs, symptoms, and medication alerts allowed by patient consent toggles; every report/visit view logs an immutable entry in `phi_audit_logs`.
3. **HTTPS Required for Mic/Camera on LAN:** Use Docker port `8443` or `cloudflared` on mobile devices so `navigator.mediaDevices.getUserMedia()` and `SpeechRecognition` operate in a Secure Context.
4. **Single-Process WebSocket Architecture:** `WebSocketManager` runs in memory on 1 Uvicorn worker; multi-worker horizontal scaling requires adding a Redis Pub/Sub event bus.

---

## Running Automated Tests

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```
