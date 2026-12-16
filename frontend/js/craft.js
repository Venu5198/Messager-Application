/* OncoCircle AI — High-craft accessible UI micro-interactions
 * Accessibility guardrail: every non-essential motion flattens cleanly under
 * `prefers-reduced-motion: reduce` and `body.neuropathy-mode` (Big Tap).
 */
(function (ns) {
  "use strict";

  function isReducedMotion() {
    if (typeof document !== "undefined" && document.body?.classList?.contains("neuropathy-mode")) {
      return true;
    }
    return Boolean(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
  }

  // 1. Tab Pill Glide: leading edge stretches first, trailing edge catches up
  function animateTabGlider(navEl, gliderEl, activeBtn) {
    if (!navEl || !gliderEl || !activeBtn || !activeBtn.offsetWidth) return;
    const targetLeft = activeBtn.offsetLeft;
    const targetWidth = activeBtn.offsetWidth;
    const prev = navEl._craftPrevGlider;

    navEl.classList.add("has-glider");
    if (navEl._craftGliderTimer) {
      clearTimeout(navEl._craftGliderTimer);
      navEl._craftGliderTimer = null;
    }

    if (!prev || isReducedMotion() || (prev.left === targetLeft && prev.width === targetWidth)) {
      gliderEl.classList.remove("is-gliding-lead");
      gliderEl.style.width = `${targetWidth}px`;
      gliderEl.style.transform = `translate3d(${targetLeft}px, 0, 0)`;
      navEl._craftPrevGlider = { left: targetLeft, width: targetWidth };
      return;
    }

    const stretchLeft = Math.min(prev.left, targetLeft);
    const stretchRight = Math.max(prev.left + prev.width, targetLeft + targetWidth);
    const stretchWidth = Math.max(targetWidth, stretchRight - stretchLeft);

    gliderEl.classList.add("is-gliding-lead");
    gliderEl.style.width = `${stretchWidth}px`;
    gliderEl.style.transform = `translate3d(${stretchLeft}px, 0, 0)`;

    navEl._craftGliderTimer = setTimeout(() => {
      gliderEl.classList.remove("is-gliding-lead");
      gliderEl.style.width = `${targetWidth}px`;
      gliderEl.style.transform = `translate3d(${targetLeft}px, 0, 0)`;
      navEl._craftGliderTimer = null;
    }, 95);

    navEl._craftPrevGlider = { left: targetLeft, width: targetWidth };
  }

  // 2. Hold-to-Confirm: fills smoothly while held, drains back on early release
  let lastHoldHintAt = 0;
  function bindHoldConfirm(el, options = {}) {
    if (!el || el.dataset.craftHoldBound === "1") return;
    el.dataset.craftHoldBound = "1";
    const durationMs = Number(options.durationMs || 850);
    const hintText = options.hintText || "Hold briefly to confirm delete";
    const onConfirm = options.onConfirm;
    if (typeof onConfirm !== "function") return;

    el.classList.add("craft-hold-btn");
    if (!el.getAttribute("title")) {
      el.setAttribute("title", `${hintText} (Hold)`);
    }

    let rafId = null;
    let startAt = 0;
    let holding = false;
    let busy = false;
    let pointerInside = false;

    const resetBar = () => {
      holding = false;
      el.classList.remove("is-holding");
      el.classList.add("is-draining");
      el.style.setProperty("--craft-hold-pct", "0%");
      setTimeout(() => el.classList.remove("is-draining"), 260);
    };

    const runConfirm = async () => {
      if (busy) return;
      busy = true;
      el.classList.remove("is-holding", "is-draining");
      el.classList.add("is-confirmed");
      el.style.setProperty("--craft-hold-pct", "100%");
      try {
        await onConfirm(el);
      } finally {
        busy = false;
        if (document.body.contains(el)) {
          el.classList.remove("is-confirmed");
          el.style.setProperty("--craft-hold-pct", "0%");
        }
      }
    };

    const tick = (now) => {
      if (!holding) return;
      const pct = Math.min(1, (now - startAt) / durationMs);
      el.style.setProperty("--craft-hold-pct", `${(pct * 100).toFixed(1)}%`);
      if (pct >= 1) {
        holding = false;
        rafId = null;
        runConfirm();
        return;
      }
      rafId = requestAnimationFrame(tick);
    };

    el.addEventListener("pointerdown", (ev) => {
      if (busy || (ev.button !== undefined && ev.button !== 0)) return;
      ev.preventDefault();
      if (isReducedMotion() && options.instantInAccessibleMode) {
        runConfirm();
        return;
      }
      holding = true;
      pointerInside = true;
      startAt = performance.now();
      el.classList.remove("is-draining", "is-confirmed");
      el.classList.add("is-holding");
      el.style.setProperty("--craft-hold-pct", "4%");
      try {
        el.setPointerCapture?.(ev.pointerId);
      } catch (_) {}
      if (rafId) cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(tick);
    });

    const cancelHold = (wasRelease) => {
      if (!holding) return;
      const heldMs = performance.now() - startAt;
      if (rafId) {
        cancelAnimationFrame(rafId);
        rafId = null;
      }
      resetBar();
      if (wasRelease && heldMs < durationMs && heldMs > 20 && pointerInside) {
        const now = Date.now();
        if (now - lastHoldHintAt > 1800) {
          lastHoldHintAt = now;
          ns.notify?.toast?.(hintText, "info", 1900);
        }
      }
    };

    el.addEventListener("pointerup", (ev) => {
      try {
        el.releasePointerCapture?.(ev.pointerId);
      } catch (_) {}
      cancelHold(true);
    });
    el.addEventListener("pointercancel", () => cancelHold(false));
    el.addEventListener("pointerleave", () => {
      pointerInside = false;
      cancelHold(false);
    });

    // Keyboard accessibility: Enter or Space remains immediate & barrier-free
    el.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.preventDefault();
        runConfirm();
      }
    });
  }

  // 3. Button-to-Progress Morph: button -> inline progress pill -> spring checkmark -> restore
  async function withButtonProgress(btn, asyncFn, options = {}) {
    if (!btn) return asyncFn();
    if (btn.dataset.craftBusy === "1") return undefined;

    const loadingLabel = options.loadingLabel || "Saving…";
    const doneLabel = options.doneLabel || "Saved";
    const originalHtml = btn.innerHTML;
    const originalMinW = btn.style.minWidth || "";
    const lockedWidth = Math.max(btn.offsetWidth || 0, 96);

    btn.dataset.craftBusy = "1";
    btn.disabled = true;
    btn.style.minWidth = `${lockedWidth}px`;
    btn.classList.add("craft-progress-btn", "is-progress");
    btn.classList.remove("is-done");
    btn.innerHTML = `<span class="craft-prog-track"><span class="craft-prog-bar"></span></span><span class="craft-prog-label">${ns.api?.escapeHtml ? ns.api.escapeHtml(loadingLabel) : loadingLabel}</span>`;

    try {
      const result = await asyncFn();
      if (document.body.contains(btn)) {
        btn.classList.remove("is-progress");
        btn.classList.add("is-done");
        btn.innerHTML = `<span class="craft-prog-check" aria-hidden="true">✓</span><span class="craft-prog-label">${ns.api?.escapeHtml ? ns.api.escapeHtml(doneLabel) : doneLabel}</span>`;
        const settleMs = isReducedMotion() ? 280 : 820;
        setTimeout(() => {
          if (!document.body.contains(btn)) return;
          btn.classList.remove("is-done");
          btn.innerHTML = originalHtml;
          btn.style.minWidth = originalMinW;
          btn.disabled = false;
          delete btn.dataset.craftBusy;
        }, settleMs);
      } else {
        delete btn.dataset.craftBusy;
      }
      return result;
    } catch (err) {
      if (document.body.contains(btn)) {
        btn.classList.remove("is-progress", "is-done");
        btn.innerHTML = originalHtml;
        btn.style.minWidth = originalMinW;
        btn.disabled = false;
      }
      delete btn.dataset.craftBusy;
      throw err;
    }
  }

  // 4. Origin-Aware Menu / Popover / Modal: grows from the exact trigger clicked
  function applyOriginPop(menuEl, anchorElOrXY) {
    if (!menuEl) return;
    let ax = null;
    let ay = null;
    if (anchorElOrXY && typeof anchorElOrXY.getBoundingClientRect === "function") {
      const r = anchorElOrXY.getBoundingClientRect();
      if (r.width || r.height) {
        ax = r.left + r.width / 2;
        ay = r.top + r.height / 2;
      }
    } else if (anchorElOrXY && typeof anchorElOrXY.x === "number" && typeof anchorElOrXY.y === "number") {
      ax = anchorElOrXY.x;
      ay = anchorElOrXY.y;
    }

    if (ax !== null && ay !== null) {
      const mr = menuEl.getBoundingClientRect();
      const ox = Math.max(0, Math.min(mr.width || 220, ax - mr.left));
      const oy = Math.max(0, Math.min(mr.height || 180, ay - mr.top));
      menuEl.style.transformOrigin = `${ox.toFixed(0)}px ${oy.toFixed(0)}px`;
    } else {
      menuEl.style.transformOrigin = "top right";
    }

    menuEl.classList.remove("craft-origin-pop");
    void menuEl.offsetWidth;
    menuEl.classList.add("craft-origin-pop");
  }

  // 5. Search Expand: pill unrolls smoothly into full field when tapped or focused
  function initExpandSearch(wrapEl, inputEl, triggerBtn) {
    if (!wrapEl || !inputEl) return;
    const syncState = () => {
      const active = document.activeElement === inputEl || (inputEl.value || "").trim().length > 0;
      wrapEl.classList.toggle("is-expanded", active);
    };
    triggerBtn?.addEventListener("click", () => {
      wrapEl.classList.add("is-expanded");
      setTimeout(() => inputEl.focus(), 40);
    });
    inputEl.addEventListener("focus", syncState);
    inputEl.addEventListener("blur", () => {
      setTimeout(syncState, 90);
    });
    inputEl.addEventListener("input", syncState);
    syncState();
  }

  // 6. Skeleton Handoff: blurred-shimmer reveal replacing empty load flash
  function renderSkeletonHud(container, variant = "patient") {
    if (!container) return;
    if (variant === "clinician") {
      container.innerHTML = `
        <div class="clin-desk craft-skeleton-shell" aria-busy="true" aria-label="Loading clinician desk">
          <aside class="clin-roster craft-sk-block">
            <div class="craft-sk-line w60"></div>
            <div class="craft-sk-pill"></div>
            <div class="craft-sk-pill"></div>
            <div class="craft-sk-pill"></div>
          </aside>
          <main class="clin-main">
            <div class="hud-card craft-sk-block"><div class="craft-sk-line w50"></div><div class="craft-sk-line w90"></div></div>
            <div class="hud-card craft-sk-block" style="min-height:280px;"><div class="craft-sk-line w40"></div><div class="craft-sk-box"></div></div>
          </main>
          <aside class="clin-notes">
            <div class="hud-card craft-sk-block" style="min-height:220px;"><div class="craft-sk-line w60"></div><div class="craft-sk-box"></div></div>
          </aside>
        </div>
      `;
      return;
    }
    container.innerHTML = `
      <div class="hud-container craft-skeleton-shell" aria-busy="true" aria-label="Loading oncology care overview">
        <div class="hud-card craft-sk-block"><div class="craft-sk-line w40"></div><div class="craft-sk-line w80"></div></div>
        <div class="hud-bento-grid">
          <div class="hud-card bento-span-4 craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-box"></div></div>
          <div class="hud-card bento-span-4 craft-sk-block"><div class="craft-sk-line w50"></div><div class="craft-sk-box"></div></div>
          <div class="hud-card bento-span-4 craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-box"></div></div>
        </div>
      </div>
    `;
  }

  function markSkeletonHandoff(targetEl) {
    if (!targetEl || isReducedMotion()) return;
    targetEl.classList.remove("craft-handoff-reveal");
    void targetEl.offsetWidth;
    targetEl.classList.add("craft-handoff-reveal");
    setTimeout(() => {
      targetEl.classList.remove("craft-handoff-reveal");
    }, 340);
  }

  // 7. Calm Care Heart: fills like warm nectar then settles softly for heart reactions
  function spawnCalmHeart(anchorEl) {
    if (!anchorEl || isReducedMotion()) return;
    requestAnimationFrame(() => {
      const rect = anchorEl.getBoundingClientRect();
      if (!rect.width) return;
      const heart = document.createElement("span");
      heart.className = "craft-care-heart";
      heart.setAttribute("aria-hidden", "true");
      heart.innerHTML = `
        <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
          <defs>
            <linearGradient id="craft-heart-fill" x1="0" y1="1" x2="0" y2="0">
              <stop offset="0%" stop-color="#e11d48"/>
              <stop offset="100%" stop-color="#fb7185"/>
            </linearGradient>
          </defs>
          <path class="craft-heart-outline" d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/>
          <path class="craft-heart-liquid" fill="url(#craft-heart-fill)" d="M12 21.35l-1.45-1.32C5.4 15.36 2 12.28 2 8.5 2 5.42 4.42 3 7.5 3c1.74 0 3.41.81 4.5 2.09C13.09 3.81 14.76 3 16.5 3 19.58 3 22 5.42 22 8.5c0 3.78-3.4 6.86-8.55 11.54L12 21.35z"/>
        </svg>
      `;
      heart.style.left = `${rect.left + rect.width / 2 - 12}px`;
      heart.style.top = `${rect.top - 6}px`;
      document.body.appendChild(heart);
      setTimeout(() => heart.remove(), 820);
    });
  }

  // Auto-attach Origin-Aware bloom onto #modal-card when #modal-backdrop opens
  function initModalOriginObserver() {
    let lastAnchor = null;
    document.addEventListener(
      "pointerdown",
      (ev) => {
        const target = ev.target && ev.target.closest ? ev.target.closest("button, a, .quick-pill, .flag-chip") : null;
        if (target) {
          lastAnchor = target;
        } else if (typeof ev.clientX === "number") {
          lastAnchor = { x: ev.clientX, y: ev.clientY };
        }
      },
      true
    );

    const observeBackdrop = () => {
      const backdrop = document.getElementById("modal-backdrop");
      const card = document.getElementById("modal-card");
      if (!backdrop || !card || backdrop.dataset.craftObserved === "1") return;
      backdrop.dataset.craftObserved = "1";
      let wasHidden = backdrop.classList.contains("hidden");
      const mo = new MutationObserver(() => {
        const isHidden = backdrop.classList.contains("hidden");
        if (wasHidden && !isHidden) {
          applyOriginPop(card, lastAnchor);
        }
        wasHidden = isHidden;
      });
      mo.observe(backdrop, { attributes: true, attributeFilter: ["class"] });
    };

    if (document.readyState === "loading") {
      document.addEventListener("DOMContentLoaded", observeBackdrop);
    } else {
      observeBackdrop();
    }
  }
  initModalOriginObserver();

  ns.craft = {
    isReducedMotion,
    animateTabGlider,
    bindHoldConfirm,
    withButtonProgress,
    applyOriginPop,
    initExpandSearch,
    renderSkeletonHud,
    markSkeletonHandoff,
    spawnCalmHeart,
  };
})(window.LanApp = window.LanApp || {});
