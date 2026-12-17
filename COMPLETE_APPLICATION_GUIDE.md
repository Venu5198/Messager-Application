# OncoCircle AI — Complete System Documentation & Demonstration Guide

> **OncoCircle AI** is a **100% local-first, privacy-preserving Oncology Care Circle, Clinical Workstation, and Real-Time Messaging Platform**. One host machine runs the server over local Wi-Fi/LAN or Docker Compose, while Hospital Administrators, Oncologists/Clinicians, Patients, Primary Caregivers, and Family Members connect from desktop or mobile browsers with zero mandatory cloud dependencies.

---

## Table of Contents

1. [Executive Overview (30-Second Pitch)](#1-executive-overview-30-second-pitch)
2. [Verified Technology Stack](#2-verified-technology-stack)
3. [System Architecture & Data Model (37 Collections · 166 OpenAPI Operations)](#3-system-architecture--data-model-37-collections--166-openapi-operations)
4. [High-Level & Low-Level Workflows (HLA / LLA)](#4-high-level--low-level-workflows-hla--lla)
5. [Five Role-Based Portals & Access Isolation](#5-five-role-based-portals--access-isolation)
6. [Unified Multi-Organ 3D Atlas & Report-to-Organ Highlighting](#6-unified-multi-organ-3d-atlas--report-to-organ-highlighting)
7. [Complete UI & Feature Reference (How Every Screen Works)](#7-complete-ui--feature-reference-how-every-screen-works)
8. [OncoGuide AI Assistant & 18 Controlled Tools](#8-oncoguide-ai-assistant--18-controlled-tools)
9. [Accessible Craft & 11 Clinical Micro-Interactions](#9-accessible-craft--11-clinical-micro-interactions)
10. [Installation, LAN Access & HTTPS Setup](#10-installation-lan-access--https-setup)
11. [Live End-to-End Demonstration Script (Step-by-Step)](#11-live-end-to-end-demonstration-script-step-by-step)
12. [Security Guardrails, Troubleshooting & Backup](#12-security-guardrails-troubleshooting--backup)

---

## 1. Executive Overview (30-Second Pitch)

- **The Problem:** Oncology care spans hospital intake coordinators, oncologists, nurses, caregivers, patients, and extended family. Standard group chats bury critical alerts (like neutropenic fever or missed antiemetics) under casual messages, chemotherapy neuropathy makes typing painful, patients cannot easily describe anatomical pain sites, and raw CBC/imaging PDFs overwhelm patients right before short clinic visits.
- **The Solution:** **OncoCircle AI** unifies five role-scoped portals over one modular FastAPI + MongoDB + WebSockets server:
  1. **Hospital Intake Desk (`hospital_admin`):** Onboards patients, issues 8-character one-time activation claim codes, assigns doctors/caregivers/family, and batch-uploads CT/MRI/Pathology/CBC reports that auto-sync plain-English summaries and **3D cancerous organ localization** directly to patient and clinician screens.
  2. **Clinician Command Desk (`clinician`):** Real-time **Urgency Roster (`RED / AMBER / Labs`)**, **Pre-Chemo Clearance Board**, CTCAE v5 toxicity trends, **3D Doctor View** with cycle scrubbing, private **SOAP Notes** (with AI drafting), **Clinical Orders**, and deterministic **BSA / CrCl calculators**.
  3. **Patient & Caregiver Hub (`patient` / `caregiver`):** Daily hydration & activity rings, Days 7–14 **Nadir (Low-Immunity) Watch**, adaptive **1-Min Cancer Check-In** (`Full Form` or `Guided Steps`), **3D Symptom Pinning**, **Vault & ER** (ER Card, 28-Day Visit Brief, multi-report comparison), and **Care Rooms** (Clinical vs. Family isolation + Peer Buddy + WebRTC video calls).
  4. **Family Support Portal (`family`):** Isolated to **Family Support** and **Family Room** only — practical errand claiming (**Help Request Board**) and encouragement with zero exposure to private medical labs or clinical threads.
  5. **OncoGuide AI (`agent`):** Personal AI assistant (plus `"Clinical AI"` mode for doctors) with long-term isolated memory, scheduled reminders, **18 controlled tools**, and strict human-approval gates before external actions.

---

## 2. Verified Technology Stack

Every entry below is verified directly against [requirements.txt](requirements.txt), [docker-compose.yml](docker-compose.yml), [backend/app/](backend/app/), and [frontend/](frontend/):

| Layer | Technology | Exact Role in OncoCircle AI |
| :--- | :--- | :--- |
| **API Framework** | **Python 3.12+ / FastAPI** | `fastapi>=0.115.0`, `pydantic>=2.9.0`, `pydantic-settings>=2.6.0` — Modular monolith across **19 API routers** (**140 paths / 166 OpenAPI operations** + `/ws`) |
| **ASGI Server** | **Uvicorn (standard)** | `uvicorn[standard]>=0.32.0` — Multi-port async HTTP + WebSocket runtime (`backend.app.portal_runner`: shared `:8000` + role-locked `:8001–:8005` in one shared event loop) |
| **Database & ODM** | **MongoDB 7 + Beanie + PyMongo Async** | `mongo:7`, `beanie>=2.0.0`, `pymongo>=4.10.0` (`AsyncMongoClient`, zero SQLite/Motor) across **37 collections** |
| **Auth & Sessions** | **Argon2id + Revocable Tokens** | `argon2-cffi>=23.1.0` password hashes + hashed tokens in `user_sessions` (`ACCESS_TOKEN_EXPIRE_MINUTES=1440`) |
| **Real-Time & Calls** | **FastAPI WebSockets + WebRTC** | `websockets>=13.1` on `/ws` for instant messages, presence, typing, receipts, SOS banners, 3D updates, and P2P audio/video signaling |
| **3D Anatomy Engine** | **Three.js + Local GLB Models** | Bundled [three-bundle.min.js](frontend/js/vendor/three-bundle.min.js) loading local [human_body.glb](frontend/static/models/human_body.glb) (`54` meshes) + [anatomy_atlas.glb](frontend/static/models/anatomy_atlas.glb) (`38` organ sub-meshes, `171,773` triangles) |
| **Document Parsing** | **pypdf + aiofiles + stdlib** | `pypdf>=5.0.0`, `aiofiles>=24.1.0`, deterministic biomarker & anatomy localization rules, optional `PIL`/`pytesseract` image OCR, WAV waveform bar extraction |
| **Frontend Stack** | **HTML5 + CSS3 + Vanilla JS** | Zero-build responsive multi-page UI (`/welcome`, `/login`, `/`), unified clinical light theme, **A+ Easy-Read**, **Big Tap** neuropathy mode, Web Speech dictation & read-aloud |
| **AI Provider Router** | **ModelRouter** | Supports offline **deterministic** rules, local **Ollama** (`http://127.0.0.1:11434`), or **xAI Grok** (`https://api.x.ai/v1`) via `httpx>=0.27.2` |
| **LAN HTTPS Proxy** | **Nginx Alpine (`https-proxy`)** | TLS 1.2/1.3 reverse proxy on `:8443` + role-locked HTTP virtual hosts on `:8001–:8005` forwarding REST & WS/WSS to `backend:8000` |
| **CI/CD & Testing** | **Pytest + GitHub Actions** | `pytest>=8.3.0`, `pytest-asyncio>=0.24.0`, `node --check`, `python -m compileall`, Docker smoke checks (**52 automated tests** across **16 test files**) |

---

## 3. System Architecture & Data Model (37 Collections · 166 OpenAPI Operations)

### Repository Layout

```text
Messager Application/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI factory, lifespan, 4 background loops, /ws, static SPA
│   │   ├── config.py              # Pydantic Settings loaded from .env
│   │   ├── api/                   # 16 modules exposing 18 FastAPI routers (119 OpenAPI routes)
│   │   ├── agent_tools/           # ToolRegistry (18 tools): tools.py + medical_tools.py
│   │   ├── services/              # Core chat/auth/search + services/medical/* + services/agent/*
│   │   ├── models/                # 32 Beanie ODM models (root, models/agent/*, models/medical/*)
│   │   ├── repositories/          # Database query helpers
│   │   ├── schemas/               # Pydantic v2 request/response schemas
│   │   ├── websocket/             # In-memory WebSocketManager, WSEventType constants, handlers
│   │   └── database/mongodb.py    # AsyncMongoClient + init_beanie(DOCUMENT_MODELS)
│   └── tests/                     # 12 test suites (43 pytest tests)
├── frontend/
│   ├── welcome.html               # Interactive Solvane welcome showcase
│   ├── login.html                 # 3-tab Auth (Sign In | Create Account | Hospital Claim)
│   ├── index.html                 # Role-adaptive workspace shell
│   ├── css/                       # fonts.css, themes.css, style.css, medical.css, responsive.css, welcome.css
│   ├── js/                        # app.js, medical.js, admin.js, clinician.js, bodymap3d.js, craft.js, agent.js, chat.js, ...
│   └── static/models/             # human_body.glb & anatomy_atlas.glb (100% offline/local-first)
├── nginx/                         # HTTPS (:8443) TLS proxy & self-signed SAN cert script
├── scripts/                       # run_windows.ps1, run_linux.sh, get_lan_ip.py
├── storage/                       # Private authenticated file store (attachments/, voice/, avatars/, reports/)
├── docker-compose.yml             # mongodb + backend + https-proxy
└── .env.example                   # Environment template
```

### Four Continuous Background Loops (`backend/app/main.py`)

1. **Disappearing Message Cleanup (`_expiration_cleanup_loop`):** Removes expired ephemeral messages and purges attachment files on interval (`expiration_cleanup_interval_seconds`, default `5s`).
2. **Scheduled Messages (`_scheduled_messages_loop`, every `5s`):** Delivers queued scheduled messages automatically at their due timestamp.
3. **Medication & Surveillance Worker (`_medication_worker_loop`, every `15s`):** Dispatches medication dose reminders, escalates missed critical doses, and marks overdue survivorship surveillance milestones.
4. **AI Reminder Worker (`_reminder_worker_loop`, default `15s`):** Pushes `agent.reminder_due` notifications over WebSocket when `OncoGuide AI` reminders become due.

### All 37 MongoDB Collections (`DOCUMENT_MODELS`)

- **Core Messaging, Auth & Media (`9`):** `User`, `UserSession`, `Conversation`, `Message`, `MessageState`, `MessageReaction`, `MessageReceipt`, `Attachment`, `ScheduledMessage`.
- **Oncology Care, 3D Atlas, Clinician, Hospital Ops & Audit (`22`):** `CareCircle`, `PhiAuditLog`, `SymptomLog`, `TriageAlert`, `TreatmentCycle`, `Medication`, `MedicationLog`, `MedicalReport`, `HelpRequest`, `ActivityLog`, `CareAppointment`, `ClinicalNote`, `ClinicalOrder`, `ClinicalPhoto`, `ChemoDoseLog`, `SurveillanceItem`, `PainPin`, `EPrescription`, `RefillRequest`, `HospitalBill`, `DischargeSummary`, `TumorBoardConsensus`.
- **Personal OncoGuide AI (`6`):** `UserAgent`, `AgentMemory`, `AgentSession`, `AgentTask`, `AgentExecution`, `AgentPermission`.

### Futuristic Global Oncology Capabilities

1. **Patient Digital Twin Readiness (`GET /api/care-circles/{circle_id}/digital-twin`):** Real-time `0–100` treatment readiness score combining hydration, medication adherence, ANC trends, pain trajectory, and distress thermometer with `🔊 Read Brief`.
2. **HL7 FHIR R4 `mCODE` Export (`GET /api/care-circles/{circle_id}/fhir-export`):** Standards-compliant FHIR R4 `Bundle` (`Patient`, `Condition`, biomarker/vitals `Observation`, `MedicationRequest`) with interactive modal preview & `.json` export.
3. **UK NHS Clinician Release-Hold (`hold_for_clinician_review` + `POST /api/reports/{report_id}/release`):** Redacts sensitive pathology/scan biomarkers, Visit Summary lab flags, FHIR observations, and file downloads (`403`) until the oncologist releases them with a walkthrough note.
4. **Psycho-Oncology Distress Thermometer (`0–10` + chips):** Embedded into **1-Min Cancer Check-In** with deterministic `AMBER` alerting whenever `distress_score >= 7`.
5. **TMC-Navya Virtual Tumor Board Consensus (`POST/GET /api/care-circles/{circle_id}/tumor-board`):** Captures multi-specialty MedOnc/SurgOnc/RadOnc decisions + patient goals and injects `tumor_board` events directly into **Chronological Cancer Care Timeline**.

---

## 4. High-Level & Low-Level Workflows (HLA / LLA)

### High-Level Architecture (HLA)

```mermaid
flowchart LR
    subgraph Clients["Role Clients (LAN / HTTPS)"]
        HA["Hospital Admin\n(Intake Desk)"]
        DR["Clinician\n(Command Desk + SOAP)"]
        PT["Patient / Caregiver\n(Today + 3D Map + Vault)"]
        FM["Family Member\n(Help Board + Family Room)"]
    end

    subgraph Edge["Network Edge"]
        NGINX["Nginx TLS Proxy\n(:8443 WSS / HTTPS)"]
        HTTP["Direct LAN HTTP\n(:8000 WS / HTTP)"]
    end

    subgraph Core["FastAPI Modular Monolith (1 Worker)"]
        API["18 REST Routers\n(119 OpenAPI Routes)"]
        WS["WebSocketManager\n(/ws Live Sync & WebRTC)"]
        SVC["Domain Services\n(Triage, Localization,\nClinician, Vault, Audit)"]
        AI["OncoGuide AI\n(18 Tools + Approval Gate)"]
    end

    subgraph Persist["Local Storage"]
        DB[("MongoDB 7\n32 Collections")]
        DISK[("./storage\nPrivate Reports & Media")]
    end

    HA & DR & PT & FM --> NGINX
    HA & DR & PT & FM --> HTTP
    NGINX & HTTP --> API
    NGINX & HTTP --> WS
    API --> SVC --> DB
    API --> AI --> SVC
    SVC --> DISK
    SVC --> WS
```

### Low-Level Flow 1 (LLA): Hospital Admin Onboarding → Report Upload → 3D Organ Sync

```mermaid
sequenceDiagram
    actor Admin as Hospital Admin
    participant Desk as Admin Desk
    participant AdminSvc as AdminService
    participant ReportSvc as ReportService
    participant Loc as anatomy_localization
    participant DB as MongoDB
    participant WS as WebSocket
    actor Targets as Patient & Clinician

    Admin->>Desk: Create patient + diagnosis
    Desk->>AdminSvc: POST /api/admin/patients
    AdminSvc->>DB: Save User (claim hash), CareCircle, Clinical & Family Rooms
    AdminSvc-->>Desk: Return 8-char Claim Code
    Admin->>Desk: Upload CT / PET / Pathology / CBC report
    Desk->>ReportSvc: POST /api/admin/patients/{circle_id}/reports
    ReportSvc->>ReportSvc: Extract text (pypdf/OCR) + parse 12 biomarkers
    ReportSvc->>Loc: extract_cancer_localization(text, title, diagnosis)
    Loc-->>DB: Persist target_organ, cancer_subsite, lesion_summary on CareCircle
    ReportSvc->>DB: Save MedicalReport + PhiAuditLog
    ReportSvc->>WS: Broadcast report.analyzed & clinical.updated
    WS-->>Targets: Refresh Vault & auto-isolate affected 3D organ lobe
```

### Low-Level Flow 2 (LLA): Deterministic Safety Triage, Check-In & SOS

```mermaid
sequenceDiagram
    actor User as Patient / Caregiver
    participant UI as Check-In or Clinical Room
    participant Svc as TriageService
    participant DB as MongoDB
    participant WS as WebSocket
    actor Team as Clinician & Caregiver

    User->>UI: Enter Temp >= 38.0 C, SpO2 < 92%, red-flag chip, or chat phrase
    UI->>Svc: Evaluate CTCAE v5 + CRITICAL_RED_FLAGS (deterministic, zero LLM)
    Svc->>DB: Store SymptomLog & TriageAlert (red or amber)
    opt RED Triage Level
        Svc->>WS: Broadcast triage.alert + sos.triggered
        WS-->>UI: Pin red SOS Alert Banner at top
        WS-->>Team: Sound chime + Urgency Roster RED + Video Consult CTA
    end
```

### Low-Level Flow 3 (LLA): OncoGuide AI 18-Tool & Human-Approval Gate

```mermaid
sequenceDiagram
    actor User
    participant Drawer as OncoGuide AI Drawer
    participant Orch as Orchestrator
    participant Reg as ToolRegistry (18 Tools)
    participant Perm as PermissionEngine
    participant DB as MongoDB

    User->>Drawer: Prompt + optional conversation context
    Drawer->>Orch: POST /api/agent/chat
    Orch->>Reg: Route via Grok / Ollama / deterministic fallback
    Reg->>Perm: Evaluate user-specific AgentPermission
    alt Read-Only Clinical or Search Tool
        Reg->>DB: Query authorized CareCircle or messages
        Reg-->>Drawer: Return structured explanation + safety note
    else Write Tool (send_message / log_hydration / update_status)
        Perm-->>Drawer: Pause with "pending_approval" card
        User->>Drawer: Click Approve -> POST /api/agent/executions/{id}/approve
        Drawer->>Reg: Execute audited tool action & persist result
    end
```

---

## 5. Five Role-Based Portals & Access Isolation

OncoCircle AI strictly isolates UI controls, session cookies (`lan_session_<role>`), and backend/WebSocket access across **5 dedicated role ports (`8001–8005`)** while keeping shared `:8000` (HTTP) and `:8443` (HTTPS). Unnecessary global messenger chrome is pruned per role so each user sees only what belongs to their job.

| Role | Dedicated Port | Navigation Tabs | Allowed Actions & Exclusive Scope | Strictly Hidden / Blocked |
| :--- | :--- | :--- | :--- | :--- |
| **`hospital_admin`** | **`:8005`** | `Hospital Intake Desk` (`Intake & Documents`, `OPD Queue & Labs`, `Billing & Cashless Pre-Auth`, `Refills & Discharge`) | Onboard patients, reissue 8-char claim codes, link clinicians/caregivers/family, batch-upload reports, manage OPD/Chemo queue tokens & lab tracking, post Smart Card deposits & TPA Pre-Auth approvals, fulfill refills, publish discharge summaries, view Hospital PHI Audit Trail. | Patient check-ins, SOS button, Big Tap, Search, Care Rooms chat, OncoGuide AI, reading Drop-Box private reports if enabled. |
| **`clinician`** | **`:8004`** | `Clinician Desk`, `Care Rooms`, `Vault & ER`, `OncoGuide AI` (`Clinical AI`) | Urgency Roster (`RED / AMBER / Labs`), Pre-Chemo Clearance (`Sign Off` / Hold-to-Defer), Vitals Sparklines (`Weight/BP/HR/SpO2/Urine` auto-filling BSA), 3D Doctor View + cycle scrub, private SOAP notes (+ AI Draft), Clinical Orders, Write e-Rx (`1-0-1` + allergy check) & Discharge Summary, BSA/CrCl calculators, Quick Report Review, Clinical Room chat & `🔍 Search`. | `Today & Activity`, `Big Tap`, `A+`, `SOS`, patient hydration quick-log bar, Family Help Board, Care Status Note / wallpaper picker. |
| **`patient`** | **`:8001`** | `Today & Activity`, `Care Rooms`, `Vault & ER` (`Reports & Brief`, `e-Rx & Refills`, `Timeline & Discharge`, `Billing & Insurance`), `OncoGuide AI` | Full personal HUD, 1-Min Check-In (`Weight/BP/SpO2/Urine` + `Guided Steps`), live OPD/Chair Token banner, `+ Book Lab / Home Collection`, appointment reschedule, 3D Symptom Pinning, **Peer Buddy**, ER Card, 28-Day Brief, downloadable e-Rx + `Request Refill`, Cancer Timeline & Discharge PDF, Insurance Pre-Auth & Smart Card view, PHI Consent switches, **`EN/हिन्दी/తెలుగు/தமிழ்`**, **`A+`**, **`Big Tap`**, **`SOS`**. | Hospital Intake Desk, Clinician Roster, Private Clinician SOAP Notes. |
| **`caregiver`** | **`:8002`** | `Today & Activity`, `Care Rooms`, `Vault & ER`, `OncoGuide AI` | Caregiver Proxy Posting (`Post on behalf of patient`), Status Broadcast Banner updates, live SOS banners, appointment & medication tracking, consent-gated clinical tabs (`reports`, `symptoms`, `meds`), **`A+`**, **`Big Tap`**, **`SOS`**. | Unconsented patient data, Clinician Private SOAP Notes, Hospital Intake Desk. |
| **`family`** | **`:8003`** | `Family Support`, `Family Room` | View patient's public Status Banner, coordinate rides/meals/groceries on **Family Help Request Board** (`Post Support Item` / `Claim Task`), warm messaging & `❤️` reactions in **Family & Friends Room**, **`A+`**, **`🔍 Search`**. | `Clinical Room`, `Vault & ER`, `OncoGuide AI`, `SOS`, `Big Tap`, symptoms, 3D pins, lab reports. |

---

## 6. Unified Multi-Organ 3D Atlas & Report-to-Organ Highlighting

Both the Patient HUD (`Today & Activity`) and Clinician Command Desk mount [bodymap3d.js](frontend/js/bodymap3d.js) backed by two local, zero-CDN `.glb` assets:

- **Outer Sculpted Human Mesh ([human_body.glb](frontend/static/models/human_body.glb)):** Full standing human figure (`54` meshes, subsurface alabaster skin material, surface-normal `THREE.Raycaster` pinning across front, back, chest port, hands, and feet).
- **Segmented Multi-Organ Atlas ([anatomy_atlas.glb](frontend/static/models/anatomy_atlas.glb)):** `38` anatomical sub-meshes (`171,773` triangles) across **8 oncology organ groups**:
  1. **`lungs`:** `right_upper_lobe`, `right_middle_lobe`, `right_lower_lobe`, `left_upper_lobe`, `left_lower_lobe`, `trachea_bronchi`
  2. **`breast`:** `left_breast_uoq`, `left_breast_inner`, `right_breast_uoq`, `right_breast_inner`, `axillary_lymph_nodes`, `chest_port`
  3. **`liver`:** `right_hepatic_lobe`, `left_hepatic_lobe`, `gallbladder_biliary`
  4. **`gi_upper`:** `stomach_fundus_body`, `stomach_antrum`, `pancreas_head`, `pancreas_body_tail`
  5. **`colon`:** `ascending_colon`, `transverse_colon`, `descending_colon`, `sigmoid_colon`, `rectum`
  6. **`pelvic_gu`:** `kidney_left`, `kidney_right`, `bladder`, `prostate`, `uterus_ovaries`
  7. **`neuro_hn`:** `brain_frontal`, `brain_temporal`, `brain_parietal`, `brain_occipital`, `cerebellum`, `thyroid`, `cervical_lymph_nodes`
  8. **`hematologic`:** `spleen`, `lymphatic_chain`

### How Automatic Organ Isolation & Dual Pinning Work

1. **Report-to-Organ Localization:** Whenever a Hospital Admin creates/updates a patient diagnosis or uploads a scan/pathology report, `extract_cancer_localization()` inspects the document and persists `target_organ`, `cancer_subsite`, `lesion_summary`, and `source_report_title` onto the patient's `CareCircle`.
2. **4 Viewing Modes:** Slider + quick buttons switch between **`Skin` (`0%`)**, **`X-Ray` (`55%`)**, **`Deep` (`100%`)**, and **`Organ Only`** (hides outer body & unrelated organs, auto-frames `OrbitControls` around the affected organ, pulses the exact cancerous sub-mesh in crimson `#e11d48`, and shows a clinical callout banner). Unmapped diagnoses safely stay in X-Ray mode with a clear disabled hint.
3. **One-Click Jump from Vault:** Report cards carrying localization data display **`🔬 View Highlighted Organ in 3D`** on both Patient Vault and Clinician Labs cards.
4. **Dual-Output 3D Symptom Pins (`pain_pins`):** Tapping any anatomical region records `(x, y, z)`, severity `1–10`, sensation (`Sharp`, `Dull Ache`, `Burning`, `Tingling / Numb`, `Swelling / Warm`), and onset — generating a calm patient comfort summary + a clinician localization/CTCAE correlation note. High-risk zones (e.g., `chest_central`, port site with `swelling_hot`, calf swelling DVT screen) trigger immediate deterministic RED/AMBER alerts.

---

## 7. Complete UI & Feature Reference (How Every Screen Works)

### A. Welcome & Auth (`/welcome`, `/login`)

- **`/welcome`:** Interactive Solvane-style introduction with clickable module drawers (`Triage Safety`, `Care Rooms`, `ER & Vault`), Light/Dark hero toggle, and direct Sign-In / Registration entry.
- **`/login`:** Single-row 3-tab card:
  1. **Sign In:** Standard username + password login.
  2. **Create Account:** Choose among all **5 roles** (`Patient`, `Caregiver`, `Family`, `Clinician`, `Hospital Admin`). Selecting `Patient` expands optional **Patient Care & ER Setup**; selecting `Caregiver`, `Family`, or `Clinician` shows **Specialty / Relationship**.
  3. **Hospital Claim:** Hospital-onboarded patients enter their assigned username + 8-character **Hospital Claim Code** to activate their account and set a private password.

### B. Hospital Intake Desk (`hospital_admin`)

- **Top KPI Strip:** `Onboarded Patients`, `Pending Patient Claim`, `Active Claimed Charts`, `Hospital Reports Synced` (`X pending MD`).
- **Sticky Left Registry:** Searchable, filterable (`All`, `Pending`, `Claimed`) patient directory with Recent selection chips and **`+ New Patient`** onboarding modal.
- **Right Intake & Document Sync Workspace:** Edit diagnosis/stage/regimen/starter meds (`Save & Sync Chart`), reissue claim code, assign/unlink doctors, caregivers, and family (`Clinical vs Family Room Auto-Isolated`), batch-upload CT/PET/MRI/Pathology/CBC/CMP documents with instant `3D Target` localization badges, and inspect the immutable `Hospital PHI Intake & Upload Audit Trail`.

### C. Clinician Command Desk (`clinician`)

- **Sticky Left Urgency Roster:** Auto-sorted patient triage queue (`RED`, `AMBER`, `Labs`) with search, filter pills, Nadir badges, nurse handoff badges, and CTCAE G2+ tags (collapses into a slide-over drawer `< 1200px`).
- **Top Patient Header & Clinical Workspace Grid:**
  - **Pre-Chemo Clearance Board:** Displays ANC, Platelets, 48h fever watch, unreviewed labs, **`✓ Sign Off Clearance`**, and Hold-to-Confirm **`Hold / Defer Cycle`**.
  - **Active Alerts & Nurse-to-Doctor Handoff:** Acknowledge, Resolve, or escalate to Oncologist (`Handoff`).
  - **Vitals Sparklines & CTCAE v5 Toxicity:** Inline SVG sparklines for Temp, Pain, and Hydration + latest CTCAE v5 domain grades + quick cycle dose logging.
  - **3D Pain & Symptom Body Map (Doctor View):** Multi-organ isolation + clinical differentials + **Cycle Scrub** filter (`All`, `Cycle 1`, `Cycle 2`...).
  - **Private SOAP Notes:** Strictly hidden from patients (`Clinician-Only · Hidden from Patient`) with **`Fill Vitals`**, **`✨ AI Draft`** (`POST /api/clinician/patients/{id}/soap-draft`), and Hold-to-Confirm delete.
  - **Labs, Organ Deltas & Cumulative Dose Ceilings:** Detects multi-visit lab deltas (`Creatinine`, `ANC`, `Platelets`), tracks Anthracycline/Oxaliplatin/Bleomycin cumulative lifetime dose ceilings, offers **`✓ Quick Review`**, and links **`🔬 View Highlighted Organ in 3D`**.
  - **Quick Clinical Orders:** One-tap presets (`⚡ -20% Dose Reduction + Renal/CXR`, `🩺 Protocol: Cough & Port Check`) or custom Lab/Imaging/Med/Hold/Consult orders with optional Clinical Room broadcast.
  - **Deterministic BSA & CrCl Calculators + Longitudinal Photos & Survivorship Surveillance:** Non-LLM Mosteller BSA & Cockcroft-Gault CrCl math + authorized wound/skin comparison photos + overdue follow-up scan trackers.

### D. Patient & Caregiver Workspace (`patient`, `caregiver`)

- **Today & Activity:**
  - **Setup Checklist (`Get Set Up`):** 4-step connected stepper syncing completion/hide state to MongoDB.
  - **Daily Activity & Hydration:** Hydration progress ring (`+250 ml` / `+500 ml` undoable quick-logs with particle burst + `+ Activity` modal).
  - **Cycle & Immunity Watch:** Active regimen progress ring + automatic **Days 7–14 Low-Immunity (Nadir) Watch** alerts.
  - **Triage & SOS Queue:** Real-time open RED/AMBER alerts with **`Acknowledge`**, **`Resolve`**, and **`Ask AI ▾`**.
  - **1-Min Cancer Check-In:** Toggle between **`Full Form`** and 4-step **`Guided Steps`**; cancer-type-specific question packs (`lung`, `gi_oral`, `hematologic`, `solid_tumor`, `general`); live temperature threshold badge (`>= 38.0°C`).
  - **Today's Meds & Comfort Tips + Upcoming Appointments:** Dose schedule tracking (`Mark Taken` / `Skip`), symptom-matched non-medical comfort tips with **`🔊 Listen`**, and appointment management (`Mark Done`, Hold-to-Confirm `Delete`).
  - **Interactive 3D Body Map:** Organ-focused X-Ray / isolation + surface pinning + plain-English comfort output.
- **Care Rooms:**
  - Separated sections (**Clinical Room**, **Family & Friends Room**, **Peer Buddy Support**, Direct Chats), filter input, and **`Peer Buddy`** matcher (patient only).
  - **Status Broadcast Banner**, **Help Board** modal, **`Ask AI ▾`**, Room Search **`🔍`**, Pinned **`📌`**, Info **`ℹ`** (disappearing timer + member management), and 1:1 **`📞` / `📹` WebRTC Calls**.
  - **Quick Care Bar:** **`+250ml Water`**, **`+ Took Med`**, **`+ Pain 1-10`**, **`Dictate`**, and **`Post on behalf of patient`** (caregiver proxy toggle).
  - **All 18 Core Messaging Capabilities:** Send/receive, offline WebSocket catch-up, edit, delete-for-me/everyone (Hold-to-Confirm), reply (+ swipe-to-reply), forward, copy, emoji reactions (with floating `❤️` nectar animation), star, pin, global/room search, `✓`/`✓✓` delivery/read receipts, message info receipts, 100 MB attachments, 28-bar voice waveform player (`1x / 1.25x / 1.5x`), disappearing messages, and encrypted WebRTC calls.
- **Vault & ER:**
  - **Digital ER Emergency Card:** Instant hospital intake view (`Edit ER Info`, `Copy ER Info`, `Ask AI ▾`, `Nadir` alert pill).
  - **28-Day Doctor Visit Summary:** Aggregates 28 days of symptoms, pain/fatigue averages, med adherence, hydration, orders, 3D pins, and labs — **`🔊 Listen`**, **`Ask AI ▾`**, **`Export .md`**, and **`Copy Visit Brief`**.
  - **Health Reports & Lab Translator Vault:** **10-Second Clinical Snapshot**, filter pills (`All`, `Flagged`, `Pending Review`, `CBC`, `CMP`, `Pathology`, `Imaging`, `Discharge`, `Rx`), expandable **`🔍 Search`**, deterministic biomarker extraction (`12` markers), plain-English explanation + doctor questions, **`Preview`**, **`Download`**, Hold-to-Confirm **`Delete`**, **`🔬 View Highlighted Organ in 3D`**, and **Multi-Report Comparison Stacking**.

### E. Family Support View (`family`)

- **Top Support Context Bar:** Displays patient's pinned status broadcast and a 1-click **`Open Family & Friends Chat`** CTA on the same row.
- **7+5 Bento Cards:** **Family Help Request Board** (`Post Support Item` / `Claim Task` for rides, meals, groceries, errands) alongside **How Family Support Works** explaining room privacy isolation.

---

## 8. OncoGuide AI Assistant & 18 Controlled Tools

Open **`OncoGuide AI`** from the top navbar, click **`✨ Compare in OncoGuide AI`** from a stacked Vault selection, highlight text inside reports/messages to use the **Selection Toolbar**, or click **`Ask AI ▾`** on supported clinical cards.

- **Role-Aware Mode:** Clinicians see **`Clinical AI`** quick chips (`Triage & 3D Pins`, `Labs & Imaging`, `Clinical Unread`, `Summarize Room`); Patients/Caregivers see **`OncoGuide`** chips (`Missed Med?`, `Health Check`, `Meds & Cycle`, `Visit Brief`, `Set Reminder`).
- **4 Tabs Inside Drawer:** `Chat`, `Memory` (view/delete isolated `agent_memories`), `Tasks` (reminders/todos), `Settings` (personality, language, tool permissions).

### All 18 Registered Tools (`backend/app/agent_tools/registry.py`)

| Category | Tool Name | Purpose & Approval Policy |
| :--- | :--- | :--- |
| **Oncology Clinical (7)** | `get_symptom_trends` | Fetches recent check-ins, vitals, and open triage alerts |
| **Oncology Clinical** | `get_medication_schedule` | Checks active cycle & today's taken/pending medications |
| **Oncology Clinical** | `explain_medical_reports` | Summarizes parsed biomarkers & suggested doctor questions |
| **Oncology Clinical** | `prepare_doctor_visit_brief` | Compiles cycles, symptoms, med adherence & labs into a pre-visit brief |
| **Oncology Clinical** | `get_comfort_tips` | Returns verified non-medical comfort tips (`radiation_throat`, `nausea`, `neuropathy`, `fatigue`, etc.) |
| **Oncology Clinical (Gated)** | `log_hydration` | Logs water (`water_ml`) into `Today & Activity` — **always requires approval** |
| **Oncology Clinical (Gated)** | `update_status` | Updates Care Circle Status Broadcast Banner — **always requires approval** |
| **Messaging & Directory (6)** | `search_messages` | Searches authorized rooms by keyword, contact, or sender |
| **Messaging & Directory** | `summarize_conversation` | Fetches recent messages in a room to summarize concisely |
| **Messaging & Directory** | `get_unread_summary` | Lists conversations with unread counts and previews |
| **Messaging & Directory** | `find_contact` | Searches registered directory users |
| **Messaging & Directory** | `draft_message` | Prepares a reply draft without sending |
| **Messaging (Gated)** | `send_message` | Sends a chat message — **requires explicit user approval** unless opted in |
| **Files & Attachments (2)** | `search_attachments` | Searches files shared inside authorized rooms |
| **Files & Attachments** | `read_attachment_text` | Reads safe text excerpts from `.txt`, `.md`, `.csv`, `.json` attachments |
| **Productivity & Memory (3)** | `create_reminder` | Schedules a reminder task triggering a WebSocket notification |
| **Productivity & Memory** | `list_tasks` | Lists pending, due, completed, or cancelled tasks |
| **Productivity & Memory** | `save_memory` | Stores user-stated preferences inside per-user isolated memory |

---

## 9. Accessible Craft & 11 Clinical Micro-Interactions

Implemented in [craft.js](frontend/js/craft.js) and [medical.css](frontend/css/medical.css) to keep the UI responsive and calm **without altering the clean white medical aesthetic**. All non-essential motion automatically flattens when **`Big Tap` (`body.neuropathy-mode`)** or **`prefers-reduced-motion: reduce`** is active.

1. **Animated Mode Switching:** `animateModeSwitch()` uses `document.startViewTransition` (with `.craft-mode-morph` fallback) on **`A+`** and **`Big Tap`**.
2. **Connected Progress Indicators:** `.craft-stepper` renders 4 linked step circles in `Get Set Up · Your Care Circle Checklist`.
3. **Skeleton-to-Content Transition:** Role-matched shimmer skeletons (`admin`, `clinician`, `family`, `patient`) blur-reveal into live content.
4. **Real-Time Input Feedback:** `#dc-temp-feedback` warns live at `>= 37.5°C` / `>= 38.0°C`, and `#msg-live-feedback` alerts above the Care Room composer when urgent symptom keywords are typed.
5. **Elastic Overscroll:** GPU `translate3d` rubber-band bounce at scroll boundaries (`#medical-hud-view`, `#messages-scroll`, `#agent-turns`).
6. **Swipe-to-Action:** Horizontal swipe right on any Care Room message bubble reveals `↩ Reply` and triggers reply mode.
7. **Hold-to-Confirm:** Press-and-hold safety bar on destructive actions (`Delete` reports, `Delete` appointments, `Hold / Defer Cycle`, `Delete` SOAP notes, and danger confirmation dialogs); Enter/Space keyboard activation stays instant.
8. **Selection-Aware Floating Toolbar:** Highlighting 6+ characters inside messages, reports, SOAP notes, 3D focus cards, or OncoGuide replies pops `#craft-selection-toolbar` (`📋 Copy | ✨ Ask OncoGuide AI | 🔊 Listen`).
9. **Particle Burst Feedback:** Spawns 8 quick teal/emerald micro-dots on `+250 ml` / `+500 ml` hydration, marking meds `Taken`, checklist toggles, and claiming Family Help tasks.
10. **Multi-Selection Stacking:** Ticking report checkboxes stacks cards (`.craft-multi-selected`) and slides in `#vault-stack-bar` (`✨ Compare in OncoGuide AI` / `Clear`).
11. **Animated Empty-State Transition:** Soft blur-rise entry on teaching empty states (`.ux-empty-teach`) and Care Room empty cards.

*(Plus Tab Pill Glide on header navigation, Button-to-Progress morphing on saves, Origin-Aware modal/popover bloom, Expandable Vault search pill, Custom Squash Switches, and Care Heart animations.)*

---

## 10. Installation, LAN Access & HTTPS Setup

### Option A: Docker Compose (Recommended — MongoDB + Backend + Nginx HTTPS)

```powershell
# 1. Create environment configuration
Copy-Item .env.example .env

# 2. (Optional) Edit .env to set SECRET_KEY, LAN_IP (e.g. 192.168.1.50), and AI_PROVIDER
#    AI_PROVIDER=deterministic works 100% offline with zero external LLM keys.

# 3. Build and start all 3 services (lan-messenger-mongo, lan-messenger-backend, lan-messenger-https)
docker compose up -d --build

# 4. Verify health on both HTTP (:8000) and HTTPS (:8443)
curl.exe -s http://localhost:8000/api/health
curl.exe -sk https://localhost:8443/api/health
```

Expected health JSON: `{"status":"ok","mongodb":"connected","active_ws_connections":0,"online_users":0}`.

### Option B: Direct Host Python (`.venv`) + MongoDB

- **Windows (PowerShell):**
  ```powershell
  python -m venv .venv
  .\.venv\Scripts\Activate.ps1
  pip install -r requirements.txt
  .\scripts\run_windows.ps1
  ```
- **Linux / macOS:**
  ```bash
  python3 -m venv .venv
  source .venv/bin/activate
  pip install -r requirements.txt
  chmod +x scripts/run_linux.sh
  ./scripts/run_linux.sh
  ```

### Multi-Device LAN, Role Ports (`8001–8005`) & Mobile Browser URLs

- **Find Host LAN IP & All Portal URLs:** `.\.venv\Scripts\python.exe scripts\get_lan_ip.py` (or `ipconfig` / `hostname -I`).
- **Dedicated Role Portals (Run all 5 simultaneously in normal Chrome tabs — isolated `lan_session_<role>` cookies & strict `403` role lock):**
  - `http://localhost:8001` — **Patient Portal** (`patient`)
  - `http://localhost:8002` — **Caregiver Portal** (`caregiver`)
  - `http://localhost:8003` — **Family Support Portal** (`family`)
  - `http://localhost:8004` — **Clinician Portal** (`clinician`)
  - `http://localhost:8005` — **Hospital Admin Portal** (`hospital_admin`)
- **Shared All-Roles Portal:** `http://localhost:8000/welcome` or `http://localhost:8000`
- **Mobile Phone on Wi-Fi (Full Voice Dictation + WebRTC Video):** **`https://<HOST_LAN_IP>:8443`** *(accept the one-time self-signed TLS warning so Chrome grants microphone & camera permissions)*.
- **Windows Firewall (Admin PowerShell if phone cannot reach host):**
  ```powershell
  New-NetFirewallRule -DisplayName "OncoCircle Role & Shared Ports" -Direction Inbound -LocalPort 8000-8005,8443 -Protocol TCP -Action Allow -Profile Private
  ```

---

## 11. Live End-to-End Demonstration Script (Step-by-Step)

Run this 6-minute multi-window demo to showcase every major system capability smoothly:

1. **Setup 4 Accounts (or 4 Browser Profiles / Windows):**
   - `Hospital Admin` (`hospital_admin`) on desktop tab 1
   - `Oncologist` (`clinician`) on desktop tab 2
   - `Family Friend` (`family`) on desktop tab 3
   - `Patient` (`patient`) + `Caregiver` (`caregiver`) on laptop / `375px` mobile view
2. **Hospital Admin Intake & Automatic 3D Localization (Tab 1):**
   - Log in as `hospital_admin` -> click **`+ New Patient`** -> enter Name, username, and Cancer Diagnosis (e.g., `Stage IIIA Non-Small Cell Lung Cancer`), link the Oncologist, Caregiver, and Family Member, and note the 8-character **Claim Code**.
   - Upload a CT/Pathology `.pdf` or `.txt` mentioning `"right upper lobe mass (decreased from 4.2 cm to 2.8 cm)"` and `"Creatinine: 1.45 mg/dL"`.
   - Show the **`3D Target: Right Upper Lobe (Lungs)`** badge generated immediately on Synced Hospital Documents.
3. **Patient Activation, 3D Organ Isolation & Real-Time Feedback (Tab 4 / Mobile):**
   - Open `/login` -> **`Hospital Claim`** -> activate the patient chart with the claim code and new password.
   - Scroll to **Interactive 3D Body Map**: verify it opens automatically in **`Organ Only`** mode isolating the **Lungs** and pulsing **`right_upper_lobe`** in crimson, then tap **`Full Body`** and drop a symptom pin on `Feet / Toes` (tingling) or `Port Site`.
   - Tap **`+250 ml`** hydration (show particle burst + Undo toast), type `38.4` in **`Temp (°C)`** to show live **`Fever alert threshold (>= 38.0°C)`** input feedback (or submit `38.3°C` to trigger a live **RED Emergency SOS Banner** across Doctor & Caregiver screens).
   - Visit **`Vault & ER`**, tick a report checkbox to show **Multi-Selection Stacking (`#vault-stack-bar`)**, highlight plain-English text to reveal the **Selection Toolbar (`Copy | Ask OncoGuide AI | Listen`)**, and click **`🔬 View Highlighted Organ in 3D`**.
4. **Caregiver Proxy & Approval-Gated OncoGuide AI (Caregiver Session):**
   - Open **Care Rooms -> Clinical Room**, toggle **`Post on behalf of patient`**, type/dictate an update, or swipe right on a message bubble to trigger **`↩ Reply`**.
   - Open **OncoGuide AI**, ask `"Log 500ml of water and update my status to Resting after clinic"`, and approve the queued execution card.
5. **Family Support Isolation (Tab 3):**
   - Show that `family` sees only **`Supporting [Patient]`**, **`Family Help Request Board`** (post & 1-tap `Claim Task`), and **`Family Room`** — zero access to clinical chats or lab reports.
6. **Clinician Command Desk & Pre-Chemo Orders (Tab 2):**
   - Select the patient in the sticky **Urgency Roster**, review the **Pre-Chemo Clearance Board**, inspect the **3D Doctor View** + CTCAE grade, click **`✨ AI Draft`** in **Private SOAP Notes**, and issue a **Quick Clinical Order** (`-20% Dose Reduction + Renal/CXR`).

---

## 12. Security Guardrails, Troubleshooting & Backup

### Built-In Safety & Privacy Rules

- **No-Diagnosis Guardrail:** Every lab explanation, 3D comfort guide, comfort tip, and AI brief carries an explicit *"Informational support only — not a medical diagnosis"* disclaimer and never alters prescribed medications autonomously.
- **Role & PHI Consent Enforcement:** Patient consent toggles (`caregiver_reports`, `caregiver_symptoms`, `caregiver_meds`, and `Hospital Upload-Only Drop-Box Mode`) are enforced server-side. Vault views, downloads, exports, and admin actions write entries to `phi_audit_logs`.
- **Private Storage Outside Webroot:** Uploaded attachments, voice notes, avatars, and medical reports live under `./storage/` and require authenticated API authorization on every read.
- **Single-Worker WebSocket Scope:** Keep Uvicorn running at `--workers 1` (already configured in [Dockerfile](Dockerfile) and run scripts) so in-memory room presence and WebRTC signaling stay consistent.

### Automated Verification Commands

```powershell
# 1. Verify all frontend JS modules
Get-ChildItem frontend\js -Filter *.js | ForEach-Object { node --check $_.FullName }

# 2. Verify Python compilation
.\.venv\Scripts\python.exe -m compileall -q backend scripts

# 3. Run full 52-test suite against MongoDB
.\.venv\Scripts\pytest.exe backend/tests -v --tb=short
```

### Troubleshooting & Backups

| Issue | Resolution |
| :--- | :--- |
| **Voice `Dictate`, `🎤` mic, or `📹` WebRTC blocked on phone** | Open `https://<HOST_LAN_IP>:8443` instead of plain `http://:8000` so Chrome runs in a Secure Context. |
| **Port 8000 already in use (`WinError 10048`)** | Run **either** Docker (`docker compose up -d`) **or** `scripts/run_windows.ps1`, not both simultaneously. |
| **Browser shows stale JS/CSS after update** | Hard-refresh (`Ctrl+Shift+R` / `Cmd+Shift+R`). Static HTML/CSS/JS routes also return `Cache-Control: no-store`. |
| **Backup MongoDB + `./storage` files** | `docker exec lan-messenger-mongo mongodump --db lan_messenger --archive=/tmp/backup.gz --gzip` + copy `./storage/` & `.env`. |
