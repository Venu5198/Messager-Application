/* Toast notifications and clipboard helpers */
window.LanApp = window.LanApp || {};

(function (ns) {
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
  };
})(window.LanApp);
