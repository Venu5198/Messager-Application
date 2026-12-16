# OncoCircle AI — Complete Application, Architecture & User Operations Guide

> **OncoCircle AI** (built on our modular **LAN Messenger** foundation) is a **100% local-first, privacy-focused Oncology Care Circle & Real-Time Messaging Platform**. One computer runs the server on local Wi-Fi/LAN (or Docker), and patients, family caregivers, and clinicians connect from Windows, Linux, macOS, or Android/mobile browsers with zero mandatory cloud messaging dependencies.

---

## Table of Contents

1. [How to Explain OncoCircle AI in 30 Seconds](#1-how-to-explain-oncocircle-ai-in-30-seconds)
2. [Technology Stack Used](#2-technology-stack-used)
3. [System Architecture, Workers & Database (26 Collections)](#3-system-architecture-workers--database-26-collections)
4. [How to Install, Start & Access on Every Device](#4-how-to-install-start--access-on-every-device)
5. [Complete UI Control Reference (Every Screen & Button)](#5-complete-ui-control-reference-every-screen--button)
6. [Use-Case Playbooks: Step-by-Step Operations](#6-use-case-playbooks-step-by-step-operations)
7. [18 Core Messaging Operations & Collaboration Tools](#7-18-core-messaging-operations--collaboration-tools)
8. [OncoGuide AI Assistant & 15 Controlled Tools](#8-oncoguide-ai-assistant--15-controlled-tools)
9. [Security, Privacy, Guardrails & Operational Caveats](#9-security-privacy-guardrails--operational-caveats)
10. [Troubleshooting & Backup Quick Reference](#10-troubleshooting--backup-quick-reference)

---

## 1. How to Explain OncoCircle AI in 30 Seconds

When presenting **OncoCircle AI** to management, clinicians, patients, or engineers:

- **The Problem:** During cancer treatment, critical updates (fevers, chemo cycles, lab PDFs, medication changes) get buried in chaotic group chats, patients suffer "chemo brain" and finger neuropathy that make typing painful, and caregivers don't know which symptoms are normal vs. medical emergencies.
- **The Solution:** OncoCircle AI turns a standard local network into a **4-space private Oncology Care Hub**:
  1. **Today & Activity:** Hydration ring, chemo cycle & Days 7–14 **Nadir (low-immunity) Watch**, 1-minute cancer-specific symptom check-ins with automatic Red/Amber/Green safety rules, medication logs, comfort tips, and upcoming appointments.
  2. **Care Rooms:** Automatically isolates sensitive medical threads (**Clinical Room**) from emotional support & errands (**Family & Friends Room** + **Help Request Board**) and 1-on-1 survivor support (**Peer Buddy Chat**), with caregiver proxy posting and encrypted P2P audio/video calls.
  3. **Vault & ER:** Instant **Digital ER Emergency Card**, **28-Day Doctor Visit Summary** (copy or `.md` export), and a **Lab & Pathology Report Translator** that turns bloodwork into plain English with explicit *"No Diagnosis"* safety guardrails.
  4. **OncoGuide AI:** A personal AI assistant for every user with long-term memory, reminders, report/message tools, and strict **human-approval gates** before taking write actions.

---

## 2. Technology Stack Used

Every component below is verified directly against the repository (`requirements.txt`, `docker-compose.yml`, `nginx/`, `backend/`, and `frontend/`):

| Layer | Technology | Version / Role in This Application |
| :--- | :--- | :--- |
| **Backend API Framework** | **Python 3.12+ / FastAPI** | `fastapi>=0.115.0`, `pydantic>=2.9.0`, `pydantic-settings>=2.6.0` — Modular monolith REST APIs & typed validation |
| **ASGI Server** | **Uvicorn (standard)** | `uvicorn[standard]>=0.32.0` — Single-worker async HTTP + WebSocket server bound to `0.0.0.0:8000` |
| **Database & ODM** | **MongoDB 7 + Beanie + PyMongo Async** | `mongo:7`, `beanie>=2.0.0`, `pymongo>=4.10.0` (`AsyncMongoClient`, zero Motor/SQLite) across **26 document models** |
| **Authentication & Security** | **Argon2 + SHA-256 Sessions** | `argon2-cffi>=23.1.0` for password hashing; revocable server-side session tokens in `user_sessions`; explicit membership & PHI consent checks |
| **Real-Time Transport** | **FastAPI WebSockets + WebRTC** | `websockets>=13.1` on `/ws` for instant messages, typing, presence, delivery/read receipts, SOS alerts, and 1:1 WebRTC signaling |
| **Files & Document Parsing** | **Local Storage + pypdf + aiofiles** | `aiofiles>=24.1.0`, `pypdf>=5.0.0`, `python-multipart>=0.0.12`, pure-stdlib WAV waveform extraction (`wave`/`struct`), optional local `PIL`/`pytesseract` image fallback; files stored outside public static dirs in `./storage/` |
| **Frontend UI** | **HTML5 + CSS3 + Vanilla JavaScript** | Zero-build responsive mobile-first UI (`/welcome`, `/login`, `/`), light/dark themes, spring animations, Web Speech API dictation, `SpeechSynthesis` read-aloud |
| **AI Inference Router** | **ModelRouter (Multi-Provider)** | Pluggable `deterministic` (100% offline rule-based), local `ollama`, or `grok` (`https://api.x.ai/v1`) via `httpx>=0.27.2` |
| **HTTPS Proxy (LAN Mobile)** | **Nginx Alpine (`https-proxy`)** | Self-signed TLS 1.2/1.3 reverse proxy on port `:8443` forwarding HTTP + WSS (`/ws`) to `backend:8000` (required for mobile camera/mic permissions) |
| **Containers & CI/CD** | **Docker Compose + GitHub Actions** | Multi-container stack (`mongodb`, `backend`, `https-proxy`) + automated CI checks (JS `node --check`, Python `compileall`, `pytest>=8.3.0`, Docker smoke test) |

---

## 3. System Architecture, Workers & Database (26 Collections)

### High-Level Architecture

```
Desktop / Android Mobile Browser (HTTPS :8443 via Nginx  OR  HTTP :8000 on LAN)
        │                                       ▲
        │ REST API (/api/*) & WebSocket (/ws)   │ Real-time events & WebRTC signaling
        ▼                                       │
FastAPI Modular Monolith (backend/app/main.py — single Uvicorn worker)
 ├── API Routers (15 modules: auth, users, conversations, messages, search,
 │   reactions, attachments, agent, care_circles, care_pack, activities,
 │   symptoms, treatments, reports, sos)
 ├── Domain Services (services/medical/*, services/agent/*, message/conversation/attachment)
 ├── In-Memory WebSocketManager (/ws)
 └── 4 Async Background Workers (started in FastAPI lifespan)
        │                                       │
        ▼                                       ▼
MongoDB 7 (26 Beanie Collections)       Local Filesystem (./storage)
(messaging, oncology care,              (attachments/, voice/, avatars/, reports/ —
 personal AI agent, phi_audit_logs)      never exposed directly as static URLs)
```

### Folder Structure

```text
lan-messenger/
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app, routers, 4 background loops, /ws & static SPA routes
│   │   ├── config.py            # Environment settings (.env)
│   │   ├── api/                 # 15 thin REST route modules
│   │   ├── services/            # Messaging + services/medical/* + services/agent/*
│   │   ├── agent_tools/         # 15 controlled OncoGuide AI tools (registry.py, tools.py, medical_tools.py)
│   │   ├── models/              # 26 Beanie ODM models (root, models/agent/*, models/medical/*)
│   │   ├── schemas/             # Pydantic request/response contracts
│   │   ├── repositories/        # Data access helpers
│   │   ├── websocket/           # Connection manager, event types, WS handlers
│   │   └── database/mongodb.py  # PyMongo AsyncMongoClient + init_beanie(DOCUMENT_MODELS)
│   └── tests/                   # Automated pytest suites (auth, messaging, WS, agent, oncology)
├── frontend/
│   ├── welcome.html             # Solvane animated introduction & quick module preview drawers
│   ├── login.html               # Role-based Sign In / Registration + ER setup
│   ├── index.html               # Main 4-space app shell
│   ├── css/                     # fonts.css, themes.css, style.css, medical.css, responsive.css, welcome.css
│   └── js/                      # api.js, app.js, medical.js, chat.js, agent.js, attachments.js, voice.js, webrtc.js, ...
├── nginx/                       # Reverse proxy HTTPS (:8443) Dockerfile, nginx.conf, self-signed cert generator
├── scripts/                     # run_windows.ps1, run_linux.sh, get_lan_ip.py
├── storage/                     # Authenticated private file store (attachments, voice, avatars, reports)
├── docs/                        # Application walkthrough & screenshots
├── docker-compose.yml           # 3 services: mongodb, backend, https-proxy
└── .env.example                 # Configuration template
```

### 4 Background Workers (Always Running Inside `main.py`)

1. **Disappearing Message Cleanup (`_expiration_cleanup_loop`):** Deletes expired disappearing messages and notifies connected clients in real time.
2. **Scheduled Messages (`_scheduled_messages_loop`, every 5s):** Automatically delivers queued scheduled messages when their target timestamp arrives.
3. **Medication Reminders (`_medication_worker_loop`, every 15s):** Dispatches medication reminders and escalates missed critical doses.
4. **AI Task & Reminder Worker (`_reminder_worker_loop`):** Fires WebSocket alerts when an `OncoGuide AI` personal reminder or task comes due.

### All 26 MongoDB Collections (`DOCUMENT_MODELS`)

- **Core Messaging & Auth (9):** `users`, `user_sessions`, `conversations`, `messages`, `message_states`, `message_reactions`, `message_receipts`, `attachments`, `scheduled_messages`.
- **Oncology Care & Compliance (11):** `care_circles`, `phi_audit_logs`, `symptom_logs`, `triage_alerts`, `treatment_cycles`, `medications`, `medication_logs`, `medical_reports`, `help_requests`, `activity_logs`, `care_appointments`.
- **Personal AI Assistant (6):** `user_agents`, `agent_memories`, `agent_sessions`, `agent_tasks`, `agent_executions`, `agent_permissions`.

---

## 4. How to Install, Start & Access on Every Device

### Method A: Docker Compose (Recommended — Includes MongoDB + Backend + HTTPS)

From the project root:

```powershell
# 1. Create .env from template (optional; customize SECRET_KEY & AI settings)
Copy-Item .env.example .env

# 2. (Optional) Put your host LAN IP into .env so nginx TLS cert includes it, e.g.:
# LAN_IP=192.168.1.100

# 3. Build and start all 3 containers (mongodb, backend, https-proxy)
docker compose up -d --build
```

Verify containers and health:

```powershell
docker compose ps
curl.exe -s http://localhost:8000/api/health
```

Expected response: `{"status":"ok","mongodb":"connected","active_ws_connections":0,"online_users":0}`.

### Method B: Running Directly on Host Python (`.venv`) + MongoDB

#### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
# Ensure MongoDB Community Server (or Docker mongodb) is running on port 27017
.\scripts\run_windows.ps1
```

#### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
chmod +x scripts/run_linux.sh
./scripts/run_linux.sh
```

> **Note:** Both scripts automatically run `scripts/get_lan_ip.py`, display your LAN URLs, and bind Uvicorn to `0.0.0.0:8000`. Do not bind only to `127.0.0.1` if phones/other PCs need access.

### Configuring the AI Provider (`.env`)

In `.env`:
- `AI_ENABLED=true`
- **Completely Offline (Default Fallback / Safe Mode):** Set `AI_PROVIDER=deterministic` — works with zero LLM server using clinical & keyword tool workflows.
- **Local Ollama LLM:** Install Ollama locally (`ollama serve`), set `AI_PROVIDER=ollama`, `OLLAMA_BASE_URL=http://127.0.0.1:11434`, `OLLAMA_MODEL=llama3.2`.
- **Grok API (Optional External):** Set `AI_PROVIDER=grok`, `GROK_API_KEY=...`, `GROK_BASE_URL=https://api.x.ai/v1`, `GROK_MODEL=grok-3-mini`.

### Opening on Desktop vs. Android / Mobile Over Wi-Fi

1. **Find your host PC's LAN IP:**
   ```powershell
   .\.venv\Scripts\python.exe scripts\get_lan_ip.py
   ```
2. **Allow ports through Windows Firewall** (run PowerShell **As Administrator**):
   ```powershell
   New-NetFirewallRule -DisplayName "OncoCircle HTTP 8000" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private
   New-NetFirewallRule -DisplayName "OncoCircle HTTPS 8443" -Direction Inbound -LocalPort 8443 -Protocol TCP -Action Allow -Profile Private
   ```
3. **Open the right URL:**
   - **Desktop (Host PC):** `http://localhost:8000/welcome` (or `http://localhost:8000/`)
   - **Mobile / Android / Second PC (HTTP):** `http://<HOST_LAN_IP>:8000` (great for text chat, HUD logging, reports)
   - **Mobile / Android Full Permissions (HTTPS):** `https://<HOST_LAN_IP>:8443`
     - *Why `:8443` matters:* Modern browsers block Microphone (**Voice Notes**, **Dictate**) and Camera (**WebRTC Video Calls**) on insecure `http://` LAN IPs. Accept the one-time self-signed certificate warning in Chrome (Advanced -> Proceed), or front `localhost:8000` with a temporary `cloudflared` quick tunnel.

---

## 5. Complete UI Control Reference (Every Screen & Button)

### A. Welcome Showcase (`/welcome`)

- **Purpose:** Calm landing page explaining OncoCircle AI before login.
- **Controls:**
  - Header drawer links: **`Triage Safety`**, **`Care Rooms`**, **`ER & Vault`**, and Menu (`≡`) open quick-preview drawers.
  - **`☀️` / `🌙`:** Switch Light / Dark mode.
  - **`Sign In` & Hero Pill Card:** Jump directly to `/login` or `/login?tab=register`.

### B. Sign In & Role-Based Registration (`/login`)

- **Sign In Tab:** Enter Username + Password. Issued a revocable session token (`lan_messenger_token`).
- **Create Account Tab:** Choose one of 3 roles:
  1. **Patient:** Expands **Patient Care & ER Setup** (Cancer Type, Stage, Drug Allergies, Emergency Contact Name & Phone). Automatically creates your Care Circle, **Clinical Room**, and **Family & Friends Room**.
  2. **Caregiver:** Add Relationship/Specialty (e.g., *Spouse*, *Daughter*). Ready to be linked to a patient's Care Circle.
  3. **Clinician:** Add Oncology Specialty (e.g., *Medical Oncology*, *Oncology Nurse*). Only granted access to Clinical Rooms and consented PHI.

### C. Global Top Floating Navigation Bar

| Control | Function |
| :--- | :--- |
| **User Pill (Avatar + Name + Live Dot)** | Opens **Profile & Active Sessions** modal: edit display name, avatar image upload, chat wallpaper preset, see active sessions/revoke tokens, or Log Out. Connection dot shows `Connected` / `Reconnecting`. |
| **`Today & Activity`** | Main Oncology Bento Dashboard (hydration, cycle, triage, 1-Min check-in, meds, appointments). |
| **`Care Rooms`** | Multi-room messenger sidebar + active chat + quick care log bar + calls + Help Board. |
| **`Vault & ER`** | Emergency ER Wallet Card, 28-Day Visit Summary + `.md` export, and Lab/Pathology Translator Vault. |
| **`OncoGuide AI`** | Opens your personal AI Assistant drawer (Chat, Memory, Tasks, Settings/Permissions). |
| **`A+`** (`#easy-read-toggle-btn`) | Toggles **Easy-Read Comfort Text** (larger typography & generous line spacing). **Synced to server** across devices (`PATCH /api/users/me`). |
| **`Big Tap`** (`#neuropathy-toggle-btn`) | Toggles **Low-Fatigue / Neuropathy Mode** (`>= 48px` buttons & bigger sliders for numb/tingling fingers). **Synced to server** across devices. |
| **`★` (Starred)** | Opens side panel listing all messages you privately starred across rooms. |
| **`🔍` (Global Search)** | Search message text across all conversations you belong to. |
| **`＋` (New Chat)** | Start a new 1:1 private conversation or custom group conversation. |
| **`🌙` / `☀️` (Theme)** | Switches Calm Clinical Light vs. Dark theme cleanly across all cards and bubbles. |
| **`SOS` (Red Pill)** | Immediate **Emergency Oncology SOS** modal — fires a real-time RED alert banner across the entire Care Circle. |

### D. Space 1: Today & Activity (`#mode-hud-btn`)

- **Header Card:** Circle selector (if a caregiver/clinician belongs to multiple circles), **Team & Consent** button (add caregivers/clinicians & set granular PHI consent toggles + inspect PHI Audit Logs), **Update Status** button, and **Open Care Chat**.
- **Get Set Up · Care Circle Checklist:** 4 onboarding steps (`Confirm Care & ER Profile`, `Add Chemo / Treatment Cycle`, `Invite Caregiver or Clinician`, `Complete 1-Min Check-In`). Progress & `Hide` state **sync to MongoDB** (`PATCH /api/care-circles/{id}/onboarding`).
- **Card 1 — Daily Activity & Hydration:** Progress ring vs daily fluid goal, quick **`+250 ml`** / **`+500 ml`** hydration buttons, **`+ Activity`** modal (water, steps, walk/stretch minutes, sleep hours, nutrition level).
- **Card 2 — Cycle & Immunity Watch:** **`+ Cycle`** modal (regimen name, modality, cycle number/total, length, start date). Highlights **Days 7–14 Low-Immunity (Nadir) Watch** automatically.
- **Card 3 — Triage & SOS Queue:** Displays open `RED` and `AMBER` triage alerts with **`Acknowledge`** and **`Resolve`** buttons.
- **Card 4 — 1-Min Cancer Check-In:** Switch between **`Full Form`** and **`Guided Steps`** (4 calm swipe-style steps). Auto-adapts symptom chips based on cancer type (`solid_tumor`, `gi_oral`, `hematologic`, `lung`, `general`).
- **Card 5 — Today's Meds & Comfort Tips:** **`+ Medication`** modal (name, dosage, times, critical flag, instructions), **`Mark Taken`** / **`Skip`** dose buttons, plus dynamically matched **Verified Comfort Tips** with **`🔊 Listen`** voice read-aloud.
- **Card 6 — Upcoming Appointments & Infusions:** **`+ Appointment`** modal (title, type: `Oncologist Visit` / `Chemo Infusion` / `Lab Draw` / `Imaging Scan` / `Radiation` / `Other`, date/time, clinic, doctor, prep notes), **`Mark Done`**, and **`Delete`**.
- **Every Card Has `Copy for AI ▾`:** Click to either **✨ Ask OncoGuide AI** (opens assistant pre-loaded with context), **📋 Copy Markdown**, or **💬 Copy AI Prompt**.

### E. Space 2: Care Rooms (`#mode-chat-btn`)

- **Sidebar:** Filter rooms, click **`Peer Buddy`** to match 1-on-1 with another patient sharing your diagnosis.
- **Pinned Patient Status Banner:** Shows patient's current broadcast (*"Resting after chemo today — texts welcome"*) with **`Update Status`**.
- **Room Header Tools:** **`Copy for AI ▾`**, **`Help Board`** (Family Help Request Board for claiming rides/meals/groceries), **`📞`** Audio Call, **`📹`** Video Call (1:1 chats), **`🔍`** Chat Search, **`📌`** Pinned Messages, **`●`** Mark Unread, **`ℹ`** Conversation Info & Settings (members, shared media, disappearing timer).
- **Quick Care Log Bar (Above Composer):** **`+250ml Water`**, **`+ Took Med`**, **`+ Pain 1-10`**, **`Dictate`** (hands-free Web Speech voice-to-text into the message box), and **`Post on behalf of patient`** checkbox (visible only to linked Caregivers).
- **Prompt Hint Strip:** Rotating one-tap supportive phrases (`Tap to use`) to reduce typing fatigue.
- **Message Composer:** `📎` Attach up to 100 MB, `🎤` Voice message recorder, `😊` Emoji picker, `⊕` (**Create Poll** / **Schedule Message**), `✨` Ask OncoGuide AI about active room, text box, **`Send`**.

### F. Space 3: Vault & ER (`#mode-vault-btn`)

- **Oncology ER Emergency Wallet Card:** Displays diagnosis, stage, current cycle & **Nadir Alert** badge, allergies, active medications, emergency contact, and oncologists; **`Edit ER Info`** and **`Copy ER Info`** for hospital intake.
- **28-Day Doctor Visit Summary:** Aggregates last 28 days of check-ins, pain/fatigue averages, med adherence %, avg daily water, peak temp, and smart questions for your doctor; **`🔊 Listen`**, **`Copy for AI ▾`**, **`Export .md`** (downloads `.md` file), **`Copy Visit Brief`**.
- **Lab & Pathology Report Translator Vault:**
  - **`Upload Lab / Pathology PDF`:** Upload `.pdf`, `.txt`, `.csv`, `.md`, or image photos (`.png`, `.jpg`, `.jpeg`, `.webp`) + optional **`Key Numbers / Photo Notes`** (for photographed reports).
  - Extracts key biomarkers (`WBC`, `ANC`, `Hemoglobin`, `Platelets`, `Creatinine`) with Normal/Low/High pills, plain-English explanations, suggested doctor questions, **`🔊 Listen`**, **`Download`**, **`Delete`**, and explicit *"No Diagnosis"* disclaimer.

---

## 6. Use-Case Playbooks: Step-by-Step Operations

### Use Case 1: Setting Up a Multi-Person Care Circle With Strict Privacy
1. **Patient** registers on `/login?tab=register` with Role = `Patient` and fills Cancer Type (`Breast Cancer`), Stage (`II`), Allergies (`Penicillin`), and Emergency Contact.
2. **Spouse** registers with Role = `Caregiver`; **Oncologist** registers with Role = `Clinician`. A **Family Friend** registers as `Caregiver` (Friend) and **another patient** registers with `Breast Cancer`.
3. **Patient** opens **Today & Activity -> Team & Consent**:
   - Links Spouse as `caregiver` and Oncologist as `clinician`.
   - Sets PHI Consent toggles (`Caregiver can view Lab Reports`, `Symptoms`, `Medications`).
   - Adds Family Friend only to **Family & Friends Room** (via room info `ℹ` -> Add Member) so they **never** see Clinical Room chats, Symptoms, or Vault reports.

### Use Case 2: Automated Neutropenic Fever Escalation & Video Consult
1. Patient logs a Chemo Cycle under **`+ Cycle`** (Cycle 1, start date 9 days ago -> Day 9 = active **Nadir Watch**).
2. In **1-Min Cancer Check-In**, Patient enters Temperature `38.3°C` (or checks **`Fever / Chills`** or types `"Having fever of 101 and chills"` inside Clinical Room).
3. **Deterministic Triage Engine** immediately triggers a **RED Triage Alert** + pushes `sos.triggered` & `triage.alert` WebSocket events to linked Caregivers and Oncologists -> a pulsing **EMERGENCY SOS ACTIVE** bar locks onto everyone's top screen.
4. Oncologist clicks **`Video Consult`** directly on the SOS banner (on HTTPS `:8443`) to initiate an encrypted P2P WebRTC check-in, then clicks **`Acknowledge`** and **`Resolve`** after medical guidance is given.

### Use Case 3: Chemo Neuropathy & Low-Fatigue Daily Routine
1. On mobile or desktop, Patient taps **`A+`** and **`Big Tap`** in the top nav bar (settings persist in MongoDB across all devices).
2. Patient taps **Today & Activity** -> switches Check-In to **`Guided Steps`** and glides large sliders through the 4 steps.
3. Later, in **Care Rooms**, fingers hurt from neuropathy: Patient taps **`Dictate`**, speaks *"Took anti-nausea tablet and resting now"*, optionally taps **`+ Took Med`** and **`+250ml Water`** right above the composer, or holds **`🎤`** to send a recorded voice note with a 28-bar waveform player.

### Use Case 4: Caregiver Proxy Posting & Family Help Board
1. Patient taps **Update Status** -> selects *"Resting after chemo today — texts welcome, no calls please."* Family sees the pinned status at the top of the rooms.
2. While Patient sleeps, linked Spouse opens **Clinical Room**, checks **`Post on behalf of patient`**, and writes *"Temp checked at 37.1°C, keeping ginger tea down."* Every recipient clearly sees the proxy attribution tag alongside the sender name.
3. Spouse switches to **Family & Friends Room** -> clicks **`Help Board`** -> creates `+ Help Request`: *"Ride needed Tuesday 9:00 AM infusion clinic"*. Family Friend taps **`Claim Task`**, preventing duplicate trips.

### Use Case 5: Lab Report Upload, Biomarker Translation & Pre-Visit Prep
1. Two days before an oncology visit, Patient visits **Vault & ER** -> clicks **`Upload Lab / Pathology PDF`**.
2. If uploading a phone photo of a printed sheet, Patient types `"WBC: 1.8 k/uL, ANC: 0.7, Hemoglobin: 10.2, Platelets: 118"` into **`Key Numbers / Photo Notes`** and uploads the image.
3. OncoCircle parses the biomarkers, marks low `WBC`/`ANC` warning chips with calm plain-English tooltips, and logs access in `phi_audit_logs`.
4. Before leaving for the clinic, Patient clicks **`Export .md`** on **28-Day Doctor Visit Summary** (plus checks **`Upcoming Appointments & Infusions`** on **Today & Activity**) and carries the **Oncology ER Card** into the appointment.

---

## 7. 18 Core Messaging Operations & Collaboration Tools

All 18 LAN Messenger operations work natively inside every Care Room, Private Chat, and Group Chat:

| # | Operation | How to Use in UI |
| :--- | :--- | :--- |
| 1 | **Send Message** | Type or dictate in composer and press `Send` / `Enter` |
| 2 | **Receive + Offline Sync** | Instant WebSocket delivery + auto catch-up sync upon reconnect |
| 3 | **Edit Message** | Hover/tap message `⋮` (or right-click) -> **Edit** (sender only; shows `edited` badge) |
| 4 | **Delete for Me** | Message menu -> **Delete for me** (hides only for your user) |
| 5 | **Delete for Everyone** | Message menu -> **Delete for everyone** (sender within time window; tombstone *"This message was deleted"*) |
| 6 | **Reply** | Message menu -> **Reply** -> click reply quote later to jump to original message |
| 7 | **Forward** | Message menu -> **Forward** -> select any authorized room/contact |
| 8 | **Copy** | Message menu -> **Copy** (Clipboard API + toast confirmation) |
| 9 | **Emoji Reactions** | Quick react / Telegram-style bounce reaction pills; click again to toggle/change |
| 10 | **Star** | Message menu -> **Star** (private per user; view in top nav **`★`**) |
| 11 | **Pin** | Message menu -> **Pin** (displays in top **`Pinned Message`** bar + **`📌`** drawer) |
| 12 | **Search** | Global search (`🔍` top bar) or room search (`🔍` chat header) with pagination |
| 13 | **Mark Unread** | Room header **`●`** button marks conversation unread only for you |
| 14 | **Message Info** | Message menu -> **Info** shows sender, timestamps, delivered & read receipts (`✓` Sent, `✓✓` Delivered, blue `✓✓` Read) |
| 15 | **Files & Media (100 MB)** | Paperclip **`📎`** uploads images (inline lightbox preview), PDFs, and docs securely |
| 16 | **Voice Messages** | Mic **`🎤`** records, previews, cancels, or sends audio with server-computed waveform bars & `1x/1.25x/1.5x` speed toggle |
| 17 | **Disappearing Messages** | Room Info **`ℹ`** -> choose expiration timer (`24h`, `7d`, `Off`) |
| 18 | **Delivery & Read Receipts** | Client-acknowledged WebSocket `message.delivered` & `message.read` events (never inferred from send) |

**Extra Collaboration Features Built In:**
- **In-Chat Polls (`⊕` -> Create Poll):** Create single/multi-choice polls in any Care Room or group chat with live vote bars.
- **Scheduled Messages (`⊕` -> Schedule Message):** Queue reminders/check-ins for a future timestamp (delivered automatically by the 5s scheduler loop).
- **Encrypted P2P Voice & Video Calls (`📞` / `📹`):** Built-in WebRTC calling inside 1:1 conversations and one-click `Video Consult` from active SOS banners.

---

## 8. OncoGuide AI Assistant & 15 Controlled Tools

Open **`OncoGuide AI`** from the top bar, or click **`✨`** in the message composer, or click **`Copy for AI ▾` -> `✨ Ask OncoGuide AI`** on any dashboard card.

### 4 Tabs Inside OncoGuide AI Drawer

1. **Chat:** Ask natural-language questions (*"Summarize my Clinical Room today"*, *"Prepare my doctor visit brief"*, *"Remind me at 8 PM to log my temperature"*). Quick chips (`Unread`, `Tasks`, `Summarize`, `Med Schedule`, `Visit Brief`) speed up one-tap use.
2. **Memory:** Inspect or delete long-term facts/preferences saved about you (`agent_memories`).
3. **Tasks:** View/complete reminders created via chat (`agent_tasks`).
4. **Settings & Permissions:** Choose AI personality/language and control tool permissions (`allow_read_messages`, `allow_send_messages`, approval gates).

### All 15 Registered Tools (`backend/app/agent_tools/registry.py`)

| Category | Tool Name | Purpose |
| :--- | :--- | :--- |
| **Oncology Clinical** | `get_symptom_trends` | Fetches recent check-ins, vitals, and open triage alerts |
| **Oncology Clinical** | `get_medication_schedule` | Checks active cycle & today's taken/pending medications |
| **Oncology Clinical** | `explain_medical_reports` | Summarizes parsed CBC/CMP biomarkers & suggested questions |
| **Oncology Clinical** | `prepare_doctor_visit_brief` | Compiles cycles, symptoms, med adherence & labs into a pre-visit brief |
| **Messaging** | `search_messages` | Searches your authorized rooms by keyword/sender |
| **Messaging** | `summarize_conversation` | Summarizes recent messages in a chosen room |
| **Messaging** | `get_unread_summary` | Lists conversations with unread messages & snippets |
| **Messaging** | `find_contact` | Finds registered users in the Care Directory |
| **Messaging** | `draft_message` | Drafts a reply without sending it |
| **Messaging (Gated)** | `send_message` | Sends a message **only after your explicit click on Approve** (unless auto-send is opted in) |
| **Files** | `search_attachments` | Searches files shared inside authorized conversations |
| **Files** | `read_attachment_text` | Reads excerpts from authorized `.txt`, `.md`, `.csv`, `.json` files |
| **Productivity** | `create_reminder` | Schedules a reminder task with WebSocket alert notification |
| **Productivity** | `list_tasks` | Lists pending/due/completed tasks |
| **Memory** | `save_memory` | Stores user-stated preferences into isolated personal memory |

> **Security Guarantee:** `OncoGuide AI` never receives direct database access, never trusts user IDs from the prompt, isolates every user's memories in MongoDB by server-verified `user_id`, and rejects unauthorized rooms cleanly.

---

## 9. Security, Privacy, Guardrails & Operational Caveats

- **Password & Session Hardening:** Argon2id password hashes; opaque random session tokens stored hashed (`user_sessions`) with expiry (`ACCESS_TOKEN_EXPIRE_MINUTES=1440`) and individual revocation.
- **No Unauthenticated Static Media:** `./storage/` (`attachments`, `voice`, `avatars`, `reports`) is stored outside `frontend/` and served strictly through authenticated FastAPI download endpoints after membership & PHI consent validation.
- **Immutable PHI Audit Trail:** Reading/downloading/exporting ER cards, 28-day visit briefs, or lab reports records an entry in `phi_audit_logs` viewable under **Team & Consent**.
- **Clinical Guardrails ("No Diagnosis"):** Comfort tips, check-in summaries, and report translations include non-diagnosis disclaimers and explicitly advise confirming treatment decisions with the oncology team.
- **Plain HTTP vs. HTTPS Warning:** Plain `http://<LAN-IP>:8000` is unencrypted on Wi-Fi. Always use **`https://<LAN-IP>:8443`** (`https-proxy` container) or an encrypted tunnel on shared Wi-Fi, especially for mic/camera permissions.
- **Single-Worker WebSocket Constraint:** Keep Uvicorn running as **1 worker** (`--workers 1`). Because `WebSocketManager` tracks live sockets in process memory, horizontal multi-worker scaling later requires adding Redis Pub/Sub.

---

## 10. Troubleshooting & Backup Quick Reference

### Common Issues & Fixes

| Symptom | Cause | Fix |
| :--- | :--- | :--- |
| **Phone cannot reach `http://<LAN-IP>:8000`** | Windows Firewall blocking port `8000`/`8443` or wrong Wi-Fi subnet | Run admin PowerShell `New-NetFirewallRule` for ports `8000` and `8443`; confirm PC & phone are on the same Private Wi-Fi (disable AP/Client isolation on router) |
| **Mic (`Dictate`/`Voice`) or Video (`📹`) blocked on Android** | Browser requires Secure Context (`https://`) for non-localhost LAN IPs | Open **`https://<HOST_LAN_IP>:8443`** (Nginx TLS container) and accept the self-signed certificate |
| **Port 8000 conflict (`WinError 10048`)** | Docker `lan-messenger-backend` is already using `:8000`, so `run_windows.ps1` cannot bind again | Run **either** `docker compose up -d` **or** `scripts/run_windows.ps1`, not both at the same time (`docker compose down` stops Docker) |
| **Stale UI after pulling updates** | Browser cache from older session | Hard refresh (`Ctrl+Shift+R`) or verify cache-busted assets (`?v=20261214_8`) and `Cache-Control: no-store` headers |
| **Need to run automated verification tests** | Want to validate DB/API/WS integrity | Ensure MongoDB is running, then run `.\.venv\Scripts\pytest.exe backend/tests -q` |

### Backing Up & Restoring Local Data

All persistent state lives in two places:
1. **MongoDB Volume (`mongodb_data`):**
   ```powershell
   # Backup MongoDB inside Docker
   docker exec lan-messenger-mongo mongodump --db lan_messenger --archive=/tmp/oncocircle_backup.gz --gzip
   docker cp lan-messenger-mongo:/tmp/oncocircle_backup.gz ./oncocircle_db_backup.gz
   ```
2. **Uploaded Files Directory (`./storage/`):** Back up the `./storage` folder (`attachments`, `voice`, `avatars`, `reports`) alongside your `.env` secret key.
