/* Hospital Management (hospital_admin) Intake, Claim PIN & Document Sync Desk */
window.LanApp = window.LanApp || {};

(function (ns) {
  let overview = null;
  let selectedCircleId = null;
  let registryQuery = "";
  let registryFilter = "all"; // "all" | "pending" | "claimed"
  let lastClaimInfo = null;

  const esc = (s) => (ns.api && ns.api.escapeHtml ? ns.api.escapeHtml(s == null ? "" : String(s)) : String(s ?? ""));

  async function loadWorkspace(preferredCircleId = null) {
    const hudEl = document.getElementById("medical-hud-view");
    if (!hudEl) return;
    const me = ns.chat.getCurrentUser();
    if (!me || me.role !== "hospital_admin") {
      hudEl.innerHTML = `<div class="hud-container"><div class="error-banner">Hospital Management role required to access Intake Desk.</div></div>`;
      return;
    }

    try {
      overview = await ns.api.get("/api/admin/overview");
    } catch (err) {
      hudEl.innerHTML = `<div class="hud-container"><div class="error-banner">${esc(err.message)}</div></div>`;
      return;
    }

    const patients = overview.patients || [];
    if (preferredCircleId && patients.some((p) => p.care_circle_id === preferredCircleId)) {
      selectedCircleId = preferredCircleId;
    } else if (!selectedCircleId || !patients.some((p) => p.care_circle_id === selectedCircleId)) {
      selectedCircleId = patients[0]?.care_circle_id || null;
    }

    let reports = [];
    let reportsRestricted = false;
    let auditLogs = [];
    if (selectedCircleId) {
      const [repRes, audRes] = await Promise.allSettled([
        ns.api.get(`/api/admin/patients/${selectedCircleId}/reports`),
        ns.api.get(`/api/admin/patients/${selectedCircleId}/audit-logs`),
      ]);
      if (repRes.status === "fulfilled") {
        reports = repRes.value || [];
      } else if (repRes.reason && repRes.reason.status === 403) {
        reportsRestricted = true;
      }
      if (audRes.status === "fulfilled") {
        auditLogs = audRes.value || [];
      }
    }

    renderAdminDesk(hudEl, { reports, reportsRestricted, auditLogs });
  }

  function filteredPatients() {
    const rows = overview?.patients || [];
    const q = registryQuery.trim().toLowerCase();
    return rows.filter((p) => {
      if (registryFilter === "pending" && p.is_claimed) return false;
      if (registryFilter === "claimed" && !p.is_claimed) return false;
      if (!q) return true;
      return `${p.display_name} ${p.username} ${p.cancer_type || ""} ${p.active_regimen || ""}`.toLowerCase().includes(q);
    });
  }

  function renderAdminDesk(hudEl, extra) {
    const ov = overview;
    const rows = filteredPatients();
    const sel = (ov.patients || []).find((p) => p.care_circle_id === selectedCircleId) || null;
    const dir = ov.directory || { clinicians: [], caregivers: [], family_members: [] };

    const kpiHtml = `
      <div class="admin-kpi-grid">
        <div class="hud-card admin-kpi-card"><span class="admin-kpi-label">Onboarded Patients</span><strong class="admin-kpi-val">${ov.total_patients}</strong></div>
        <div class="hud-card admin-kpi-card"><span class="admin-kpi-label">Pending Patient Claim</span><strong class="admin-kpi-val" style="color:var(--triage-amber);">${ov.pending_claim_patients}</strong></div>
        <div class="hud-card admin-kpi-card"><span class="admin-kpi-label">Active Claimed Charts</span><strong class="admin-kpi-val" style="color:var(--accent);">${ov.claimed_patients}</strong></div>
        <div class="hud-card admin-kpi-card"><span class="admin-kpi-label">Hospital Reports Synced</span><strong class="admin-kpi-val">${ov.total_reports} (${ov.unreviewed_reports} pending MD)</strong></div>
      </div>
    `;

    const rosterHtml = `
      <aside class="clin-roster">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;">
          <div>
            <h3 class="hud-card-title" style="margin:0;">Patient Intake Registry</h3>
            <div style="font-size:0.74rem;color:var(--text-muted);">${ov.total_patients} patient chart(s)</div>
          </div>
          <button type="button" id="adm-new-patient-btn" class="btn btn-primary" style="min-height:32px;padding:4px 10px;font-size:0.77rem;">+ New Patient</button>
        </div>
        <input id="adm-roster-search" class="input" type="search" value="${esc(registryQuery)}" placeholder="Search patient, username, dx..." style="min-height:34px;font-size:0.8rem;" />
        <div class="clin-filter-pills">
          ${[
            ["all", `All (${(ov.patients || []).length})`],
            ["pending", `Pending (${ov.pending_claim_patients})`],
            ["claimed", `Claimed (${ov.claimed_patients})`],
          ]
            .map(([k, lbl]) => `<button type="button" class="vault-filter-pill adm-filter-btn ${registryFilter === k ? "active" : ""}" data-af="${k}">${esc(lbl)}</button>`)
            .join("")}
        </div>
        <div class="clin-roster-list">
          ${
            rows.length
              ? rows
                  .map(
                    (p) => `
                  <button type="button" class="clin-roster-item ${p.care_circle_id === selectedCircleId ? "active" : ""}" data-cid="${p.care_circle_id}">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:6px;width:100%;">
                      <strong style="font-size:0.86rem;">${esc(p.display_name)}</strong>
                      <span class="triage-badge ${p.is_claimed ? "green" : "amber"}">${p.is_claimed ? "CLAIMED" : "PENDING PIN"}</span>
                    </div>
                    <div style="font-size:0.74rem;color:var(--text-muted);">@${esc(p.username)} · ${esc(p.cancer_type || "Diagnosis pending")}</div>
                    <div style="display:flex;gap:5px;flex-wrap:wrap;margin-top:4px;">
                      <span class="clin-mini-chip">${p.report_count} doc(s)</span>
                      <span class="clin-mini-chip">${p.clinicians.length} MD · ${p.caregivers.length} CG · ${p.family_members.length} Fam</span>
                    </div>
                  </button>`
                  )
                  .join("")
              : `<div class="muted-state" style="padding:16px 8px;">No patients match filter. Click + New Patient to onboard one.</div>`
          }
        </div>
      </aside>
    `;

    const claimBanner =
      lastClaimInfo && sel && lastClaimInfo.care_circle_id === sel.care_circle_id
        ? `
        <div class="admin-claim-box" role="status">
          <div>
            <strong>1-Time Patient Activation Code Ready</strong>
            <div style="font-size:0.78rem;color:var(--text-secondary);">Share with <strong>${esc(lastClaimInfo.display_name)}</strong> (@${esc(lastClaimInfo.username)}) to activate on <code>/login</code> → <strong>Hospital Claim</strong>:</div>
          </div>
          <div style="display:flex;align-items:center;gap:8px;">
            <code class="admin-claim-code">${esc(lastClaimInfo.claim_code)}</code>
            <button type="button" id="adm-copy-claim-btn" class="btn btn-primary" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Copy Code</button>
          </div>
        </div>`
        : "";

    const staffOptions = [
      ...dir.clinicians.map((u) => `<option value="${u.id}" data-role="clinician">Oncologist: ${esc(u.display_name)}${u.specialty ? ` (${esc(u.specialty)})` : ""}</option>`),
      ...dir.caregivers.map((u) => `<option value="${u.id}" data-role="caregiver">Caregiver: ${esc(u.display_name)}</option>`),
      ...dir.family_members.map((u) => `<option value="${u.id}" data-role="family">Family/Friend: ${esc(u.display_name)}</option>`),
    ].join("");

    const detailHtml = sel
      ? `
      <div style="display:flex;flex-direction:column;gap:14px;min-width:0;">
        ${claimBanner}

        <article class="hud-card">
          <div class="hud-card-header">
            <div>
              <h3 class="hud-card-title">${esc(sel.display_name)} <span style="font-weight:500;color:var(--text-muted);">(@${esc(sel.username)})</span></h3>
              <div style="font-size:0.78rem;color:var(--text-muted);margin-top:2px;">
                ${esc(sel.cancer_type || "Diagnosis not set")}${sel.stage ? ` · ${esc(sel.stage)}` : ""}
                ${sel.active_regimen ? ` · Regimen: ${esc(sel.active_regimen)} (Day ${sel.cycle_day || 1})` : ""}
              </div>
            </div>
            <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
              <span class="triage-badge ${sel.is_claimed ? "green" : "amber"}">${sel.is_claimed ? "✓ Patient Activated" : "⏳ Awaiting Patient Claim"}</span>
              ${sel.dropbox_only ? `<span class="role-pill">🔒 Drop-Box Mode (Upload Only)</span>` : ""}
              <button type="button" id="adm-reissue-claim-btn" class="btn btn-secondary" style="min-height:32px;padding:4px 10px;font-size:0.78rem;">Generate New Claim Code</button>
            </div>
          </div>

          <form id="adm-patch-form" class="admin-patch-grid">
            <input id="adm-dx" class="input" placeholder="Cancer Type (e.g. Stage IIIA NSCLC)" value="${esc(sel.cancer_type || "")}" />
            <input id="adm-stage" class="input" placeholder="Stage (e.g. Stage IIIA)" value="${esc(sel.stage || "")}" />
            <input id="adm-regimen" class="input" placeholder="Add Regimen (optional, e.g. Paclitaxel + Carboplatin)" />
            <input id="adm-med-name" class="input" placeholder="Starter Med (optional, e.g. Ondansetron)" />
            <input id="adm-med-dose" class="input" placeholder="Med Dosage (e.g. 8mg)" />
            <button type="submit" class="btn btn-primary" style="min-height:36px;">Save &amp; Sync to Patient + MD</button>
          </form>
        </article>

        <div class="admin-two-col">
          <article class="hud-card">
            <div class="hud-card-header">
              <h3 class="hud-card-title">Assign Care Team &amp; Family</h3>
              <span class="role-pill">Clinical vs Family Room Auto-Isolated</span>
            </div>
            <div style="display:flex;flex-wrap:wrap;gap:6px;margin-bottom:10px;">
              ${sel.clinicians.map((u) => `<span class="role-pill">MD: ${esc(u.display_name)} <button type="button" class="adm-unlink-btn" data-uid="${u.id}" title="Remove">×</button></span>`).join("")}
              ${sel.caregivers.map((u) => `<span class="role-pill">Caregiver: ${esc(u.display_name)} <button type="button" class="adm-unlink-btn" data-uid="${u.id}" title="Remove">×</button></span>`).join("")}
              ${sel.family_members.map((u) => `<span class="role-pill">Family: ${esc(u.display_name)} <button type="button" class="adm-unlink-btn" data-uid="${u.id}" title="Remove">×</button></span>`).join("")}
              ${!sel.clinicians.length && !sel.caregivers.length && !sel.family_members.length ? `<span style="font-size:0.78rem;color:var(--text-muted);">No doctors, caregivers, or family linked yet.</span>` : ""}
            </div>
            ${
              staffOptions
                ? `<form id="adm-link-form" style="display:flex;gap:6px;flex-wrap:wrap;">
                     <select id="adm-link-user" class="input" style="flex:1;min-width:170px;">${staffOptions}</select>
                     <select id="adm-link-role" class="input" style="max-width:130px;">
                       <option value="clinician">Oncologist</option>
                       <option value="caregiver">Caregiver</option>
                       <option value="family">Family</option>
                     </select>
                     <button type="submit" class="btn btn-primary" style="min-height:36px;">Link Member</button>
                   </form>`
                : `<div style="font-size:0.78rem;color:var(--text-muted);">Register Clinician, Caregiver, or Family accounts to assign them here.</div>`
            }
          </article>

          <article class="hud-card">
            <div class="hud-card-header">
              <h3 class="hud-card-title">Batch Upload Hospital Documents → AI Sync</h3>
            </div>
            <form id="adm-upload-form" style="display:flex;flex-direction:column;gap:8px;">
              <div style="display:flex;gap:6px;flex-wrap:wrap;">
                <input id="adm-rep-title" class="input" required placeholder="Report Title (e.g. Thoracic CT Scan)" style="flex:1;min-width:160px;" />
                <select id="adm-rep-cat" class="input" style="max-width:155px;">
                  <option value="imaging">Imaging (CT/PET/MRI)</option>
                  <option value="pathology">Pathology / Biopsy</option>
                  <option value="cbc">CBC Blood Panel</option>
                  <option value="cmp">CMP Organ Panel</option>
                  <option value="discharge">Discharge Summary</option>
                  <option value="prescription">Prescription / Order</option>
                </select>
              </div>
              <input id="adm-rep-file" class="input" type="file" accept=".pdf,.txt,.csv,.md,image/*" required />
              <textarea id="adm-rep-notes" class="input" rows="2" placeholder="Optional clinical / lab summary notes for AI extraction..."></textarea>
              <button type="submit" id="adm-upload-btn" class="btn btn-primary">Upload &amp; Run AI Extraction</button>
            </form>
          </article>
        </div>

        <article class="hud-card">
          <div class="hud-card-header">
            <h3 class="hud-card-title">Synced Hospital Documents (${extra.reports.length})</h3>
            <span style="font-size:0.76rem;color:var(--text-muted);">AI plain-English summaries sync live to Patient Vault &amp; Doctor Clearance</span>
          </div>
          ${
            extra.reportsRestricted
              ? `<div style="font-size:0.83rem;color:var(--text-secondary);padding:8px 0;">🔒 Patient enabled <strong>Hospital Upload-Only Drop-Box Mode</strong>. You can upload new reports above, while reading existing translations stays private to the Patient &amp; Oncologist.</div>`
              : extra.reports.length
                ? `<div style="display:flex;flex-direction:column;gap:8px;">
                    ${extra.reports
                      .map(
                        (r) => `
                      <div class="med-row" style="flex-direction:column;align-items:flex-start;gap:4px;">
                        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;width:100%;flex-wrap:wrap;">
                          <strong>${esc(r.title)} <span class="role-pill">${esc(r.category.toUpperCase())}</span> ${
                            r.cancer_localization && r.cancer_localization.target_organ
                              ? `<span class="adm-loc-pill">3D Target: ${esc((ns.bodymap3d?.SUBSITE_LABELS?.[r.cancer_localization.cancer_subsite] || r.cancer_localization.cancer_subsite || r.cancer_localization.target_organ))}</span>`
                              : ""
                          }</strong>
                          <span class="triage-badge ${r.reviewed_at ? "green" : "amber"}">${r.reviewed_at ? `✓ Reviewed by ${esc(r.reviewed_by_name || "MD")}` : "Pending Doctor Review"}</span>
                        </div>
                        ${r.biomarkers?.length ? `<div style="display:flex;gap:5px;flex-wrap:wrap;">${r.biomarkers.map((b) => `<span class="biomarker-pill ${esc(b.flag)}">${esc(b.name)}: ${b.value} ${esc(b.unit)}</span>`).join("")}</div>` : ""}
                        ${r.ai_plain_summary ? `<div style="font-size:0.78rem;color:var(--text-secondary);">${esc(r.ai_plain_summary)}</div>` : ""}
                      </div>`
                      )
                      .join("")}
                   </div>`
                : `<div class="muted-state" style="padding:12px 0;">No hospital documents uploaded yet. Upload a CT, Pathology, or CBC report above to auto-populate the patient &amp; doctor views.</div>`
          }
        </article>

        <article class="hud-card">
          <div class="hud-card-header"><h3 class="hud-card-title">Hospital PHI Intake &amp; Upload Audit Trail</h3></div>
          <div class="list-scroll" style="max-height:150px;">
            ${
              extra.auditLogs.length
                ? extra.auditLogs
                    .map(
                      (a) =>
                        `<div style="font-size:0.76rem;padding:4px 0;border-bottom:1px solid var(--border);">${esc(a.actor_name)} (<strong>${esc(a.actor_role)}</strong>) · ${esc(a.action)} · <span style="color:var(--text-muted);">${esc(ns.api.formatDateTime(a.created_at))}</span></div>`
                    )
                    .join("")
                : `<div class="muted-state">No audit records yet.</div>`
            }
          </div>
        </article>
      </div>`
      : `<div class="hud-card"><div class="muted-state">Select a patient from the intake registry or click <strong>+ New Patient</strong> to onboard a new chart.</div></div>`;

    hudEl.innerHTML = `<div class="hud-container">${kpiHtml}<div class="admin-desk">${rosterHtml}<main class="clin-main">${detailHtml}</main></div></div>`;
    bindAdminListeners(hudEl, sel);
  }

  function bindAdminListeners(hudEl, sel) {
    document.getElementById("adm-roster-search")?.addEventListener("input", (e) => {
      registryQuery = e.target.value;
      loadWorkspace(selectedCircleId);
    });
    hudEl.querySelectorAll(".adm-filter-btn").forEach((b) => {
      b.addEventListener("click", () => {
        registryFilter = b.dataset.af || "all";
        loadWorkspace(selectedCircleId);
      });
    });
    hudEl.querySelectorAll(".clin-roster-item").forEach((btn) => {
      btn.addEventListener("click", () => loadWorkspace(btn.dataset.cid));
    });
    document.getElementById("adm-new-patient-btn")?.addEventListener("click", openCreatePatientModal);
    document.getElementById("adm-copy-claim-btn")?.addEventListener("click", () => {
      if (lastClaimInfo?.claim_code) ns.notify.copyText(lastClaimInfo.claim_code);
    });

    if (!sel) return;

    document.getElementById("adm-reissue-claim-btn")?.addEventListener("click", async () => {
      try {
        lastClaimInfo = await ns.api.post(`/api/admin/patients/${sel.care_circle_id}/reissue-claim`, {});
        ns.notify.toast("Generated fresh 1-time patient claim code", "success");
        loadWorkspace(sel.care_circle_id);
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    document.getElementById("adm-patch-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const reg = document.getElementById("adm-regimen").value.trim();
        const med = document.getElementById("adm-med-name").value.trim();
        await ns.api.patch(`/api/admin/patients/${sel.care_circle_id}`, {
          cancer_type: document.getElementById("adm-dx").value.trim() || null,
          stage: document.getElementById("adm-stage").value.trim() || null,
          regimen_name: reg || null,
          starter_medication_name: med || null,
          starter_medication_dosage: document.getElementById("adm-med-dose").value.trim() || null,
        });
        ns.notify.toast("Patient intake chart updated & synced", "success");
        loadWorkspace(sel.care_circle_id);
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    const userSel = document.getElementById("adm-link-user");
    const roleSel = document.getElementById("adm-link-role");
    if (userSel && roleSel) {
      const syncRole = () => {
        const dr = userSel.options[userSel.selectedIndex]?.dataset.role;
        if (dr) roleSel.value = dr;
      };
      syncRole();
      userSel.addEventListener("change", syncRole);
    }

    document.getElementById("adm-link-form")?.addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await ns.api.post(`/api/admin/patients/${sel.care_circle_id}/members`, {
          user_id: userSel.value,
          circle_role: roleSel.value,
        });
        ns.notify.toast("Care member linked & rooms synced", "success");
        loadWorkspace(sel.care_circle_id);
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });

    hudEl.querySelectorAll(".adm-unlink-btn").forEach((b) => {
      b.addEventListener("click", async () => {
        try {
          await ns.api.del(`/api/admin/patients/${sel.care_circle_id}/members/${b.dataset.uid}`);
          ns.notify.toast("Member removed from circle", "info");
          loadWorkspace(sel.care_circle_id);
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
    });

    const uploadForm = document.getElementById("adm-upload-form");
    uploadForm?.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileInput = document.getElementById("adm-rep-file");
      const file = fileInput?.files?.[0];
      if (!file) {
        ns.notify.toast("Select a PDF, text, or scan image file", "info");
        return;
      }
      const btn = document.getElementById("adm-upload-btn");
      const runUpload = async () => {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("title", document.getElementById("adm-rep-title").value.trim());
        fd.append("category", document.getElementById("adm-rep-cat").value);
        const notesVal = document.getElementById("adm-rep-notes").value.trim();
        if (notesVal) fd.append("notes", notesVal);
        await ns.api.upload(`/api/admin/patients/${sel.care_circle_id}/reports`, fd);
        ns.notify.toast("Document uploaded — AI extracted & synced to Patient + Oncologist", "success", 4000);
        loadWorkspace(sel.care_circle_id);
      };
      try {
        if (ns.craft?.withButtonProgress && btn) {
          await ns.craft.withButtonProgress(btn, runUpload, { loadingLabel: "Syncing AI…", doneLabel: "Synced" });
        } else {
          await runUpload();
        }
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    });
  }

  function openCreatePatientModal() {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    const dir = overview?.directory || { clinicians: [], caregivers: [], family_members: [] };
    card.innerHTML = `
      <div class="modal-header"><h3>New Hospital Patient Intake</h3><button type="button" class="icon-btn" id="adm-c-close">✕</button></div>
      <form id="adm-create-form" style="display:flex;flex-direction:column;gap:8px;">
        <div class="reg-grid-2">
          <input id="adm-c-user" class="input" required minlength="3" maxlength="32" pattern="[A-Za-z0-9._\\-]+" placeholder="Patient Username (e.g. anita_p)" />
          <input id="adm-c-name" class="input" required maxlength="64" placeholder="Full Name (e.g. Anita Rao)" />
        </div>
        <div class="reg-grid-2">
          <input id="adm-c-dx" class="input" placeholder="Diagnosis (e.g. Breast Cancer)" />
          <input id="adm-c-stage" class="input" placeholder="Stage (e.g. Stage II)" />
        </div>
        <div class="reg-grid-2">
          <input id="adm-c-reg" class="input" placeholder="Chemo Regimen (optional)" />
          <input id="adm-c-allergies" class="input" placeholder="Allergies (comma-separated)" />
        </div>
        <div class="reg-grid-2">
          <input id="adm-c-ec-name" class="input" placeholder="ER Contact Name" />
          <input id="adm-c-ec-phone" class="input" placeholder="ER Contact Phone" />
        </div>
        <div class="reg-grid-2">
          <select id="adm-c-doc" class="input">
            <option value="">Assign Oncologist (optional)</option>
            ${dir.clinicians.map((u) => `<option value="${u.id}">${esc(u.display_name)}</option>`).join("")}
          </select>
          <select id="adm-c-cg" class="input">
            <option value="">Assign Caregiver (optional)</option>
            ${dir.caregivers.map((u) => `<option value="${u.id}">${esc(u.display_name)}</option>`).join("")}
          </select>
        </div>
        <button type="submit" class="btn btn-primary btn-full">Create Patient Profile &amp; Generate Claim PIN</button>
      </form>
    `;
    backdrop.classList.remove("hidden");
    document.getElementById("adm-c-close").onclick = () => backdrop.classList.add("hidden");
    document.getElementById("adm-create-form").onsubmit = async (e) => {
      e.preventDefault();
      try {
        const allergies = (document.getElementById("adm-c-allergies").value || "").split(",").map((s) => s.trim()).filter(Boolean);
        lastClaimInfo = await ns.api.post("/api/admin/patients", {
          username: document.getElementById("adm-c-user").value.trim(),
          display_name: document.getElementById("adm-c-name").value.trim(),
          cancer_type: document.getElementById("adm-c-dx").value.trim() || null,
          stage: document.getElementById("adm-c-stage").value.trim() || null,
          regimen_name: document.getElementById("adm-c-reg").value.trim() || null,
          allergies,
          emergency_contact_name: document.getElementById("adm-c-ec-name").value.trim() || null,
          emergency_contact_phone: document.getElementById("adm-c-ec-phone").value.trim() || null,
          clinician_id: document.getElementById("adm-c-doc").value || null,
          caregiver_id: document.getElementById("adm-c-cg").value || null,
        });
        backdrop.classList.add("hidden");
        ns.notify.toast(`Created chart for ${lastClaimInfo.display_name} (Claim PIN: ${lastClaimInfo.claim_code})`, "success", 5000);
        loadWorkspace(lastClaimInfo.care_circle_id);
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    };
  }

  ns.admin = {
    loadWorkspace,
  };
})(window.LanApp);
