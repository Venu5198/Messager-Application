# OncoCircle AI — Cancer-Care & Clinical Messenger (v2.0)

**OncoCircle AI** is a local-first, privacy-focused oncology Care Circle and real-time clinical messaging platform built with **FastAPI**, **MongoDB + Beanie ODM (PyMongo AsyncMongoClient)**, **WebSockets**, **Docker Compose**, and an **Apple Health / Linear Minimalist Vanilla JS** web interface — plus a per-user **OncoGuide AI** clinical assistant.

Operates on a local Windows/Linux/macOS computer over LAN or Wi-Fi with zero mandatory cloud messaging dependencies.

> Complete Guides: **[Complete Application &amp; Use-Case Guide](COMPLETE_APPLICATION_GUIDE.md)** · **[Quick Walkthrough](docs/APPLICATION_GUIDE.md)**

---

## Screenshots (Cancer-Care 2.0)

|                     Today & Activity Bento HUD                     |                      Structured Care Rooms & Help Board                      |
| :----------------------------------------------------------------: | :--------------------------------------------------------------------------: |
| ![Today & Activity HUD](docs/screenshots/v2_01_today_activity.png) | ![Care Rooms & Help Board](docs/screenshots/v2_02_care_rooms_help_board.png) |

|                  Vault, ER Card & Lab Translator                  |                        Role-Based Sign Up                        |                Mobile Big-Tap Neuropathy Mode                |
| :---------------------------------------------------------------: | :--------------------------------------------------------------: | :----------------------------------------------------------: |
| ![Vault & ER Emergency Card](docs/screenshots/v2_03_vault_er.png) | ![Role Setup](docs/screenshots/onco_guide_01_register_roles.png) | ![Mobile Big Tap](docs/screenshots/v2_04_mobile_big_tap.png) |

---

## Key Oncology & Messaging Capabilities

1. **4-Space Apple Health / Linear Workspace + Welcome Showcase (`/welcome`):**
   - **Today & Activity:** Hydration progress ring (`+250 ml` / `+500 ml`), steps/sleep/nutrition tracker, Treatment Cycle & Immunity **Nadir Watch (Days 7–14)** ring, Triage & SOS queue, **1-Min Cancer Check-In** (`Full Form` & 4-step **Guided Steps** with cancer-specific question packs), medication checklist, **Verified Comfort Tips**, **Upcoming Appointments & Infusions** (`+ Appointment`, `Mark Done`, `Delete`), server-synced **Care Circle Setup Checklist**, plus **`Copy for AI ▾`** and **`🔊 Listen`** read-aloud on cards.
   - **Care Rooms:** Automatic room separation into **Clinical Room**, **Family & Friends Room**, and 1-on-1 **Peer Buddy Chat**, with **Status Broadcast Banners**, **Caregiver Proxy Posting** (`on_behalf_of_id`), inline chat quick-logs (`+250ml Water`, `+ Took Med`, `+ Pain 1-10`, **Voice-to-Text Dictation**), prompt ghost-hints, and **Family Help Request Board** (`ride`, `meal`, `groceries`, `errand`).
   - **Vault & ER:** Printable/copyable **Digital ER Emergency Card** (with live Nadir alert badge, allergies, meds, contacts), **28-Day Doctor Visit Summary** with **`Export .md`** download & smart appointment questions, and **Lab & Pathology Report Translator Vault** (PDF/text/photo upload with **`Key Numbers / Photo Notes`**, plain-English biomarker summary, strict *"No Diagnosis"* guardrails, and **`Delete`** cleanup).
   - **OncoGuide AI:** Per-user clinical & messaging assistant backed by 6 MongoDB collections (`user_agents`, `agent_memories`, `agent_sessions`, `agent_tasks`, `agent_executions`, `agent_permissions`) supporting tool calls with human approval gates.
2. **Real-Time Red-Flag Safety Engine & Emergency SOS:**
   - Deterministic clinical triage monitors check-ins and live Clinical Room chat messages for neutropenic fever (`>= 38.0°C / 100.4°F`), chest pain, breathing trouble, or bleeding and raises instant WebSocket RED/AMBER alerts + top SOS banner + 1-tap encrypted P2P video consult.
