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

  ns.notify = {
    toast: showToast,
    copyText,
    playChime,
    notifyIncomingMessage,
    isSoundEnabled,
    setSoundEnabled,
    isDesktopNotifyEnabled,
    setDesktopNotifyEnabled,
  };
})(window.LanApp);
