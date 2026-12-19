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

  // Solvane Curtain & Staggered Per-Word Entrance
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce) {
    if (loader) loader.remove();
    return;
  }

  root.classList.add("js-intro");
  const anims = [];
  const run = (el, kf, opts) => {
    if (!el || typeof el.animate !== "function") return null;
    const a = el.animate(kf, Object.assign({ fill: "forwards" }, opts));
    a.pause();
    anims.push(a);
    return a;
  };

  if (loader) {
    run(
      loader,
      [{ clipPath: "inset(0 0 0 0)" }, { clipPath: "inset(100% 0 0 0)" }],
      { delay: 650, duration: 580, easing: "cubic-bezier(0.65, 0, 0.35, 1)" }
    );
  }

  const wordStarts = [900, 1080, 1200, 1320, 1440, 1540, 1640];
  document.querySelectorAll(".w-head .w-word > span").forEach((span, idx) => {
    run(
      span,
      [{ transform: "translateY(112%)" }, { transform: "translateY(0)" }],
      { delay: wordStarts[idx] || 1100 + idx * 100, duration: 680, easing: "cubic-bezier(0.16, 1, 0.3, 1)" }
    );
  });

  const fadeOrder = [".w-logo", ".w-nav", ".w-inline-card", ".w-duo-card", ".w-stat.s1", ".w-vsep", ".w-stat.s2", ".w-copy", ".w-cta"];
  fadeOrder.forEach((sel, idx) => {
    run(
      document.querySelector(sel),
      [{ opacity: 0, transform: "translateY(14px)" }, { opacity: 1, transform: "translateY(0)" }],
      { delay: 1120 + idx * 70, duration: 720, easing: "cubic-bezier(0.16, 1, 0.3, 1)" }
    );
  });

  run(
    document.querySelector(".w-rule"),
    [{ transform: "scaleX(0)" }, { transform: "scaleX(1)" }],
    { delay: 1400, duration: 820, easing: "cubic-bezier(0.65, 0, 0.35, 1)" }
  );

  let started = false;
  function startIntro() {
    if (started) return;
    started = true;
    anims.forEach((a) => a.play());
    if (anims[0] && loader) {
      anims[0].finished.then(() => loader.remove()).catch(() => loader.remove());
    }
    const last = anims[anims.length - 1];
    if (last) {
      last.finished.then(() => root.classList.remove("js-intro")).catch(() => root.classList.remove("js-intro"));
    } else {
      root.classList.remove("js-intro");
    }
  }

  Promise.race([document.fonts.ready, new Promise((r) => setTimeout(r, 900))]).then(startIntro);
  setTimeout(() => {
    startIntro();
    if (loader && document.body.contains(loader)) {
      setTimeout(() => loader.remove(), 1400);
    }
  }, 1500);
})();