3. **Neuropathy, Low-Fatigue & Cross-Device Accessibility:**
   - **Easy-Read (`A+`)** and **Big Tap (`>= 48px`)** neuropathy modes persist in MongoDB (`PATCH /api/users/me`) across desktop & Android browsers, paired with hands-free **Dictate** voice-to-text and light/dark themes.
4. **Full Core Messaging Suite (18/18 Operations):**
   - Private & group chats, edit, delete-for-me, delete-for-everyone, reply, forward, copy, Telegram-style emoji reactions, star, pin, search, mark unread, delivery/read info, encrypted media/voice uploads (up to 100 MB, with server-computed 28-bar audio waveforms), disappearing messages, polls, scheduled messages, and 1:1 WebRTC voice/video calling.

---

## Architecture Overview

- **Modular Monolith** under `backend/app/`:
  - `api/` — Auth, users, conversations, messages, attachments, reactions, search, OncoGuide agent, and oncology modules (`care_circles`, `care_pack`, `activities`, `symptoms`, `treatments`, `reports`, `sos`)
  - `services/medical/` — `CareCircleService`, `ActivityService`, `CarePackService`, `TriageService`, `TreatmentService`, `AppointmentService`, `ReportService`, `ComfortService`, `HelpService`, `AuditService`
  - `services/agent/` — `AgentManager`, `Orchestrator`, `MemoryManager`, `ContextManager`, `ToolRegistry` (`15` controlled oncology + messaging tools)
  - `models/` — `26` MongoDB Beanie ODM documents (`AsyncMongoClient`, no Motor) with explicit PHI audit logging
  - `websocket/` — Real-time event delivery (`sos.triggered`, `triage.alert`, `activity.updated`, `circle.status_updated`, `message.*`, WebRTC call signaling)
- **Frontend** under `frontend/`:
  - Mobile-first HTML5/CSS3/Vanilla JS (`welcome.html`, `index.html`, `login.html`), smooth iOS spring animations (`medical.css`, `style.css`, `welcome.css`), light/dark themes, and zero-build deployment.
- **Storage** under `storage/`:
  - Uploaded attachments, voice notes, avatars, and lab/pathology PDFs stored outside static directories behind authenticated membership & consent checks.

---

## High-Level Architecture (HLA) & Low-Level Workflows (LLA)

### High-Level Architecture (HLA)

```mermaid
flowchart LR
    subgraph Clients["Client Devices (LAN / Wi-Fi / Mobile)"]
        D["Desktop Browser\n(Today HUD, Care Rooms, Vault & ER, OncoGuide AI)"]
        M["Android Chrome / Mobile\n(Big Tap Mode, Dictate, WebRTC P2P)"]
    end

    subgraph Edge["Local Network Edge"]
        NGINX["Nginx HTTPS/WSS Proxy\n(:8443 self-signed TLS / cloudflared)"]
        HTTP["Direct LAN HTTP/WS\n(:8000)"]
    end

    subgraph Backend["FastAPI Modular Monolith (--workers 1)"]
        API["REST API Layer\n(auth, conversations, messages, care_circles,\nactivities, care_pack, reports, sos, agent)"]
        WS["WebSocketManager (/ws)\n(In-memory connections, presence, receipts, WebRTC signaling)"]
        SVC["Domain Services\n(MessageService, CareCircleService, TriageService,\nActivityService, CarePackService, ReportService,\nHelpService, ComfortService, AuditService)"]
        AI["OncoGuide AI Module\n(Orchestrator, MemoryManager, ToolRegistry - 15 tools, ModelRouter)"]
        WORKERS["Async Background Workers\n(Expiration, Scheduled msgs, Med reminders, Agent reminders)"]
    end

    subgraph Persistence["Local Persistence & Inference"]
        MONGO[("MongoDB 7 (26 Collections)\nMessaging + Oncology + Agent + phi_audit_logs")]
        DISK[("Local Filesystem (./storage)\nattachments, voice, avatars, reports")]
        LLM["ModelRouter Inference\n(Grok / Groq / Ollama or Deterministic Mode)"]
    end

    D --> NGINX
    M --> NGINX
    D --> HTTP
    NGINX --> API
    NGINX --> WS
    HTTP --> API
    HTTP --> WS
    API --> SVC
    API --> AI
    SVC --> WS
    WORKERS --> SVC
    WORKERS --> WS
    SVC --> MONGO
    SVC --> DISK
    AI --> SVC
    AI --> MONGO
    AI --> LLM
```

