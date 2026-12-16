/* Login & registration page logic */
(function () {
  const { api } = window.LanApp;
  api.applyTheme("light");

  // Redirect if already signed in
  if (api.getToken()) {
    api
      .get("/api/auth/me", { skipAuthRedirect: true })
      .then(() => {
        window.location.href = "/";
      })
      .catch(() => {
        api.setToken(null);
      });
  }

  const tabs = document.querySelectorAll(".auth-tab");
  const loginForm = document.getElementById("login-form");
  const registerForm = document.getElementById("register-form");
  const claimForm = document.getElementById("claim-form");
  const errorBanner = document.getElementById("auth-error");

  function setActiveTab(target) {
    tabs.forEach((t) => {
      const active = t.dataset.tab === target;
      t.classList.toggle("active", active);
      t.setAttribute("aria-selected", active ? "true" : "false");
    });
    loginForm.classList.toggle("hidden", target !== "login");
    registerForm.classList.toggle("hidden", target !== "register");
    if (claimForm) claimForm.classList.toggle("hidden", target !== "claim");
  }

  function setBtnLabel(btn, text) {
    const labelSpan = btn ? btn.querySelector("span:not(.aurai-cta-arrow)") : null;
    if (labelSpan) {
      labelSpan.textContent = text;
    } else if (btn) {
      btn.textContent = text;
    }
  }

  function showError(msg) {
    if (!msg) {
      errorBanner.classList.add("hidden");
      errorBanner.textContent = "";
      return;
    }
    errorBanner.textContent = msg;
    errorBanner.classList.remove("hidden");
  }

  const initialTab = new URLSearchParams(window.location.search).get("tab");
  if (initialTab === "register" || initialTab === "login" || initialTab === "claim") {
    setActiveTab(initialTab);
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      showError("");
      setActiveTab(tab.dataset.tab);
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    const btn = document.getElementById("login-submit");
    btn.disabled = true;
    setBtnLabel(btn, "Signing in...");
    try {
      const res = await api.post(
        "/api/auth/login",
        {
          username: document.getElementById("login-username").value,
          password: document.getElementById("login-password").value,
        },
        { skipAuthRedirect: true }
      );
      api.setToken(res.access_token);
      window.location.href = "/";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      setBtnLabel(btn, "Sign In");
    }
  });

  const roleBtns = document.querySelectorAll("#reg-role-selector .role-opt");
  const roleInput = document.getElementById("reg-role");
  const specWrap = document.getElementById("reg-specialty-wrap");
  const patientWrap = document.getElementById("reg-patient-wrap");
  roleBtns.forEach((b) => {
    b.addEventListener("click", () => {
      roleBtns.forEach((x) => x.classList.toggle("active", x === b));
      if (roleInput) roleInput.value = b.dataset.role;
      if (specWrap) specWrap.classList.toggle("hidden", b.dataset.role === "patient");
      if (patientWrap) patientWrap.classList.toggle("hidden", b.dataset.role !== "patient");
    });
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    const btn = document.getElementById("register-submit");
    btn.disabled = true;
    setBtnLabel(btn, "Creating account...");
    const selectedRole = roleInput ? roleInput.value : "patient";
    const specEl = document.getElementById("reg-specialty");
    try {
      const res = await api.post(
        "/api/auth/register",
        {
          username: document.getElementById("reg-username").value,
          display_name: document.getElementById("reg-display-name").value,
          password: document.getElementById("reg-password").value,
          role: selectedRole,
          specialty: specEl && specEl.value.trim() ? specEl.value.trim() : null,
        },
        { skipAuthRedirect: true }
      );
      api.setToken(res.access_token);
      if (selectedRole === "patient") {
        const cancerType = document.getElementById("reg-cancer-type")?.value.trim() || null;
        const stage = document.getElementById("reg-stage")?.value.trim() || null;
        const rawAllergies = document.getElementById("reg-allergies")?.value || "";
        const allergies = rawAllergies.split(",").map((s) => s.trim()).filter(Boolean);
        const ecName = document.getElementById("reg-ec-name")?.value.trim() || null;
        const ecPhone = document.getElementById("reg-ec-phone")?.value.trim() || null;
        await api
          .post(
            "/api/care-circles",
            {
              cancer_type: cancerType,
              stage,
              allergies,
              emergency_contact_name: ecName,
              emergency_contact_phone: ecPhone,
            },
            { skipAuthRedirect: true }
          )
          .catch(() => {});
      }
      window.location.href = "/";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      setBtnLabel(btn, "Create Account");
    }
  });

  claimForm?.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    const btn = document.getElementById("claim-submit");
    btn.disabled = true;
    setBtnLabel(btn, "Activating...");
    try {
      const res = await api.post(
        "/api/auth/claim",
        {
          username: document.getElementById("claim-username").value,
          claim_code: document.getElementById("claim-code").value,
          new_password: document.getElementById("claim-password").value,
        },
        { skipAuthRedirect: true }
      );
      api.setToken(res.access_token);
      window.location.href = "/";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      setBtnLabel(btn, "Activate Care Circle");
    }
  });
})();
