# OncoCircle AI — 5-Minute Live Demo Script

Run once before presenting to pre-populate 5 days of check-ins, meds, Nadir cycle, and room isolation:

- **Docker stack (default):**

```powershell
docker compose exec -T backend python scripts/seed_demo.py
```

- **Host Uvicorn (no Docker):**

```powershell
.\.venv\Scripts\python.exe scripts\seed_demo.py
```

## Demo Accounts (Password for all: `DemoPass123!`)

- **Desktop Browser 1 (Normal Window):** `maya` (Patient — Day 10 AC-T Nadir)
- **Desktop Browser 2 (Incognito Window):** `mark` (Caregiver) or `dr_rao` (Oncologist)
- **Mobile Phone (`https://<HOST_LAN_IP>:8443` or `cloudflared`):** `liam` (Family Friend — isolated strictly to Family Room) or `maya` (for mobile Big-Tap + Dictation)

---

### Minute 1 — Today & Activity + Immunity Watch (Browser 1: `maya`)

1. Point out the **Today & Activity** Bento HUD:
   - Hydration ring sits at `25%` (`500 / 2000 ml`). Click **`+250 ml`** -> ring smoothly animates to `38%`.
   - Middle card shows **AC-T · Cycle 2/4 · Day 10 of 21** + amber **Low-Immunity Watch (Days 7–14)** banner.
   - Right card lists **Ondansetron 8 mg** (`Pending`).

### Minute 2 — Care Rooms, Big Tap & Caregiver Proxy (Browsers 1 & 2)

1. Switch Browser 1 (`maya`) to **Care Rooms** -> click **Maya Lin's Clinical Room**.
   - Toggle **Big Tap** in header (`>= 48px` buttons for chemo neuropathy), tap **`+250ml Water`** inline, and show the pinned **Patient Status Banner**.
   - On HTTPS mobile, tap **`Dictate`** for hands-free voice-to-text.
2. In Browser 2 (`mark`), check **`Post on behalf of patient`** above the composer and send:
   *"Maya drank ginger tea and resting nicely this afternoon."*
   -> Shows crisp white-on-teal **Caregiver Proxy** attribution pill.

### Minute 3 — Room Isolation & Help Board (Phone: `liam`)

1. Open **Care Rooms** on Phone as `liam` (Family Friend):
   - Point out `liam` **only sees `Maya Lin's Family & Friends`** — zero Clinical Room history, zero **Vault & ER** medical access.
   - Tap **Help Board** -> click **Claim Task** on *"Ride to Tuesday 9:00 AM Oncology Clinic"*.

### Minute 4 — Lab Translator, 28-Day Visit Brief & Human-Gated AI (`maya`)

1. Switch Browser 1 (`maya`) to **Vault & ER**:
   - Point out **Digital ER Emergency Card** showing **NADIR LOW IMMUNITY WINDOW**, allergies (`Penicillin, Latex`), and ER contact (`Mark Lin · +1-555-0199`).
   - Show the **28-Day Doctor Visit Summary** already populated from 5 days of check-ins + smart appointment questions.
   - Click **Upload Lab / Pathology PDF** -> upload `docs/sample_cbc_report.txt` -> biomarker pills (`WBC`, `ANC`, `Hemoglobin`, `Platelets`) + plain-English explanation + *"No Diagnosis"* guardrail appear immediately.
2. Open **OncoGuide AI**:
   - Click **Visit Brief** for an instant doctor-ready summary.
   - Ask: *"Send a message to Maya Lin's Clinical Room saying resting well today"* -> pauses cleanly at **`Approve & Send` / `Reject`** human approval gate.

### Minute 5 — Automatic Neutropenic Fever Safety Alert (`maya` -> `mark`/`dr_rao`)

1. In Browser 1 (`maya`), type in **Clinical Room**:
   `Having chills and a fever of 101`
2. Watch the deterministic **Safety Engine** fire a full-width **RED Emergency Alert Banner** live across both `maya` and `mark`/`dr_rao` via WebSocket, with 1-tap **Video Consult**, **Acknowledge**, and **Resolve**.
