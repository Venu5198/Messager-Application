/* File attachment upload, preview rendering, and authorized download */
window.LanApp = window.LanApp || {};

(function (ns) {
  const MAX_CLIENT_BYTES = 100 * 1024 * 1024;
  const pendingAttachments = [];
  const blobUrlCache = new Map();

  function getPending() {
    return pendingAttachments;
  }

  function clearPending() {
    pendingAttachments.length = 0;
    renderPending();
  }

  function renderPending() {
    const container = document.getElementById("pending-attachments");
    if (!container) return;
    if (pendingAttachments.length === 0) {
      container.classList.add("hidden");
      container.innerHTML = "";
      return;
    }
    container.classList.remove("hidden");
    container.innerHTML = "";
    pendingAttachments.forEach((att, idx) => {
      const chip = document.createElement("span");
      chip.className = "pending-chip";
      chip.innerHTML = `<span>${ns.api.escapeHtml(att.original_filename)} (${ns.api.formatBytes(att.size)})</span>`;
      const rm = document.createElement("button");
      rm.type = "button";
      rm.textContent = "✕";
      rm.setAttribute("aria-label", "Remove attachment");
      rm.addEventListener("click", async () => {
        try {
          await ns.api.del(`/api/attachments/${att.id}`);
        } catch (_) {}
        pendingAttachments.splice(idx, 1);
        renderPending();
      });
      chip.appendChild(rm);
      container.appendChild(chip);
    });
  }

  async function uploadFile(file, conversationId, kind = "attachment", durationSeconds = null) {
    if (file.size > MAX_CLIENT_BYTES) {
      throw new Error(`"${file.name}" exceeds the 100 MB limit.`);
    }
    const form = new FormData();
    form.append("file", file);
    if (conversationId) form.append("conversation_id", conversationId);
    form.append("kind", kind);
    if (durationSeconds !== null) form.append("duration_seconds", String(durationSeconds));
    return await ns.api.post("/api/attachments", form);
  }

  async function handleFileSelection(files, conversationId) {
    for (const file of files) {
      try {
        ns.notify.toast(`Uploading ${file.name}...`, "info", 1800);
        const uploaded = await uploadFile(file, conversationId, "attachment");
        pendingAttachments.push(uploaded);
        renderPending();
      } catch (err) {
        ns.notify.toast(err.message, "error");
      }
    }
  }

  async function fetchAuthorizedBlobUrl(url) {
    if (blobUrlCache.has(url)) return blobUrlCache.get(url);
    const token = ns.api.getToken();
    const res = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "same-origin",
    });
    if (!res.ok) throw new Error("Failed to load attachment");
    const blob = await res.blob();
    const objUrl = URL.createObjectURL(blob);
    blobUrlCache.set(url, objUrl);
    return objUrl;
  }

  async function downloadAttachment(att) {
    try {
      const objUrl = await fetchAuthorizedBlobUrl(`${att.download_url}?download=1`);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = att.original_filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
    } catch (err) {
      ns.notify.toast(err.message, "error");
    }
  }

  function renderAttachmentElement(att) {
    const wrap = document.createElement("div");

    if (att.kind === "voice" || (att.mime_type && att.mime_type.startsWith("audio/"))) {
      wrap.className = "att-voice";
      const audio = document.createElement("audio");
      audio.controls = true;
      audio.preload = "metadata";
      fetchAuthorizedBlobUrl(att.download_url)
        .then((u) => {
          audio.src = u;
        })
        .catch(() => {});
      wrap.appendChild(audio);
      return wrap;
    }

    if (att.mime_type && att.mime_type.startsWith("image/")) {
      const img = document.createElement("img");
      img.className = "att-image";
      img.alt = att.original_filename;
      img.loading = "lazy";
      fetchAuthorizedBlobUrl(att.download_url)
        .then((u) => {
          img.src = u;
        })
        .catch(() => {
          img.alt = "Image unavailable";
        });
      img.addEventListener("click", () => {
        openImagePreview(att);
      });
      wrap.appendChild(img);
      return wrap;
    }

    if (att.mime_type && att.mime_type.startsWith("video/")) {
      const video = document.createElement("video");
      video.controls = true;
      video.preload = "metadata";
      video.style.maxWidth = "280px";
      video.style.maxHeight = "240px";
      video.style.borderRadius = "10px";
      fetchAuthorizedBlobUrl(att.download_url)
        .then((u) => {
          video.src = u;
        })
        .catch(() => {});
      wrap.appendChild(video);
      return wrap;
    }

    const fileBtn = document.createElement("button");
    fileBtn.type = "button";
    fileBtn.className = "att-file";
    fileBtn.innerHTML = `
      <span style="font-size:1.3rem;">📄</span>
      <span class="att-file-meta">
        <div class="att-file-name">${ns.api.escapeHtml(att.original_filename)}</div>
        <div class="att-file-size">${ns.api.formatBytes(att.size)}</div>
      </span>
      <span style="font-weight:700;">⬇</span>
    `;
    fileBtn.addEventListener("click", () => downloadAttachment(att));
    wrap.appendChild(fileBtn);
    return wrap;
  }

  function openImagePreview(att) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header">
        <h3>${ns.api.escapeHtml(att.original_filename)}</h3>
        <button type="button" class="icon-btn" id="modal-close-img">✕</button>
      </div>
      <div style="text-align:center;">
        <img id="preview-full-img" style="max-width:100%;max-height:65dvh;border-radius:10px;" alt="${ns.api.escapeHtml(att.original_filename)}" />
      </div>
      <div style="margin-top:12px;display:flex;justify-content:flex-end;">
        <button type="button" class="btn btn-primary" id="preview-dl-btn">Download</button>
      </div>
    `;
    backdrop.classList.remove("hidden");
    fetchAuthorizedBlobUrl(att.download_url).then((u) => {
      const img = document.getElementById("preview-full-img");
      if (img) img.src = u;
    });
    document.getElementById("modal-close-img").addEventListener("click", () => backdrop.classList.add("hidden"));
    document.getElementById("preview-dl-btn").addEventListener("click", () => downloadAttachment(att));
  }

  ns.attachments = {
    getPending,
    clearPending,
    uploadFile,
    handleFileSelection,
    renderAttachmentElement,
    downloadAttachment,
  };
})(window.LanApp);
