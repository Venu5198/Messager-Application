/* OncoCircle AI 2.0 — 4-Space Medical Care Controller (Today & Activity, Care Rooms, Vault & ER, Neuropathy Dictation) */
window.LanApp = window.LanApp || {};

(function (ns) {
  let circles = [];
  let activeCircleId = null;
  let activeSpace = "today"; // "today" | "chat" | "vault"
  let hudState = {
    cycles: [],
    symptoms: [],
    meds: [],
    reports: [],
    alerts: [],
    activitySummary: null,
    questionPack: null,
    erCard: null,
    visitSummary: null,
    helpRequests: [],
  };
  let activeSosAlert = null;
  let speechRec = null;

  function activeCircle() {
    return circles.find((c) => c.id === activeCircleId) || circles[0] || null;
  }

  const BIOMARKER_TIPS = {
    WBC: "White blood cells fight infection. Low WBC means extra caution around crowds & fevers.",
    ANC: "Neutrophils protect against bacterial infection. Below 1.5 requires close fever monitoring.",
    Hemoglobin: "Oxygen-carrying protein in red blood cells. Low levels can cause fatigue or shortness of breath.",
    Platelets: "Help blood clot. Low platelets mean watch for unusual bruising or bleeding.",
    Creatinine: "Kidney function marker monitored to keep infusion dosing safe.",
  };

  const SPRING_CHECK_SVG =
    '<svg class="spring-check-svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg>';

  function updatePillGlider() {
    const nav = document.getElementById("nav-segmented");
    const glider = document.getElementById("nav-pill-glider");
    const activeBtn = nav ? nav.querySelector(".mode-btn.active") : null;
    if (!nav || !glider || !activeBtn || !activeBtn.offsetWidth) return;
    nav.classList.add("has-glider");
    glider.style.width = `${activeBtn.offsetWidth}px`;
    glider.style.transform = `translate3d(${activeBtn.offsetLeft}px, 0, 0)`;
  }

  function setMode(mode) {
    activeSpace = mode === "chat" ? "chat" : mode === "vault" ? "vault" : "today";
    const hudEl = document.getElementById("medical-hud-view");
    const chatEl = document.getElementById("chat-active");
    const emptyEl = document.getElementById("empty-chat");
    const hudBtn = document.getElementById("mode-hud-btn");
    const chatBtn = document.getElementById("mode-chat-btn");
    const vaultBtn = document.getElementById("mode-vault-btn");
    const shell = document.getElementById("app-shell");

    const isHud = activeSpace !== "chat";
    if (hudBtn) hudBtn.classList.toggle("active", activeSpace === "today");
    if (chatBtn) chatBtn.classList.toggle("active", activeSpace === "chat");
    if (vaultBtn) vaultBtn.classList.toggle("active", activeSpace === "vault");
    if (shell) shell.classList.toggle("hud-mode", isHud);
    requestAnimationFrame(updatePillGlider);

    if (isHud) {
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
        syncChatRoomChrome(conv);
      } else {
        if (shell) shell.classList.remove("mobile-chat-open");
        if (emptyEl) emptyEl.classList.remove("hidden");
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
        <div class="hud-container">
          <div class="hud-card" style="max-width:560px;margin:20px auto;">
            <div class="hud-card-header">
              <h3 class="hud-card-title">Welcome to OncoCircle AI (${ns.api.escapeHtml(me?.role || "member")})</h3>
            </div>
            <p style="margin:0;color:var(--text-secondary);">No patient Care Circle is linked yet. Initialize a Care Circle or ask a patient/clinician to link you.</p>
            <button type="button" id="create-first-circle-btn" class="btn btn-primary">Initialize Care Circle</button>
          </div>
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
    const [cycles, symptoms, meds, reports, alerts, activitySummary, questionPack, erCard, visitSummary, helpRequests] =
      await Promise.all([
        ns.api.get(`/api/care-circles/${c.id}/cycles`).catch(() => []),
        ns.api.get(`/api/care-circles/${c.id}/symptoms?limit=14`).catch(() => []),
        ns.api.get(`/api/care-circles/${c.id}/medications`).catch(() => []),
        ns.api.get(`/api/care-circles/${c.id}/reports`).catch(() => []),
        ns.api.get("/api/triage-alerts?only_open=true").catch(() => []),
        ns.api.get(`/api/care-circles/${c.id}/activities/summary`).catch(() => null),
        ns.api.get(`/api/care-circles/${c.id}/question-pack`).catch(() => null),
        activeSpace === "vault" ? ns.api.get(`/api/care-circles/${c.id}/er-card`).catch(() => null) : Promise.resolve(null),
        activeSpace === "vault" ? ns.api.get(`/api/care-circles/${c.id}/visit-summary?days=28`).catch(() => null) : Promise.resolve(null),
        ns.api.get(`/api/care-circles/${c.id}/help-requests`).catch(() => []),
      ]);

    hudState = { cycles, symptoms, meds, reports, alerts, activitySummary, questionPack, erCard, visitSummary, helpRequests };
    renderSosBanner();
    syncChatRoomChrome(ns.chat.getActiveConversation());
    if (activeSpace === "vault") renderVaultHud(c);
    else if (activeSpace === "today") renderTodayHud(c);
  }

  const PACK_LABELS = {
    solid_tumor: "Solid Tumor",
    gi_oral: "GI & Oral",
    hematologic: "Blood / Hematologic",
    lung: "Lung Care",
    general: "General Care",
  };

  function renderSosBanner() {
    const banner = document.getElementById("sos-live-banner");
    const txt = document.getElementById("sos-banner-text");
    const ackBtn = document.getElementById("sos-banner-ack-btn");
    const resBtn = document.getElementById("sos-banner-resolve-btn");
    if (!banner || !txt) return;
    const openUrgent = (hudState.alerts || []).find((a) => a.severity === "red" && a.status !== "resolved") || activeSosAlert;
    if (!openUrgent || openUrgent.status === "resolved") {
      banner.classList.add("hidden");
      return;
    }
    activeSosAlert = openUrgent;
    txt.innerHTML = `<strong>${ns.api.escapeHtml(openUrgent.title)}</strong> — ${ns.api.escapeHtml(openUrgent.details || "Immediate attention requested")} <em>(${ns.api.escapeHtml(openUrgent.status)})</em>`;
    if (ackBtn) ackBtn.classList.toggle("hidden", openUrgent.status !== "open");
    if (resBtn) resBtn.classList.remove("hidden");
    banner.classList.remove("hidden");
  }

  function renderHydrationRing(summary) {
    const ml = summary?.water_ml_today || 0;
    const goal = summary?.water_goal_ml || 2000;
    const pct = summary?.water_pct || 0;
    const r = 34;
    const circ = 2 * Math.PI * r;
    const dash = ((100 - pct) / 100) * circ;
    return `
      <div class="cycle-ring-wrap">
        <svg width="84" height="84" viewBox="0 0 84 84" style="flex-shrink:0;">
          <circle cx="42" cy="42" r="${r}" fill="none" stroke="var(--border)" stroke-width="7"/>
          <circle cx="42" cy="42" r="${r}" fill="none" stroke="var(--accent)" stroke-width="7"
            stroke-linecap="round" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dash.toFixed(1)}"
            transform="rotate(-90 42 42)"/>
          <text x="42" y="39" text-anchor="middle" fill="var(--text-primary)" font-size="13" font-weight="700">${pct}%</text>
          <text x="42" y="53" text-anchor="middle" fill="var(--text-muted)" font-size="9">${ml} ml</text>
        </svg>
        <div style="display:flex;flex-direction:column;gap:6px;flex:1;">
          <div style="font-size:0.84rem;font-weight:700;">${ml} / ${goal} ml Daily Water</div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;">
            <button type="button" class="btn btn-primary quick-water-hud" data-ml="250" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">+250 ml</button>
            <button type="button" class="btn btn-secondary quick-water-hud" data-ml="500" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">+500 ml</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderCycleRing(cycle, phase) {
    if (!cycle) {
      return `<div style="color:var(--text-muted);font-size:0.85rem;">No active chemo/radiation cycle added yet. Click <strong>+ Cycle</strong> to unlock cycle-aware hydration &amp; Nadir alerts.</div>`;
    }
    const pct = Math.min(100, Math.round((cycle.cycle_day / Math.max(1, cycle.cycle_length_days)) * 100));
    const r = 34;
    const circ = 2 * Math.PI * r;
    const dash = ((100 - pct) / 100) * circ;
    return `
      <div class="cycle-ring-wrap">
        <svg width="84" height="84" viewBox="0 0 84 84" style="flex-shrink:0;">
          <circle cx="42" cy="42" r="${r}" fill="none" stroke="var(--border)" stroke-width="7"/>
          <circle cx="42" cy="42" r="${r}" fill="none" stroke="var(--accent)" stroke-width="7"
            stroke-linecap="round" stroke-dasharray="${circ.toFixed(1)}" stroke-dashoffset="${dash.toFixed(1)}"
            transform="rotate(-90 42 42)"/>
          <text x="42" y="39" text-anchor="middle" fill="var(--text-primary)" font-size="13" font-weight="700">Day ${cycle.cycle_day}</text>
          <text x="42" y="53" text-anchor="middle" fill="var(--text-muted)" font-size="10">of ${cycle.cycle_length_days}</text>
        </svg>
        <div style="display:flex;flex-direction:column;gap:4px;">
          <div style="font-weight:700;">${ns.api.escapeHtml(cycle.regimen_name)}</div>
          <div style="font-size:0.8rem;color:var(--text-secondary);">
            <span class="role-pill">${ns.api.escapeHtml(cycle.modality)}</span> Cycle ${cycle.cycle_number}/${cycle.total_cycles}
          </div>
          ${phase?.phase_label ? `<div style="font-size:0.77rem;color:var(--accent);font-weight:600;">${ns.api.escapeHtml(phase.phase_label)}</div>` : ""}
        </div>
      </div>
      ${phase?.is_nadir_window ? `<div class="nadir-banner"><strong>Low-Immunity Watch (Days 7–14):</strong> ${ns.api.escapeHtml(phase.guidance)}</div>` : phase?.guidance ? `<div style="font-size:0.78rem;color:var(--text-secondary);">${ns.api.escapeHtml(phase.guidance)}</div>` : ""}
    `;
  }

  function renderHudHeader(circle) {
    const me = ns.chat.getCurrentUser();
    const esc = ns.api.escapeHtml;
    const latestSym = hudState.symptoms[0] || null;
    const triageClass = latestSym ? latestSym.triage_level : "green";
    const circleOptions = circles
      .map((c) => `<option value="${c.id}" ${c.id === circle.id ? "selected" : ""}>${esc(c.patient?.display_name || "Patient")}${c.cancer_type ? ` — ${esc(c.cancer_type)}` : ""}</option>`)
      .join("");

    return `
      <div class="hud-topbar">
        <div>
          <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
            <strong style="font-size:1.12rem;letter-spacing:-0.02em;">${esc(circle.patient?.display_name || "Care Circle")}</strong>
            <span class="role-pill">${esc(me?.role || "patient")}</span>
            <span class="triage-badge ${triageClass}">Triage · ${esc(triageClass)}</span>
          </div>
          <div style="font-size:0.8rem;color:var(--text-muted);margin-top:3px;">
            ${circle.cancer_type ? `${esc(circle.cancer_type)}${circle.stage ? ` · ${esc(circle.stage)}` : ""}` : "Active Oncology Care Circle"}
            · ${circle.caregivers.length} Caregiver(s), ${circle.clinicians.length} Clinician(s)
            ${circle.status_broadcast ? ` · Status: <em>"${esc(circle.status_broadcast)}"</em>` : ""}
          </div>
        </div>
        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
          ${circles.length > 1 ? `<select id="hud-circle-select" class="input" style="width:auto;padding:6px 10px;font-size:0.82rem;">${circleOptions}</select>` : ""}
          <button type="button" id="hud-status-btn" class="btn btn-secondary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">Status Banner</button>
          <button type="button" id="hud-team-btn" class="btn btn-secondary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">Team &amp; Consent</button>
          <button type="button" id="hud-open-chat-btn" class="btn btn-primary" style="min-height:36px;padding:6px 12px;font-size:0.82rem;">Open Clinical Chat</button>
        </div>
      </div>
    `;
  }

  function renderTodayHud(circle) {
    const hudEl = document.getElementById("medical-hud-view");
    const esc = ns.api.escapeHtml;
    const sum = hudState.activitySummary;
    const activeCycle = hudState.cycles.find((cy) => cy.status === "active") || hudState.cycles[0] || null;
    const pack = hudState.questionPack;
    const cancerQuestions = (pack?.questions || []).filter((q) => q.flag && q.flag !== "fever");
    const tips = sum?.comfort_tips;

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
              <span class="triage-badge ${m.taken_today ? "green" : "amber"}">${m.taken_today ? `${SPRING_CHECK_SVG} Taken` : "Pending"}</span>
            </div>
            <div style="font-size:0.76rem;color:var(--text-muted);">Times: ${esc((m.schedule_times || []).join(", "))}${m.instructions ? ` · ${esc(m.instructions)}` : ""}</div>
            <div style="display:flex;gap:6px;margin-top:2px;">
              <button type="button" class="btn btn-primary med-log-btn" data-id="${m.id}" data-status="taken" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Mark Taken</button>
              <button type="button" class="btn btn-secondary med-log-btn" data-id="${m.id}" data-status="skipped" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Skip</button>
            </div>
          </div>`
          )
          .join("")
      : `<div style="font-size:0.84rem;color:var(--text-muted);">No medications configured yet.</div>`;

    hudEl.innerHTML = `
      <div class="hud-container">
        ${renderHudHeader(circle)}

        <div class="hud-bento-grid">
          <article class="hud-card bento-span-4">
            <div class="hud-card-header">
              <h3 class="hud-card-title"><span class="hud-icon-badge"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2.69l5.66 5.66a8 8 0 1 1-11.31 0z"/></svg></span>Daily Activity &amp; Hydration</h3>
              <button type="button" id="hud-log-act-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">+ Activity</button>
            </div>
            ${renderHydrationRing(sum)}
            <div class="activity-metrics-grid">
              <div class="metric-chip"><span class="metric-chip-label">Movement / Steps</span><span class="metric-chip-val">${sum?.steps_today || 0} steps · ${sum?.movement_minutes_today || 0}m</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Sleep &amp; Energy</span><span class="metric-chip-val">${sum?.sleep_hours_latest ?? "—"}h · Energy ${sum?.energy_score_latest ?? "—"}/10</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Meals Today</span><span class="metric-chip-val">${sum?.meals_logged_today || 0} logged</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Nutrition</span><span class="metric-chip-val">${esc((sum?.nutrition_latest || "Not logged").replace(/_/g, " "))}</span></div>
            </div>
          </article>

          <article class="hud-card bento-span-4">
            <div class="hud-card-header">
              <h3 class="hud-card-title"><span class="hud-icon-badge"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg></span>Cycle &amp; Immunity Watch</h3>
              <button type="button" id="hud-add-cycle-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">+ Cycle</button>
            </div>
            ${renderCycleRing(activeCycle, sum?.cycle_phase)}
          </article>

          <article class="hud-card bento-span-4">
            <div class="hud-card-header">
              <h3 class="hud-card-title"><span class="hud-icon-badge danger"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg></span>Triage &amp; SOS Queue</h3>
              <span class="role-pill">${hudState.alerts.length} Open</span>
            </div>
            ${alertsHtml}
          </article>

          <article class="hud-card bento-span-6">
            <div class="hud-card-header">
              <h3 class="hud-card-title"><span class="hud-icon-badge"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg></span>1-Min Cancer Check-In (${esc(PACK_LABELS[pack?.pack_key] || "General Care")})</h3>
              <span class="role-pill">Auto Red-Flag Safety</span>
            </div>
            <form id="daily-checkin-form" style="display:flex;flex-direction:column;gap:10px;">
              <div class="vitals-grid">
                <div><label for="dc-temp" style="font-size:0.74rem;color:var(--text-muted);">Temp (°C)</label><input id="dc-temp" class="input" type="number" step="0.1" min="33" max="43" placeholder="36.8" /></div>
                <div><label for="dc-sleep" style="font-size:0.74rem;color:var(--text-muted);">Sleep (hrs)</label><input id="dc-sleep" class="input" type="number" step="0.5" min="0" max="24" placeholder="7.5" /></div>
                <div><label for="dc-water" style="font-size:0.74rem;color:var(--text-muted);">Fluids (ml)</label><input id="dc-water" class="input" type="number" min="0" max="3000" value="250" /></div>
              </div>
              <label class="slider-row"><span>Energy</span><input id="dc-energy" type="range" min="1" max="10" value="6" /><strong id="dc-energy-v">6</strong></label>
              <label class="slider-row"><span>Pain</span><input id="dc-pain" type="range" min="0" max="10" value="1" /><strong id="dc-pain-v">1</strong></label>
              <label class="slider-row"><span>Nausea</span><input id="dc-nausea" type="range" min="0" max="10" value="0" /><strong id="dc-nausea-v">0</strong></label>
              <label class="slider-row"><span>Neuropathy</span><input id="dc-neuro" type="range" min="0" max="10" value="0" /><strong id="dc-neuro-v">0</strong></label>
              <div class="form-group" style="margin:0;">
                <label for="dc-nutrition" style="font-size:0.74rem;color:var(--text-muted);">Keeping Food / Water Down?</label>
                <select id="dc-nutrition" class="input">
                  <option value="full_meal">Eating full meals normally</option>
                  <option value="small_snack">Small snacks / light bites</option>
                  <option value="fluids_only">Liquids only today</option>
                  <option value="unable_to_eat">Struggling to keep fluids down</option>
                </select>
              </div>
              <div class="flag-chips" id="dc-flags">
                <button type="button" class="flag-chip" data-flag="fever">Fever / Chills</button>
                <button type="button" class="flag-chip" data-flag="shortness_of_breath">Trouble Breathing</button>
                <button type="button" class="flag-chip" data-flag="chest_pain">Chest Pain</button>
                <button type="button" class="flag-chip" data-flag="bleeding">Unusual Bleeding</button>
                ${cancerQuestions.map((q) => `<button type="button" class="flag-chip" data-flag="${esc(q.flag)}">${esc(q.prompt)}</button>`).join("")}
              </div>
              <input id="dc-notes" class="input" maxlength="500" placeholder="Anything else to tell your nurse or caregiver..." />
              <button type="submit" class="btn btn-primary btn-full">Complete 1-Min Check-In</button>
            </form>
          </article>

          <article class="hud-card bento-span-6">
            <div class="hud-card-header">
              <h3 class="hud-card-title"><span class="hud-icon-badge"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.5 20.5 19 12a4.95 4.95 0 1 0-7-7L3.5 13.5a4.95 4.95 0 1 0 7 7Z"/><line x1="8.5" y1="8.5" x2="15.5" y2="15.5"/></svg></span>Today's Meds &amp; Comfort Tips</h3>
              <button type="button" id="hud-add-med-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">+ Medication</button>
            </div>
            ${medsHtml}
            ${tips ? `
            <div class="med-row" style="border-color:var(--accent);">
              <strong style="font-size:0.86rem;color:var(--accent);">Verified Comfort Tips · ${esc(tips.title || "")}</strong>
              <ul style="margin:4px 0;padding-left:18px;font-size:0.8rem;color:var(--text-secondary);">
                ${(tips.tips || []).map((t) => `<li>${esc(t)}</li>`).join("")}
              </ul>
              <div class="clinical-disclaimer">${esc(tips.warning || tips.source_note || "")}</div>
            </div>` : ""}
          </article>
        </div>
      </div>
    `;
    bindTodayListeners(circle);
  }

  function renderVaultHud(circle) {
    const hudEl = document.getElementById("medical-hud-view");
    const esc = ns.api.escapeHtml;
    const er = hudState.erCard;
    const vs = hudState.visitSummary;

    const reportsHtml = hudState.reports.length
      ? hudState.reports
          .map(
            (r) => `
          <div class="report-card">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <div><strong>${esc(r.title)}</strong> <span class="role-pill" style="margin-left:6px;">${esc(r.category)}</span></div>
              <button type="button" class="btn btn-secondary report-dl-btn" data-id="${r.id}" data-name="${esc(r.original_filename)}" style="min-height:30px;padding:3px 10px;font-size:0.76rem;">Download</button>
            </div>
            ${r.biomarkers && r.biomarkers.length ? `<div class="biomarker-grid">${r.biomarkers.map((b) => {
              const tip = BIOMARKER_TIPS[b.name] || "Lab marker extracted from report. Confirm ranges with your oncologist.";
              return `<span class="biomarker-pill ${esc(b.flag)}" tabindex="0" data-warm-tip="${esc(tip)}">${esc(b.name)}: ${b.value} ${esc(b.unit)} (${esc(b.flag)})</span>`;
            }).join("")}</div>` : ""}
            ${r.ai_plain_summary ? `<div style="font-size:0.82rem;color:var(--text-secondary);line-height:1.45;">${esc(r.ai_plain_summary).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>").replace(/\n/g, "<br>")}</div>` : ""}
            ${r.doctor_questions && r.doctor_questions.length ? `<details style="font-size:0.78rem;"><summary style="cursor:pointer;color:var(--accent);font-weight:600;">Smart Oncologist Questions (${r.doctor_questions.length})</summary><ul style="margin:6px 0 0;padding-left:18px;">${r.doctor_questions.map((q) => `<li>${esc(q)}</li>`).join("")}</ul></details>` : ""}
            <div class="clinical-disclaimer">${esc(r.disclaimer)}</div>
          </div>`
          )
          .join("")
      : `<div style="font-size:0.84rem;color:var(--text-muted);">Upload CBC, CMP, pathology, or scan PDFs to get calm plain-English translations.</div>`;

    hudEl.innerHTML = `
      <div class="hud-container">
        ${renderHudHeader(circle)}

        <div class="hud-bento-grid">
          <article class="hud-card bento-span-6">
            <div class="hud-card-header">
              <h3 class="hud-card-title">Digital ER Emergency Card</h3>
              <div style="display:flex;gap:6px;">
                <button type="button" id="er-edit-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">Edit ER Info</button>
                <button type="button" id="er-copy-btn" class="btn btn-secondary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">Copy ER Info</button>
              </div>
            </div>
            ${er ? `
            <div class="er-wallet-card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                <strong style="font-size:1rem;">${esc(er.patient_name)}</strong>
                ${er.is_nadir_window ? `<span class="triage-badge red">NADIR LOW IMMUNITY WINDOW</span>` : ""}
              </div>
              <div style="font-size:0.83rem;"><strong>Diagnosis:</strong> ${esc(er.cancer_type || "Not set")}${er.stage ? ` (${esc(er.stage)})` : ""}</div>
              <div style="font-size:0.83rem;"><strong>Cycle:</strong> ${esc(er.cycle_status)}</div>
              <div style="font-size:0.83rem;"><strong>Allergies:</strong> ${er.allergies.length ? esc(er.allergies.join(", ")) : "None listed"}</div>
              <div style="font-size:0.83rem;"><strong>Meds:</strong> ${er.active_medications.length ? esc(er.active_medications.join("; ")) : "None logged"}</div>
              <div style="font-size:0.83rem;"><strong>Oncologist(s):</strong> ${er.oncologists.length ? esc(er.oncologists.join(", ")) : "Not linked"}</div>
              <div style="font-size:0.83rem;"><strong>Emergency Contact:</strong> ${esc([er.emergency_contact_name, er.emergency_contact_phone].filter(Boolean).join(" · ") || "Not set")}</div>
              <div class="clinical-disclaimer" style="border-color:var(--triage-red);">${esc(er.precaution_note)}</div>
            </div>` : `<div class="muted-state">Loading ER card...</div>`}
          </article>

          <article class="hud-card bento-span-6">
            <div class="hud-card-header">
              <h3 class="hud-card-title">28-Day Doctor Visit Summary</h3>
              <button type="button" id="visit-copy-btn" class="btn btn-primary" style="min-height:30px;padding:4px 10px;font-size:0.78rem;">Copy Visit Brief</button>
            </div>
            ${vs ? `
            <div class="activity-metrics-grid">
              <div class="metric-chip"><span class="metric-chip-label">Symptom Check-Ins</span><span class="metric-chip-val">${vs.symptom_checkins} · Red ${vs.red_alerts_count} / Amber ${vs.amber_alerts_count}</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Averages (Pain / Fatigue)</span><span class="metric-chip-val">${vs.avg_pain}/10 · ${vs.avg_fatigue}/10</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Med Adherence</span><span class="metric-chip-val">${vs.medication_adherence_pct}%</span></div>
              <div class="metric-chip"><span class="metric-chip-label">Avg Daily Fluids</span><span class="metric-chip-val">${vs.avg_daily_water_ml} ml · Peak ${vs.max_temp_c ? vs.max_temp_c + "°C" : "—"}</span></div>
            </div>
            <div style="font-size:0.82rem;font-weight:700;margin-top:4px;">Smart Questions for Next Appointment</div>
            <ul style="margin:0;padding-left:18px;font-size:0.8rem;color:var(--text-secondary);">
              ${vs.suggested_questions.map((q) => `<li>${esc(q)}</li>`).join("")}
            </ul>
            <div class="clinical-disclaimer">${esc(vs.disclaimer)}</div>` : `<div class="muted-state">Loading 28-day visit brief...</div>`}
          </article>

          <article class="hud-card bento-span-12">
            <div class="hud-card-header">
              <h3 class="hud-card-title">Lab &amp; Pathology Report Translator Vault</h3>
              <button type="button" id="hud-upload-report-btn" class="btn btn-primary" style="min-height:34px;padding:5px 12px;font-size:0.8rem;">Upload Lab / Pathology PDF</button>
            </div>
            ${reportsHtml}
          </article>
        </div>
      </div>
    `;
    bindVaultListeners(circle);
  }

  function bindCommonHudListeners(circle) {
    document.getElementById("hud-circle-select")?.addEventListener("change", (e) => {
      activeCircleId = e.target.value;
      refreshHud();
    });
    document.getElementById("hud-open-chat-btn")?.addEventListener("click", async () => {
      const targetConv = circle.clinical_conversation_id || circle.primary_conversation_id;
      if (targetConv) {
        setMode("chat");
        await ns.chat.selectConversation(targetConv);
      } else {
        setMode("chat");
      }
    });
    document.getElementById("hud-team-btn")?.addEventListener("click", () => openTeamModal(circle));
    document.getElementById("hud-status-btn")?.addEventListener("click", () => openStatusModal(circle));
  }

  function bindTodayListeners(circle) {
    bindCommonHudListeners(circle);
    document.getElementById("hud-add-cycle-btn")?.addEventListener("click", () => openAddCycleModal(circle));
    document.getElementById("hud-add-med-btn")?.addEventListener("click", () => openAddMedModal(circle));
    document.getElementById("hud-log-act-btn")?.addEventListener("click", () => openLogActivityModal(circle));

    document.querySelectorAll(".quick-water-hud").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await ns.api.post(`/api/care-circles/${circle.id}/activities`, { water_ml: parseInt(btn.dataset.ml, 10) });
          ns.notify.toast(`+${btn.dataset.ml} ml hydration logged`, "success");
          refreshHud();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });

    [
      ["dc-energy", "dc-energy-v"],
      ["dc-pain", "dc-pain-v"],
      ["dc-nausea", "dc-nausea-v"],
      ["dc-neuro", "dc-neuro-v"],
    ].forEach(([i, o]) => {
      const inp = document.getElementById(i);
      const out = document.getElementById(o);
      if (inp && out) inp.addEventListener("input", () => (out.textContent = inp.value));
    });

    document.querySelectorAll("#dc-flags .flag-chip").forEach((b) => {
      b.addEventListener("click", () => b.classList.toggle("selected"));
    });

    document.getElementById("daily-checkin-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const flags = Array.from(document.querySelectorAll("#dc-flags .flag-chip.selected")).map((b) => b.dataset.flag);
      const temp = document.getElementById("dc-temp").value;
      const sleep = document.getElementById("dc-sleep").value;
      try {
        const res = await ns.api.post(`/api/care-circles/${circle.id}/daily-checkin`, {
          energy_score: parseInt(document.getElementById("dc-energy").value, 10),
          fever_or_chills: flags.includes("fever"),
          temperature_c: temp ? parseFloat(temp) : null,
          pain_score: parseInt(document.getElementById("dc-pain").value, 10),
          nausea_score: parseInt(document.getElementById("dc-nausea").value, 10),
          neuropathy_score: parseInt(document.getElementById("dc-neuro").value, 10),
          nutrition_status: document.getElementById("dc-nutrition").value,
          water_ml: parseInt(document.getElementById("dc-water").value || "0", 10),
          sleep_hours: sleep ? parseFloat(sleep) : null,
          red_flags: flags,
          notes: document.getElementById("dc-notes").value.trim() || null,
        });
        const sym = res.symptom;
        ns.notify.toast(
          sym.urgent_guidance || `Check-in complete (Triage: ${sym.triage_level.toUpperCase()})`,
          sym.triage_level === "red" ? "error" : "success",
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
  }

  function bindVaultListeners(circle) {
    bindCommonHudListeners(circle);
    document.getElementById("hud-upload-report-btn")?.addEventListener("click", () => openUploadReportModal(circle));
    document.getElementById("er-edit-btn")?.addEventListener("click", () => openErEditModal(circle));
    document.getElementById("er-copy-btn")?.addEventListener("click", () => {
      const er = hudState.erCard;
      if (!er) return;
      const ecStr = [er.emergency_contact_name, er.emergency_contact_phone].filter(Boolean).join(" · ") || "Not set";
      const text = `ONCOLOGY ER CARD\nPatient: ${er.patient_name}\nDiagnosis: ${er.cancer_type || "N/A"} ${er.stage || ""}\nCycle: ${er.cycle_status}\nAllergies: ${er.allergies.join(", ") || "None"}\nMeds: ${er.active_medications.join(", ") || "None"}\nEmergency Contact: ${ecStr}\n${er.precaution_note}`;
      ns.notify.copyText(text);
    });
    document.getElementById("visit-copy-btn")?.addEventListener("click", () => {
      if (hudState.visitSummary?.printable_markdown) {
        ns.notify.copyText(hudState.visitSummary.printable_markdown);
      }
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

  function syncChatRoomChrome(conv) {
    const c = activeCircle();
    const statusBanner = document.getElementById("chat-status-banner");
    const statusText = document.getElementById("chat-status-text");
    const proxyWrap = document.getElementById("ql-proxy-wrap");
    const me = ns.chat.getCurrentUser();

    if (statusBanner && statusText) {
      if (c && c.status_broadcast) {
        statusText.innerHTML = `<strong>Patient Status:</strong> ${ns.api.escapeHtml(c.status_broadcast)}`;
        statusBanner.classList.remove("hidden");
      } else if (conv && (conv.room_type === "clinical" || conv.room_type === "family")) {
        statusText.innerHTML = `<strong>Patient Status:</strong> Set a pinned update (e.g. resting after chemo)`;
        statusBanner.classList.remove("hidden");
      } else {
        statusBanner.classList.add("hidden");
      }
    }

    if (proxyWrap && me) {
      const isCg = c && (c.caregivers || []).some((g) => g.id === me.id);
      proxyWrap.classList.toggle("hidden", !isCg);
    }
  }

  function getProxyPatientId() {
    const chk = document.getElementById("ql-proxy-toggle");
    const c = activeCircle();
    if (chk && chk.checked && c) return c.patient_id;
    return null;
  }

  function openStatusModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const esc = ns.api.escapeHtml;
    card.innerHTML = `
      <div class="modal-header"><h3>Update Patient Status Broadcast</h3><button type="button" class="icon-btn" id="st-close">✕</button></div>
      <div class="flag-chips" style="margin-bottom:10px;">
        <button type="button" class="flag-chip st-preset" data-val="Resting after chemo today — texts welcome, no calls please.">Resting after chemo</button>
        <button type="button" class="flag-chip st-preset" data-val="Feeling steady today — calls &amp; visits welcome.">Feeling steady today</button>
        <button type="button" class="flag-chip st-preset" data-val="At hospital infusion clinic — caregiver replying.">At clinic</button>
      </div>
      <input id="st-input" class="input" maxlength="240" value="${esc(circle.status_broadcast || "")}" placeholder="Enter pinned status message..." style="margin-bottom:12px;" />
      <div style="display:flex;gap:8px;">
        <button type="button" id="st-save" class="btn btn-primary" style="flex:1;">Save Broadcast</button>
        <button type="button" id="st-clear" class="btn btn-secondary">Clear</button>
      </div>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("st-close").onclick = () => backdrop.classList.add("hidden");
    card.querySelectorAll(".st-preset").forEach((b) => {
      b.onclick = () => (document.getElementById("st-input").value = b.dataset.val);
    });
    const saveStatus = async (val) => {
      try {
        const updated = await ns.api.patch(`/api/care-circles/${circle.id}/status`, { status_broadcast: val });
        const idx = circles.findIndex((x) => x.id === updated.id);
        if (idx >= 0) circles[idx] = updated;
        backdrop.classList.add("hidden");
        syncChatRoomChrome(ns.chat.getActiveConversation());
        if (activeSpace !== "chat") refreshHud();
        ns.notify.toast("Status broadcast updated", "success");
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
    document.getElementById("st-save").onclick = () => saveStatus(document.getElementById("st-input").value.trim() || null);
    document.getElementById("st-clear").onclick = () => saveStatus(null);
  }

  async function openHelpBoardPanel() {
    const c = activeCircle();
    if (!c) return;
    ns.chat.openSidePanel("Help Request Board", async (body) => {
      let items = [];
      try {
        items = await ns.api.get(`/api/care-circles/${c.id}/help-requests`);
      } catch (err) {
        body.innerHTML = `<div class="error-banner">${ns.api.escapeHtml(err.message)}</div>`;
        return;
      }
      const esc = ns.api.escapeHtml;
      body.innerHTML = `
        <form id="help-create-form" style="display:flex;flex-direction:column;gap:8px;">
          <input id="help-title" class="input" required placeholder="Need a ride, meal, or groceries..." />
          <div style="display:flex;gap:6px;">
            <select id="help-cat" class="input"><option value="ride">Ride</option><option value="meal">Meal</option><option value="groceries">Groceries</option><option value="errand">Errand</option></select>
            <button type="submit" class="btn btn-primary" style="white-space:nowrap;">Post Request</button>
          </div>
        </form>
        <div id="help-list" style="display:flex;flex-direction:column;gap:8px;">
          ${items.length ? items.map((h) => `
            <div class="med-row">
              <div style="display:flex;justify-content:space-between;align-items:center;">
                <strong>${esc(h.title)}</strong>
                <span class="role-pill">${esc(h.category)} · ${esc(h.status)}</span>
              </div>
              <div style="font-size:0.76rem;color:var(--text-muted);">Posted by ${esc(h.created_by_name)}${h.claimed_by_name ? ` · Claimed by ${esc(h.claimed_by_name)}` : ""}</div>
              <div style="display:flex;gap:6px;">
                ${h.status === "open" ? `<button type="button" class="btn btn-primary help-claim" data-id="${h.id}" style="min-height:30px;padding:3px 10px;font-size:0.76rem;">Claim Task</button>` : ""}
                ${h.status !== "completed" ? `<button type="button" class="btn btn-secondary help-done" data-id="${h.id}" style="min-height:30px;padding:3px 10px;font-size:0.76rem;">Mark Done</button>` : ""}
              </div>
            </div>
          `).join("") : `<div class="muted-state">No help requests yet.</div>`}
        </div>
      `;
      document.getElementById("help-create-form").onsubmit = async (e) => {
        e.preventDefault();
        try {
          await ns.api.post(`/api/care-circles/${c.id}/help-requests`, {
            title: document.getElementById("help-title").value.trim(),
            category: document.getElementById("help-cat").value,
          });
          openHelpBoardPanel();
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      };
      body.querySelectorAll(".help-claim").forEach((b) => {
        b.onclick = async () => {
          await ns.api.post(`/api/help-requests/${b.dataset.id}/claim`, {});
          openHelpBoardPanel();
        };
      });
      body.querySelectorAll(".help-done").forEach((b) => {
        b.onclick = async () => {
          await ns.api.post(`/api/help-requests/${b.dataset.id}/complete`, {});
          openHelpBoardPanel();
        };
      });
    });
  }

  async function openPeerBuddyModal() {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const esc = ns.api.escapeHtml;
    let buddies = [];
    try {
      buddies = await ns.api.get("/api/care-circles/peer-buddies");
    } catch (err) {
      ns.notify.toast(err.message, "error");
      return;
    }
    card.innerHTML = `
      <div class="modal-header"><h3>Peer Buddy Matching</h3><button type="button" class="icon-btn" id="pb-close">✕</button></div>
      <p style="font-size:0.84rem;color:var(--text-secondary);">Connect 1-on-1 with another patient navigating a similar diagnosis.</p>
      <div class="list-scroll">
        ${buddies.length ? buddies.map((b) => `
          <div class="list-row" style="justify-content:space-between;">
            <div style="text-align:left;">
              <strong>${esc(b.user.display_name)}</strong>
              <div style="font-size:0.78rem;color:var(--text-muted);">${esc(b.cancer_type || "Oncology peer")} ${b.same_cancer_match ? "· Same diagnosis match" : ""}</div>
            </div>
            <button type="button" class="btn btn-primary pb-connect" data-uid="${b.user.id}" style="min-height:32px;padding:4px 12px;font-size:0.78rem;">Connect</button>
          </div>
        `).join("") : `<div class="muted-state">No other patients opted in yet.</div>`}
      </div>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("pb-close").onclick = () => backdrop.classList.add("hidden");
    card.querySelectorAll(".pb-connect").forEach((btn) => {
      btn.onclick = async () => {
        try {
          const conv = await ns.api.post(`/api/care-circles/peer-buddy/${btn.dataset.uid}`, {});
          ns.chat.upsertConversation(conv);
          backdrop.classList.add("hidden");
          setMode("chat");
          await ns.chat.selectConversation(conv.id);
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      };
    });
  }

  function openLogActivityModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header"><h3>Log Daily Activity</h3><button type="button" class="icon-btn" id="act-close">✕</button></div>
      <form id="act-form">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px;">
          <div><label>Water (ml)</label><input id="act-water" class="input" type="number" min="0" value="250" /></div>
          <div><label>Steps</label><input id="act-steps" class="input" type="number" min="0" value="500" /></div>
          <div><label>Walk / Stretch (min)</label><input id="act-move" class="input" type="number" min="0" value="10" /></div>
          <div><label>Sleep (hrs)</label><input id="act-sleep" class="input" type="number" step="0.5" min="0" max="24" placeholder="7.5" /></div>
        </div>
        <div class="form-group"><label>Meal / Nutrition</label><select id="act-nut" class="input"><option value="">No meal update</option><option value="full_meal">Full meal</option><option value="small_snack">Small snack</option><option value="fluids_only">Fluids only</option><option value="unable_to_eat">Unable to keep food down</option></select></div>
        <button type="submit" class="btn btn-primary btn-full">Save Activity</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("act-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("act-form").onsubmit = async (e) => {
      e.preventDefault();
      const s = document.getElementById("act-sleep").value;
      const nut = document.getElementById("act-nut").value;
      try {
        await ns.api.post(`/api/care-circles/${circle.id}/activities`, {
          water_ml: parseInt(document.getElementById("act-water").value || "0", 10),
          steps: parseInt(document.getElementById("act-steps").value || "0", 10),
          movement_minutes: parseInt(document.getElementById("act-move").value || "0", 10),
          sleep_hours: s ? parseFloat(s) : null,
          nutrition_status: nut || null,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast("Activity saved", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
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
        <h3 style="color:var(--triage-red);margin:0;">Trigger Oncology Emergency SOS</h3>
        <button type="button" class="icon-btn" id="sos-close">✕</button>
      </div>
      <p style="font-size:0.86rem;color:var(--text-secondary);">Alerts linked Caregivers and Clinicians immediately with your latest vitals snapshot.</p>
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

  function openErEditModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const esc = ns.api.escapeHtml;
    card.innerHTML = `
      <div class="modal-header"><h3>Edit Medical &amp; ER Card Info</h3><button type="button" class="icon-btn" id="er-ed-close">✕</button></div>
      <form id="er-ed-form" style="display:flex;flex-direction:column;gap:10px;">
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
          <div><label for="er-ed-cancer" style="font-size:0.78rem;">Cancer Type</label><input id="er-ed-cancer" class="input" maxlength="120" value="${esc(circle.cancer_type || "")}" placeholder="e.g. Breast Cancer" /></div>
          <div><label for="er-ed-stage" style="font-size:0.78rem;">Stage</label><input id="er-ed-stage" class="input" maxlength="60" value="${esc(circle.stage || "")}" placeholder="e.g. Stage II" /></div>
        </div>
        <div><label for="er-ed-allergies" style="font-size:0.78rem;">Drug Allergies (comma-separated)</label><input id="er-ed-allergies" class="input" value="${esc((circle.allergies || []).join(", "))}" placeholder="e.g. Penicillin, Sulfa" /></div>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;">
          <div><label for="er-ed-ec-name" style="font-size:0.78rem;">Emergency Contact Name</label><input id="er-ed-ec-name" class="input" maxlength="80" value="${esc(circle.emergency_contact_name || "")}" placeholder="e.g. Mark (Spouse)" /></div>
          <div><label for="er-ed-ec-phone" style="font-size:0.78rem;">Emergency Contact Phone</label><input id="er-ed-ec-phone" class="input" maxlength="40" value="${esc(circle.emergency_contact_phone || "")}" placeholder="e.g. +1-555-0199" /></div>
        </div>
        <button type="submit" class="btn btn-primary btn-full">Save ER Card Info</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("er-ed-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("er-ed-form").onsubmit = async (e) => {
      e.preventDefault();
      const rawAllergies = document.getElementById("er-ed-allergies").value || "";
      const allergies = rawAllergies.split(",").map((s) => s.trim()).filter(Boolean);
      try {
        await ns.api.patch(`/api/care-circles/${circle.id}`, {
          cancer_type: document.getElementById("er-ed-cancer").value.trim() || null,
          stage: document.getElementById("er-ed-stage").value.trim() || null,
          allergies,
          emergency_contact_name: document.getElementById("er-ed-ec-name").value.trim() || null,
          emergency_contact_phone: document.getElementById("er-ed-ec-phone").value.trim() || null,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast("ER Emergency Card updated", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
  }

  function openAddCycleModal(circle) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const todayIso = new Date().toISOString().slice(0, 10);
    card.innerHTML = `
      <div class="modal-header"><h3>Add Treatment Cycle</h3><button type="button" class="icon-btn" id="cy-close">✕</button></div>
      <form id="cy-form">
        <div class="form-group"><label for="cy-mod">Treatment Type</label><select id="cy-mod" class="input"><option value="chemotherapy">Chemotherapy</option><option value="radiation">Radiation</option><option value="immunotherapy">Immunotherapy</option><option value="targeted">Targeted Therapy</option><option value="followup">Follow-Up</option></select></div>
        <div class="form-group"><label for="cy-reg">Regimen Name</label><input id="cy-reg" class="input" required placeholder="e.g. FOLFOX, AC-T" /></div>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin-bottom:12px;">
          <div><label for="cy-num" style="font-size:0.78rem;">Cycle #</label><input id="cy-num" class="input" type="number" min="1" value="1" /></div>
          <div><label for="cy-tot" style="font-size:0.78rem;">Total Cycles</label><input id="cy-tot" class="input" type="number" min="1" value="6" /></div>
          <div><label for="cy-len" style="font-size:0.78rem;">Length (days)</label><input id="cy-len" class="input" type="number" min="1" value="21" /></div>
        </div>
        <div class="form-group"><label for="cy-start">Cycle Start Date (for accurate Cycle Day)</label><input id="cy-start" class="input" type="date" value="${todayIso}" /></div>
        <div class="form-group"><label for="cy-loc">Clinic / Location</label><input id="cy-loc" class="input" placeholder="e.g. Daycare Ward B" /></div>
        <button type="submit" class="btn btn-primary btn-full">Save Cycle</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("cy-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("cy-form").onsubmit = async (e) => {
      e.preventDefault();
      const startVal = document.getElementById("cy-start").value;
      try {
        await ns.api.post(`/api/care-circles/${circle.id}/cycles`, {
          modality: document.getElementById("cy-mod").value,
          regimen_name: document.getElementById("cy-reg").value.trim(),
          cycle_number: parseInt(document.getElementById("cy-num").value, 10),
          total_cycles: parseInt(document.getElementById("cy-tot").value, 10),
          cycle_length_days: parseInt(document.getElementById("cy-len").value, 10),
          start_date: startVal ? new Date(`${startVal}T08:00:00Z`).toISOString() : null,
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
        <div class="form-group"><label for="med-name">Medication Name</label><input id="med-name" class="input" required placeholder="e.g. Ondansetron" /></div>
        <div class="form-group"><label for="med-dose">Dosage</label><input id="med-dose" class="input" required placeholder="e.g. 8 mg" /></div>
        <div class="form-group"><label for="med-times">Daily reminder times (local HH:MM)</label><input id="med-times" class="input" value="08:00, 20:00" /></div>
        <div class="form-group"><label for="med-inst">Instructions</label><input id="med-inst" class="input" placeholder="e.g. Take 30m after meal" /></div>
        <label for="med-crit" class="toggle-row" style="margin-bottom:12px;"><span>Critical med (alert caregiver if missed)</span><input id="med-crit" type="checkbox" /></label>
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
        <div class="form-group"><label>Report Title</label><input id="rep-title" class="input" required placeholder="e.g. Cycle 3 Pre-Chemo CBC" /></div>
        <div class="form-group"><label>Category</label><select id="rep-cat" class="input"><option value="cbc">CBC / Bloodwork</option><option value="cmp">CMP / Metabolic Panel</option><option value="pathology">Pathology</option><option value="imaging">CT / PET / MRI Imaging</option><option value="discharge">Discharge Summary</option><option value="prescription">Prescription</option></select></div>
        <div class="form-group"><label>PDF, Text, or Image File</label><input id="rep-file" class="input" type="file" required accept=".pdf,.txt,.csv,.md,.png,.jpg,.jpeg,.webp" /></div>
        <button type="submit" id="rep-submit" class="btn btn-primary btn-full">Upload &amp; Analyze</button>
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
        btn.textContent = "Upload & Analyze";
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
    const candidates = users.filter((u) => !existingIds.has(u.id) && (u.role === "caregiver" || u.role === "clinician"));

    card.innerHTML = `
      <div class="modal-header"><h3>Care Circle Team, Consent &amp; Audit</h3><button type="button" class="icon-btn" id="team-close">✕</button></div>
      <div class="form-group">
        <label for="cc-cancer-type">Medical Profile &amp; ER Contacts</label>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-bottom:6px;">
          <input id="cc-cancer-type" class="input" placeholder="Cancer Type (e.g. Breast Cancer)" value="${esc(circle.cancer_type || "")}" />
          <input id="cc-allergies" class="input" placeholder="Allergies (comma-separated)" value="${esc((circle.allergies || []).join(", "))}" />
          <input id="cc-ec-name" class="input" placeholder="Emergency Contact Name" value="${esc(circle.emergency_contact_name || "")}" />
          <input id="cc-ec-phone" class="input" placeholder="Emergency Contact Phone" value="${esc(circle.emergency_contact_phone || "")}" />
        </div>
        <button type="button" id="cc-save-meta" class="btn btn-secondary btn-full">Save Medical Profile</button>
      </div>
      ${candidates.length ? `
      <div class="form-group">
        <label for="cc-add-user">Add Caregiver or Clinician</label>
        <div style="display:flex;gap:6px;">
          <select id="cc-add-user" class="input">${candidates.map((u) => `<option value="${u.id}" data-role="${esc(u.role)}">${esc(u.display_name)} (${esc(u.role)})</option>`).join("")}</select>
          <select id="cc-add-role" class="input" style="max-width:125px;"><option value="caregiver">Caregiver</option><option value="clinician">Clinician</option></select>
          <button type="button" id="cc-add-btn" class="btn btn-primary">Add</button>
        </div>
      </div>` : `<div style="font-size:0.78rem;color:var(--text-muted);margin-bottom:10px;">No unlinked caregiver or clinician accounts available yet.</div>`}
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
    const userSel = document.getElementById("cc-add-user");
    const roleSel = document.getElementById("cc-add-role");
    if (userSel && roleSel) {
      const syncRole = () => {
        const chosenRole = userSel.options[userSel.selectedIndex]?.dataset.role;
        if (chosenRole === "caregiver" || chosenRole === "clinician") roleSel.value = chosenRole;
      };
      syncRole();
      userSel.addEventListener("change", syncRole);
    }
    document.getElementById("cc-save-meta")?.addEventListener("click", async () => {
      const allergies = (document.getElementById("cc-allergies").value || "").split(",").map((s) => s.trim()).filter(Boolean);
      try {
        await ns.api.patch(`/api/care-circles/${circle.id}`, {
          cancer_type: document.getElementById("cc-cancer-type").value.trim() || null,
          allergies,
          emergency_contact_name: document.getElementById("cc-ec-name").value.trim() || null,
          emergency_contact_phone: document.getElementById("cc-ec-phone").value.trim() || null,
        });
        ns.notify.toast("Care Circle profile updated", "success");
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
        const convs = await ns.api.get("/api/conversations").catch(() => null);
        if (convs) ns.chat.setConversations(convs);
        backdrop.classList.add("hidden");
        ns.notify.toast("Member added to Care Rooms", "success");
        refreshHud();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });
    card.querySelectorAll(".cc-consent").forEach((chk) => {
      chk.addEventListener("change", async () => {
        await ns.api.patch(`/api/care-circles/${circle.id}/consent`, { [chk.dataset.key]: chk.checked });
        ns.notify.toast("Consent setting saved", "success");
      });
    });
  }

  async function runInlineQuickLog(action, extra = {}) {
    const c = activeCircle();
    if (!c) {
      ns.notify.toast("Open a Care Circle first", "info");
      return;
    }
    const conv = ns.chat.getActiveConversation();
    try {
      const res = await ns.api.post(`/api/care-circles/${c.id}/quick-log`, {
        action,
        conversation_id: conv ? conv.id : null,
        ...extra,
      });
      if (res.message) ns.chat.upsertMessageLocally(res.message);
      ns.notify.toast(res.logged_text || "Logged", "success");
    } catch (err) {
      ns.notify.toast(err.message, "error");
    }
  }

  function toggleVoiceDictation() {
    const btn = document.getElementById("ql-dictate-btn");
    const labelEl = btn?.querySelector(".voice-pill-label") || btn;
    const input = document.getElementById("message-input");
    const Rec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!Rec) {
      ns.notify.toast("Voice-to-Text requires Chrome or Edge browser", "info");
      return;
    }
    if (speechRec) {
      speechRec.stop();
      speechRec = null;
      btn?.classList.remove("recording");
      if (labelEl) labelEl.textContent = "Dictate";
      return;
    }
    speechRec = new Rec();
    speechRec.lang = "en-US";
    speechRec.interimResults = false;
    btn?.classList.add("recording");
    if (labelEl) labelEl.textContent = "Listening...";
    speechRec.onresult = (e) => {
      const transcript = e.results?.[0]?.[0]?.transcript || "";
      if (input && transcript) {
        input.value = (input.value ? input.value + " " : "") + transcript;
        input.focus();
      }
    };
    speechRec.onend = () => {
      speechRec = null;
      btn?.classList.remove("recording");
      if (labelEl) labelEl.textContent = "Dictate";
    };
    speechRec.onerror = () => {
      speechRec = null;
      btn?.classList.remove("recording");
      if (labelEl) labelEl.textContent = "Dictate";
    };
    speechRec.start();
  }

  function bindWebSocketEvents() {
    ns.ws.on("sos.triggered", (data) => {
      activeSosAlert = data;
      ns.notify.playChime();
      ns.notify.toast(`${data.title}: ${data.details || ""}`, "error", 8000);
      renderSosBanner();
      if (activeSpace !== "chat") refreshHud();
    });
    ns.ws.on("sos.acknowledged", (data) => {
      activeSosAlert = data;
      ns.notify.toast(`${data.responder_name || "Care team"} acknowledged SOS`, "success", 5000);
      renderSosBanner();
      if (activeSpace !== "chat") refreshHud();
    });
    ns.ws.on("triage.alert", (data) => {
      ns.notify.playChime();
      ns.notify.toast(`${data.title}: ${data.details || ""}`, data.severity === "red" ? "error" : "info", 6500);
      renderSosBanner();
      if (activeSpace !== "chat") refreshHud();
    });
    ns.ws.on("circle.status_updated", (data) => {
      const c = circles.find((x) => x.id === data.care_circle_id);
      if (c) c.status_broadcast = data.status_broadcast;
      syncChatRoomChrome(ns.chat.getActiveConversation());
      if (activeSpace !== "chat") refreshHud();
    });
    ns.ws.on("activity.updated", () => {
      if (activeSpace === "today") refreshHud();
    });
    ns.ws.on("med.reminder_due", (data) => {
      ns.notify.playChime();
      ns.notify.toast(`Medication due: ${data.name} (${data.dosage})`, "info", 6000);
    });
    ns.ws.on("report.analyzed", () => {
      if (activeSpace !== "chat") refreshHud();
    });
  }

  function bindSpotlightCards() {
    const hudEl = document.getElementById("medical-hud-view");
    if (!hudEl || hudEl.dataset.spotlightBound) return;
    hudEl.dataset.spotlightBound = "1";
    hudEl.addEventListener("pointermove", (e) => {
      const card = e.target.closest(".hud-card");
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--spot-x", `${e.clientX - rect.left}px`);
      card.style.setProperty("--spot-y", `${e.clientY - rect.top}px`);
    });
  }

  function bindStaticControls() {
    bindSpotlightCards();
    requestAnimationFrame(updatePillGlider);
    setTimeout(updatePillGlider, 120);
    window.addEventListener("resize", () => requestAnimationFrame(updatePillGlider));
    document.getElementById("mode-hud-btn")?.addEventListener("click", () => setMode("today"));
    document.getElementById("mode-chat-btn")?.addEventListener("click", () => setMode("chat"));
    document.getElementById("mode-vault-btn")?.addEventListener("click", () => setMode("vault"));
    document.getElementById("sos-trigger-btn")?.addEventListener("click", openSosModal);
    document.getElementById("peer-buddy-btn")?.addEventListener("click", openPeerBuddyModal);
    document.getElementById("chat-help-btn")?.addEventListener("click", openHelpBoardPanel);
    document.getElementById("chat-status-edit-btn")?.addEventListener("click", () => {
      const c = activeCircle();
      if (c) openStatusModal(c);
    });

    const neuroBtn = document.getElementById("neuropathy-toggle-btn");
    if (localStorage.getItem("oncocircle_neuropathy") === "true") {
      document.body.classList.add("neuropathy-mode");
      if (neuroBtn) neuroBtn.classList.add("btn-primary");
    }
    neuroBtn?.addEventListener("click", () => {
      const on = document.body.classList.toggle("neuropathy-mode");
      localStorage.setItem("oncocircle_neuropathy", on ? "true" : "false");
      neuroBtn.classList.toggle("btn-primary", on);
      requestAnimationFrame(updatePillGlider);
      ns.notify.toast(on ? "Big-Tap Neuropathy Mode enabled" : "Standard sizing restored", "info");
    });

    document.getElementById("ql-water-btn")?.addEventListener("click", () => runInlineQuickLog("water", { water_ml: 250 }));
    document.getElementById("ql-med-btn")?.addEventListener("click", async () => {
      const c = activeCircle();
      if (!c) {
        ns.notify.toast("Open a Care Circle first", "info");
        return;
      }
      const meds = hudState.meds && hudState.meds.length ? hudState.meds : await ns.api.get(`/api/care-circles/${c.id}/medications`).catch(() => []);
      const pending = meds.find((m) => !m.taken_today);
      if (!pending) {
        ns.notify.toast(meds.length ? "All of today's scheduled medications are already marked taken" : "No scheduled medications yet — add one under Today & Activity", "info");
        return;
      }
      await runInlineQuickLog("med_taken", { medication_id: pending.id });
    });
    document.getElementById("ql-dictate-btn")?.addEventListener("click", toggleVoiceDictation);
    document.getElementById("ql-pain-btn")?.addEventListener("click", () => {
      const backdrop = document.getElementById("modal-backdrop");
      const card = document.getElementById("modal-card");
      card.innerHTML = `
        <div class="modal-header"><h3>Log Pain Level (0–10)</h3><button type="button" class="icon-btn" id="qp-close">✕</button></div>
        <div class="flag-chips" style="margin-bottom:12px;">
          <button type="button" class="flag-chip qp-preset" data-val="1">1 · Mild</button>
          <button type="button" class="flag-chip qp-preset" data-val="4">4 · Moderate</button>
          <button type="button" class="flag-chip qp-preset" data-val="7">7 · Strong</button>
          <button type="button" class="flag-chip qp-preset" data-val="9">9 · Severe</button>
        </div>
        <label class="slider-row" style="margin-bottom:14px;"><span>Pain</span><input id="qp-slider" type="range" min="0" max="10" value="4" /><strong id="qp-val">4</strong></label>
        <button type="button" id="qp-save" class="btn btn-primary btn-full">Save Pain Log</button>
      `;
      backdrop.classList.remove("hidden");
      const slider = document.getElementById("qp-slider");
      const out = document.getElementById("qp-val");
      slider.oninput = () => (out.textContent = slider.value);
      card.querySelectorAll(".qp-preset").forEach((b) => {
        b.onclick = () => {
          slider.value = b.dataset.val;
          out.textContent = b.dataset.val;
        };
      });
      document.getElementById("qp-close").onclick = () => backdrop.classList.add("hidden");
      document.getElementById("qp-save").onclick = async () => {
        const val = parseInt(slider.value, 10) || 0;
        backdrop.classList.add("hidden");
        await runInlineQuickLog("pain", { pain_score: val });
      };
    });

    document.getElementById("sos-banner-ack-btn")?.addEventListener("click", async () => {
      if (!activeSosAlert) return;
      await ns.api.post(`/api/alerts/${activeSosAlert.id}/acknowledge`, {});
      activeSosAlert.status = "acknowledged";
      renderSosBanner();
      if (activeSpace !== "chat") refreshHud();
    });

    document.getElementById("sos-banner-resolve-btn")?.addEventListener("click", async () => {
      if (!activeSosAlert) return;
      await ns.api.post(`/api/alerts/${activeSosAlert.id}/resolve`, { note: "Resolved via top banner" });
      activeSosAlert = null;
      renderSosBanner();
      ns.notify.toast("Alert resolved", "success");
      if (activeSpace !== "chat") refreshHud();
    });

    document.getElementById("sos-banner-call-btn")?.addEventListener("click", async () => {
      const c = activeCircle();
      const convId = activeSosAlert?.snapshot?.conversation_id || c?.clinical_conversation_id || c?.primary_conversation_id;
      if (!convId) return;
      const conv = ns.chat.getConversations().find((x) => x.id === convId);
      const otherMember = conv?.members?.find((m) => m.user.id !== ns.chat.getCurrentUser()?.id)?.user;
      if (conv && conv.type === "private") {
        ns.webrtc.startCall(conv.id, ns.chat.getConversationTitle(conv), "video");
      } else if (otherMember) {
        const direct = await ns.api.post("/api/conversations", { type: "private", member_ids: [otherMember.id] });
        ns.chat.upsertConversation(direct);
        ns.webrtc.startCall(direct.id, otherMember.display_name, "video");
      } else {
        ns.notify.toast("Link a care member first to start a 1:1 video consult", "info");
      }
    });
  }

  ns.medical = {
    setMode,
    refreshHud,
    syncChatRoomChrome,
    getProxyPatientId,
    bindWebSocketEvents,
    bindStaticControls,
  };
})(window.LanApp);
