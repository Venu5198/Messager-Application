/* Message context menu, reactions, forward, delete confirmation, and message info modal */
window.LanApp = window.LanApp || {};

(function (ns) {
  const QUICK_EMOJIS = ["👍", "❤️", "😂", "😮", "😢", "🙏"];

  function closeContextMenu() {
    const menu = document.getElementById("context-menu");
    if (menu) {
      menu.classList.add("hidden");
      menu.innerHTML = "";
    }
  }

  let pendingConfirmResolve = null;

  function closeModal() {
    const backdrop = document.getElementById("modal-backdrop");
    if (backdrop) backdrop.classList.add("hidden");
    if (pendingConfirmResolve) {
      const res = pendingConfirmResolve;
      pendingConfirmResolve = null;
      res(false);
    }
  }

  function confirmDialog(title, bodyText, confirmLabel, danger = true) {
    if (pendingConfirmResolve) {
      const prev = pendingConfirmResolve;
      pendingConfirmResolve = null;
      prev(false);
    }
    return new Promise((resolve) => {
      pendingConfirmResolve = resolve;
      const backdrop = document.getElementById("modal-backdrop");
      const card = document.getElementById("modal-card");
      card.innerHTML = `
        <div class="modal-header">
          <h3>${ns.api.escapeHtml(title)}</h3>
          <button type="button" class="icon-btn" id="confirm-close">✕</button>
        </div>
        <p style="margin:0 0 18px;color:var(--text-secondary);">${ns.api.escapeHtml(bodyText)}</p>
        <div style="display:flex;justify-content:flex-end;gap:8px;">
          <button type="button" class="btn btn-secondary" id="confirm-cancel">Cancel</button>
          <button type="button" class="btn ${danger ? "btn-danger" : "btn-primary"}" id="confirm-ok">${ns.api.escapeHtml(confirmLabel)}</button>
        </div>
      `;
      backdrop.classList.remove("hidden");
      const finish = (val) => {
        pendingConfirmResolve = null;
        closeModal();
        resolve(val);
      };
      document.getElementById("confirm-close").onclick = () => finish(false);
      document.getElementById("confirm-cancel").onclick = () => finish(false);
      const okBtn = document.getElementById("confirm-ok");
      if (danger && ns.craft?.bindHoldConfirm) {
        ns.craft.bindHoldConfirm(okBtn, {
          durationMs: 700,
          hintText: `Hold briefly to ${confirmLabel}`,
          onConfirm: () => finish(true),
        });
      } else {
        okBtn.onclick = () => finish(true);
      }
    });
  }

  function openForwardModal(msg) {
    const convs = ns.chat.getConversations();
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `
      <div class="modal-header">
        <h3>Forward Message</h3>
        <button type="button" class="icon-btn" id="fwd-close">✕</button>
      </div>
      <div id="fwd-list" class="list-scroll"></div>
    `;
    const list = document.getElementById("fwd-list");
    convs.forEach((c) => {
      const title = ns.chat.getConversationTitle(c);
      const row = document.createElement("button");
      row.type = "button";
      row.className = "list-row";
      row.innerHTML = `<span><strong>${ns.api.escapeHtml(title)}</strong></span><span class="badge-pill">${c.type}</span>`;
      row.addEventListener("click", async () => {
        try {
          await ns.api.post(`/api/messages/${msg.id}/forward`, { target_conversation_id: c.id });
          closeModal();
          ns.notify.toast(`Forwarded to ${title}`, "success");
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
      list.appendChild(row);
    });
    backdrop.classList.remove("hidden");
    document.getElementById("fwd-close").onclick = closeModal;
  }

  async function openMessageInfoModal(msgId) {
    const backdrop = document.getElementById("modal-backdrop");
    const card = document.getElementById("modal-card");
    card.innerHTML = `<div class="muted-state">Loading message info...</div>`;
    backdrop.classList.remove("hidden");
    try {
      const info = await ns.api.get(`/api/messages/${msgId}/info`);
      const m = info.message;
      const receiptsHtml =
        info.receipts.length === 0
          ? `<div class="muted-state">No recipient receipt details available.</div>`
          : info.receipts
              .map(
                (r) => `
              <div class="list-row">
                <div>
                  <div style="font-weight:600;">${ns.api.escapeHtml(r.display_name)} (@${ns.api.escapeHtml(r.username)})</div>
                  <div style="font-size:0.78rem;color:var(--text-secondary);">
                    Delivered: ${ns.api.escapeHtml(ns.api.formatDateTime(r.delivered_at))}<br/>
                    Read: ${ns.api.escapeHtml(ns.api.formatDateTime(r.read_at))}
                  </div>
                </div>
              </div>
            `
              )
              .join("");

      card.innerHTML = `
        <div class="modal-header">
          <h3>Message Info</h3>
          <button type="button" class="icon-btn" id="info-close">✕</button>
        </div>
        <div style="padding:10px;border-radius:10px;background:var(--bg-surface-alt);margin-bottom:14px;">
          <div style="font-size:0.84rem;font-weight:700;color:var(--accent);">${ns.api.escapeHtml(m.sender_name)}</div>
          <div style="margin:6px 0;">${ns.api.escapeHtml(m.content || `[${m.message_type}]`)}</div>
          <div style="font-size:0.78rem;color:var(--text-muted);">
            Sent: ${ns.api.escapeHtml(ns.api.formatDateTime(m.created_at))}<br/>
            ${m.edited_at ? `Edited: ${ns.api.escapeHtml(ns.api.formatDateTime(m.edited_at))}<br/>` : ""}
            ${m.expires_at ? `Expires: ${ns.api.escapeHtml(ns.api.formatDateTime(m.expires_at))}<br/>` : ""}
            Status: <strong>${ns.api.escapeHtml(m.status.toUpperCase())}</strong>
          </div>
        </div>
        <h4 style="margin:0 0 8px;font-size:0.9rem;">Delivery &amp; Read Receipts</h4>
        <div class="list-scroll">${receiptsHtml}</div>
      `;
      document.getElementById("info-close").onclick = closeModal;
    } catch (err) {
      closeModal();
      ns.notify.toast(err.message, "error");
    }
  }

  function openContextMenu(msg, conv, currentUser, anchorX, anchorY) {
    const menu = document.getElementById("context-menu");
    if (!menu || !conv || !currentUser) return;
    menu.innerHTML = "";

    const isMine = msg.sender_id === currentUser.id;
    const isDeleted = Boolean(msg.deleted_at);
    const meMember = conv.members.find((m) => m.user.id === currentUser.id);
    const canPin = !isDeleted && (conv.type === "private" || Boolean(meMember && meMember.is_admin));

    if (!isDeleted) {
      const reactBar = document.createElement("div");
      reactBar.className = "context-menu-reactions";
      QUICK_EMOJIS.forEach((emoji) => {
        const b = document.createElement("button");
        b.type = "button";
        b.className = "context-emoji-btn";
        b.textContent = emoji;
        b.addEventListener("click", async () => {
          closeContextMenu();
          const alreadyMine = msg.reactions.some((r) => r.emoji === emoji && r.reacted_by_me);
          try {
            if (alreadyMine) {
              await ns.api.del(`/api/messages/${msg.id}/reactions`);
            } else {
              await ns.api.post(`/api/messages/${msg.id}/reactions`, { emoji });
            }
          } catch (err) {
            ns.notify.toast(err.message, "error");
          }
        });
        reactBar.appendChild(b);
      });
      menu.appendChild(reactBar);
    }

    function addAction(label, onClick, isDanger = false) {
      const item = document.createElement("button");
      item.type = "button";
      item.className = "context-item" + (isDanger ? " danger" : "");
      item.textContent = label;
      item.addEventListener("click", () => {
        closeContextMenu();
        onClick();
      });
      menu.appendChild(item);
    }

    if (!isDeleted) {
      addAction("Reply", () => ns.chat.setReplyTarget(msg));
      addAction("Forward", () => openForwardModal(msg));
      if (ns.agent && msg.content) {
        addAction("Ask AI about this", () => ns.agent.openWithPrompt(`Explain or help me reply to this message from ${msg.sender_name}: "${msg.content}"`, msg.conversation_id));
      }
      if (msg.content) {
        addAction("Copy text", () => ns.notify.copyText(msg.content));
      }
      addAction(msg.is_starred ? "Unstar" : "Star", async () => {
        try {
          const res = await ns.api.post(`/api/messages/${msg.id}/star`, {});
          ns.chat.updateLocalStar(msg.id, res.is_starred);
          ns.notify.toast(res.is_starred ? "Message starred" : "Removed from starred", "success");
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      });
      if (canPin) {
        addAction(msg.is_pinned ? "Unpin" : "Pin", async () => {
          try {
            await ns.api.post(`/api/messages/${msg.id}/pin`, {});
          } catch (err) {
            ns.notify.toast(err.message, "error");
          }
        });
      }
      if (isMine && msg.message_type !== "voice") {
        addAction("Edit", () => ns.chat.setEditTarget(msg));
      }
    }

    addAction(
      "Delete for me",
      async () => {
        const ok = await confirmDialog("Delete for me?", "This message will be hidden only for you.", "Delete for me");
        if (!ok) return;
        try {
          await ns.api.del(`/api/messages/${msg.id}`);
          ns.chat.removeMessageLocally(msg.conversation_id, msg.id);
        } catch (err) {
          ns.notify.toast(err.message, "error");
        }
      },
      true
    );

    if (isMine && !isDeleted) {
      addAction(
        "Delete for everyone",
        async () => {
          const ok = await confirmDialog(
            "Delete for everyone?",
            "All conversation members will see a deleted message placeholder.",
            "Delete for everyone"
          );
          if (!ok) return;
          try {
            await ns.api.post(`/api/messages/${msg.id}/delete-everyone`, {});
          } catch (err) {
            ns.notify.toast(err.message, "error");
          }
        },
        true
      );
    }

    addAction("Message info", () => openMessageInfoModal(msg.id));

    menu.classList.remove("hidden");
    const rect = menu.getBoundingClientRect();
    const x = Math.min(anchorX, window.innerWidth - rect.width - 12);
    const y = Math.min(anchorY, window.innerHeight - rect.height - 12);
    menu.style.left = `${Math.max(8, x)}px`;
    menu.style.top = `${Math.max(8, y)}px`;
    ns.craft?.applyOriginPop(menu, { x: anchorX, y: anchorY });
  }

  document.addEventListener("click", (e) => {
    const menu = document.getElementById("context-menu");
    if (menu && !menu.classList.contains("hidden") && !menu.contains(e.target) && !e.target.closest(".message-actions-trigger")) {
      closeContextMenu();
    }
  });

  ns.actions = {
    openContextMenu,
    closeContextMenu,
    confirmDialog,
    closeModal,
  };
})(window.LanApp);
