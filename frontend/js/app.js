/* Application bootstrap, modals (new chat, profile/sessions), and global DOM listeners */
(function () {
  const { api, chat, ws, attachments, voice, notify, actions } = window.LanApp;

  api.applyTheme(api.getTheme());

  async function openNewChatModal() {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    let users = [];
    try {
      users = await api.get("/api/users");
      chat.setUsers(users);
    } catch (err) {
      notify.toast(err.message, "error");
      return;
    }

    card.innerHTML = `
      <div class="modal-header">
        <h3>New Conversation</h3>
        <button type="button" class="icon-btn" id="new-chat-close">✕</button>
      </div>
      <div class="auth-tabs" style="margin-bottom:14px;">
        <button type="button" class="auth-tab active" data-mode="private">Private Chat</button>
        <button type="button" class="auth-tab" data-mode="group">Group Chat</button>
      </div>
      <div id="group-name-wrap" class="form-group hidden">
        <label for="new-group-name">Group Name</label>
        <input id="new-group-name" class="input" maxlength="100" placeholder="e.g. Home Team" />
      </div>
      <div class="form-group">
        <label for="user-search-input">Select User(s)</label>
        <input id="user-search-input" class="input" type="search" placeholder="Search registered users..." />
      </div>
      <div id="new-chat-users" class="list-scroll"></div>
      <div id="group-create-footer" class="hidden" style="margin-top:14px;display:flex;justify-content:flex-end;">
        <button type="button" id="create-group-btn" class="btn btn-primary">Create Group</button>
      </div>
    `;

    let mode = "private";
    const selectedIds = new Set();

    function renderUsersList() {
      const q = document.getElementById("user-search-input").value.trim().toLowerCase();
      const container = document.getElementById("new-chat-users");
      const filtered = users.filter(
        (u) => u.display_name.toLowerCase().includes(q) || u.username.toLowerCase().includes(q)
      );
      if (filtered.length === 0) {
        container.innerHTML = `<div class="muted-state">No other registered users found. Open the app on another device and register a second account!</div>`;
        return;
      }
      container.innerHTML = "";
      filtered.forEach((u) => {
        const row = document.createElement("button");
        row.type = "button";
        row.className = "list-row";
        const checked = selectedIds.has(u.id);
        row.innerHTML = `
          <div style="text-align:left;">
            <div style="font-weight:600;">${api.escapeHtml(u.display_name)}</div>
            <div style="font-size:0.78rem;color:var(--text-muted);">@${api.escapeHtml(u.username)} · ${u.is_online ? "Online" : "Offline"}</div>
          </div>
          ${mode === "group" ? `<span class="badge-pill">${checked ? "Selected ✓" : "Select"}</span>` : `<span class="badge-pill">Chat</span>`}
        `;
        row.addEventListener("click", async () => {
          if (mode === "private") {
            try {
              const conv = await api.post("/api/conversations", { type: "private", member_ids: [u.id] });
              chat.upsertConversation(conv);
              actions.closeModal();
              await chat.selectConversation(conv.id);
            } catch (err) {
              notify.toast(err.message, "error");
            }
          } else {
            if (selectedIds.has(u.id)) selectedIds.delete(u.id);
            else selectedIds.add(u.id);
            renderUsersList();
          }
        });
        container.appendChild(row);
      });
    }

    card.querySelectorAll(".auth-tab").forEach((tab) => {
      tab.addEventListener("click", () => {
        mode = tab.dataset.mode;
        card.querySelectorAll(".auth-tab").forEach((t) => t.classList.toggle("active", t === tab));
        document.getElementById("group-name-wrap").classList.toggle("hidden", mode !== "group");
        document.getElementById("group-create-footer").classList.toggle("hidden", mode !== "group");
        renderUsersList();
      });
    });

    document.getElementById("user-search-input").addEventListener("input", renderUsersList);
    document.getElementById("new-chat-close").addEventListener("click", actions.closeModal);
    document.getElementById("create-group-btn").addEventListener("click", async () => {
      const name = document.getElementById("new-group-name").value.trim();
      if (!name) {
        notify.toast("Enter a group name", "error");
        return;
      }
      if (selectedIds.size === 0) {
        notify.toast("Select at least one member", "error");
        return;
      }
      try {
        const conv = await api.post("/api/conversations", {
          type: "group",
          name,
          member_ids: Array.from(selectedIds),
        });
        chat.upsertConversation(conv);
        actions.closeModal();
        await chat.selectConversation(conv.id);
      } catch (err) {
        notify.toast(err.message, "error");
      }
    });

    renderUsersList();
    backdrop.classList.remove("hidden");
  }

  async function openProfileModal() {
    const me = chat.getCurrentUser();
    if (!me) return;
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `<div class="muted-state">Loading profile...</div>`;
    backdrop.classList.remove("hidden");

    let sessions = [];
    try {
      sessions = await api.get("/api/auth/sessions");
    } catch (_) {}

    card.innerHTML = `
      <div class="modal-header">
        <h3>Profile &amp; Sessions</h3>
        <button type="button" class="icon-btn" id="prof-close">✕</button>
      </div>
      <form id="profile-form">
        <div class="form-group">
          <label>Username</label>
          <input class="input" value="@${api.escapeHtml(me.username)}" disabled />
        </div>
        <div class="form-group">
          <label for="prof-display-name">Display Name</label>
          <input id="prof-display-name" class="input" value="${api.escapeHtml(me.display_name)}" required maxlength="64" />
        </div>
        <div class="form-group">
          <label for="prof-bio">Status / Bio</label>
          <input id="prof-bio" class="input" value="${api.escapeHtml(me.bio || "")}" maxlength="200" placeholder="Available on LAN" />
        </div>
        <button type="submit" class="btn btn-primary">Save Profile</button>
      </form>

      <h4 style="margin:18px 0 8px;font-size:0.9rem;">Active Sessions (${sessions.length})</h4>
      <div id="sessions-list" class="list-scroll" style="max-height:180px;margin-bottom:16px;"></div>

      <button type="button" id="logout-btn" class="btn btn-danger btn-full">Sign Out</button>
    `;

    const sList = document.getElementById("sessions-list");
    sessions.forEach((s) => {
      const row = document.createElement("div");
      row.className = "list-row";
      row.innerHTML = `
        <div style="min-width:0;">
          <div style="font-size:0.82rem;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">
            ${api.escapeHtml(s.device_info || "Browser Session")} ${s.is_current ? '<span class="badge-pill">Current</span>' : ""}
          </div>
          <div style="font-size:0.74rem;color:var(--text-muted);">Started: ${api.escapeHtml(api.formatDateTime(s.created_at))}</div>
        </div>
        ${!s.is_current ? `<button type="button" class="btn btn-secondary revoke-btn" style="min-height:30px;padding:4px 8px;">Revoke</button>` : ""}
      `;
      const revBtn = row.querySelector(".revoke-btn");
      if (revBtn) {
        revBtn.addEventListener("click", async () => {
          await api.del(`/api/auth/sessions/${s.id}`);
          openProfileModal();
        });
      }
      sList.appendChild(row);
    });

    document.getElementById("prof-close").addEventListener("click", actions.closeModal);
    document.getElementById("profile-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const updated = await api.patch("/api/users/me", {
          display_name: document.getElementById("prof-display-name").value,
          bio: document.getElementById("prof-bio").value,
        });
        chat.setCurrentUser(updated);
        document.getElementById("my-display-name").textContent = updated.display_name;
        const myAv = document.getElementById("my-avatar");
        myAv.textContent = api.initials(updated.display_name);
        myAv.style.background = api.avatarColor(updated.display_name);
        notify.toast("Profile updated", "success");
      } catch (err) {
        notify.toast(err.message, "error");
      }
    });

    document.getElementById("logout-btn").addEventListener("click", async () => {
      try {
        await api.post("/api/auth/logout", {});
      } catch (_) {}
      ws.disconnect();
      api.setToken(null);
      window.location.href = "/login";
    });
  }

  async function init() {
    if (!api.getToken()) {
      // Also check cookie-based session via /api/auth/me before redirecting
      try {
        const me = await api.get("/api/auth/me", { skipAuthRedirect: true });
        chat.setCurrentUser(me);
      } catch (_) {
        window.location.href = "/login";
        return;
      }
    }

    try {
      const me = chat.getCurrentUser() || (await api.get("/api/auth/me"));
      chat.setCurrentUser(me);
      document.getElementById("my-display-name").textContent = me.display_name;
      const myAv = document.getElementById("my-avatar");
      myAv.textContent = api.initials(me.display_name);
      myAv.style.background = api.avatarColor(me.display_name);

      const [users, convs] = await Promise.all([api.get("/api/users"), api.get("/api/conversations")]);
      chat.setUsers(users);
      chat.setConversations(convs);

      chat.bindWebSocketEvents();
      ws.connect();
    } catch (err) {
      notify.toast(err.message, "error");
    }

    // Bind static UI controls
    document.getElementById("theme-btn").addEventListener("click", () => api.toggleTheme());
    document.getElementById("profile-btn").addEventListener("click", openProfileModal);
    document.getElementById("agent-btn").addEventListener("click", () => window.LanApp.agent.openPanel());
    document.getElementById("chat-ai-assist-btn").addEventListener("click", () => {
      const c = chat.getActiveConversation();
      window.LanApp.agent.openPanel(c ? c.id : null);
    });
    document.getElementById("new-chat-btn").addEventListener("click", openNewChatModal);
    document.getElementById("empty-new-chat-btn").addEventListener("click", openNewChatModal);
    const emptyAiBtn = document.getElementById("empty-ai-btn");
    if (emptyAiBtn) emptyAiBtn.addEventListener("click", () => window.LanApp.agent.openPanel());
    document.getElementById("starred-btn").addEventListener("click", () => chat.openStarredPanel());
    document.getElementById("global-search-btn").addEventListener("click", () => chat.openSearchPanel(null));
    document.getElementById("sidebar-filter").addEventListener("input", () => chat.setConversations(chat.getConversations()));

    document.getElementById("mobile-back-btn").addEventListener("click", () => chat.closeMobileChat());
    document.getElementById("load-older-btn").addEventListener("click", () => chat.loadOlderMessages());
    document.getElementById("chat-search-btn").addEventListener("click", () => {
      const c = chat.getActiveConversation();
      if (c) chat.openSearchPanel(c.id);
    });
    document.getElementById("chat-pinned-btn").addEventListener("click", () => chat.openPinnedPanel());
    document.getElementById("pinned-bar-open").addEventListener("click", () => chat.openPinnedPanel());
    document.getElementById("chat-info-btn").addEventListener("click", () => chat.openConversationInfoPanel());
    document.getElementById("chat-header-info").addEventListener("click", () => chat.openConversationInfoPanel());
    document.getElementById("chat-unread-btn").addEventListener("click", async () => {
      const c = chat.getActiveConversation();
      if (!c) return;
      try {
        const updated = await api.post(`/api/conversations/${c.id}/unread`, {});
        chat.upsertConversation(updated);
        chat.closeMobileChat();
        document.getElementById("chat-active").classList.add("hidden");
        document.getElementById("empty-chat").classList.remove("hidden");
        notify.toast("Marked as unread", "success");
      } catch (err) {
        notify.toast(err.message, "error");
      }
    });

    document.getElementById("side-panel-close").addEventListener("click", () => chat.closeSidePanel());
    document.getElementById("cancel-reply-btn").addEventListener("click", () => {
      chat.setReplyTarget(null);
      chat.setEditTarget(null);
      document.getElementById("message-input").value = "";
    });

    document.getElementById("send-btn").addEventListener("click", () => chat.sendCurrentMessage());
    const msgInput = document.getElementById("message-input");
    msgInput.addEventListener("input", () => {
      msgInput.style.height = "auto";
      msgInput.style.height = `${Math.min(msgInput.scrollHeight, 120)}px`;
      chat.handleTypingInput();
    });
    msgInput.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        chat.sendCurrentMessage();
      }
    });

    const fileInput = document.getElementById("file-input");
    document.getElementById("attach-btn").addEventListener("click", () => fileInput.click());
    fileInput.addEventListener("change", async () => {
      const c = chat.getActiveConversation();
      if (c && fileInput.files && fileInput.files.length > 0) {
        await attachments.handleFileSelection(Array.from(fileInput.files), c.id);
      }
      fileInput.value = "";
    });

    // Support clipboard paste & drag-and-drop uploads inside the active chat
    msgInput.addEventListener("paste", async (e) => {
      const c = chat.getActiveConversation();
      if (!c || !e.clipboardData || !e.clipboardData.files || e.clipboardData.files.length === 0) return;
      e.preventDefault();
      await attachments.handleFileSelection(Array.from(e.clipboardData.files), c.id);
    });

    const chatPane = document.querySelector(".chat-pane");
    if (chatPane) {
      chatPane.addEventListener("dragover", (e) => {
        if (chat.getActiveConversation()) e.preventDefault();
      });
      chatPane.addEventListener("drop", async (e) => {
        const c = chat.getActiveConversation();
        if (!c || !e.dataTransfer || !e.dataTransfer.files || e.dataTransfer.files.length === 0) return;
        e.preventDefault();
        await attachments.handleFileSelection(Array.from(e.dataTransfer.files), c.id);
      });
    }

    voice.bindControls();

    document.getElementById("modal-backdrop").addEventListener("click", (e) => {
      if (e.target.id === "modal-backdrop") actions.closeModal();
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
