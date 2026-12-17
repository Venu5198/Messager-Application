# OncoCircle AI — Cancer-Care Companion & Clinical Messenger

> **A calm, local-first oncology Care Circle and real-time clinical messenger uniting patients, caregivers, family, and oncologists on a single privacy-preserving workspace.**

Built with **FastAPI**, **MongoDB + Beanie ODM (`AsyncMongoClient`)**, **WebSockets**, **Three.js (local sculpted 3D anatomy)**, **WebRTC**, **Docker Compose**, and a zero-build **Clinical White Vanilla JS** interface — running securely over your local computer, LAN Wi-Fi (`:8000` HTTP / `:8443` HTTPS), or Cloudflare tunnel without mandatory cloud messaging dependencies.

[Visual Tour](#visual-feature-tour) · [Why OncoCircle AI](#why-oncocircle-ai-real-oncology-friction--calm-solutions) · [Who Uses OncoCircle](#who-it-is-designed-for) · [Architecture & Workflows](#high-level-architecture-hla--low-level-workflows-lla) · [5-Minute Setup](#setup--running-locally) · [Complete Guide](COMPLETE_APPLICATION_GUIDE.md) · [E2E Demo Use Cases](END_TO_END_DEMO_USE_CASES.md)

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

| Role | Dedicated Port | Access Scope | Key Capabilities |
| :--- | :--- | :--- | :--- |
| **Hospital Admin** (`hospital_admin`) | **`:8005`** | **Hospital Intake Desk** (admin-only portal) | Onboards patients, issues 8-char one-time claim codes, links care teams, batch-drops up to 8 PDF/lab files with **Instant Pre-Check** preview, **`fill-if-empty` chart/cycle auto-fill**, automatic **3D cancerous organ localization**, lab order auto-advance (`report_ready`), Pre-Chemo `ANC/Cr` flagging, 1-click Rx sync, and PHI intake auditing. |
| **Patient** (`patient`) | **`:8001`** | Full personal Care Circle + consent toggles | Daily check-ins, hydration & meds tracking, 3D multi-organ X-Ray & symptom pinning, lab vault (with multi-report AI comparison stacking) & ER card, Care Rooms + **Peer Buddy**, OncoGuide AI, and granular PHI consent switches. |
| **Primary Caregiver** (`caregiver`) | **`:8002`** | Authorized Care Rooms + consent-gated clinical tabs | **Caregiver Proxy Posting** (`Post on behalf of patient` when resting), Status Broadcast updates, live SOS alerts, delegated tracking & appointment prep. |
| **Family & Friends** (`family`) | **`:8003`** | Isolated to **Family Support** & **Family Room** only | Emotional support, `❤️` care reactions, claiming practical **Help Requests** (rides, meals, groceries) — zero access to sensitive Clinical Room chats, 3D pins, or Vault labs. |
| **Clinician / Oncologist** (`clinician`) | **`:8004`** | **Clinician Desk** + Clinical Rooms + authorized Vault | **Urgency Roster (`RED / AMBER / Labs`)**, **Pre-Chemo Clearance** (`Sign Off` / Hold-to-Defer), 3D Doctor View (CTCAE pins + organ isolation + cycle scrub), Quick Report Sign-Off, Private **SOAP Notes** (+ AI Draft), BSA/CrCl calculators, and Clinical Orders. |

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
| <img src="docs/screenshots/v3_07_clinician_desk.png" alt="Clinician Command Desk" width="520" /> | <img src="docs/screenshots/v3_08_mobile_big_tap.png" alt="Mobile Big-Tap Mode" width="165" /> |

---

## Key Capabilities in Detail

### 1. Unified Multi-Organ 3D Atlas & Dual AI Localization
- **Local Sculpted Anatomy (`human_body.glb` + `anatomy_atlas.glb`):** Zero-CDN Three.js viewer combining the outer sculpted human mesh (`54` meshes) and the segmented **Unified Multi-Organ 3D Atlas** (`38` anatomical sub-meshes, `171,773` triangles across `lungs`, `breast`, `liver`, `gi_upper`, `colon`, `pelvic_gu`, `neuro_hn`, and `hematologic`) with an interactive **Anatomical Layer Slider** (`Skin 0%` → `X-Ray` → `Deep 100%` + **`Organ Only`** isolation).
- **Report-to-Organ Cancer Highlighting (`anatomy_localization.py`):** Diagnosis metadata and uploaded CT/PET/MRI/Pathology reports automatically isolate the affected organ in `Organ Only` mode, pulse the cancerous sub-mesh (e.g., `right_upper_lobe`, `right_hepatic_lobe`, `sigmoid_colon`) in crimson, and add **`🔬 View Highlighted Organ in 3D`** on Vault & Clinician cards.
- **One Pin → Two Tailored Explanations:** A single tap places a surface-normal pin and generates calm comfort guidance for the patient plus anatomical zone + **CTCAE grade considerations** for the oncologist (with automatic RED alerts on high-risk zones such as chest pain, port heat/redness, or calf swelling).

### 2. Hospital Portal Operations Suite (e-Rx, OPD Queue, Billing, Discharge & Multi-Language)
- **Digital e-Prescriptions (`e-Rx`) & Refill Workflow:** Oncologists issue structured hospital e-Rx (`1-0-1` dosing, auto allergy cross-reactivity alerts, and daily Meds sync); patients download printable hospital Rx copies and tap **`Request Refill`** fulfilled live by Pharmacy/Admin (`:8005` / `:8004`).
- **OPD / Chemo Chair Queue & Lab Sample Pipeline:** Patients request slots or reschedules (`Request Reschedule`) and book **Home Phlebotomy / Counter Labs** (`Ordered → Booked → Sample Collected → Processing → Report Ready`); Hospital Admin issues live **OPD / Infusion Chair Queue Tokens** (`Token #INF-01 · Est. Wait`) synced over WebSockets.
- **Billing, Smart Card Deposits & Cashless TPA Pre-Auth:** Tracks cycle estimates, itemized invoices, Smart Card receipts (`RCPT-...`), and cashless Insurance / Govt Scheme Pre-Authorization (`Submitted → Query → Approved`) between Hospital Admin (`:8005`) and Patient/Caregiver (`:8001` / `:8002`).
- **Discharge Summaries, Treatment Timeline & Expanded Vitals:** Structured printable Admission/Discharge Summaries, chronological Cancer Care Timeline, expanded check-in vitals (**Weight**, **BP**, **Pulse**, **SpO2**, **Urine Output**) auto-filling the Clinician's BSA calculator, and 4-language switching (**English**, **हिन्दी**, **తెలుగు**, **தமிழ்**).

### 3. Global Futuristic Oncology Standards (FHIR mCODE, NHS Safeguard, Distress & Digital Twin)
- **Patient Digital Twin Readiness Telemetry (`GET /api/care-circles/{circle_id}/digital-twin`):** Computes a real-time `0–100` treatment readiness ring and status band (`ready` / `monitor_closely` / `hold_review`) across hydration, medication adherence, latest ANC/neutropenia trends, pain trajectory, and psycho-oncology distress with 1-tap **`🔊 Read Brief`** audio output.
- **HL7 FHIR R4 `mCODE` Interoperability Bundle (`GET /api/care-circles/{circle_id}/fhir-export`):** Generates an international **HL7 FHIR R4 / mCODE** JSON `Bundle` (containing `Patient`, `Condition`, biomarker/vitals `Observation`, and active `MedicationRequest` resources) with preview, copy, and `.json` download.
- **UK NHS "Breaking News" Clinician Hold Safeguard (`POST /api/reports/{report_id}/release`):** Hospital Admins (`:8005`) can flag sensitive pathology/imaging uploads with `hold_for_clinician_review`, hiding raw biomarkers, 28-Day Brief lab flags, FHIR observations, and file downloads (`403`) from Patient/Caregiver until an Oncologist (`:8004`) walks through them and clicks **`Release to Patient`** with a warm walkthrough note.
- **Psycho-Oncology Distress Thermometer (`0–10`) & Deterministic Alerting:** Captures `0–10` emotional distress + stress-factor chips (`Pain`, `Fatigue`, `Worry / Anxiety`, `Poor Sleep`) inside **1-Min Cancer Check-In**, automatically raising an **AMBER** triage alert when `distress_score >= 7`.
- **TMC-Navya Multidisciplinary Virtual Tumor Board (`POST/GET /api/care-circles/{circle_id}/tumor-board`):** Records cross-specialty Medical, Surgical, and Radiation Oncology perspectives alongside patient preferences and consensus plans (`NCCN` / evidence notes), feeding directly into the chronological **Cancer Care Timeline**.

### 4. Automated Document Data Extraction & Batch Intake Sync (`document_extractor.py`)
- **Multi-File Batch Dropzone & Instant Pre-Check (`POST /api/admin/reports/preview-extract`):** Drag-and-drop up to 8 PDFs, text reports, or lab images onto the Admin dropzone to auto-fill `#adm-rep-title` + category, inspect extracted `Dx`, `Stage` (clinical or pathology TNM such as `pT2b pN2`), `3D Target` organ/lobe, biomarker counts, and `Will Auto-Fill Blank Chart` preview pills **before** clicking Upload.
- **`fill-if-empty` Chart & Regimen Protection:** Uploading reports populates empty `CareCircle` intake fields (`cancer_type`, `stage`, `diagnosis_summary`, `allergies`, emergency contacts, and an initial active `TreatmentCycle` when none exists) without ever overwriting doctor-confirmed values.
- **Upload-Triggered Lab & Pre-Chemo Workflows:** Uploading CBC/CMP/Pathology/Imaging automatically advances matching open lab/imaging `ClinicalOrder` bookings (`ordered` / `sample_collected` → `report_ready`), reverts `"cleared"` Pre-Chemo cycles back to `"pending"` when `ANC < 1.5`, `Creatinine > 1.3`, `Platelets < 75`, or `WBC < 2.0`, emits a deduplicated `amber` alert (`clinician_ids`-only when held), and extracts `1-0-1` / `BD` / `HS` medication schedules for 1-click **`💊 Sync Med(s)`** (`POST /api/reports/{id}/sync-medications`).

### 5. Dedicated Clinician / Oncologist Desk
- **Urgency Roster (`RED / AMBER / Labs`):** Sticky left patient triage queue with instant chart switching.
- **Pre-Chemo Clearance Board:** Surfaces ANC, Platelets, 48-hour fever window, and pending lab reviews before explicit doctor clearance or guarded **Hold-to-Defer** cycle deferral.
- **Private Clinician-Only SOAP Notes & Clinical Orders:** AI-drafted S/O/A/P notes (strictly private from patient view with verification banners) plus Clinical Orders (`Lab`, `Imaging`, `Medication`, `Triage Check`) that can notify the Clinical Room.

### 6. Vault, Lab Translator & 28-Day Visit Prep
- **10-Second Clinical Snapshot:** Aggregates latest lab flags and trends (`WBC`, `ANC`, `Hemoglobin`, `Platelets`, `Creatinine`, `ALT`) right above the report list with expandable **`🔍 Search`** filtering.
- **Plain-English Biomarker Translator:** Parses uploaded PDF/text/photo reports (`pypdf` + deterministic `BIOMARKER_RULES`), adds explicit *"No Diagnosis"* guardrails, generates **Smart Questions** for the next oncology visit, and records every read/upload in `phi_audit_logs`.
- **Digital ER Emergency Card & 28-Day Summary:** Print-ready emergency summary with live **Nadir Watch** alerts, allergies, regimen, active meds, and `.md` export.

### 7. OncoGuide AI (Approval-Gated, Patient-Safe)
- **18 Controlled Tools** (`11` messaging/task/memory tools + `7` oncology tools: `get_symptom_trends`, `get_medication_schedule`, `explain_medical_reports`, `prepare_doctor_visit_brief`, `get_comfort_tips`, `log_hydration`, `update_status`).
- **Doctor-Style Guidance & Approval Gates:** Gives actionable reminder scheduling and empathetic check-in feedback while requiring explicit user approval (`POST /api/agent/executions/{id}/approve`) before executing external write actions (`send_message`, `log_hydration`, `update_status`).
- **Works Offline/Locally or with Cloud LLMs:** Supports **Ollama** locally, **Groq / xAI Grok** (`GROK_API_KEY` / `OPENAI_API_KEY`), or deterministic fallback rules.

### 8. Accessible Craft UI & Real-Time Messaging Core
- **11+ Accessible Craft Micro-Interactions:** Animated mode transitions, 4-node connected setup stepper, skeleton shimmer handoff, live temperature (`>= 38.0°C`) and chat urgent-phrase input feedback, elastic overscroll, swipe-to-reply, **Hold-to-Confirm** safety protection on destructive deletes/deferrals, selection-aware floating toolbar (`Copy | Ask OncoGuide AI | Listen`), particle burst feedback, **Multi-Report Comparison Stacking**, and animated empty states — all automatically flattened under **`Big Tap`** and `prefers-reduced-motion`.
- **Full Core Messenger:** Private & group Care Rooms, edit, delete-for-me/everyone, reply (+ swipe-to-reply), forward, copy, emoji reactions, star, pin, global/room search, delivery/read receipts, encrypted attachments & voice notes (`28-bar` waveforms up to 100 MB), scheduled messages, disappearing messages, and encrypted 1:1 WebRTC voice/video consults.

---

## Architecture Overview

- **Backend Modular Monolith** (`backend/app/`):
  - `api/` — `auth`, `users`, `conversations`, `search`, `messages`, `reactions`, `attachments`, `agent`, `care_circles`, `care_pack`, `activities`, `symptoms`, `treatments`, `reports`, `sos`, `clinician`, `hospital_ops`, `admin` (**19 routers**)
  - `services/` & `services/medical/` — `AdminService`, `HospitalOpsService`, `CareCircleService`, `ClinicianService`, `PainPinService`, `TriageService`, `ActivityService`, `CarePackService`, `TreatmentService`, `AppointmentService`, `MedicationService`, `ReportService`, `DocumentExtractor`, `AnatomyLocalization`, `ComfortService`, `HelpService`, `AuditService`, plus messaging & WebRTC services
  - `services/agent/` & `agent_tools/` — `AgentManager`, `Orchestrator`, `MemoryManager`, `ContextManager`, `PermissionEngine`, `TaskManager`, `ModelRouter`, and `ToolRegistry` (`18` tools)
  - `database/mongodb.py` — **37** Beanie ODM collections on PyMongo `AsyncMongoClient` (`9` messaging, `6` OncoGuide AI, `22` oncology, clinician, hospital-ops & tumor-board models including immutable `PhiAuditLog`)
  - `websocket/` — Live event delivery (`sos.triggered`, `triage.alert`, `activity.updated`, `circle.status_updated`, `rx.updated`, `queue.updated`, `billing.updated`, `message.*`, `agent.reminder_due`, WebRTC signaling)
- **Frontend** (`frontend/`):
  - Zero-build HTML5/CSS3/Vanilla JS (`welcome.html`, `login.html`, `index.html`, `medical.js`, `clinician.js`, `admin.js`, `hospital_ops_ui.js`, `i18n.js`, `bodymap3d.js`, `craft.js`, `agent.js`, `chat.js`, `medical.css`, `responsive.css`, `welcome.css`)
- **Protected Storage** (`storage/`):
  - Lab reports, attachments, clinical photos, voice notes, and avatars saved outside static directories behind role, Care Circle, consent, and PHI audit verification.

---

## High-Level Architecture (HLA) & Low-Level Workflows (LLA)

### High-Level Architecture (HLA)

```mermaid
flowchart LR
    subgraph Clients["Clients (LAN / Mobile)"]
        D["Desktop UI\n(HUD, 3D Map, Rooms,\nVault, AI, Doctor Desk)"]
        M["Mobile / Tablet\n(Big Tap >= 48px,\nDictate, WebRTC)"]
    end

    subgraph Edge["Network Edge"]
        NGINX["Nginx HTTPS\n(:8443 / cloudflared)"]
        HTTP["LAN HTTP\n(:8000)"]
    end

    subgraph Backend["FastAPI Monolith (1 Worker)"]
        API["REST API\n(Auth, Chat, Oncology,\nReports, SOS, Agent)"]
        WS["WebSocketManager\n(/ws Live Alerts & Calls)"]
        SVC["Domain Services\n(Triage, Clinician, 3D Pins,\nActivity, Vault, Audit)"]
        AI["OncoGuide AI\n(18 Tools + ModelRouter)"]
        WORKERS["Async Loops\n(Reminders & Expiry)"]
    end

    subgraph Store["Local Persistence"]
        MONGO[("MongoDB 7\n37 Collections")]
        DISK[("./storage\nEncrypted Files")]
        LLM["LLM / Rules\n(Grok / Groq / Ollama)"]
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
    participant UI as Care Rooms
    participant API as Messages API
    participant MsgSvc as MessageService
    participant Triage as TriageService
    participant DB as MongoDB
    participant WS as WebSocket
    actor Team as Care Team

    Sender->>UI: Send msg (+ optional Proxy toggle)
    UI->>API: POST message + Bearer token
    API->>MsgSvc: Verify membership & consent
    MsgSvc->>DB: Save Message first
    MsgSvc->>WS: Broadcast "message.created"
    WS-->>Team: Live bubble (+ Proxy badge)

    alt Room linked to CareCircle
        MsgSvc->>Triage: inspect_chat_red_flags()
        Triage->>Triage: Check fever >= 38C, chest pain, breathing
        opt Red-flag matched
            Triage->>DB: Insert TriageAlert (red)
            Triage->>WS: Broadcast "triage.alert"
            WS-->>UI: Emergency SOS Banner
            WS-->>Team: SOS Banner + Chime + P2P Video
        end
    end
```

---

### Low-Level Workflow 2 (LLA): 3D Symptom Pinning, Cancer Auto-Focus & Dual AI Localization

```mermaid
flowchart LR
    A["Patient / Doctor Opens 3D Map"] --> B["Load local human_body.glb\n& Apply CANCER_ANATOMY_MAP"]
    B --> C["Auto-frame Organ & X-Ray Slider\n(Skin 0% <-> X-Ray <-> Deep)"]
    C --> D["Tap 3D Mesh Surface\nRaycaster -> Zone ID"]
    D --> E["Save Pin + Severity/Sensation\nCheck Red-Flag Zones"]
    E -->|"Patient"| F["Plain-English Comfort Tips\n(No-Diagnosis Guardrail)"]
    E -->|"Doctor"| G["Anatomical Site, CTCAE Grade\n& Red-Flag Triage Alert"]
```

---

### Low-Level Workflow 3 (LLA): Secure Lab Upload, Biomarker Parsing & PHI Audit

```mermaid
sequenceDiagram
    actor Patient as Patient / Caregiver
    participant Vault as Vault & ER
    participant API as Reports API
    participant Circle as CareCircle
    participant Audit as AuditLog
    participant Parser as ReportService
    participant Disk as ./storage
    participant DB as MongoDB

    Patient->>Vault: Upload PDF/Image + Photo Notes
    Vault->>API: FormData upload
    API->>Circle: Check role & consent
    Circle->>Audit: Log PhiAuditLog entry
    Parser->>Disk: Store UUID file outside webroot
    Parser->>Parser: Extract text + BIOMARKER_RULES
    Parser->>DB: Save MedicalReport + summary
    Parser-->>Vault: Update 10-Sec Snapshot & Questions
```

---

### Low-Level Workflow 4 (LLA): OncoGuide AI Request & Human-Approval Gate

```mermaid
sequenceDiagram
    actor User
    participant UI as OncoGuide AI
    participant API as Agent API
    participant Orch as Orchestrator
    participant Tools as 18 Tools
    participant Perm as Permissions
    participant DB as MongoDB

    User->>UI: Ask clinical or chat question
    UI->>API: Prompt + session context
    API->>Orch: Load user-scoped agent_memories
    Orch->>Tools: Route via LLM or safe fallback

    alt Read-Only Clinical / Search Tool
        Tools->>DB: Query authorized CareCircle/chat
        Tools-->>Orch: Return structured fenced summary
    else External Write (send_message)
        Tools->>Perm: Require explicit approval
        Perm-->>UI: Show Approve & Send card
        User->>API: POST approve execution
        API->>Tools: Send verified message & audit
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

**Access URLs (Shared + Dedicated Role-Locked Ports):**
- **Dedicated Role Portals (Run all 5 simultaneously in normal Chrome tabs — isolated `lan_session_<role>` cookies, strict `403` role lock + shared live WebSockets & MongoDB):**
  - `http://localhost:8001` — **Patient Portal** (`patient`)
  - `http://localhost:8002` — **Caregiver Portal** (`caregiver`)
  - `http://localhost:8003` — **Family Support Portal** (`family`)
  - `http://localhost:8004` — **Clinician Portal** (`clinician`)
  - `http://localhost:8005` — **Hospital Admin Portal** (`hospital_admin`)
- **Shared All-Roles Portal:** `http://localhost:8000` (HTTP) or `https://<HOST_LAN_IP>:8443` *(for local Windows Docker tabs use `http://localhost:8000–8005`; run `scripts/run_windows.ps1` natively after `docker compose down` if exposing LAN Wi-Fi IP to mobile devices, or use `https://localhost:8443` for WebRTC/Dictation)*
- **Optional Public HTTPS Tunnel:** `cloudflared tunnel --url http://localhost:8000`

*(Find your LAN IP & all role URLs via `ipconfig` or `.\.venv\Scripts\python.exe scripts\get_lan_ip.py` on Windows, `hostname -I` on Linux/macOS.)*

---

## Automated Tests & CI/CD Pipeline

Run all **55** automated tests across **17** test files covering authentication, role-dedicated ports, automated document extraction & batch sync, e-Rx/queue/lab pipelines, billing/pre-auth/discharge/timeline, expanded BP/output vitals, HL7 FHIR mCODE / NHS release-hold / distress / tumor-board / digital twin, messaging, attachments/waveforms, WebSockets, OncoGuide AI, Hospital Admin intake, Unified 3D Atlas localization, clinician workspace, and 3D pain pins:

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

> Explore deeper technical & step-by-step walkthroughs in **[COMPLETE_APPLICATION_GUIDE.md](COMPLETE_APPLICATION_GUIDE.md)**, **[END_TO_END_DEMO_USE_CASES.md](END_TO_END_DEMO_USE_CASES.md)**, and **[docs/APPLICATION_GUIDE.md](docs/APPLICATION_GUIDE.md)**.
