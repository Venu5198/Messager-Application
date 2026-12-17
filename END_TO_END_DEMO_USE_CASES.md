# OncoCircle AI — End-to-End Application Control & Live Demo Use-Case Playbook

> **Companion Operator Manual:** This document gives presenters, QA engineers, and clinical stakeholders **complete end-to-end control** over every screen in OncoCircle AI through **7 clinical demonstration scenarios**. Every step lists **where to click**, **what happens under the hood**, **which feature is demonstrated**, and **what to verify live**.

For architecture, 37 database models, 166 OpenAPI operations, and installation details, see [COMPLETE_APPLICATION_GUIDE.md](COMPLETE_APPLICATION_GUIDE.md) and [README.md](README.md).

---

## Table of Contents

1. [Demo Environment & Multi-Role Setup](#1-demo-environment--multi-role-setup)
2. [End-to-End Control Map (All 5 Role Portals)](#2-end-to-end-control-map-all-5-role-portals)
3. [Use Case 1 — Hepatobiliary (Liver) Cancer: Hospital Intake, Claim Code & 3D Organ Isolation](#use-case-1--hepatobiliary-liver-cancer-hospital-intake-claim-code--3d-organ-isolation)
4. [Use Case 2 — Colorectal Cancer (Nadir Days 7–14): Guided Check-In, Febrile SOS & Pre-Chemo Hold](#use-case-2--colorectal-cancer-nadir-days-714-guided-check-in-febrile-sos--pre-chemo-hold)
5. [Use Case 3 — Chemotherapy Neuropathy & Caregiver Proxy: Big Tap, Voice Dictation & Video Consult](#use-case-3--chemotherapy-neuropathy--caregiver-proxy-big-tap-voice-dictation--video-consult)
6. [Use Case 4 — Dual-Layer 3D Symptom Pinning: Foot Neuropathy vs. Acute Port-Site Red Flag](#use-case-4--dual-layer-3d-symptom-pinning-foot-neuropathy-vs-acute-port-site-red-flag)
7. [Use Case 5 — Vault Multi-Report AI Stacking, Selection Toolbar, 28-Day Brief & Drop-Box Privacy](#use-case-5--vault-multi-report-ai-stacking-selection-toolbar-28-day-brief--drop-box-privacy)
8. [Use Case 6 — Approval-Gated OncoGuide AI, Family Room Isolation & Clinician Orders/Calculators](#use-case-6--approval-gated-oncoguide-ai-family-room-isolation--clinician-orderscalculators)
9. [Use Case 7 — Futuristic Global Oncology: NHS Release-Hold, Distress Thermometer, Digital Twin, Tumor Board & HL7 FHIR mCODE](#use-case-7--futuristic-global-oncology-nhs-release-hold-distress-thermometer-digital-twin-tumor-board--hl7-fhir-mcode)
10. [Ready-to-Upload Sample Clinical Reports (Copy & Save)](#9-ready-to-upload-sample-clinical-reports-copy--save)
11. [Pre-Demo Verification Checklist](#10-pre-demo-verification-checklist)

---

## 1. Demo Environment & Multi-Role Setup

### Start the Stack

```powershell
docker compose up -d --build
curl.exe -s http://localhost:8000/api/health
```

Expected response: `{"status":"ok","mongodb":"connected","active_ws_connections":0,"online_users":0}`.

### Open 5 Role-Dedicated Portals in Normal Chrome Tabs (No Incognito Needed!)

Each role runs on its own isolated localhost port (`8001–8005`) with its own `lan_session_<role>` cookie and strict `403` role lock while sharing one real-time WebSocket & MongoDB backend:

| Window | Dedicated URL | Device / Size | Role to Register (`/login?tab=register`) | Demo Persona |
| :--- | :--- | :--- | :--- | :--- |
| **Window 1** | `http://localhost:8005` | Desktop `1440×900` | **Hospital Admin** (`hospital_admin`) | Hospital Coordinator (`demo_admin`) |
| **Window 2** | `http://localhost:8004` | Desktop `1440×900` | **Clinician** (`clinician`, Specialty: `Medical Oncology`) | Dr. Kavya Nair (`dr_kavya`) |
| **Window 3** | `http://localhost:8003` | Laptop / Tab `1440×900` | **Family** (`family`, Relationship: `Brother`) | Arjun (`arjun_fam`) |
| **Window 4** | `http://localhost:8002` | Laptop or Mobile (`375×812`) | **Caregiver** (`caregiver`, Relationship: `Spouse`) | Meera (`meera_cg`) |
| **Window 5** | `http://localhost:8001` | Desktop Tab `1440×900` | **Patient** (`patient` — **`Hospital Claim`** tab) | Vikram (`vikram_demo`) |

*(Shared all-roles entry remains available at `http://localhost:8000` HTTP and `https://localhost:8443` HTTPS.)*

> **Tip for Microphone & Camera on Mobile (`Voice Dictation`, `🎤` Voice Notes, `📹` Video Call):** Open **`https://<HOST_LAN_IP>:8443`** on your phone (find IP via `.\.venv\Scripts\python.exe scripts\get_lan_ip.py`) and accept the one-time local certificate warning.

---

## 2. End-to-End Control Map (All 5 Role Portals)

| Role | Top Tabs & Actions | Primary Workspace Controls | Privacy / Access Boundary |
| :--- | :--- | :--- | :--- |
| **`hospital_admin`** | `Hospital Intake Desk` | KPI bar, sticky `Patient Intake Registry`, `+ New Patient`, `Generate New Claim Code`, `Save & Sync Chart`, `Assign Care Team & Family`, `Batch Upload Hospital Documents → AI Sync`, `Hospital PHI Intake & Upload Audit Trail` | Cannot view chat rooms, SOS tools, or drop-box protected lab translations |
| **`clinician`** | `Clinician Desk`, `Care Rooms`, `Vault & ER`, `OncoGuide AI`, `🔍 Search` | Sticky `Urgency Roster (RED/AMBER/Labs)`, `Pre-Chemo Clearance Board`, `Active Alerts & Nurse Handoff`, `Vitals Sparklines & CTCAE v5`, `3D Body Map (Doctor View)`, `Private SOAP Notes` (`Fill Vitals` / `✨ AI Draft`), `Labs & Dose Ceilings`, `Quick Clinical Orders`, `BSA & CrCl Calculators`, `Wound Photos & Surveillance` | Full clinical view + private SOAP notes invisible to patient/family |
| **`patient`** | `Today & Activity`, `Care Rooms`, `Vault & ER`, `OncoGuide AI`, `A+`, `Big Tap`, `🔍 Search`, `SOS` | `Team & Consent`, `Status Banner`, `Get Set Up` 4-step stepper, Hydration `+250 ml`/`+500 ml`, `+ Cycle`, `1-Min Cancer Check-In`, `+ Medication`, `+ Appointment`, `Interactive 3D Body Map`, `Peer Buddy`, `Digital ER Card`, `28-Day Visit Summary`, Vault Report Stacking | Controls all PHI consent toggles & Hospital Upload-Only Drop-Box privacy |
| **`caregiver`** | Same 4 spaces + `A+`, `Big Tap`, `🔍 Search`, `SOS` (no Peer Buddy) | **`Post on behalf of patient`** proxy toggle in Clinical Room, `Status Banner` editing, emergency SOS acknowledgement, consent-gated check-in/meds/vault access | Restricted immediately if patient disables `caregiver_reports`, `caregiver_symptoms`, or `caregiver_meds` |
| **`family`** | `Family Support`, `Family Room`, `A+`, `🔍 Search` | Patient's public `Status Banner` summary, `Open Family & Friends Chat`, `Family Help Request Board` (`Post Support Item` / `Claim Task`), `Family & Friends Room` chat + `❤️` reactions | Strictly isolated from Clinical Room, 3D pins, symptoms, medications, and Vault reports |

---

## Use Case 1 — Hepatobiliary (Liver) Cancer: Hospital Intake, Claim Code & 3D Organ Isolation

**Scenario:** Hospital management onboards **Vikram (`vikram_demo`)**, diagnoses Hepatocellular Carcinoma (HCC), links Dr. Kavya, Caregiver Meera, and Family Member Arjun, and uploads his abdominal CT scan report. Vikram claims his account and sees his **Liver (`right_hepatic_lobe`)** automatically isolated and highlighted in 3D.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **1.1** | `Hospital Admin` → **Hospital Intake Desk** | Click **`+ New Patient`**. Fill Username `vikram_demo`, Full Name `Vikram Sen`, Diagnosis `Hepatocellular Carcinoma (Liver)`, Stage `Stage II`, Regimen `Atezolizumab + Bevacizumab`, Allergies `Contrast Dye`, Emergency Contact `Meera Sen (+91-9876501234)`, Oncologist `Dr. Kavya Nair`, Caregiver `Meera`. Click **`Create Profile & Claim PIN`**. | Zero-friction hospital-led onboarding, automatic Care Circle + isolated Clinical/Family room creation, secure 8-char one-time **Claim Code** (`admin.js` / `AdminService`). |
| **1.2** | `Hospital Admin` → **Hospital Intake Desk** | Under **Assign Care Team & Family**, select `Family/Friend: Arjun` and click **`Link Member`**. | Automatic role-room separation (`Dr. Kavya` + `Meera` added to Clinical Room; `Arjun` isolated to Family Room only). |
| **1.3** | `Hospital Admin` → **Batch Upload Hospital Documents → AI Sync** | Title: `Abdominal Triphasic CT Scan`, Category: `Imaging (CT/PET/MRI)`, upload `Liver_CT_Scan_Report.txt` (from [Section 9](#9-ready-to-upload-sample-clinical-reports-copy--save)), and click **`Upload & Sync AI Localization`**. | **Button-to-Progress** morphing button (`Syncing AI…` → `Synced`), deterministic parsing of `AST`, `ALT`, `Bilirubin`, `Creatinine`, and **Report-to-Organ Localization** persisting `target_organ: liver` + `cancer_subsite: right_hepatic_lobe`. |
| **1.4** | `Hospital Admin` → **Synced Hospital Documents** | Verify the new report card displays the crimson badge **`3D Target: Right Hepatic Lobe (Liver)`** and elevated `AST`/`ALT`/`Bilirubin` pills, while **Hospital PHI Intake & Upload Audit Trail** records the action. | Live biomarker flagging (`ReportService`), anatomical metadata sync, and immutable `phi_audit_logs`. |
| **1.5** | `Patient` (`vikram_demo`) → **`/login` → `Hospital Claim`** | Enter Username `vikram_demo`, paste the 8-char Claim Code, set password `Password123!`, and click submit. | Secure 1-time hospital claim activation (`POST /api/auth/claim`) immediately loading the pre-populated Care Circle. |
| **1.6** | `Patient` (`vikram_demo`) → **Today & Activity → Interactive 3D Body Map** | Scroll to the **Interactive 3D Body Map**. Verify **`Organ Only · Liver & Biliary`** is active by default, hiding the outer body skin and highlighting **`right_hepatic_lobe`** in pulsing crimson (`Highlighted: Right Hepatic Lobe (Liver) — 3.4 cm hypervascular lesion...`), with **Care Focus: Liver & Biliary** calm explanation beside it. Click **`Full Body`**, then **`Primary Site`**. | **Unified Multi-Organ 3D Atlas (`anatomy_atlas.glb`)**, automatic camera `Box3` framing, real sculpted liver sub-meshes, and safe 1-tap full-body reset (`bodymap3d.js`). |
| **1.7** | `Patient` (`vikram_demo`) → **Vault & ER** | Scroll to **Health Reports & Lab Translator Vault** and click **`🔬 View Highlighted Organ in 3D`** on the CT report card. | Seamless deep-link from Lab/Imaging Vault directly back to the isolated cancerous organ lobe in 3D. |

---

## Use Case 2 — Colorectal Cancer (Nadir Days 7–14): Guided Check-In, Febrile SOS & Pre-Chemo Hold

**Scenario:** A patient on **FOLFOX** chemotherapy enters the **Days 7–14 Nadir (Low-Immunity) Watch** window, develops a **`38.4°C` fever** during their check-in, triggering real-time input warnings, a Care Circle-wide **RED Emergency SOS Banner**, nurse-to-doctor handoff, and an oncologist **Hold-to-Confirm Cycle Deferral**.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **2.1** | `Patient` → **Today & Activity → Cycle & Immunity Watch** | Click **`+ Cycle`**, choose `Chemotherapy`, Regimen `FOLFOX`, Cycle `# 2`, Total Cycles `8`, Length `21`, set **Cycle Start Date** to **9 days ago**, and click **`Save Cycle`**. | **Cycle & Immunity Watch** SVG ring computes Day 10/21 and displays the amber **Low-Immunity Watch (Days 7–14)** warning banner automatically (`TreatmentService`). |
| **2.2** | `Patient` → **1-Min Cancer Check-In** | Click **`Guided Steps`** tab, inspect the 4-step segmented indicator, type `38.4` in `Temp (°C)`, or switch back to **`Full Form`** and type `38.4` in `#dc-temp`. | **Real-Time Input Feedback (`#dc-temp-feedback`):** Immediately illuminates in red: `"Fever alert threshold (>= 38.0°C) — clinic SOS ready"` before submission; try `36.8` to show green `"Normal temperature range"`. |
| **2.3** | `Patient` → **1-Min Cancer Check-In** | Keep Temp `38.4`, set Pain `5`, check **`Fever / Chills`**, select Stools/day `5`, Oral Intake `Reduced intake`, and click **`Complete 1-Min Check-In`**. | **Deterministic Safety Triage (`TriageService`)** + **NCI CTCAE v5** grading (`fever`, `diarrhea`, `nausea_oral_intake`). Never waits on an LLM to detect febrile neutropenia. |
| **2.4** | `Patient`, `Caregiver`, `Clinician` (All Open Windows) | Observe the red **SOS Alert Banner** (`#sos-live-banner`) lock onto the top of all authorized screens simultaneously via WebSocket (`triage.alert` / `sos.triggered`), while **Window 3 (`Family`) stays calm and shielded**. | Sub-second WebSocket emergency escalation + strict non-clinical shielding of Family members. |
| **2.5** | `Clinician` (`dr_kavya`) → **Clinician Desk** | Click the top **`RED`** patient in the sticky **Urgency Roster**. Review **Active Alerts & Nurse-to-Doctor Handoff** -> click **`Pin Handoff`** and enter `"Hold Day 14 oxaliplatin infusion; draw blood cultures + CBC STAT"`. | Live Urgency Roster triage sorting (`RED` > `AMBER` > `GREEN`), **Nurse-to-Doctor Handoff** pinning (`pinned_for_oncologist`). |
| **2.6** | `Clinician` (`dr_kavya`) → **Pre-Chemo Clearance Board** | Inspect **Pre-Chemo Clearance Board** (`HOLD RECOMMENDED` / 48h Fever: `YES`). **Press and hold** **`Defer / Hold Cycle`** until the fill bar completes (`750ms`), enter deferral reason `"Febrile neutropenia workup"`, and submit. | **Hold-to-Confirm** destructive/critical safety gate (`craft.bindHoldConfirm`), preventing accidental single-click chemo cycle holds. |
| **2.7** | `Clinician` → **Active Alerts** | Click **`Acknowledge`** and then **`Resolve`** on the triage alert once clinic triage is arranged. | Closed-loop clinical alert lifecycle synchronized over WebSocket (`sos-live-banner` clears cleanly). |

---

## Use Case 3 — Chemotherapy Neuropathy & Caregiver Proxy: Big Tap, Voice Dictation & Video Consult

**Scenario:** After Cycle 3, the patient has painful finger numbness (**peripheral neuropathy**) and fatigue. They enable **`A+`** + **`Big Tap`**, use voice tools, and rest while Primary Caregiver **Meera** logs updates on their behalf and starts an encrypted video check-in.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **3.1** | `Patient` (Desktop or `375×812` Mobile) → **Top Nav Bar** | Click **`A+`** and then **`Big Tap`**. Observe smooth View Transition morph and notice all interactive pills, sliders, and quick buttons expand to **`>= 48px`** touch targets while decorative animations flatten automatically. | **Animated Mode Switching** (`craft.animateModeSwitch`) + **Low-Fatigue / Neuropathy Accessibility Mode** synced to MongoDB (`PATCH /api/users/me`). |
| **3.2** | `Patient` → **Today & Activity → Status Banner** | Click **`Status Banner`**, pick *"Resting after chemo today — texts welcome, no calls"*, and save. | Cross-room **Status Broadcast Banner** (`circle.status_updated`) visible across Clinical and Family rooms so visitors don't call repeatedly. |
| **3.3** | `Caregiver` (`meera_cg`) → **Care Rooms → Clinical Room** | Check **`Post on behalf of patient`** toggle (squash-switch animation) above the composer. Click **`+250ml Water`** (click **Undo** or let it commit) and **`+ Took Med`**, then type *"Vikram is resting comfortably, temp 37.2°C"* and click **`Send`**. | **Caregiver Proxy Posting** (`Caregiver Proxy · On behalf of Vikram Sen` attribution badge), **Particle Burst Feedback** (`craft.spawnParticleBurst`), and **Undoable** quick-logs (`toastWithUndo`). |
| **3.4** | `Caregiver` → **Care Rooms → Clinical Room** | Type `"chills and chest pain"` into `#message-input` (without sending yet) to observe **`#msg-live-feedback`** (`Urgent symptom phrase detected — automated Care Team safety alert checks on send`), then clear it. Swipe right on an existing message bubble to trigger **`↩ Reply`**. | **Real-Time Composer Feedback** + **Swipe-to-Action** (`craft.bindSwipeToAction`), plus **`🎤` Voice Message** (`28-bar` waveform player with `1x/1.25x/1.5x` speed) and **`Dictate`** speech-to-text on HTTPS `:8443`. |
| **3.5** | `Patient` + `Clinician` → **Care Rooms (1:1 Private / Peer Buddy)** | On HTTPS `:8443`, open a 1:1 thread with the clinician (or click **`Video Consult`** on an active SOS banner) and click **`📹`** (Video Call). | Encrypted local-network **WebRTC P2P Audio/Video Consult** signaled over `/ws` (`call.offer`, `call.answer`, `call.ice`). |

---

## Use Case 4 — Dual-Layer 3D Symptom Pinning: Foot Neuropathy vs. Acute Port-Site Red Flag

**Scenario:** A patient experiences two distinct symptoms: mild **bilateral tingling in feet** and sudden **warmth/tightness around their right chest chemo port**. Two taps on the **3D Body Map** generate plain-English patient guidance and clinical CTCAE correlation notes simultaneously.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **4.1** | `Patient` → **Today & Activity → Interactive 3D Body Map** | Click **`Full Body`** and drag the **Anatomical Layer** slider across **`Skin` (0%) → `X-Ray` (55%) → `Deep` (100%)** to inspect ribcage, spine, organs, and chest port catheter. | Interactive multi-layer 3D anatomy viewer (`human_body.glb` + `anatomy_atlas.glb`) with `ResizeObserver` aspect-ratio lock. |
| **4.2** | `Patient` → **Interactive 3D Body Map** | Click **`Hands/Feet`**, tap the **Feet / Toes**, choose Intensity `5/10`, Sensation `Tingling / Numb`, Duration `A few days`, note `"Cold floor triggers pins and needles"`, and click **`Save 3D Symptom Pin`**. | Surface-normal `THREE.Raycaster` pinning, **Button-to-Progress** save button, and reassuring patient guidance (*"protect feet from extreme cold..."*) paired with doctor note (**CTCAE Grade 2 Peripheral Sensory Neuropathy**). |
| **4.3** | `Patient` → **Interactive 3D Body Map** | Click **`Port/Chest`**, tap the **Right Upper Chest / Port Site**, choose Intensity `7/10`, Sensation `Swelling / Warm`, Duration `Getting worse`, and click **`Save 3D Symptom Pin`**. | **High-Risk Red-Flag Pin Zone (`PainPinService`):** Automatically raises a **RED Triage Alert** + prompts immediate nursing inspection of the port pocket (*Possible Port-Site Phlebitis / Catheter Pocket Infection*). |
| **4.4** | `Clinician` (`dr_kavya`) → **Clinician Desk → 3D Body Map (Doctor View)** | Inspect the crimson/amber pins on the 3D mesh and click **`Cycle 1`** / **`All`** in the **Cycle Scrub** toolbar. | Real-time doctor clinical breakdown, CTCAE toxicity grades, and longitudinal **Cycle Scrubbing** across chemo cycles. |

---

## Use Case 5 — Vault Multi-Report AI Stacking, Selection Toolbar, 28-Day Brief & Drop-Box Privacy

**Scenario:** Before a 10-minute follow-up visit, the patient uploads sequential lab panels, compares two reports side-by-side with OncoGuide AI, highlights medical terms inline, exports a 28-day Doctor Visit Summary, and tests **Hospital Upload-Only Drop-Box Mode**.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **5.1** | `Patient` → **Vault & ER → Health Reports Vault** | Click **`+ Upload Health Report`**, Title `Pre-Cycle 3 CBC Panel`, Category `CBC / Bloodwork`, upload `Cycle3_CBC_Panel.txt` (from [Section 9](#9-ready-to-upload-sample-clinical-reports-copy--save)), and click **`Upload & Analyze`**. | Real-time biomarker parsing (`WBC: 2.1 low`, `ANC: 0.9 low`, `Hemoglobin: 9.8 low`, `Platelets: 105 low`), plain-English summary + **Smart Oncologist Questions**. |
| **5.2** | `Patient` → **Vault & ER** | Observe the **10-Second Clinical Snapshot** bar updating latest values + deltas, click the **`🔍`** icon in the vault toolbar to expand **Search**, and type `ANC` or `liver`. | Expandable **Search Expand (`craft.initExpandSearch`)** + forgiving fuzzy filtering across biomarkers and notes. |
| **5.3** | `Patient` → **Vault & ER → Multi-Selection Stacking** | Tick the checkbox on **both** `Abdominal Triphasic CT Scan` and `Pre-Cycle 3 CBC Panel`. Notice the cards lift with stacked borders (`.craft-multi-selected`) and the sticky dark **`#vault-stack-bar`** appears (`"2 reports stacked"`). Click **`✨ Compare in OncoGuide AI`**. | **Multi-Selection Stacking** combining longitudinal imaging + blood counts directly into a unified OncoGuide AI comparison prompt. |
| **5.4** | `Patient` → **Vault & ER → Selection Toolbar** | Drag-highlight any sentence (`>= 6` chars) inside a report card's plain-English summary -> click **`🔊 Listen`** or **`✨ Ask OncoGuide AI`** on the floating **`#craft-selection-toolbar`**. | **Selection-Aware Floating Toolbar** (`Copy | Ask OncoGuide AI | Listen`) inside reports, messages, SOAP cards, and 3D focus notes. |
| **5.5** | `Patient` → **Vault & ER → 28-Day Summary & ER Card** | Click **`Export .md`** on **28-Day Doctor Visit Summary** and **`Copy ER Info`** on **Digital ER Emergency Card**. | Printable/downloadable `.md` visit brief aggregating symptoms, meds, 3D pins, orders, and labs + ER wallet readiness. |
| **5.6** | `Patient` → **Today & Activity → Team & Consent** | Click **`Team & Consent`**, toggle ON **`Hospital Admin Upload-Only Drop-Box Mode`**, then switch to **Window 1 (`Hospital Admin`)** and refresh. | **PHI Drop-Box Mode:** Hospital Admin can still upload new files, while existing translated clinical reports are hidden (`403`) from non-clinical eyes and logged in `phi_audit_logs`. *(Toggle back OFF if continuing admin checks.)* |

---

## Use Case 6 — Approval-Gated OncoGuide AI, Family Room Isolation & Clinician Orders/Calculators

**Scenario:** Show how OncoGuide AI empowers patients without ever making unsupervised write changes, how Family coordination stays effortless and isolated, and how the Oncologist completes the clinical loop with BSA/CrCl calculators, cumulative dose ceilings, AI SOAP drafting, and surveillance scheduling.

### Step-by-Step Control & Demonstrated Features

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **6.1** | `Patient` → **OncoGuide AI Drawer** | Open **OncoGuide AI**, tap **`Missed Med?`**, then type: `"Log 500ml water, check comfort tips for nausea, and remind me daily at 8 PM to log my temperature"`. | Doctor-style empathetic guidance, verified `get_comfort_tips`, automated reminder creation (**Tasks** tab), and **Human-Approval Gate** (`pending_approval`) pausing `log_hydration` until the user clicks **`Approve`**. |
| **6.2** | `Family` (`arjun_fam`) → **Family Support** | Click **`Family Support`** -> confirm `Open Family & Friends Chat` aligns cleanly on row 1 -> enter `"Drive Vikram to Thursday 9 AM lab draw"`, category `Ride`, click **`Post Support Item`**, then click **`Claim Task`**. | Strict `family` UI isolation (no clinical tabs/alerts), **Particle Burst** on task claim, and balanced 7+5 Help Board layout (`HELP_UPDATED` WS event). |
| **6.3** | `Clinician` (`dr_kavya`) → **Clinician Desk → Calculators & Dose Ceilings** | Under **BSA & CrCl Calculators**, enter Weight `68` kg, Height `172` cm, Age `58`, SCr `1.45` mg/dL, Sex `Male` -> click **`Compute`**. Under **Cumulative Chemo Organ Safety Ceilings**, log `Oxaliplatin`, `85` mg/m², Cycle `2`. | Deterministic (zero-LLM) Mosteller **BSA** + Cockcroft-Gault **CrCl** renal dosing check + lifetime cumulative chemotherapy ceiling tracker (`ChemoDoseLog`). |
| **6.4** | `Clinician` → **Private SOAP Notes & Quick Orders** | Click **`✨ AI Draft`** -> review synthesized `S / O / A / P` draft (incorporating 3D pins, vitals, and lab flags) -> click **`Save Private SOAP Note`**. Then under **Quick Clinical Orders**, click **`⚡ -20% Dose Reduction + Renal/CXR`** and **`Issue Order`**. | AI-assisted clinician-only SOAP documentation (never visible to patient/family) + instant Clinical Order dispatch into the Clinical Room. |
| **6.5** | `Patient` → **Care Rooms → Peer Buddy** | Open **Care Rooms** -> click **`Peer Buddy`** in the sidebar to inspect same-cancer-type survivor matching options. | Safe 1-on-1 survivor support matching (`GET /api/care-circles/peer-buddies`). |

---

## Use Case 7 — Futuristic Global Oncology: NHS Release-Hold, Distress Thermometer, Digital Twin, Tumor Board & HL7 FHIR mCODE

**Scenario:** Hospital Admin uploads a sensitive pathology biopsy held for clinician review (`UK NHS Safeguard`), the patient completes a high-distress check-in (`0–10`) while inspecting their **Digital Twin Readiness** and exporting an **HL7 FHIR R4 `mCODE` Bundle**, and the Oncologist releases the report with a warm walkthrough note before publishing a **Virtual Tumor Board Consensus**.

| Step | Actor & Screen | Exact Actions to Take | Feature Demonstrated |
| :--- | :--- | :--- | :--- |
| **7.1** | `Hospital Admin` (`8005`) → **Batch Upload** | Upload a pathology report with **`Hold sensitive Pathology/Scan until Oncologist walkthrough (UK NHS Rule)`** checked. | UK NHS breaking-news protection (`🔒 Held for MD Walkthrough`) — blocks patient/caregiver raw biomarkers, Visit Brief flags, and file downloads (`403`). |
| **7.2** | `Patient` (`8001`) → **Today & Activity** | Inspect the **Patient Digital Twin Readiness** ring (`0–100`), click **`🔊 Read Brief`**, and click **`HL7 FHIR mCODE`** to preview & export the JSON bundle. | **Digital Twin Telemetry** + international **HL7 FHIR R4 mCODE** interoperability (`Patient`, `Condition`, `Observation`, `MedicationRequest`). |
| **7.3** | `Patient` (`8001`) → **1-Min Cancer Check-In** | Slide **Distress (0–10)** to **`8`**, tap distress factor chips (`Worry / Anxiety`, `Poor Sleep`), and submit. | **Psycho-Oncology Distress Thermometer** raising an immediate deterministic **AMBER** distress alert (`distress_score >= 7`) & updating Digital Twin band. |
| **7.4** | `Clinician` (`8004`) → **Clinician Desk** | Inspect full held biomarkers + Digital Twin telemetry, click **`Release to Patient`** with a walkthrough note, then click **`+ Tumor Board`** to publish multi-specialty consensus. | Closed-loop **NHS Release Walkthrough** unlocking Patient Vault & **TMC-Navya Virtual Tumor Board** synced to **Chronological Cancer Care Timeline**. |

---

## 9. Ready-to-Upload Sample Clinical Reports (Copy & Save)

Save either snippet as a `.txt` file on your desktop to upload live during demos:

### Sample 1: `Liver_CT_Scan_Report.txt` (For Use Case 1)

```text
REGIONAL ONCOLOGY CENTRE — TRIPHASIC ABDOMINAL CT REPORT
Patient: Vikram Sen | Diagnosis: Hepatocellular Carcinoma (Stage II)
Date: December 17, 2026

IMAGING FINDINGS:
- Primary hypervascular arterial-enhancing mass in the right hepatic lobe (Segment VI), measuring 3.4 cm with venous washout.
- Left hepatic lobe and gallbladder biliary tree are unremarkable without biliary ductal dilation.
- No ascites or extrahepatic lymphadenopathy.

LABORATORY CORRELATION:
- AST: 68 U/L
- ALT: 74 U/L
- Bilirubin: 1.9 mg/dL
- Creatinine: 1.1 mg/dL
```

### Sample 2: `Cycle3_CBC_Panel.txt` (For Use Case 5)

```text
ONCOLOGY LABS — PRE-CHEMO COMPLETE BLOOD COUNT (CBC)
Patient: Vikram Sen | Cycle 3 Pre-Infusion Panel

HEMATOLOGY RESULTS:
- WBC: 2.1 x10^9/L (Low)
- ANC: 0.9 x10^9/L (Moderate Neutropenia)
- Hemoglobin: 9.8 g/dL (Low)
- Platelets: 105 x10^9/L (Low)
- Creatinine: 1.45 mg/dL (Mildly Elevated)
```

---

## 10. Pre-Demo Verification Checklist

Run these 3 commands right before presenting to confirm zero syntax issues, healthy containers, and all **52 automated tests** passing:

```powershell
# 1. Confirm Docker containers & endpoints are healthy
docker compose ps
curl.exe -s http://localhost:8000/api/health
curl.exe -sk https://localhost:8443/api/health

# 2. Verify frontend JS & backend Python compilation
Get-ChildItem frontend\js -Filter *.js | ForEach-Object { node --check $_.FullName }
.\.venv\Scripts\python.exe -m compileall -q backend scripts

# 3. Run full 52-test regression suite
.\.venv\Scripts\pytest.exe backend/tests -q --tb=short
```

> **Quick Demo Hygiene Tip:** Hard-refresh (`Ctrl+Shift+R`) after updates, keep `docker compose` running (`--workers 1` for WebSocket consistency), and use `https://<HOST_LAN_IP>:8443` when demoing microphone dictation or camera WebRTC calls from a phone.
