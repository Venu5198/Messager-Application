/* Toast notifications, Web Audio chime, Desktop notifications, and clipboard helpers */
window.LanApp = window.LanApp || {};

(function (ns) {
  const SOUND_KEY = "lan_messenger_sound";
  const DESKTOP_NOTIFY_KEY = "lan_messenger_desktop_notify";
  let audioCtx = null;

  function isSoundEnabled() {
    return localStorage.getItem(SOUND_KEY) !== "false";
  }

  function setSoundEnabled(val) {
    localStorage.setItem(SOUND_KEY, val ? "true" : "false");
  }

  function isDesktopNotifyEnabled() {
    return localStorage.getItem(DESKTOP_NOTIFY_KEY) === "true";
  }

  async function setDesktopNotifyEnabled(val) {
    if (val && typeof Notification !== "undefined" && Notification.permission === "default") {
      try {
        await Notification.requestPermission();
      } catch (_) {}
    }
    localStorage.setItem(DESKTOP_NOTIFY_KEY, val ? "true" : "false");
  }

  function playChime() {
    if (!isSoundEnabled()) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return;
      if (!audioCtx) audioCtx = new Ctx();
      if (audioCtx.state === "suspended") audioCtx.resume().catch(() => {});

      const now = audioCtx.currentTime;
      const notes = [659.25, 880]; // soft E5 -> A5 chime
      notes.forEach((freq, idx) => {
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.type = "sine";
        osc.frequency.setValueAtTime(freq, now + idx * 0.08);
        gain.gain.setValueAtTime(0.001, now + idx * 0.08);
        gain.gain.exponentialRampToValueAtTime(0.08, now + idx * 0.08 + 0.02);
        gain.gain.exponentialRampToValueAtTime(0.001, now + idx * 0.08 + 0.18);
        osc.connect(gain);
        gain.connect(audioCtx.destination);
        osc.start(now + idx * 0.08);
        osc.stop(now + idx * 0.08 + 0.2);
      });
    } catch (_) {}
  }

  function notifyIncomingMessage(title, body, onClick) {
    playChime();
    if (!isDesktopNotifyEnabled() || typeof Notification === "undefined") return;
    if (Notification.permission !== "granted") return;
    try {
      const n = new Notification(title, { body: body.slice(0, 120), icon: "/assets/logo.svg" });
      n.onclick = () => {
        window.focus();
        if (onClick) onClick();
        n.close();
      };
    } catch (_) {}
  }

  const pendingUndos = new Set();

  function showToast(message, type = "info", durationMs = 3000) {
    const container = document.getElementById("toast-container");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast ${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, durationMs);
  }

  function toastWithUndo(message, onCommit, options = {}) {
    const container = document.getElementById("toast-container");
    if (!container || typeof onCommit !== "function") {
      if (typeof onCommit === "function") onCommit();
      return;
    }
    const delayMs = Number(options.delayMs || 4500);
    const el = document.createElement("div");
    el.className = "toast success toast-has-undo";
    const span = document.createElement("span");
    span.textContent = message;
    const undoBtn = document.createElement("button");
    undoBtn.type = "button";
    undoBtn.className = "toast-undo-btn";
    undoBtn.textContent = "Undo";
    const track = document.createElement("span");
    track.className = "toast-undo-track";
    track.setAttribute("aria-hidden", "true");
    const bar = document.createElement("span");
    bar.className = "toast-undo-bar";
    bar.style.animationDuration = `${delayMs}ms`;
    track.appendChild(bar);
    el.appendChild(span);
    el.appendChild(undoBtn);
    el.appendChild(track);
    container.appendChild(el);

    let settled = false;
    const entry = {
      flush: () => {
        if (settled) return;
        settled = true;
        clearTimeout(timer);
        pendingUndos.delete(entry);
        el.remove();
        Promise.resolve(onCommit()).catch((err) => showToast(err?.message || "Action failed", "error"));
      },
    };
    const timer = setTimeout(entry.flush, delayMs);
    pendingUndos.add(entry);

    undoBtn.addEventListener("click", () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      pendingUndos.delete(entry);
      el.remove();
      if (typeof options.onUndo === "function") options.onUndo();
      showToast("Cancelled — no changes saved", "info", 2400);
    });
  }

  if (typeof window !== "undefined") {
    window.addEventListener("pagehide", () => {
      Array.from(pendingUndos).forEach((e) => e.flush());
    });
  }

  function fuzzyMatch(haystack, query) {
    const q = String(query || "").trim().toLowerCase();
    if (!q) return true;
    const rawHay = String(haystack || "").toLowerCase();
    const normHay = rawHay.replace(/[\s\-_\/\.]+/g, "");
    const tokens = q.split(/\s+/).filter(Boolean);
    return tokens.every((tok) => {
      const nt = tok.replace(/[\s\-_\/\.]+/g, "");
      return rawHay.includes(tok) || (nt && normHay.includes(nt));
    });
  }

  function formatFixableError(errOrMsg, context = "") {
    const raw = typeof errOrMsg === "string" ? errOrMsg : errOrMsg?.message || "Something went wrong";
    const low = raw.toLowerCase();
    if (low.includes("invalid username") || low.includes("incorrect") || low.includes("401")) {
      return "Incorrect username or password — check spelling & Caps Lock, or use the Hospital Claim tab if you have a Claim PIN.";
    }
    if (low.includes("claim code") || low.includes("not activated")) {
      return "Check your 8-character Claim Code on the Hospital Intake tab, or ask Hospital Intake to generate a new PIN.";
    }
    if (low.includes("already exists") || low.includes("taken")) {
      return "That username is already registered — try adding initials or numbers (e.g. anita_04).";
    }
    if (low.includes("network") || low.includes("failed to fetch")) {
      return `Connection paused${context ? ` while ${context}` : ""} — check Wi-Fi or local server and retry.`;
    }
    return raw;
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        showToast("Copied to clipboard", "success");
        return true;
      }
    } catch (_) {
      // Fall through to textarea fallback for HTTP LAN origins
    }

    const ta = document.createElement("textarea");
    ta.value = text;
    ta.setAttribute("readonly", "");
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showToast("Copied to clipboard", "success");
      return true;
    } catch (_) {
      showToast("Could not copy automatically", "error");
      return false;
    } finally {
      ta.remove();
    }
  }

  let activeSpeakBtn = null;

  function stopSpeaking() {
    if (typeof window.speechSynthesis !== "undefined") {
      window.speechSynthesis.cancel();
    }
    if (activeSpeakBtn) {
      const label = activeSpeakBtn.dataset.origLabel || "🔊 Listen";
      if (ns.craft?.morphIcon) ns.craft.morphIcon(activeSpeakBtn, ns.api?.escapeHtml ? ns.api.escapeHtml(label) : label);
      else activeSpeakBtn.textContent = label;
      activeSpeakBtn.classList.remove("speaking");
      activeSpeakBtn = null;
    }
  }

  function speakText(text, btnEl = null) {
    if (typeof window.speechSynthesis === "undefined" || typeof SpeechSynthesisUtterance === "undefined") {
      showToast("Read aloud is unavailable in this browser", "info");
      return;
    }
    const clean = String(text || "").replace(/\*\*|__|`/g, "").replace(/\s+/g, " ").trim();
    if (!clean) return;
    if (btnEl && activeSpeakBtn === btnEl) {
      stopSpeaking();
      return;
    }
    stopSpeaking();
    const utt = new SpeechSynthesisUtterance(clean.slice(0, 2400));
    utt.rate = 0.95;
    if (btnEl) {
      if (!btnEl.dataset.origLabel) btnEl.dataset.origLabel = btnEl.textContent.trim();
      if (ns.craft?.morphIcon) ns.craft.morphIcon(btnEl, "⏹ Stop");
      else btnEl.textContent = "⏹ Stop";
      btnEl.classList.add("speaking");
      activeSpeakBtn = btnEl;
    }
    utt.onend = stopSpeaking;
    utt.onerror = stopSpeaking;
    window.speechSynthesis.speak(utt);
  }

  let copyPopoverEl = null;

  function closeCopyForAiMenu() {
    if (copyPopoverEl) {
      copyPopoverEl.remove();
      copyPopoverEl = null;
    }
  }

  function openCopyForAiMenu(anchorBtn, payload) {
    if (!anchorBtn || !payload) return;
    if (copyPopoverEl && copyPopoverEl.dataset.owner === anchorBtn.id) {
      closeCopyForAiMenu();
      return;
    }
    closeCopyForAiMenu();
    const pop = document.createElement("div");
    pop.className = "copy-ai-popover";
    pop.setAttribute("role", "menu");
    pop.dataset.owner = anchorBtn.id || "btn";
    pop.innerHTML = `
      <button type="button" class="copy-ai-opt" data-act="ask">✨ Ask OncoGuide AI</button>
      <button type="button" class="copy-ai-opt" data-act="md">📋 Copy Summary</button>
      <button type="button" class="copy-ai-opt" data-act="prompt">💬 Copy Question</button>
    `;
    document.body.appendChild(pop);
    const rect = anchorBtn.getBoundingClientRect();
    const popW = Math.min(220, window.innerWidth - 20);
    const left = Math.max(10, Math.min(window.innerWidth - popW - 10, rect.right - popW));
    const top = Math.min(window.innerHeight - 140, rect.bottom + 6);
    pop.style.left = `${left}px`;
    pop.style.top = `${top}px`;
    ns.craft?.applyOriginPop(pop, anchorBtn);
    copyPopoverEl = pop;

    pop.querySelector('[data-act="ask"]').addEventListener("click", () => {
      closeCopyForAiMenu();
      if (ns.agent && typeof ns.agent.openWithPrompt === "function") {
        ns.agent.openWithPrompt(payload.prompt || payload.markdown || "", payload.convId || null, true);
      }
    });
    pop.querySelector('[data-act="md"]').addEventListener("click", () => {
      closeCopyForAiMenu();
      copyText(payload.markdown || payload.prompt || "");
    });
    pop.querySelector('[data-act="prompt"]').addEventListener("click", () => {
      closeCopyForAiMenu();
      copyText(payload.prompt || payload.markdown || "");
    });

    setTimeout(() => {
      const onDocClick = (ev) => {
        if (!pop.contains(ev.target) && ev.target !== anchorBtn) {
          closeCopyForAiMenu();
          document.removeEventListener("click", onDocClick);
        }
      };
      document.addEventListener("click", onDocClick);
    }, 0);
  }

  ns.notify = {
    toast: showToast,
    toastWithUndo,
    fuzzyMatch,
    formatFixableError,
    copyText,
    speakText,
    stopSpeaking,
    openCopyForAiMenu,
    closeCopyForAiMenu,
    playChime,
    notifyIncomingMessage,
    isSoundEnabled,
    setSoundEnabled,
    isDesktopNotifyEnabled,
    setDesktopNotifyEnabled,
  };
})(window.LanApp);
