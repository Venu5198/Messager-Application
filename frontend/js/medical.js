/* OncoCircle AI — Calm Biometric HUD, Symptom Triage, Meds, Reports & Emergency SOS */
window.LanApp = window.LanApp || {};

(function (ns) {
  let circles = [];
  let activeCircleId = null;
  let hudState = { cycles: [], symptoms: [], meds: [], reports: [], alerts: [] };
  let activeSosAlert = null;
  let hudVisible = true;

  function activeCircle() {
    return circles.find((c) => c.id === activeCircleId) || circles[0] || null;
  }

  function setMode(mode) {
    hudVisible = mode === "hud";
    const hudEl = document.getElementById("medical-hud-view");
    const chatEl = document.getElementById("chat-active");
    const emptyEl = document.getElementById("empty-chat");
    const hudBtn = document.getElementById("mode-hud-btn");
    const chatBtn = document.getElementById("mode-chat-btn");
    const shell = document.getElementById("app-shell");

    if (hudBtn) hudBtn.classList.toggle("active", hudVisible);
    if (chatBtn) chatBtn.classList.toggle("active", !hudVisible);

    if (hudVisible) {
      if (hudEl) hudEl.classList.remove("hidden");
      if (chatEl) chatEl.classList.add("hidden");
      if (emptyEl) emptyEl.classList.add("hidden");
      if (shell) shell.classList.add("mobile-chat-open");
      refreshHud();
    } else {
      if (hudEl) hudEl.classList.add("hidden");
      const conv = ns.chat.getActiveConversation();
      if (conv && chatEl) {
        chatEl.classList.remove("hidden");
        if (emptyEl) emptyEl.classList.add("hidden");
      } else if (emptyEl) {
        emptyEl.classList.remove("hidden");
      }
    }
  }

  async function refreshHud() {
    const hudEl = document.getElementById("medical-hud-view");
    if (!hudEl) return;
    try {
      circles = await ns.api.get("/api/care-circles/me");
    } catch (err) {
      hudEl.innerHTML = `<div class="error-banner">${ns.api.escapeHtml(err.message)}</div>`;
      return;
    }

    if (!circles.length) {
      const me = ns.chat.getCurrentUser();
      hudEl.innerHTML = `
        <div class="hud-card" style="max-width:560px;margin:20px auto;">
          <div class="hud-card-header">
            <h3 class="hud-card-title">Welcome to OncoCircle AI (${ns.api.escapeHtml(me?.role || "member")})</h3>
          </div>
          <p style="margin:0;color:var(--text-secondary);">No patient Care Circle is linked to your account yet. Create your own Care Circle or ask a patient/clinician to add your username.</p>
          <button type="button" id="create-first-circle-btn" class="btn btn-primary">Initialize Care Circle</button>
        </div>
      `;
      document.getElementById("create-first-circle-btn")?.addEventListener("click", async () => {
        try {
          const c = await ns.api.post("/api/care-circles", {});
          circles = [c];
          activeCircleId = c.id;
          refreshHud();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
      return;
    }

    if (!activeCircleId || !circles.some((c) => c.id === activeCircleId)) {
      activeCircleId = circles[0].id;
    }
    const c = activeCircle();
    const [cycles, symptoms, meds, reports, alerts] = await Promise.all([
      ns.api.get(`/api/care-circles/${c.id}/cycles`).catch(() => []),
      ns.api.get(`/api/care-circles/${c.id}/symptoms?limit=14`).catch(() => []),
      ns.api.get(`/api/care-circles/${c.id}/medications`).catch(() => []),
      ns.api.get(`/api/care-circles/${c.id}/reports`).catch(() => []),
      ns.api.get("/api/triage-alerts?only_open=true").catch(() => []),
    ]);
    hudState = { cycles, symptoms, meds, reports, alerts };
    renderSosBanner();
    renderHud(c);
  }

  function renderSosBanner() {
    const banner = document.getElementById("sos-live-banner");
    const txt = document.getElementById("sos-banner-text");
    if (!banner || !txt) return;
    const openUrgent = (hudState.alerts || []).find((a) => a.severity === "red" && a.status !== "resolved") || activeSosAlert;
    if (!openUrgent || openUrgent.status === "resolved") {
      banner.classList.add("hidden");
      return;
    }
    activeSosAlert = openUrgent;
    txt.innerHTML = `<strong>🚨 ${ns.api.escapeHtml(openUrgent.title)}</strong> — ${ns.api.escapeHtml(openUrgent.details || "Immediate attention requested")} <em>(${ns.api.escapeHtml(openUrgent.status)})</em>`;
    banner.classList.remove("hidden");
  }

  function buildSparkline(logs) {
    if (!logs || logs.length < 2) return `<div style="font-size:0.78rem;color:var(--text-muted);">Log 2+ check-ins to visualize 7-day pain &amp; fatigue trend.</div>`;
    const recent = logs.slice(0, 7).reverse();
    const w = 260;
    const h = 48;
    const pts = (key) =>
      recent
        .map((r, idx) => {
          const x = Math.round((idx / (recent.length - 1)) * (w - 16) + 8);
          const y = Math.round(h - 6 - ((r[key] || 0) / 10) * (h - 14));
          return `${x},${y}`;
        })
        .join(" ");
    return `
      <div style="display:flex;flex-direction:column;gap:4px;">
        <div style="font-size:0.74rem;color:var(--text-muted);">Recent Pain (cyan) &amp; Fatigue (amber) Trend</div>
        <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:50px;background:var(--bg-hover);border-radius:10px;">
          <polyline fill="none" stroke="var(--accent)" stroke-width="2.5" stroke-linecap="round" points="${pts("pain_score")}" />
          <polyline fill="none" stroke="var(--triage-amber)" stroke-width="2" stroke-dasharray="3 3" stroke-linecap="round" points="${pts("fatigue_score")}" />
        </svg>
      </div>
    `;
  }

  function renderCycleRing(cycle) {
    if (!cycle) {
      return `
        <div style="color:var(--text-muted);font-size:0.86rem;">No active chemo/radiation cycle added yet.</div>
      `;
    }
    const pct = Math.min(100, Math.round((cycle.cycle_day / Math.max(1, cycle.cycle_length_days)) * 100));
    const r = 34;
    const circ = 2 * Math.PI * r;
    const dash = ((100 - pct) / 100) * circ;
    return `
      <div class="cycle-ring-wrap">
        <svg width="86" height="86" viewBox="0 0 86 86" style="flex-shrink:0;">
          <circle cx="43" cy="43" r="${r}" fill="none" stroke="var(--border)" stroke-width="7"/>
          <circle cx="43" cy="43" r="${r}" fill="none" stroke="var(--accent)" stroke-width="7"
            stroke-linecap="round" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dash.toFixed(1)}"
            transform="rotate(-90 43 43)"/>
          <text x="43" y="40" text-anchor="middle" fill="var(--text-primary)" font-size="13" font-weight="700">Day ${cycle.cycle_day}</text>
          <text x="43" y="54" text-anchor="middle" fill="var(--text-muted)" font-size="10">of ${cycle.cycle_length_days}</text>
        </svg>
        <div style="display:flex;flex-direction:column;gap:4px;">
          <div style="font-weight:700;">${ns.api.escapeHtml(cycle.regimen_name)}</div>
          <div style="font-size:0.8rem;color:var(--text-secondary);">
            <span class="role-pill">${ns.api.escapeHtml(cycle.modality)}</span>
            Cycle ${cycle.cycle_number} of ${cycle.total_cycles}
          </div>
          ${cycle.location ? `<div style="font-size:0.78rem;color:var(--text-muted);">📍 ${ns.api.escapeHtml(cycle.location)}</div>` : ""}
        </div>
      </div>
    `;
  }

  function renderHud(circle) {
    const hudEl = document.getElementById("medical-hud-view");
    const me = ns.chat.getCurrentUser();
    const esc = ns.api.escapeHtml;
    const activeCycle = hudState.cycles.find((cy) => cy.status === "active") || hudState.cycles[0] || null;
    const latestSym = hudState.symptoms[0] || null;
    const triageClass = latestSym ? latestSym.triage_level : "green";

    const circleOptions = circles
      .map((c) => `<option value="${c.id}" ${c.id === circle.id ? "selected" : ""}>${esc(c.patient?.display_name || "Patient")}${c.cancer_type ? ` — ${esc(c.cancer_type)}` : ""}</option>`)
      .join("");

    const alertsHtml = hudState.alerts.length
      ? hudState.alerts
          .map(
            (a) => `
          <div class="alert-row">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <span class="triage-badge ${a.severity}">${esc(a.severity)} · ${esc(a.source_type)}</span>
              <span style="font-size:0.75rem;color:var(--text-muted);">${esc(a.status)}</span>
            </div>
            <div style="font-weight:600;font-size:0.88rem;">${esc(a.title)}</div>
            <div style="font-size:0.8rem;color:var(--text-secondary);">${esc(a.details || "")}</div>
            <div style="display:flex;gap:6px;flex-wrap:wrap;margin-top:4px;">
              ${a.status === "open" ? `<button type="button" class="btn btn-secondary alert-ack-btn" data-id="${a.id}" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Acknowledge</button>` : ""}
              <button type="button" class="btn btn-primary alert-resolve-btn" data-id="${a.id}" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Resolve</button>
            </div>
          </div>`
          )
          .join("")
      : `<div style="font-size:0.84rem;color:var(--text-muted);">No open red or amber triage alerts. All monitored signs are stable.</div>`;

    const medsHtml = hudState.meds.length
      ? hudState.meds
          .map(
            (m) => `
          <div class="med-row">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <div>
                <strong>${esc(m.name)}</strong> <span style="font-size:0.8rem;color:var(--text-secondary);">${esc(m.dosage)}</span>
                ${m.is_critical ? `<span class="triage-badge amber" style="margin-left:4px;">Critical</span>` : ""}
              </div>
              <span class="triage-badge ${m.taken_today ? "green" : "amber"}">${m.taken_today ? "Taken" : "Pending"}</span>
            </div>
            <div style="font-size:0.76rem;color:var(--text-muted);">Schedule: ${esc((m.schedule_times || []).join(", "))}${m.instructions ? ` · ${esc(m.instructions)}` : ""}</div>
            <div style="display:flex;gap:6px;margin-top:2px;">
              <button type="button" class="btn btn-primary med-log-btn" data-id="${m.id}" data-status="taken" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">✓ Mark Taken</button>
              <button type="button" class="btn btn-secondary med-log-btn" data-id="${m.id}" data-status="skipped" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Skip</button>
            </div>
          </div>`
          )
          .join("")
      : `<div style="font-size:0.84rem;color:var(--text-muted);">No medications configured yet.</div>`;

    const reportsHtml = hudState.reports.length
      ? hudState.reports
          .map(
            (r) => `
          <div class="report-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <div>
                <strong>${esc(r.title)}</strong>
                <span class="role-pill" style="margin-left:6px;">${esc(r.category)}</span>
              </div>
              <button type="button" class="btn btn-secondary report-dl-btn" data-id="${r.id}" data-name="${esc(r.original_filename)}" style="min-height:30px;padding:3px 10px;font-size:0.76rem;">Download</button>
            </div>
            ${r.biomarkers && r.biomarkers.length ? `<div class="biomarker-grid">${r.biomarkers.map((b) => `<span class="biomarker-pill ${esc(b.flag)}">${esc(b.name)}: ${b.value} ${esc(b.unit)} (${esc(b.flag)})</span>`).join("")}</div>` : ""}
            ${r.ai_plain_summary ? `<div style="font-size:0.81rem;color:var(--text-secondary);line-height:1.45;">${esc(r.ai_plain_summary)}</div>` : ""}
            ${r.doctor_questions && r.doctor_questions.length ? `<details style="font-size:0.78rem;"><summary style="cursor:pointer;color:var(--accent);font-weight:600;">Suggested Questions for Oncologist (${r.doctor_questions.length})</summary><ul style="margin:6px 0 0;padding-left:18px;">${r.doctor_questions.map((q) => `<li>${esc(q)}</li>`).join("")}</ul></details>` : ""}
            <div class="clinical-disclaimer">${esc(r.disclaimer)}</div>
          </div>`
          )
          .join("")
      : `<div style="font-size:0.84rem;color:var(--text-muted);">Upload bloodwork (CBC/CMP), pathology, or imaging PDFs to extract biomarkers and plain-language summaries.</div>`;

    hudEl.innerHTML = `
      <div class="hud-topbar">
        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
          <button type="button" id="hud-mobile-back-btn" class="icon-btn mobile-back-btn" aria-label="Back to sidebar">←</button>
          <div>
            <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
              <strong style="font-size:1.02rem;">${esc(circle.patient?.display_name || "Care Circle")}</strong>
              <span class="role-pill">${esc(me?.role || "patient")}</span>
              <span class="triage-badge ${triageClass}">Triage: ${esc(triageClass)}</span>
            </div>
            <div style="font-size:0.78rem;color:var(--text-muted);margin-top:2px;">
              ${circle.cancer_type ? `${esc(circle.cancer_type)}${circle.stage ? ` · ${esc(circle.stage)}` : ""}` : "Oncology Care Circle Active"}
              · Team: ${circle.caregivers.length} Caregiver(s), ${circle.clinicians.length} Clinician(s)
            </div>
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          ${circles.length > 1 ? `<select id="hud-circle-select" class="input" style="width:auto;padding:6px 10px;font-size:0.82rem;">${circleOptions}</select>` : ""}
          <button type="button" id="hud-open-chat-btn" class="btn btn-secondary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">💬 Care Chat</button>
          <button type="button" id="hud-team-btn" class="btn btn-secondary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">👥 Team &amp; Consent</button>
          <button type="button" id="hud-ai-btn" class="btn btn-primary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">✨ OncoGuide AI</button>
        </div>
      </div>

      <div class="hud-grid">
        <article class="hud-card">
          <div class="hud-card-header">
            <h3 class="hud-card-title">🩺 Treatment Cycle &amp; Regimen</h3>
            <button type="button" id="hud-add-cycle-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">+ Cycle</button>
          </div>
          ${renderCycleRing(activeCycle)}
          ${buildSparkline(hudState.symptoms)}
        </article>

        <article class="hud-card">
          <div class="hud-card-header">
            <h3 class="hud-card-title">🚨 Clinical Triage &amp; SOS Queue</h3>
            <span class="role-pill">${hudState.alerts.length} Open</span>
          </div>
          ${alertsHtml}
        </article>

        <article class="hud-card">
          <div class="hud-card-header">
            <h3 class="hud-card-title">🌡️ 20-Second Symptom Check-In</h3>
            <span style="font-size:0.74rem;color:var(--text-muted);">Deterministic Triage</span>
          </div>
          <form id="symptom-checkin-form" style="display:flex;flex-direction:column;gap:10px;">
            <div class="vitals-grid">
              <div>
                <label for="sym-temp" style="font-size:0.74rem;color:var(--text-muted);">Temp (°C)</label>
                <input id="sym-temp" class="input" type="number" step="0.1" min="33" max="43" placeholder="36.8" />
              </div>
              <div>
                <label for="sym-spo2" style="font-size:0.74rem;color:var(--text-muted);">SpO2 (%)</label>
                <input id="sym-spo2" class="input" type="number" min="50" max="100" placeholder="98" />
              </div>
              <div>
                <label for="sym-hr" style="font-size:0.74rem;color:var(--text-muted);">Heart Rate</label>
                <input id="sym-hr" class="input" type="number" min="30" max="240" placeholder="76" />
              </div>
            </div>
            <label class="slider-row"><span>Pain</span><input id="sym-pain" type="range" min="0" max="10" value="1" /><strong id="sym-pain-v">1</strong></label>
            <label class="slider-row"><span>Nausea</span><input id="sym-nausea" type="range" min="0" max="10" value="0" /><strong id="sym-nausea-v">0</strong></label>
            <label class="slider-row"><span>Fatigue</span><input id="sym-fatigue" type="range" min="0" max="10" value="2" /><strong id="sym-fatigue-v">2</strong></label>
            <label class="slider-row"><span>Neuropathy</span><input id="sym-neuro" type="range" min="0" max="10" value="0" /><strong id="sym-neuro-v">0</strong></label>
            <div class="flag-chips" id="sym-flags">
              <button type="button" class="flag-chip" data-flag="fever">Fever / Chills</button>
              <button type="button" class="flag-chip" data-flag="shortness_of_breath">Shortness of Breath</button>
              <button type="button" class="flag-chip" data-flag="chest_pain">Chest Pain</button>
              <button type="button" class="flag-chip" data-flag="bleeding">Bleeding</button>
              <button type="button" class="flag-chip" data-flag="uncontrolled_vomiting">Severe Vomiting</button>
            </div>
            <input id="sym-notes" class="input" maxlength="500" placeholder="Notes (appetite, mouth sores, dizziness)..." />
            <button type="submit" class="btn btn-primary btn-full">Submit Daily Check-In</button>
          </form>
        </article>

        <article class="hud-card">
          <div class="hud-card-header">
            <h3 class="hud-card-title">💊 Medications &amp; Adherence</h3>
            <button type="button" id="hud-add-med-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">+ Medication</button>
          </div>
          ${medsHtml}
        </article>
      </div>

      <article class="hud-card">
        <div class="hud-card-header">
          <h3 class="hud-card-title">📄 Medical Reports Vault &amp; AI Plain-Language Explainer</h3>
          <button type="button" id="hud-upload-report-btn" class="btn btn-primary" style="min-height:34px;padding:5px 12px;font-size:0.8rem;">Upload Lab / Pathology PDF</button>
        </div>
        ${reportsHtml}
      </article>
    `;

    bindHudListeners(circle);
  }

  function bindHudListeners(circle) {
    document.getElementById("hud-mobile-back-btn")?.addEventListener("click", () => {
      document.getElementById("app-shell")?.classList.remove("mobile-chat-open");
    });

    document.getElementById("hud-circle-select")?.addEventListener("change", (e) => {
      activeCircleId = e.target.value;
      refreshHud();
    });

    document.getElementById("hud-open-chat-btn")?.addEventListener("click", async () => {
      if (circle.primary_conversation_id) {
        setMode("chat");
        await ns.chat.selectConversation(circle.primary_conversation_id);
      } else {
        setMode("chat");
      }
    });

    document.getElementById("hud-ai-btn")?.addEventListener("click", () => {
      ns.agent.openPanel(circle.primary_conversation_id || null);
    });

    document.getElementById("hud-team-btn")?.addEventListener("click", () => openTeamModal(circle));
    document.getElementById("hud-add-cycle-btn")?.addEventListener("click", () => openAddCycleModal(circle));
    document.getElementById("hud-add-med-btn")?.addEventListener("click", () => openAddMedModal(circle));
    document.getElementById("hud-upload-report-btn")?.addEventListener("click", () => openUploadReportModal(circle));

    [
      ["sym-pain", "sym-pain-v"],
      ["sym-nausea", "sym-nausea-v"],
      ["sym-fatigue", "sym-fatigue-v"],
      ["sym-neuro", "sym-neuro-v"],
    ].forEach(([inId, outId]) => {
      const inp = document.getElementById(inId);
      const out = document.getElementById(outId);
      if (inp && out) inp.addEventListener("input", () => (out.textContent = inp.value));
    });

    document.querySelectorAll("#sym-flags .flag-chip").forEach((btn) => {
      btn.addEventListener("click", () => btn.classList.toggle("selected"));
    });

    document.getElementById("symptom-checkin-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const flags = Array.from(document.querySelectorAll("#sym-flags .flag-chip.selected")).map((b) => b.dataset.flag);
      const tVal = document.getElementById("sym-temp").value;
      const sVal = document.getElementById("sym-spo2").value;
      const hVal = document.getElementById("sym-hr").value;
      try {
        const res = await ns.api.post("/api/symptoms", {
          care_circle_id: circle.id,
          temperature_c: tVal ? parseFloat(tVal) : null,
          spo2: sVal ? parseInt(sVal, 10) : null,
          heart_rate: hVal ? parseInt(hVal, 10) : null,
          pain_score: parseInt(document.getElementById("sym-pain").value, 10),
          nausea_score: parseInt(document.getElementById("sym-nausea").value, 10),
          fatigue_score: parseInt(document.getElementById("sym-fatigue").value, 10),
          neuropathy_score: parseInt(document.getElementById("sym-neuro").value, 10),
          red_flags: flags,
          notes: document.getElementById("sym-notes").value.trim() || null,
        });
        ns.notify.toast(
          res.urgent_guidance || `Check-in saved (Triage: ${res.triage_level.toUpperCase()})`,
          res.triage_level === "red" ? "error" : res.triage_level === "amber" ? "info" : "success",
          5500
        );
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    document.querySelectorAll(".med-log-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.api.post(`/api/medications/${btn.dataset.id}/log`, { status: btn.dataset.status });
          ns.notify.toast(`Medication marked ${btn.dataset.status}`, "success");
          refreshHud();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });

    document.querySelectorAll(".alert-ack-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.api.post(`/api/alerts/${btn.dataset.id}/acknowledge`, {});
          ns.notify.toast("Alert acknowledged", "success");
          refreshHud();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });

    document.querySelectorAll(".alert-resolve-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.api.post(`/api/alerts/${btn.dataset.id}/resolve`, { note: "Reviewed by care circle" });
          ns.notify.toast("Alert resolved", "success");
          activeSosAlert = null;
          refreshHud();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });

    document.querySelectorAll(".report-dl-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          const token = ns.api.getToken();
          const res = await fetch(`/api/reports/${btn.dataset.id}/download`, {
            headers: token ? { Authorization: `Bearer ${token}` } : {},
          });
          if (!res.ok) throw new Error("Download failed");
          const blob = await res.blob();
          const url = URL.createObjectURL(blob);
          const a = document.createElement("a");
          a.href = url;
          a.download = btn.dataset.name || "report";
          a.click();
          URL.revokeObjectURL(url);
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });
  }

  function openSosModal() {
    const c = activeCircle();
    if (!c) {
      ns.notify.toast("Create or join a Care Circle first", "info");
      return;
    }
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header">
        <h3 style="color:var(--triage-red);margin:0;">🚨 Trigger Oncology Emergency SOS</h3>
        <button type="button" class="icon-btn" id="sos-close">✕</button>
      </div>
      <p style="font-size:0.86rem;color:var(--text-secondary);">Alerts all linked Caregivers and Clinicians immediately with your latest vitals snapshot.</p>
      <div class="flag-chips" id="sos-tag-list" style="margin-bottom:10px;">
        <button type="button" class="flag-chip selected" data-tag="High Fever">High Fever</button>
        <button type="button" class="flag-chip" data-tag="Breathing Trouble">Breathing Trouble</button>
        <button type="button" class="flag-chip" data-tag="Severe Pain">Severe Pain</button>
        <button type="button" class="flag-chip" data-tag="Dizziness / Fall">Dizziness / Fall</button>
      </div>
      <input id="sos-reason" class="input" maxlength="280" value="Urgent help needed — please check in or start video consult." style="margin-bottom:12px;" />
      <button type="button" id="sos-confirm-btn" class="sos-btn" style="width:100%;min-height:46px;font-size:0.95rem;">SEND EMERGENCY SOS NOW</button>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("sos-close").onclick = () => backdrop.classList.add("hidden");
    card.querySelectorAll(".flag-chip").forEach((b) => b.addEventListener("click", () => b.classList.toggle("selected")));
    document.getElementById("sos-confirm-btn").onclick = async () => {
      const tags = Array.from(card.querySelectorAll(".flag-chip.selected")).map((b) => b.dataset.tag);
      const reason = document.getElementById("sos-reason").value.trim() || "Urgent SOS";
      try {
        await ns.api.post("/api/sos", { care_circle_id: c.id, reason, tags });
        backdrop.classList.add("hidden");
        ns.notify.toast("Emergency SOS sent to your Care Circle", "error", 5000);
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
  }

  function openAddCycleModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header"><h3>Add Treatment Cycle</h3><button type="button" class="icon-btn" id="cy-close">✕</button></div>
      <form id="cy-form">
        <div class="form-group"><label>Modality</label><select id="cy-mod" class="input"><option value="chemotherapy">Chemotherapy</option><option value="radiation">Radiation</option><option value="immunotherapy">Immunotherapy</option><option value="targeted">Targeted Therapy</option><option value="followup">Follow-Up</option></select></div>
        <div class="form-group"><label>Regimen Name</label><input id="cy-reg" class="input" required placeholder="e.g. FOLFOX, AC-T, Pembrolizumab" /></div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:12px;">
          <div><label style="font-size:0.78rem;">Cycle #</label><input id="cy-num" class="input" type="number" min="1" value="1" /></div>
          <div><label style="font-size:0.78rem;">Total</label><input id="cy-tot" class="input" type="number" min="1" value="6" /></div>
          <div><label style="font-size:0.78rem;">Length (d)</label><input id="cy-len" class="input" type="number" min="1" value="21" /></div>
        </div>
        <div class="form-group"><label>Clinic / Location</label><input id="cy-loc" class="input" placeholder="e.g. Oncology Daycare Ward B" /></div>
        <button type="submit" class="btn btn-primary btn-full">Save Cycle</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("cy-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("cy-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        await ns.api.post(`/api/care-circles/${circle.id}/cycles`, {
          modality: document.getElementById("cy-mod").value,
          regimen_name: document.getElementById("cy-reg").value.trim(),
          cycle_number: parseInt(document.getElementById("cy-num").value, 10),
          total_cycles: parseInt(document.getElementById("cy-tot").value, 10),
          cycle_length_days: parseInt(document.getElementById("cy-len").value, 10),
          location: document.getElementById("cy-loc").value.trim() || null,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast("Treatment cycle added", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
  }

  function openAddMedModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header"><h3>Add Medication</h3><button type="button" class="icon-btn" id="med-close">✕</button></div>
      <form id="med-form">
        <div class="form-group"><label>Medication Name</label><input id="med-name" class="input" required placeholder="e.g. Ondansetron / Capecitabine" /></div>
        <div class="form-group"><label>Dosage</label><input id="med-dose" class="input" required placeholder="e.g. 8 mg" /></div>
        <div class="form-group"><label>Times (comma-separated HH:MM UTC)</label><input id="med-times" class="input" value="08:00, 20:00" /></div>
        <div class="form-group"><label>Instructions</label><input id="med-inst" class="input" placeholder="e.g. Take 30m after meal" /></div>
        <label class="toggle-row" style="margin-bottom:12px;"><span>Critical oncology med (escalate to caregiver if missed)</span><input id="med-crit" type="checkbox" /></label>
        <button type="submit" class="btn btn-primary btn-full">Save Medication</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("med-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("med-form").onsubmit = async (e) => {
      e.preventDefault();
      const times = document.getElementById("med-times").value.split(",").map((s) => s.trim()).filter(Boolean);
      try {
        await ns.api.post(`/api/care-circles/${circle.id}/medications`, {
          name: document.getElementById("med-name").value.trim(),
          dosage: document.getElementById("med-dose").value.trim(),
          schedule_times: times.length ? times : ["08:00"],
          instructions: document.getElementById("med-inst").value.trim() || null,
          is_critical: document.getElementById("med-crit").checked,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast("Medication saved", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
  }

  function openUploadReportModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header"><h3>Upload Medical Report</h3><button type="button" class="icon-btn" id="rep-close">✕</button></div>
      <form id="rep-form">
        <div class="form-group"><label>Report Title</label><input id="rep-title" class="input" required placeholder="e.g. Cycle 3 Pre-Chemo CBC Bloodwork" /></div>
        <div class="form-group"><label>Category</label><select id="rep-cat" class="input"><option value="cbc">CBC / Bloodwork</option><option value="cmp">CMP / Metabolic Panel</option><option value="pathology">Pathology</option><option value="imaging">CT / PET / MRI Imaging</option><option value="discharge">Discharge Summary</option><option value="prescription">Prescription</option></select></div>
        <div class="form-group"><label>PDF, Text, or Image File</label><input id="rep-file" class="input" type="file" required accept=".pdf,.txt,.csv,.md,.png,.jpg,.jpeg,.webp" /></div>
        <button type="submit" id="rep-submit" class="btn btn-primary btn-full">Upload &amp; Analyze Biomarkers</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("rep-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("rep-form").onsubmit = async (e) => {
      e.preventDefault();
      const f = document.getElementById("rep-file").files?.[0];
      if (!f) return;
      const btn = document.getElementById("rep-submit");
      btn.disabled = true;
      btn.textContent = "Analyzing...";
      const fd = new FormData();
      fd.append("title", document.getElementById("rep-title").value.trim());
      fd.append("category", document.getElementById("rep-cat").value);
      fd.append("file", f);
      try {
        await ns.api.upload(`/api/care-circles/${circle.id}/reports`, fd);
        backdrop.classList.add("hidden");
        ns.notify.toast("Report uploaded & biomarkers analyzed", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      } finally {
        btn.disabled = false;
        btn.textContent = "Upload & Analyze Biomarkers";
      }
    };
  }

  async function openTeamModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const [users, audits] = await Promise.all([
      ns.api.get("/api/users").catch(() => []),
      ns.api.get(`/api/care-circles/${circle.id}/audit-logs?limit=15`).catch(() => []),
    ]);
    const esc = ns.api.escapeHtml;
    const me = ns.chat.getCurrentUser();
    const isPatient = me && me.id === circle.patient_id;
    const existingIds = new Set([circle.patient_id, ...circle.caregivers.map((x) => x.id), ...circle.clinicians.map((x) => x.id)]);
    const candidates = users.filter((u) => !existingIds.has(u.id));

    card.innerHTML = `
      <div class="modal-header"><h3>Care Circle Team, Consent &amp; Audit</h3><button type="button" class="icon-btn" id="team-close">✕</button></div>
      <div class="form-group">
        <label>Diagnosis / Oncology Context</label>
        <div style="display:flex;gap:6px;">
          <input id="cc-cancer-type" class="input" placeholder="e.g. Breast Cancer Stage II" value="${esc(circle.cancer_type || "")}" />
          <button type="button" id="cc-save-meta" class="btn btn-secondary">Save</button>
        </div>
      </div>
      ${candidates.length ? `
      <div class="form-group">
        <label>Add Caregiver or Clinician</label>
        <div style="display:flex;gap:6px;">
          <select id="cc-add-user" class="input">${candidates.map((u) => `<option value="${u.id}">${esc(u.display_name)} (${esc(u.role)})</option>`).join("")}</select>
          <select id="cc-add-role" class="input" style="max-width:125px;"><option value="caregiver">Caregiver</option><option value="clinician">Clinician</option></select>
          <button type="button" id="cc-add-btn" class="btn btn-primary">Add</button>
        </div>
      </div>` : ""}
      ${isPatient ? `
      <div style="display:flex;flex-direction:column;gap:6px;margin:10px 0;">
        <label class="toggle-row"><span>Caregivers can view lab reports</span><input class="cc-consent" data-key="caregiver_reports" type="checkbox" ${circle.consent_settings.caregiver_reports ? "checked" : ""} /></label>
        <label class="toggle-row"><span>Caregivers can view symptom logs</span><input class="cc-consent" data-key="caregiver_symptoms" type="checkbox" ${circle.consent_settings.caregiver_symptoms ? "checked" : ""} /></label>
        <label class="toggle-row"><span>Caregivers receive medication alerts</span><input class="cc-consent" data-key="caregiver_meds" type="checkbox" ${circle.consent_settings.caregiver_meds ? "checked" : ""} /></label>
      </div>` : ""}
      <div style="font-size:0.8rem;font-weight:700;margin-top:8px;">Recent PHI Access Audit Trail</div>
      <div class="list-scroll" style="max-height:150px;">
        ${audits.length ? audits.map((a) => `<div style="font-size:0.75rem;padding:4px 0;border-bottom:1px solid var(--border);">${esc(a.actor_name)} (${esc(a.actor_role)}) · <strong>${esc(a.action)}</strong> · ${esc(a.resource_type)}</div>`).join("") : `<div style="font-size:0.76rem;color:var(--text-muted);">No audit entries yet.</div>`}
      </div>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("team-close").onclick = () => backdrop.classList.add("hidden");

    document.getElementById("cc-save-meta")?.addEventListener("click", async () => {
      try {
        await ns.api.patch(`/api/care-circles/${circle.id}`, {
          cancer_type: document.getElementById("cc-cancer-type").value.trim() || null,
        });
        ns.notify.toast("Diagnosis info updated", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    document.getElementById("cc-add-btn")?.addEventListener("click", async () => {
      try {
        await ns.api.post(`/api/care-circles/${circle.id}/members`, {
          user_id: document.getElementById("cc-add-user").value,
          circle_role: document.getElementById("cc-add-role").value,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast("Care member added to Care Circle & Chat", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    card.querySelectorAll(".cc-consent").forEach((chk) => {
      chk.addEventListener("change", async () => {
        try {
          await ns.api.patch(`/api/care-circles/${circle.id}/consent`, { [chk.dataset.key]: chk.checked });
          ns.notify.toast("Consent setting saved", "success");
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });
  }

  function bindWebSocketEvents() {
    ns.ws.on("sos.triggered", (data) => {
      activeSosAlert = data;
      ns.notify.playChime();
      ns.notify.toast(`${data.title}: ${data.details || ""}`, "error", 8000);
      renderSosBanner();
      if (hudVisible) refreshHud();
    });
    ns.ws.on("sos.acknowledged", (data) => {
      activeSosAlert = data;
      ns.notify.toast(`${data.responder_name || "Care team"} acknowledged SOS`, "success", 5000);
      renderSosBanner();
      if (hudVisible) refreshHud();
    });
    ns.ws.on("triage.alert", (data) => {
      ns.notify.playChime();
      ns.notify.toast(`${data.title}: ${data.details || ""}`, data.severity === "red" ? "error" : "info", 6500);
      if (hudVisible) refreshHud();
    });
    ns.ws.on("med.reminder_due", (data) => {
      ns.notify.playChime();
      ns.notify.toast(`Medication due: ${data.name} (${data.dosage})`, "info", 6000);
    });
    ns.ws.on("med.missed_escalated", (data) => {
      ns.notify.playChime();
      ns.notify.toast(`Missed critical dose: ${data.name} (${data.scheduled_time})`, "error", 6500);
    });
    ns.ws.on("report.analyzed", () => {
      if (hudVisible) refreshHud();
    });
  }

  function bindStaticControls() {
    document.getElementById("mode-hud-btn")?.addEventListener("click", () => setMode("hud"));
    document.getElementById("mode-chat-btn")?.addEventListener("click", () => setMode("chat"));
    document.getElementById("sos-trigger-btn")?.addEventListener("click", openSosModal);

    document.getElementById("sos-banner-ack-btn")?.addEventListener("click", async () => {
      if (!activeSosAlert) return;
      try {
        await ns.api.post(`/api/alerts/${activeSosAlert.id}/acknowledge`, {});
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    document.getElementById("sos-banner-call-btn")?.addEventListener("click", async () => {
      const c = activeCircle();
      const convId = activeSosAlert?.snapshot?.conversation_id || c?.primary_conversation_id;
      if (!convId) return;
      const convs = ns.chat.getConversations();
      const conv = convs.find((x) => x.id === convId);
      const otherMember = conv?.members?.find((m) => m.user.id !== ns.chat.getCurrentUser()?.id)?.user;
      if (conv && conv.type === "private") {
        ns.webrtc.startCall(conv.id, ns.chat.getConversationTitle(conv), "video");
      } else if (otherMember) {
        const direct = await ns.api.post("/api/conversations", { type: "private", member_ids: [otherMember.id] });
        ns.chat.upsertConversation(direct);
        ns.webrtc.startCall(direct.id, otherMember.display_name, "video");
      } else {
        ns.notify.toast("Add a care member first to start a 1:1 video consult", "info");
      }
    });
  }

  ns.medical = {
    setMode,
    refreshHud,
    bindWebSocketEvents,
    bindStaticControls,
  };
})(window.LanApp);
