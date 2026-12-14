/* REST API client, token management, and shared formatting helpers */
window.LanApp = window.LanApp || {};

(function (ns) {
  const TOKEN_KEY = "lan_messenger_token";
  const THEME_KEY = "lan_messenger_theme";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY);
  }

  function setToken(token) {
    if (token) {
      localStorage.setItem(TOKEN_KEY, token);
    } else {
      localStorage.removeItem(TOKEN_KEY);
    }
  }

  function getTheme() {
    return localStorage.getItem(THEME_KEY) || "light";
  }

  function applyTheme(theme) {
    const resolved = theme === "dark" ? "dark" : "light";
    document.documentElement.setAttribute("data-theme", resolved);
    localStorage.setItem(THEME_KEY, resolved);
    const btn = document.getElementById("theme-btn") || document.getElementById("theme-toggle-btn");
    if (btn) {
      btn.textContent = resolved === "dark" ? "☀️" : "🌙";
    }
  }

  function toggleTheme() {
    applyTheme(getTheme() === "dark" ? "light" : "dark");
  }

  function escapeHtml(value) {
    return String(value ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initials(name) {
    const parts = String(name || "?").trim().split(/\s+/);
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  }

  const AVATAR_GRADIENTS = [
    "linear-gradient(135deg, #6366f1 0%, #8b5cf6 100%)",
    "linear-gradient(135deg, #ec4899 0%, #f43f5e 100%)",
    "linear-gradient(135deg, #06b6d4 0%, #3b82f6 100%)",
    "linear-gradient(135deg, #10b981 0%, #059669 100%)",
    "linear-gradient(135deg, #f59e0b 0%, #ea580c 100%)",
    "linear-gradient(135deg, #8b5cf6 0%, #06b6d4 100%)",
  ];

  function avatarColor(name) {
    const str = String(name || "?");
    let hash = 0;
    for (let i = 0; i < str.length; i += 1) {
      hash = (hash * 31 + str.charCodeAt(i)) >>> 0;
    }
    return AVATAR_GRADIENTS[hash % AVATAR_GRADIENTS.length];
  }

  const avatarBlobCache = new Map();

  function renderAvatar(el, displayName, avatarUrl, extraHtml = "") {
    if (!el) return;
    el.style.background = avatarColor(displayName);
    if (!avatarUrl) {
      el.innerHTML = `${escapeHtml(initials(displayName))}${extraHtml}`;
      return;
    }
    el.innerHTML = `${escapeHtml(initials(displayName))}${extraHtml}`;
    const applyImg = (srcUrl) => {
      el.innerHTML = `<img class="avatar-img" src="${srcUrl}" alt="${escapeHtml(displayName)}" />${extraHtml}`;
    };
    if (avatarBlobCache.has(avatarUrl)) {
      applyImg(avatarBlobCache.get(avatarUrl));
      return;
    }
    const token = getToken();
    fetch(avatarUrl, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "same-origin",
    })
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (!blob) return;
        const objUrl = URL.createObjectURL(blob);
        avatarBlobCache.set(avatarUrl, objUrl);
        applyImg(objUrl);
      })
      .catch(() => {});
  }

  function applyWallpaper(preset) {
    const pane = document.querySelector(".chat-pane");
    if (!pane) return;
    const valid = ["default", "aurora", "sunset", "mint", "midnight"];
    pane.setAttribute("data-wallpaper", valid.includes(preset) ? preset : "default");
  }

  function formatTime(isoString) {
    if (!isoString) return "";
    const d = new Date(isoString);
    if (Number.isNaN(d.getTime())) return "";
    return d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }

  function formatDateTime(isoString) {
    if (!isoString) return "—";
    const d = new Date(isoString);
    if (Number.isNaN(d.getTime())) return "—";
    return d.toLocaleString([], { dateStyle: "medium", timeStyle: "short" });
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes)) return "0 B";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
  }

  async function request(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    const token = getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    const res = await fetch(path, {
      method: options.method || "GET",
      headers,
      body:
        options.body && !(options.body instanceof FormData) && typeof options.body !== "string"
          ? JSON.stringify(options.body)
          : options.body,
      credentials: "same-origin",
    });

    if (res.status === 401 && !options.skipAuthRedirect) {
      setToken(null);
      if (!window.location.pathname.startsWith("/login") && !window.location.pathname.startsWith("/welcome")) {
        window.location.href = "/login";
      }
    }

    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await res.json() : await res.text();
    if (!res.ok) {
      const detail =
        (data && typeof data === "object" && (data.detail || data.message)) ||
        (typeof data === "string" && data) ||
        `Request failed (${res.status})`;
      const err = new Error(Array.isArray(detail) ? detail.map((d) => d.msg || d).join(", ") : detail);
      err.status = res.status;
      throw err;
    }
    return data;
  }

  ns.api = {
    getToken,
    setToken,
    getTheme,
    applyTheme,
    toggleTheme,
    escapeHtml,
    initials,
    avatarColor,
    renderAvatar,
    applyWallpaper,
    formatTime,
    formatDateTime,
    formatBytes,
    request,
    get: (path, opts) => request(path, Object.assign({ method: "GET" }, opts)),
    post: (path, body, opts) => request(path, Object.assign({ method: "POST", body }, opts)),
    upload: (path, formData, opts) => request(path, Object.assign({ method: "POST", body: formData }, opts)),
    patch: (path, body, opts) => request(path, Object.assign({ method: "PATCH", body }, opts)),
    del: (path, opts) => request(path, Object.assign({ method: "DELETE" }, opts)),
  };
})(window.LanApp);