---

### Low-Level Workflow 1 (LLA): Messaging, Caregiver Proxy & Real-Time Red-Flag Safety

When any member sends a message into a **Clinical** or **Family & Friends** room, persistence completes first, live WebSocket broadcast runs immediately, and `TriageService.inspect_chat_red_flags` scans text deterministically without blocking message delivery:

```mermaid
sequenceDiagram
    actor Sender as Patient / Caregiver
    participant UI as Care Rooms JS
    participant API as POST /api/conversations/{id}/messages
    participant MsgSvc as MessageService
    participant Triage as TriageService
    participant DB as MongoDB
    participant WS as WebSocketManager
    actor Team as Linked Caregiver & Oncologist

    Sender->>UI: Send message (optional on_behalf_of_id proxy toggle)
    UI->>API: HTTP POST + Bearer token
    API->>MsgSvc: Validate membership & caregiver relationship
    MsgSvc->>DB: Insert Message (persisted before broadcast)
    MsgSvc->>WS: Broadcast "message.created" to room members
    WS-->>Team: Real-time chat bubble (with Caregiver Proxy badge if proxied)

    alt Room linked to CareCircle (clinical or family)
        MsgSvc->>Triage: inspect_chat_red_flags(circle_id, sender, text)
        Triage->>Triage: Match fever >= 38.0C/101F, chest pain, breathing, bleeding
        opt Red-flag symptom matched
            Triage->>DB: Insert TriageAlert (severity="red", status="open")
            Triage->>WS: Broadcast "triage.alert" to Patient + Caregivers + Clinicians
            WS-->>UI: Drop down Emergency SOS Banner
            WS-->>Team: Drop down Emergency SOS Banner + Chime + Video Consult option
        end
    end
```

---

### Low-Level Workflow 2 (LLA): Daily Activity Monitoring, Hydration Ring & Immunity Nadir Watch

Daily hydration, steps, sleep, medications, and **1-Min Cancer Check-In** scores feed both the Bento HUD and longitudinal visit metrics:

```mermaid
flowchart TD
    A["Patient triggers:\n1-Min Check-In (/daily-checkin)\nor Chat Quick-Log (/quick-log)"] --> B["CareCircleService.require_access()"]
    B --> C{"Action Type?"}

    C -->|"+250ml Water / Activity"| D["ActivityService.log_activity()\nInsert ActivityLog (water_ml, steps, sleep, meals)"]
    C -->|"+ Pain 1-10 or Check-In"| E["TriageService.log_symptom()\nEvaluate Temp, Pain, Nausea, Fatigue, Neuropathy, Flags"]
    C -->|"+ Took Med"| F["MedicationService.log_dose()\nInsert MedicationLog (status='taken')"]

    D --> G["ActivityService.get_daily_summary()\nCheck active TreatmentCycle start_date"]
    E --> G
    F --> G

    G --> H{"Cycle Day Phase?\n(start_date -> cycle_day)"}
    H -->|"Day 1: Infusion Day"| I["water_goal_ml = 2400 ml"]
    H -->|"Days 2-6: Early Recovery"| J1["water_goal_ml = 2200 ml"]
    H -->|"Days 7-14: Nadir Watch"| J2["is_nadir_window = true\nwater_goal_ml = 2000 ml"]
    H -->|"Day 15+ / No Cycle"| J3["water_goal_ml = 2000 ml"]

    I --> K["ComfortService.get_tips()\nMatch verified non-medical comfort guidance"]
    J1 --> K
    J2 --> K
    J3 --> K
    K --> L["Broadcast activity.updated (+ triage.alert if Amber/Red)\nAnimate SVG Hydration Ring + Update Comfort Card"]
```

---

### Low-Level Workflow 3 (LLA): Secure Lab Report Upload, Biomarker Extraction & PHI Audit

