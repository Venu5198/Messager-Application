/* OncoCircle AI Welcome Page — Solvane Curtain Reveal, Theme Toggle & Feature Sheet */
(function () {
  const { api } = window.LanApp;
  const root = document.documentElement;
  const loader = document.getElementById("welcome-loader");

  // Single bright White theme across the whole application
  api.applyTheme("light");

  // If user already has an active session, update primary CTA to go straight to dashboard
  if (api.getToken()) {
    api
      .get("/api/auth/me", { skipAuthRedirect: true })
      .then(() => {
        const cta = document.getElementById("welcome-primary-cta");
        const label = document.getElementById("welcome-cta-label");
        const signin = document.getElementById("welcome-signin-link");
        if (cta) cta.href = "/";
        if (label) label.textContent = "Open Care Circle";
        if (signin) {
          signin.href = "/";
          signin.textContent = "Dashboard";
        }
      })
      .catch(() => {
        api.setToken(null);
      });
  }

  // Frosted Glass + Blurred Logo Footer scroll reaction (shrink CTA gently & settle glass footer)
  const footerEl = document.getElementById("welcome-footer");
  if (footerEl && typeof IntersectionObserver !== "undefined") {
    const footerObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          document.body.classList.toggle("footer-in-view", entry.isIntersecting);
        });
      },
      { threshold: 0.12 }
    );
    footerObs.observe(footerEl);
  }
  // Rewrite portal links inside footer to match current hostname dynamically
  document.querySelectorAll("[data-portal-port]").forEach((a) => {
    const p = a.getAttribute("data-portal-port");
    if (p) {
      a.href = `${window.location.protocol}//${window.location.hostname}:${p}/login`;
    }
  });

  // Feature overview drawer
  const drawer = document.getElementById("welcome-drawer");
  const menuBtn = document.getElementById("welcome-menu-btn");
  const closeBtn = document.getElementById("w-drawer-close");
  const topicLinks = document.querySelectorAll("[data-drawer]");

  function openDrawer(topic) {
    if (!drawer) return;
    drawer.classList.remove("hidden");
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "true");
    drawer.querySelectorAll("[data-topic]").forEach((el) => {
      el.classList.toggle("active", Boolean(topic && el.dataset.topic === topic));
    });
  }

  function closeDrawer() {
    if (!drawer) return;
    drawer.classList.add("hidden");
    if (menuBtn) menuBtn.setAttribute("aria-expanded", "false");
  }

  topicLinks.forEach((btn) => {
    btn.addEventListener("click", () => openDrawer(btn.dataset.drawer));
  });
  if (menuBtn) menuBtn.addEventListener("click", () => openDrawer("triage"));
  if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
  if (drawer) {
    drawer.addEventListener("click", (e) => {
      if (e.target === drawer) closeDrawer();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeDrawer();
  });

  // Fast Doherty-threshold reveal (< 320ms): avoid blocking first paint with a full-screen curtain
  if (loader) loader.remove();
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) return;

  document.querySelectorAll(".w-head .w-word > span").forEach((span, idx) => {
    span.animate?.(
      [{ opacity: 0.65, transform: "translateY(14px)" }, { opacity: 1, transform: "translateY(0)" }],
      { duration: 240, delay: idx * 24, easing: "cubic-bezier(0.16, 1, 0.3, 1)", fill: "backwards" }
    );
  });

  [".w-inline-card", ".w-duo-card", ".w-stat.s1", ".w-stat.s2", ".w-copy", ".w-cta"].forEach((sel, idx) => {
    const el = document.querySelector(sel);
    el?.animate?.(
      [{ opacity: 0.72, transform: "translateY(8px)" }, { opacity: 1, transform: "translateY(0)" }],
      { duration: 240, delay: 40 + idx * 28, easing: "cubic-bezier(0.16, 1, 0.3, 1)", fill: "backwards" }
    );
  });
})();
