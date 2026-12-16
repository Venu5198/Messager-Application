# OncoCircle AI — Quick Walkthrough Guide

> For the full architectural specification, all **5 roles**, Unified 3D Multi-Organ Atlas, **18 OncoGuide AI tools**, **11 Craft micro-interactions**, and step-by-step live demo playbook, see **[../COMPLETE_APPLICATION_GUIDE.md](../COMPLETE_APPLICATION_GUIDE.md)**.

This quick guide summarizes OncoCircle AI from first registration to daily symptom monitoring, family coordination, red-flag safety alerts, and oncology appointment prep.

---

## Real-World Example: Maya's Care Circle

Follow four users sharing the same local LAN / Wi-Fi server:

| User | Role | Responsibility |
| :--- | :--- | :--- |
| **Maya** (`patient`) | Patient (`Breast Cancer`, `Stage II`, `AC-T`) | Daily 1-Min Check-In, hydration & med logging, Care Rooms, Voice Dictation, Big-Tap Neuropathy Mode |
| **Mark** (`caregiver`) | Spouse / Primary Caregiver | Monitors hydration & Red Flags, posts Caregiver Proxy updates when Maya sleeps, coordinates Family Help Board |
| **Dr. Rao** (`clinician`) | Oncologist | Participates in Clinical Room only, reviews 28-Day Visit Summaries & translated lab PDFs, receives urgent alerts |
| **Sara** (`patient`) | Peer Buddy (`Breast Cancer`) | 1-on-1 encouragement and side-effect tips in a private Peer Buddy room |

---

## Step 1: Role-Based Account & ER Setup (`/login`)

1. Open `http://localhost:8000` (or `https://<HOST_LAN_IP>:8443` on mobile Chrome for encrypted mic/video permissions).
2. Switch to **Create Account** and choose **Patient**, **Caregiver**, or **Clinician**.
3. For **Patients**, expand **Patient Care & ER Setup** (Cancer Type, Stage, Drug Allergies, Emergency Contact Name & Phone) — this initializes the Care Circle automatically upon signup.

![Role-Based Registration Screen](screenshots/onco_guide_01_register_roles.png)

---

## Step 2: Link Care Team & Structured Care Rooms

1. Click **Team & Consent** in the top header card of **Today & Activity**.
2. Link registered **Caregivers** and **Clinicians** and configure patient PHI consent toggles (`caregiver_reports`, `caregiver_symptoms`, `caregiver_meds`).
3. OncoCircle automatically isolates messaging into focused rooms:
   - **Clinical Room** — Maya, Mark, and Dr. Rao (medical updates, triage alerts, clinical notes).
   - **Family & Friends Room** — Supportive check-ins plus the **Help Request Board**.
   - **Peer Buddy Chat** — Tap **Peer Buddy** in the Care Rooms sidebar to connect 1-on-1 with Sara.

---

## Step 3: Daily Routine in **Today & Activity**

![Today & Activity Bento Dashboard](screenshots/v2_01_today_activity.png)

1. **Daily Activity & Hydration Ring:** Tap **`+250 ml`** / **`+500 ml`** or **`+ Activity`** (steps, walking minutes, sleep, nutrition).
2. **Cycle & Immunity Watch:** Click **`+ Cycle`** to set regimen, length, and start date. During **Days 7–14** post-chemo, the amber **Low-Immunity Watch (Nadir)** banner activates automatically.
3. **1-Min Cancer Check-In:** Set Temp (°C), Energy, Pain, Nausea, Neuropathy sliders, and cancer-specific question chips -> auto-computes triage severity (`Green`, `Amber`, or `Red`).
4. **Today's Meds & Comfort Tips:** Click **`+ Medication`** (local reminder times) and **Mark Taken**; **Verified Comfort Tips** dynamically match logged symptoms with supportive, non-medical guidance.

---

## Step 4: Everyday Messaging in **Care Rooms**

![Structured Care Rooms & Family Help Request Board](screenshots/v2_02_care_rooms_help_board.png)

1. **Status Broadcast Banner:** Set a pinned update (*"Resting after chemo until 6 PM — texts welcome"*) across rooms so family doesn't call repeatedly.
2. **Inline Chat Quick-Logs:** Tap **`+250ml Water`**, **`+ Took Med`**, or **`+ Pain 1-10`** right above the message composer.
3. **Caregiver Proxy Posting:** Mark can check **`Post on behalf of patient`** when Maya is resting; outgoing bubbles display a clear attribution pill.
4. **Family Help Request Board:** Click **Help Board** inside Family & Friends Room to post and 1-tap claim rides, meals, or grocery runs.
5. **Big-Tap & Dictation:** Enable **`Big Tap`** for larger `>= 48px` buttons and **`Dictate`** for hands-free voice-to-text on HTTPS/LAN.

![Mobile Responsive Big-Tap Layout](screenshots/v2_04_mobile_big_tap.png)

---

## Step 5: Automatic Red-Flag Safety Alerts & Emergency SOS

- Logging a fever `>= 38.0°C (100.4°F)`, typing urgent red-flag symptoms in Clinical Room chat, or tapping the red **`SOS`** navbar pill raises an immediate WebSocket **Emergency SOS Banner** and queue item.
- Caregivers/clinicians can launch a **Video Consult** directly or click **Acknowledge** -> **Resolve**.

---

## Step 6: Doctor Visit Prep & **Vault & ER** + **OncoGuide AI**

![Vault & ER Emergency Card, 28-Day Summary & Lab Translator](screenshots/v2_03_vault_er.png)

1. **Digital ER Emergency Card:** Displays diagnosis, Nadir immunity status, allergies, medications, oncologist contacts, and emergency phone, with **Edit ER Info** and **Copy ER Info**.
2. **28-Day Doctor Visit Summary:** Aggregates 28 days of check-ins, pain/fatigue averages, med adherence %, peak temperature, and smart oncologist questions (**Copy Visit Brief**).
3. **Lab & Pathology Report Translator Vault:** Upload CBC/CMP/pathology PDFs or text reports to extract flagged biomarkers (`WBC`, `ANC`, `Hgb`, `Platelets`) alongside plain-English explanations and strict *"No Diagnosis"* guardrails.
4. **OncoGuide AI:** Ask questions across authorized Care Rooms, inspect Memories/Tasks, or adjust tool approval settings.