Medical files stay outside public static folders and every upload or read writes an immutable PHI audit record:

```mermaid
sequenceDiagram
    actor Patient as Patient / Authorized Caregiver
    participant Vault as Vault & ER UI
    participant API as POST /api/care-circles/{id}/reports
    participant Circle as CareCircleService
    participant Audit as AuditService
    participant Report as ReportService
    participant Disk as ./storage/reports (UUID)
    participant DB as MongoDB

    Patient->>Vault: Select CBC / CMP / Pathology PDF or image (+ optional Photo Notes)
    Vault->>API: ns.api.upload() FormData (title, category, file, notes)
    API->>Circle: require_access(scope="reports", audit_action="upload_report")
    Circle->>Circle: Verify role + patient ConsentSettings (caregiver_reports)
    Circle->>Audit: Insert PhiAuditLog (actor_id, role, action, ip_address)
    Report->>Report: Validate MIME & size -> generate UUID filename
    Report->>Disk: Stream bytes outside static webroot
    Report->>Report: Extract text (pypdf / UTF-8) + run deterministic BIOMARKER_RULES
    Report->>Report: Generate plain-English summary + strict No-Diagnosis disclaimer
    Report->>DB: Save MedicalReport (biomarkers, storage_path, summary)
    Report-->>Vault: Render color-coded biomarker pills + Smart Oncologist Questions
```

---

### Low-Level Workflow 4 (LLA): OncoGuide AI Request & Human-Approval Tool Gate

OncoGuide AI separates read-only clinical context lookup from state-changing actions:

```mermaid
sequenceDiagram
    actor User
    participant AI_UI as OncoGuide AI Drawer
    participant API as POST /api/agent/chat
    participant Orch as Agent Orchestrator
    participant Mem as MemoryManager
    participant Reg as ToolRegistry (15 Tools)
    participant Perm as PermissionEngine
    participant DB as MongoDB

    User->>AI_UI: Ask question or request action
    AI_UI->>API: Forward prompt + optional conversation_id
    API->>Orch: Scope strictly to authenticated user session
    Orch->>Mem: Retrieve user-scoped memories (agent_memories)
    Orch->>Reg: Route via LLM tool-calls or deterministic fallback

    alt Read-Only Tools (e.g. get_symptom_trends, prepare_doctor_visit_brief, summarize_conversation)
        Reg->>DB: Execute within CareCircle / Conversation membership checks
        Reg-->>Orch: Return sanitized structured data (prompt-injection fenced)
    else Protected Write Tool (send_message without auto-send permission)
        Reg->>Perm: Check AgentPermission.send_messages
        Perm-->>Reg: Approval required -> create AgentExecution (status="pending_approval")
        Reg-->>Orch: Pause execution and return pending_approval payload
        Orch-->>AI_UI: Render Approve & Send / Reject card
        User->>API: POST /api/agent/executions/{id}/approve
        API->>Reg: Execute verified send_message & mark execution completed
    end
```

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

Run the full automated test suite (`30` tests across auth, messaging, attachments/waveforms, WebSockets, OncoGuide AI, appointments/export sync, and Cancer-Care 2.0):

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

---

## CI/CD Pipeline (GitHub Actions)

Workflow: [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) runs automatically on `push` to `main` / `feature/**`, `pull_request` to `main`, and manual `workflow_dispatch`:

1. **`quality-and-tests`:** Runs `node --check` on all `frontend/js/*.js`, `python -m compileall` across `backend/` + `scripts/`, and all `pytest` tests against an isolated `mongo:7` service container.
2. **`docker-build-and-smoke`:** Validates `docker compose config -q`, builds both `Dockerfile` and `nginx/Dockerfile`, boots the full stack, and checks `/api/health` + `/login` on `:8000` (HTTP) and `:8443` (HTTPS).
3. **`auto-pr` (on `feature/**` push):** Automatically opens a Pull Request targeting `main` once both test and Docker smoke jobs pass.
4. **`publish-ghcr` (on `main` push):** Builds and publishes `oncocircle-backend` and `oncocircle-https` container images to GitHub Container Registry (`ghcr.io`) using `GITHUB_TOKEN`.
