/* Login & registration page logic */
(function () {
  const { api } = window.LanApp;
  api.applyTheme(api.getTheme());

  const themeBtn = document.getElementById("theme-toggle-btn");
  if (themeBtn) themeBtn.addEventListener("click", () => api.toggleTheme());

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
  const errorBanner = document.getElementById("auth-error");

  function showError(msg) {
    if (!msg) {
      errorBanner.classList.add("hidden");
      errorBanner.textContent = "";
      return;
    }
    errorBanner.textContent = msg;
    errorBanner.classList.remove("hidden");
  }

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      showError("");
      const target = tab.dataset.tab;
      tabs.forEach((t) => {
        const active = t.dataset.tab === target;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", active ? "true" : "false");
      });
      loginForm.classList.toggle("hidden", target !== "login");
      registerForm.classList.toggle("hidden", target !== "register");
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    const btn = document.getElementById("login-submit");
    btn.disabled = true;
    btn.textContent = "Signing in...";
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
      btn.textContent = "Sign In";
    }
  });

  const roleBtns = document.querySelectorAll("#reg-role-selector .role-opt");
  const roleInput = document.getElementById("reg-role");
  const specWrap = document.getElementById("reg-specialty-wrap");
  roleBtns.forEach((b) => {
    b.addEventListener("click", () => {
      roleBtns.forEach((x) => x.classList.toggle("active", x === b));
      if (roleInput) roleInput.value = b.dataset.role;
      if (specWrap) specWrap.classList.toggle("hidden", b.dataset.role === "patient");
    });
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    showError("");
    const btn = document.getElementById("register-submit");
    btn.disabled = true;
    btn.textContent = "Creating account...";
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
      window.location.href = "/";
    } catch (err) {
      showError(err.message);
    } finally {
      btn.disabled = false;
      btn.textContent = "Create Account";
    }
  });
})();
