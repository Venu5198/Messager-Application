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

  // 01. Animated Mode / Reading-Density Switch (View Transition API + smooth token morph fallback)
  function animateModeSwitch(mutatorFn) {
    if (typeof mutatorFn !== "function") return;
    if (isReducedMotion()) {
      mutatorFn();
      return;
    }
    if (typeof document.startViewTransition === "function") {
      try {
        document.startViewTransition(() => mutatorFn());
        return;
      } catch (_) {}
    }
    document.body.classList.add("craft-mode-morph");
    mutatorFn();
    setTimeout(() => document.body.classList.remove("craft-mode-morph"), 300);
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
    if (variant === "admin") {
      container.innerHTML = `
        <div class="hud-container craft-skeleton-shell" aria-busy="true" aria-label="Loading hospital intake desk">
          <div class="admin-kpi-grid">
            <div class="hud-card admin-kpi-card craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-line w40"></div></div>
            <div class="hud-card admin-kpi-card craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-line w40"></div></div>
            <div class="hud-card admin-kpi-card craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-line w40"></div></div>
            <div class="hud-card admin-kpi-card craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-line w40"></div></div>
          </div>
          <div class="admin-desk">
            <aside class="clin-roster craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-pill"></div><div class="craft-sk-pill"></div><div class="craft-sk-pill"></div></aside>
            <main class="clin-main"><div class="hud-card craft-sk-block" style="min-height:240px;"><div class="craft-sk-line w50"></div><div class="craft-sk-box"></div></div></main>
          </div>
        </div>
      `;
      return;
    }
    if (variant === "clinician") {
      container.innerHTML = `
        <div class="clin-shell craft-skeleton-shell" aria-busy="true" aria-label="Loading clinician desk">
          <aside class="clin-col clin-roster-col">
            <div class="hud-card craft-sk-block">
              <div class="craft-sk-line w60"></div>
              <div class="craft-sk-pill"></div>
              <div class="craft-sk-pill"></div>
              <div class="craft-sk-pill"></div>
            </div>
          </aside>
          <section class="clin-main-grid">
            <div class="hud-card clin-span-12 craft-sk-block"><div class="craft-sk-line w50"></div><div class="craft-sk-line w90"></div></div>
            <div class="hud-card clin-span-7 craft-sk-block" style="min-height:300px;"><div class="craft-sk-line w40"></div><div class="craft-sk-box"></div></div>
            <div class="hud-card clin-span-5 craft-sk-block" style="min-height:300px;"><div class="craft-sk-line w60"></div><div class="craft-sk-box"></div></div>
          </section>
        </div>
      `;
      return;
    }
    if (variant === "family") {
      container.innerHTML = `
        <div class="hud-container craft-skeleton-shell" aria-busy="true" aria-label="Loading family support">
          <div class="hud-card craft-sk-block"><div class="craft-sk-line w50"></div><div class="craft-sk-line w80"></div></div>
          <div class="hud-bento-grid">
            <div class="hud-card bento-span-7 craft-sk-block"><div class="craft-sk-line w60"></div><div class="craft-sk-box"></div></div>
            <div class="hud-card bento-span-5 craft-sk-block"><div class="craft-sk-line w50"></div><div class="craft-sk-box"></div></div>
          </div>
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

  // 05. Elastic Overscroll (GPU rubber-band at scroll boundaries, zero layout shift)
  function bindElasticScroll(el) {
    if (!el || el.dataset.craftElastic === "1") return;
    el.dataset.craftElastic = "1";
    el.classList.add("craft-elastic-target");
    let snapTimer = null;
    let currentOffset = 0;

    const bounceBack = () => {
      if (snapTimer) clearTimeout(snapTimer);
      snapTimer = setTimeout(() => {
        currentOffset = 0;
        el.style.transform = "";
      }, 95);
    };

    el.addEventListener(
      "wheel",
      (ev) => {
        if (isReducedMotion() || Math.abs(ev.deltaY) < 4) return;
        const atTop = el.scrollTop <= 1 && ev.deltaY < 0;
        const atBottom = el.scrollTop + el.clientHeight >= el.scrollHeight - 2 && ev.deltaY > 0;
        if (!atTop && !atBottom) return;
        const impulse = atTop ? Math.min(12, Math.abs(ev.deltaY) * 0.14) : -Math.min(12, Math.abs(ev.deltaY) * 0.14);
        currentOffset = Math.max(-12, Math.min(12, impulse));
        el.style.transform = `translate3d(0, ${currentOffset.toFixed(1)}px, 0)`;
        bounceBack();
      },
      { passive: true }
    );
  }

  // 06. Swipe-to-Action (Horizontal swipe gesture on Care Room messages -> Reply)
  function bindSwipeToAction(rowEl, options = {}) {
    if (!rowEl || rowEl.dataset.craftSwipeBound === "1") return;
    rowEl.dataset.craftSwipeBound = "1";
    const onTrigger = options.onTrigger;
    if (typeof onTrigger !== "function") return;

    const bubble = rowEl.querySelector(".message-bubble");
    if (!bubble) return;
    const hint = document.createElement("span");
    hint.className = "craft-swipe-hint";
    hint.textContent = options.label || "↩ Reply";
    rowEl.appendChild(hint);

    let startX = 0;
    let startY = 0;
    let dragging = false;
    let dx = 0;

    rowEl.addEventListener("pointerdown", (ev) => {
      if (isReducedMotion() || (ev.button !== undefined && ev.button !== 0)) return;
      if (ev.target && ev.target.closest && ev.target.closest("button, a, input, textarea, select")) return;
      startX = ev.clientX;
      startY = ev.clientY;
      dx = 0;
      dragging = true;
    });

    rowEl.addEventListener("pointermove", (ev) => {
      if (!dragging) return;
      const moveX = ev.clientX - startX;
      const moveY = ev.clientY - startY;
      if (Math.abs(moveY) > Math.abs(moveX) && Math.abs(moveX) < 14) {
        dragging = false;
        return;
      }
      if (moveX <= 6) {
        dx = 0;
        bubble.style.transform = "";
        hint.style.opacity = "0";
        rowEl.classList.remove("is-swiping", "swipe-armed");
        return;
      }
      dx = Math.min(72, moveX * 0.65);
      rowEl.classList.add("is-swiping");
      rowEl.classList.toggle("swipe-armed", dx >= 48);
      bubble.style.transform = `translate3d(${dx.toFixed(1)}px, 0, 0)`;
      hint.style.opacity = Math.min(1, dx / 44).toFixed(2);
      hint.style.transform = `translateY(-50%) scale(${(0.78 + Math.min(0.28, dx / 180)).toFixed(2)})`;
    });

    const endSwipe = () => {
      if (!dragging) return;
      dragging = false;
      const armed = dx >= 48;
      rowEl.classList.remove("is-swiping", "swipe-armed");
      bubble.style.transition = "transform 240ms cubic-bezier(0.22, 1, 0.36, 1)";
      bubble.style.transform = "";
      hint.style.opacity = "0";
      setTimeout(() => {
        bubble.style.transition = "";
      }, 250);
      if (armed) onTrigger();
      dx = 0;
    };

    rowEl.addEventListener("pointerup", endSwipe);
    rowEl.addEventListener("pointercancel", endSwipe);
  }

  // 08. Selection-Aware Floating Toolbar (Copy | Ask OncoGuide AI | Listen)
  let selectionBarEl = null;
  function initSelectionToolbar() {
    if (typeof document === "undefined" || document.body?.dataset?.craftSelInit === "1") return;
    if (document.body) document.body.dataset.craftSelInit = "1";

    const hideBar = () => {
      if (selectionBarEl) selectionBarEl.classList.add("hidden");
    };

    const ensureBar = () => {
      if (selectionBarEl) return selectionBarEl;
      selectionBarEl = document.createElement("div");
      selectionBarEl.id = "craft-selection-toolbar";
      selectionBarEl.className = "craft-selection-bar hidden";
      selectionBarEl.setAttribute("role", "toolbar");
      selectionBarEl.setAttribute("aria-label", "Selected text actions");
      selectionBarEl.innerHTML = `
        <button type="button" class="craft-sel-btn" data-act="copy">📋 Copy</button>
        <button type="button" class="craft-sel-btn" data-act="ai">✨ Ask OncoGuide AI</button>
        <button type="button" class="craft-sel-btn" data-act="speak">🔊 Listen</button>
      `;
      selectionBarEl.addEventListener("mousedown", (e) => e.preventDefault());
      selectionBarEl.addEventListener("click", (e) => {
        const btn = e.target.closest(".craft-sel-btn");
        if (!btn) return;
        const text = selectionBarEl.dataset.selectedText || "";
        const act = btn.dataset.act;
        if (!text) return;
        if (act === "copy") {
          ns.notify?.copyText?.(text);
          hideBar();
          window.getSelection?.()?.removeAllRanges?.();
        } else if (act === "ai") {
          hideBar();
          window.getSelection?.()?.removeAllRanges?.();
          if (ns.agent?.openWithPrompt) {
            const conv = ns.chat?.getActiveConversation?.();
            ns.agent.openWithPrompt(`Please explain this clinical phrase in plain, calm language: "${text.slice(0, 420)}"`, conv?.id || null);
          } else {
            ns.notify?.toast?.("OncoGuide AI is available on patient/clinician views", "info");
          }
        } else if (act === "speak") {
          ns.notify?.speakText?.(text, btn);
        }
      });
      document.body.appendChild(selectionBarEl);
      return selectionBarEl;
    };

    const updateFromSelection = () => {
      const sel = window.getSelection?.();
      if (!sel || sel.isCollapsed || !sel.rangeCount) {
        hideBar();
        return;
      }
      const text = sel.toString().trim();
      if (text.length < 6) {
        hideBar();
        return;
      }
      const anchorNode = sel.anchorNode?.nodeType === 3 ? sel.anchorNode.parentElement : sel.anchorNode;
      const inClinicalSurface = anchorNode && anchorNode.closest && anchorNode.closest(".message-text, .report-card, .agent-turn, .clin-soap-card, .bm3d-focus-card");
      if (!inClinicalSurface) {
        hideBar();
        return;
      }
      const rect = sel.getRangeAt(0).getBoundingClientRect();
      if (!rect || (!rect.width && !rect.height)) {
        hideBar();
        return;
      }
      const bar = ensureBar();
      bar.dataset.selectedText = text;
      bar.classList.remove("hidden");
      const barW = bar.offsetWidth || 250;
      const left = Math.max(10, Math.min(window.innerWidth - barW - 10, rect.left + rect.width / 2 - barW / 2));
      const top = Math.max(10, rect.top - 42);
      bar.style.left = `${left.toFixed(0)}px`;
      bar.style.top = `${top.toFixed(0)}px`;
    };

    document.addEventListener("mouseup", () => setTimeout(updateFromSelection, 20));
    document.addEventListener("keyup", () => setTimeout(updateFromSelection, 30));
    document.addEventListener("selectionchange", () => {
      const sel = window.getSelection?.();
      if (!sel || sel.isCollapsed) hideBar();
    });
  }

  // 09. Particle Burst Feedback (Positive clinical milestones)
  function spawnParticleBurst(anchorEl) {
    if (!anchorEl || isReducedMotion()) return;
    requestAnimationFrame(() => {
      const rect = anchorEl.getBoundingClientRect();
      if (!rect.width && !rect.height) return;
      const cx = rect.left + rect.width / 2;
      const cy = rect.top + rect.height / 2;
      const colors = ["#0d9488", "#10b981", "#38bdf8", "#f59e0b", "#14b8a6"];
      const count = 8;
      for (let i = 0; i < count; i++) {
        const dot = document.createElement("span");
        dot.className = "craft-burst-dot";
        dot.setAttribute("aria-hidden", "true");
        const angle = (Math.PI * 2 * i) / count + (i % 2 ? 0.18 : -0.14);
        const dist = 22 + (i % 3) * 8;
        dot.style.left = `${cx - 3}px`;
        dot.style.top = `${cy - 3}px`;
        dot.style.background = colors[i % colors.length];
        dot.style.setProperty("--tx", `${(Math.cos(angle) * dist).toFixed(1)}px`);
        dot.style.setProperty("--ty", `${(Math.sin(angle) * dist - 6).toFixed(1)}px`);
        document.body.appendChild(dot);
        setTimeout(() => dot.remove(), 560);
      }
    });
  }

  // Auto-attach Origin-Aware bloom onto #modal-card when #modal-backdrop opens + selection toolbar
  function initModalOriginObserver() {
    initSelectionToolbar();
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
    animateModeSwitch,
    animateTabGlider,
    bindHoldConfirm,
    withButtonProgress,
    applyOriginPop,
    initExpandSearch,
    renderSkeletonHud,
    markSkeletonHandoff,
    spawnCalmHeart,
    bindElasticScroll,
    bindSwipeToAction,
    initSelectionToolbar,
    spawnParticleBurst,
  };
})(window.LanApp = window.LanApp || {});
