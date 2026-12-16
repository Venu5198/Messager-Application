# OncoCircle AI — Cancer-Care Companion & Clinical Messenger

> **A calm, local-first oncology Care Circle and real-time clinical messenger uniting patients, caregivers, family, and oncologists on a single privacy-preserving workspace.**

Built with **FastAPI**, **MongoDB + Beanie ODM (`AsyncMongoClient`)**, **WebSockets**, **Three.js (local sculpted 3D anatomy)**, **WebRTC**, **Docker Compose**, and a zero-build **Clinical White Vanilla JS** interface — running securely over your local computer, LAN Wi-Fi (`:8000` HTTP / `:8443` HTTPS), or Cloudflare tunnel without mandatory cloud messaging dependencies.

[▶ Watch Full HD Demo Video](https://github.com/Venu5198/OncoCircle-AI/releases/download/v2.2.0-demo/oncocircle_full_demo.mp4) · [Visual Tour](#visual-feature-tour) · [Who Uses OncoCircle](#who-it-is-designed-for) · [Architecture & Workflows](#high-level-architecture-hla--low-level-workflows-lla) · [5-Minute Setup](#setup--running-locally) · [Complete Guide](COMPLETE_APPLICATION_GUIDE.md)

---

## Full Start-to-End Application Demo Video

> **Click the animated preview below (or the link underneath) to watch the complete, uninterrupted HD walkthrough from first launch to Clinician Desk & Mobile Neuropathy Mode.**

<div align="center">

[![OncoCircle AI — Watch Full Start-to-End Demo Video](docs/screenshots/oncocircle_demo_preview.gif)](https://github.com/Venu5198/OncoCircle-AI/releases/download/v2.2.0-demo/oncocircle_full_demo.mp4)

**[▶ Watch / Download Full HD Demo Video (`oncocircle_full_demo.mp4` · 22.3 MB)](https://github.com/Venu5198/OncoCircle-AI/releases/download/v2.2.0-demo/oncocircle_full_demo.mp4)** · **[Release Page (`v2.2.0-demo`)](https://github.com/Venu5198/OncoCircle-AI/releases/tag/v2.2.0-demo)**

</div>

### What the Full Demo Walkthrough Covers (Start to End)

| Step | Stage in Video | What You Will See |
| :--- | :--- | :--- |
| **1** | **Welcome Showcase (`/welcome`)** | Calm introduction page explaining red-flag triage, 3 structured Care Rooms, and local-first privacy. |
| **2** | **Role-Based Sign In (`/login`)** | Signing in as Patient (**Maya Lin**, Breast Cancer · AC-T Cycle 1) with care circle, active meds, and linked oncologist (**Dr. Sarah Chen**). |
| **3** | **Patient Today HUD & 3D X-Ray Body Map** | Logging **+250 ml Hydration**, checking the **Days 7–14 Nadir Watch**, sliding the **60% X-Ray Anatomical Layer** to inspect internal organs & chemo port, **Cancer-Type Auto-Focus**, and dropping a **3D Pain Pin** with plain-English Patient Comfort guidance. |
| **4** | **Structured Care Rooms & Help Board** | Switching tabs with elastic pill glide into **Care Rooms**, posting clinical updates, reacting with **Care Hearts (`❤️`)**, using inline Quick-Logs / Dictation / Caregiver Proxy, and opening the **Family Help Request Board**. |
| **5** | **OncoGuide AI Clinical Companion** | Triggering the context-aware `✨ Ask AI ▾` popover and receiving doctor-style, guardrailed medication scheduling & hydration advice inside **OncoGuide AI**. |
| **6** | **Vault & ER + 10-Second Clinical Snapshot** | Opening the **Digital ER Emergency Card**, reading the **10-Second Clinical Snapshot**, expanding **`🔍 Search`** cleanly to filter **`CBC`** reports, and inspecting plain-English biomarker translations + Smart Oncologist Questions. |
| **7** | **Clinician / Doctor Command Desk** | Signing in as **Dr. Sarah Chen** (`Oncologist`) to inspect the sticky **Urgency Roster**, **Pre-Chemo Clearance Board**, **Doctor 3D X-Ray Pin Breakdown** (CTCAE Grade 2 assessment), and 1-click **AI SOAP Note Draft**. |
| **8** | **Mobile Responsive & Big-Tap Mode (`375×812`)** | Adapting cleanly to phones with a sticky bottom navigation bar and **Big-Tap (`>= 48px`)** neuropathy ergonomics. |

---

## Why OncoCircle AI? (Real Oncology Friction → Calm Solutions)

Cancer treatment involves dozens of people, complex chemo cycles, unfamiliar lab reports, and exhausting side effects — and ordinary group chat apps create noise and missed warnings.

| Everyday Oncology Challenge | How OncoCircle AI Solves It |
| :--- | :--- |
| **Messy group chats mixing clinical symptoms & errands** | Automatically splits communication into **Clinical Room**, **Family & Friends Room**, and 1-on-1 **Peer Buddy Chat**, backed by strict room-level isolation. |
| **Patients don't know which side effects are emergencies** | **Deterministic Safety Engine** monitors fever (`>= 38.0°C / 100.4°F`), chest pain, breathing trouble, bleeding, and Days 7–14 **Nadir Watch**, broadcasting live RED/AMBER SOS banners. |
| **"Chemo brain" & hand tingling make typing hard** | **1-Min Guided Check-In**, inline chat buttons (`+250ml Water`, `+ Took Med`, `+ Pain 1-10`), **Voice Dictation**, **`A+` Easy-Read**, and **`Big Tap` (`>= 48px`)** neuropathy mode. |
| **Hard to explain *where* pain or tingling feels** | **Interactive 3D X-Ray Body Map** lets patients tap the exact 3D spot to generate calm comfort tips for them and precise anatomical/CTCAE notes for doctors. |
| **Confusing blood test PDFs before 10-min doctor visits** | **Vault & ER** translates labs into calm plain English, aggregates a **10-Second Clinical Snapshot**, prepares a **28-Day Visit Summary**, and maintains a 1-tap **Digital ER Card**. |
| **Doctors drown in scattered patient texts** | **Clinician Desk** prioritizes an **Urgency Roster (`RED / AMBER / Labs`)**, Pre-Chemo Clearance gates, CTCAE vitals sparklines, and **AI-assisted SOAP drafts**. |

---

## Who It Is Designed For

| Role | Access Scope | Key Capabilities |
| :--- | :--- | :--- |
| **Patient** | Full personal Care Circle + consent toggles | Daily check-ins, hydration & meds tracking, 3D X-Ray symptom pinning, lab vault & ER card, Care Rooms, OncoGuide AI, granular privacy consent switches. |
| **Primary Caregiver** | Authorized Care Rooms + consent-gated clinical tabs | **Caregiver Proxy Posting** (`Post on behalf of patient` when resting), Status Broadcast updates, live SOS alerts, delegated tracking & appointment prep. |
| **Family & Friends** | Isolated to **Family & Friends Room** only | Emotional support, `❤️` care reactions, claiming practical **Help Requests** (rides, meals, groceries) — zero access to sensitive Clinical Room chats or Vault labs. |
| **Clinician / Oncologist** | **Clinician Desk** + Clinical Rooms + authorized Vault | **Urgency Roster**, **Pre-Chemo Clearance** (`Sign Off` / Hold-to-Defer), 3D Doctor CTCAE pin inspection, Quick Report Sign-Off, AI SOAP Note drafting, and Clinical Orders. |

---

## Visual Feature Tour

| Welcome Showcase (`/welcome`) | Role-Based Sign In (`/login`) |
| :---: | :---: |
| ![Welcome Showcase](docs/screenshots/v3_01_welcome.png) | ![Role Login](docs/screenshots/v3_02_login.png) |

| Patient 3D X-Ray Body Map & Cancer Auto-Focus | Structured Care Rooms, Care Hearts & Help Board |
| :---: | :---: |
| ![3D X-Ray Body Map](docs/screenshots/v3_03_patient_3d_xray.png) | ![Care Rooms & Help Board](docs/screenshots/v3_04_care_rooms.png) |

| OncoGuide AI Clinical Companion Drawer | Vault, 10-Sec Snapshot & Expandable Search |
| :---: | :---: |
| ![OncoGuide AI Assistant](docs/screenshots/v3_05_oncoguide_ai.png) | ![Vault & ER Snapshot](docs/screenshots/v3_06_vault_er.png) |

| Clinician Command Desk, 3D CTCAE & AI SOAP Draft | Responsive Mobile (`375×812`) & Big-Tap Mode |
| :---: | :---: |
| ![Clinician Command Desk](docs/screenshots/v3_07_clinician_desk.png) | ![Mobile Big-Tap Mode](docs/screenshots/v3_08_mobile_big_tap.png) |

---

## Key Capabilities in Detail

### 1. Interactive 3D X-Ray Body Map & Dual AI Localization
- **Local Sculpted Anatomy (`human_body.glb`):** Zero-CDN Three.js viewer (`BodyParts3D` open-anatomy model) with an interactive **Anatomical Layer Slider** (`Skin 0%` → `X-Ray 45–65%` → `Deep 100%`) revealing ribcage, spine, lungs, heart, liver, stomach, and a **subcutaneous chemo port & SVC catheter**.
- **Cancer-Type Auto-Focus (`CANCER_ANATOMY_MAP`):** Automatically frames and pulses the relevant region based on the patient's diagnosis (e.g., Breast/Port, Lung, Colorectal, Liver, Stomach, Blood/Lymphoma, Brain/CNS, Pelvic) with a 1-tap **Full Body** reset for systemic symptoms like neuropathy or DVT swelling.
- **One Pin → Two Tailored Explanations:** A single tap places a surface-normal pin and generates calm comfort guidance for the patient plus anatomical zone + **CTCAE grade considerations** for the oncologist (with automatic RED alerts on high-risk zones such as chest pain, port heat/redness, or calf swelling).

### 2. Dedicated Clinician / Oncologist Desk
- **Urgency Roster (`RED / AMBER / Labs`):** Sticky left patient triage queue with instant chart switching.
- **Pre-Chemo Clearance Board:** Surfaces ANC, Platelets, 48-hour fever window, and pending lab reviews before explicit doctor clearance or guarded **Hold-to-Defer** cycle deferral.
- **Private Clinician-Only SOAP Notes & Clinical Orders:** AI-drafted S/O/A/P notes (strictly private from patient view with verification banners) plus Clinical Orders (`Lab`, `Imaging`, `Medication`, `Triage Check`) that can notify the Clinical Room.

### 3. Vault, Lab Translator & 28-Day Visit Prep
- **10-Second Clinical Snapshot:** Aggregates latest lab flags and trends (`WBC`, `ANC`, `Hemoglobin`, `Platelets`, `Creatinine`, `ALT`) right above the report list with expandable **`🔍 Search`** filtering.
- **Plain-English Biomarker Translator:** Parses uploaded PDF/text/photo reports (`pypdf` + deterministic `BIOMARKER_RULES`), adds explicit *"No Diagnosis"* guardrails, generates **Smart Questions** for the next oncology visit, and records every read/upload in `phi_audit_logs`.
- **Digital ER Emergency Card & 28-Day Summary:** Print-ready emergency summary with live **Nadir Watch** alerts, allergies, regimen, active meds, and `.md` export.

### 4. OncoGuide AI (Approval-Gated, Patient-Safe)
- **15 Controlled Tools** (`11` messaging/task/memory tools + `4` oncology tools: `get_symptom_trends`, `get_medication_schedule`, `explain_medical_reports`, `prepare_doctor_visit_brief`).
- **Doctor-Style Guidance & Approval Gates:** Gives actionable reminder scheduling and empathetic check-in feedback while requiring explicit user approval (`POST /api/agent/executions/{id}/approve`) before sending external messages.
- **Works Offline/Locally or with Cloud LLMs:** Supports **Ollama** locally, **Groq / xAI Grok** (`GROK_API_KEY` / `OPENAI_API_KEY`), or deterministic fallback rules.

### 5. Accessible Craft UI & Real-Time Messaging Core
- **Purposeful Craft Micro-Interactions:** Elastic pill glide on tab navigation, **Hold-to-Confirm** safety protection on destructive deletes and cycle deferrals, **Button-to-Progress** morphing on pin/order/SOAP saves, origin-anchored popovers/modals, expandable Vault search, custom toggle switches, skeleton shimmer handoffs, and gentle **Care Hearts (`❤️`)** — all automatically flattened under **`Big Tap`** and `prefers-reduced-motion`.
- **Full 18-Operation Core Messenger:** Private & group rooms, edit, delete-for-me/everyone, reply, forward, copy, emoji reactions, star, pin, global search, unread badge, delivery/read receipts, encrypted attachments & voice notes (`28-bar` waveforms up to 100 MB), polls, scheduled messages, disappearing messages, and encrypted 1:1 WebRTC voice/video consults.

---

## Architecture Overview

- **Backend Modular Monolith** (`backend/app/`):
  - `api/` — `auth`, `users`, `conversations`, `messages`, `attachments`, `reactions`, `search`, `agent`, `care_circles`, `care_pack`, `activities`, `symptoms`, `treatments`, `reports`, `sos`, `clinician`
  - `services/` & `services/medical/` — `CareCircleService`, `ClinicianService`, `PainPinService`, `TriageService`, `ActivityService`, `CarePackService`, `TreatmentService`, `AppointmentService`, `MedicationService`, `ReportService`, `ComfortService`, `HelpService`, `AuditService`, plus messaging & WebRTC services
  - `services/agent/` & `agent_tools/` — `AgentManager`, `Orchestrator`, `MemoryManager`, `ContextManager`, `PermissionEngine`, `TaskManager`, `ModelRouter`, and `ToolRegistry` (`15` tools)
  - `database/mongodb.py` — **32** Beanie ODM collections on PyMongo `AsyncMongoClient` (`9` messaging, `6` OncoGuide AI, `17` oncology & clinician models including immutable `PhiAuditLog`)
  - `websocket/` — Live event delivery (`sos.triggered`, `triage.alert`, `activity.updated`, `circle.status_updated`, `message.*`, `agent.reminder_due`, WebRTC signaling)
- **Frontend** (`frontend/`):
  - Zero-build HTML5/CSS3/Vanilla JS (`welcome.html`, `login.html`, `index.html`, `medical.js`, `clinician.js`, `bodymap3d.js`, `craft.js`, `agent.js`, `chat.js`, `medical.css`, `responsive.css`, `welcome.css`)
- **Protected Storage** (`storage/`):
  - Lab reports, attachments, clinical photos, voice notes, and avatars saved outside static directories behind role, Care Circle, consent, and PHI audit verification.

---

## High-Level Architecture (HLA) & Low-Level Workflows (LLA)

### High-Level Architecture (HLA)

```mermaid
flowchart LR
    subgraph Clients["Client Devices (LAN / Wi-Fi / Mobile)"]
        D["Desktop Browser\n(Today HUD & 3D Map, Care Rooms,\nVault & ER, OncoGuide AI, Clinician Desk)"]
        M["Mobile Chrome / Tablet\n(Sticky Bottom Nav, Big Tap >= 48px,\nDictate, WebRTC P2P)"]
    end

    subgraph Edge["Local Network Edge"]
        NGINX["Nginx HTTPS/WSS Proxy\n(:8443 TLS / cloudflared)"]
        HTTP["Direct LAN HTTP/WS\n(:8000)"]
    end

    subgraph Backend["FastAPI Modular Monolith (--workers 1)"]
        API["REST API Layer\n(auth, chat, care_circles, activities,\nreports, sos, clinician, agent)"]
        WS["WebSocketManager (/ws)\n(In-memory presence, receipts, alerts, WebRTC)"]
        SVC["Domain Services\n(Triage, Clinician, PainPin, CareCircle,\nActivity, Report, Help, Comfort, Audit)"]
        AI["OncoGuide AI Module\n(Orchestrator, MemoryManager,\nToolRegistry - 15 tools, ModelRouter)"]
        WORKERS["Async Background Loops\n(Expiration, Scheduled msgs, Reminders)"]
    end

    subgraph Persistence["Local Persistence & Inference"]
        MONGO[("MongoDB 7 (32 Collections)\nMessaging + Oncology + Agent + phi_audit_logs")]
        DISK[("Local Filesystem (./storage)\nattachments, voice, avatars, reports")]
        LLM["ModelRouter Inference\n(Grok / Groq / Ollama or Deterministic Rules)"]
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

    Sender->>UI: Send message (optional Caregiver Proxy toggle)
    UI->>API: HTTP POST + Bearer token
    API->>MsgSvc: Validate membership & caregiver link
    MsgSvc->>DB: Insert Message (persisted before broadcast)
    MsgSvc->>WS: Broadcast "message.created"
    WS-->>Team: Real-time message bubble (with Proxy badge if proxied)

    alt Room linked to CareCircle (clinical or family)
        MsgSvc->>Triage: inspect_chat_red_flags(circle_id, sender, text)
        Triage->>Triage: Check fever >= 38.0C/100.4F, chest pain, breathing, bleeding
        opt Red-flag symptom matched
            Triage->>DB: Insert TriageAlert (severity="red", status="open")
            Triage->>WS: Broadcast "triage.alert" to Patient, Caregivers & Clinicians
            WS-->>UI: Drop down Emergency SOS Banner
            WS-->>Team: Emergency SOS Banner + Chime + P2P Video Consult option
        end
    end
```

---

### Low-Level Workflow 2 (LLA): 3D Symptom Pinning, Cancer Auto-Focus & Dual AI Localization

```mermaid
flowchart TD
    A["Open Today HUD (Patient) or Clinician Desk (Doctor)"] --> B["Load sculpted local /static/models/human_body.glb"]
    B --> C["Read patient.cancer_type -> CANCER_ANATOMY_MAP\nAuto-frame camera, pulse target organ, set X-Ray depth"]
    C --> D["User rotates model or adjusts Layer Slider\n(Skin 0% <-> X-Ray 55% <-> Deep 100%)"]
    D --> E["Tap/Click 3D Surface -> THREE.Raycaster\nhit.point + hit.face.normal -> Anatomical Zone ID"]
    E --> F["Select Severity (1-10), Sensation & Duration\nPOST /api/care-circles/{id}/pain-pins"]
    F --> G["PainPinService evaluates High-Risk Red-Flag Zones\n(chest/port inflammation, calf DVT swelling, severe dyspnea pain)"]
    G --> H{"Output View Generated"}
    H -->|"Patient View"| I["Plain-English reassurance + comfort steps\n(No-Diagnosis guardrail)"]
    H -->|"Clinician View"| J["Anatomical site, CTCAE Grade estimate,\nregimen correlation & red-flag alert if triggered"]
```

---

### Low-Level Workflow 3 (LLA): Secure Lab Upload, Biomarker Parsing & PHI Audit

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

    Patient->>Vault: Upload CBC / CMP / Pathology file (+ optional Photo Notes)
    Vault->>API: FormData (title, category, file, notes)
    API->>Circle: require_access(scope="reports", audit_action="upload_report")
    Circle->>Circle: Verify role + patient consent toggles
    Circle->>Audit: Insert PhiAuditLog (actor_id, role, action, ip_address)
    Report->>Report: Validate MIME & size -> UUID filename
    Report->>Disk: Write bytes outside static webroot
    Report->>Report: Extract text (pypdf / UTF-8) + deterministic BIOMARKER_RULES
    Report->>Report: Generate plain-English summary + Smart Questions + No-Diagnosis note
    Report->>DB: Store MedicalReport
    Report-->>Vault: Update 10-Sec Clinical Snapshot & Report Card
```

---

### Low-Level Workflow 4 (LLA): OncoGuide AI Request & Human-Approval Gate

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

    User->>AI_UI: Ask clinical/messaging question or request action
    AI_UI->>API: Prompt + optional conversation_id
    API->>Orch: Scope strictly to authenticated user
    Orch->>Mem: Recall user-scoped memories (agent_memories)
    Orch->>Reg: Execute LLM tool calls or deterministic rules

    alt Read-Only Tools (get_symptom_trends, explain_medical_reports, prepare_doctor_visit_brief...)
        Reg->>DB: Verify CareCircle / Conversation authorization
        Reg-->>Orch: Return structured data with prompt-injection fencing
    else Protected Write Tool (send_message without auto-send permission)
        Reg->>Perm: Check AgentPermission.send_messages
        Perm-->>Reg: Hold for human approval (AgentExecution status="pending_approval")
        AI_UI-->>User: Show Approve & Send / Reject card
        User->>API: POST /api/agent/executions/{id}/approve
        API->>Reg: Deliver verified message & mark completed
    end
```

---

## Setup & Running Locally

### Option 1: Docker Compose (Recommended: MongoDB + FastAPI + Nginx HTTPS Proxy)

Copy `.env.example` to `.env`, set a random `SECRET_KEY` (plus optional `LAN_IP` for HTTPS certificate SAN and optional `GROK_API_KEY` / `OLLAMA_BASE_URL`), then run:

```powershell
docker compose up -d --build
docker compose ps
```

### Option 2: Direct Python Uvicorn (Host MongoDB Required)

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

**Access URLs:**
- **Host Desktop:** `http://localhost:8000` (or `https://localhost:8443`)
- **Mobile / Other LAN Devices:** `https://<HOST_LAN_IP>:8443` *(HTTPS recommended on phones for WebRTC calling & Voice Dictation)* or `http://<HOST_LAN_IP>:8000`
- **Optional Public HTTPS Tunnel:** `cloudflared tunnel --url http://localhost:8000`

*(Find your LAN IP via `ipconfig` or `.\.venv\Scripts\python.exe scripts\get_lan_ip.py` on Windows, `hostname -I` on Linux/macOS.)*

---

## Automated Tests & CI/CD Pipeline

Run all **38** automated tests across authentication, messaging, attachments/waveforms, WebSockets, OncoGuide AI, clinician workspace, 3D pain pins, appointments, and Cancer-Care workflows:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

Workflow [.github/workflows/ci-cd.yml](.github/workflows/ci-cd.yml) runs automatically on pushes and Pull Requests:

1. **`quality-and-tests`:** `node --check` on every `frontend/js/*.js`, `python -m compileall` across `backend/` & `scripts/`, and full `pytest` against an ephemeral `mongo:7` service container.
2. **`docker-build-and-smoke`:** Validates `docker compose config -q`, builds both `Dockerfile` and `nginx/Dockerfile`, boots the stack, and asserts live `/api/health` + `/login` on `:8000` and `:8443`.
3. **`auto-pr` (`feature/**` push):** Opens a Pull Request targeting `main` automatically once tests & Docker smoke pass.
4. **`publish-ghcr` (`main` push):** Publishes `oncocircle-backend` and `oncocircle-https` container images to `ghcr.io`.

---

## Security & Clinical Guardrails

1. **No-Diagnosis Guardrail:** Every Lab translation, 3D symptom explanation, Comfort Tip, and OncoGuide AI response explicitly clarifies it is educational support only and never modifies prescribed medications.
2. **PHI Consent & Audit Trail:** Caregivers only access clinical labs, symptoms, or meds permitted by the patient's consent settings; file uploads and Vault views log immutable entries in `phi_audit_logs`.
3. **Human-Approval AI Gate:** OncoGuide AI pauses external `send_message` tool executions until explicitly approved by the authenticated user.
4. **Single-Worker WebSocket Scope:** Keep Uvicorn at `--workers 1` for local/LAN usage because live room presence and WebRTC signaling run in memory.

---

> Explore deeper technical & use-case walkthroughs in **[COMPLETE_APPLICATION_GUIDE.md](COMPLETE_APPLICATION_GUIDE.md)** and **[docs/APPLICATION_GUIDE.md](docs/APPLICATION_GUIDE.md)**.
