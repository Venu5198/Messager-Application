/* Categorized composer emoji picker popover */
window.LanApp = window.LanApp || {};

(function (ns) {
  const CATEGORIES = [
    {
      label: "Smileys",
      emojis: ["😀", "😂", "🥹", "😍", "🤩", "😎", "🥳", "🤔", "😴", "😅", "😭", "🤯"],
    },
    {
      label: "Gestures",
      emojis: ["👍", "👎", "👏", "🙌", "🙏", "🤝", "✌️", "🤞", "🫶", "💪", "👋", "🫡"],
    },
    {
      label: "Hearts & Vibes",
      emojis: ["❤️", "🩷", "🩵", "🔥", "✨", "🎉", "💯", "⚡", "🚀", "🌟", "💐", "☕"],
    },
    {
      label: "Work & Tech",
      emojis: ["💻", "📱", "📎", "📌", "📅", "✅", "❌", "⚠️", "🔒", "🧠", "📊", "🛠️"],
    },
  ];

  function close() {
    const pop = document.getElementById("emoji-popover");
    if (pop) pop.classList.add("hidden");
  }

  function insertAtCursor(input, emoji) {
    const start = typeof input.selectionStart === "number" ? input.selectionStart : input.value.length;
    const end = typeof input.selectionEnd === "number" ? input.selectionEnd : input.value.length;
    const before = input.value.slice(0, start);
    const after = input.value.slice(end);
    input.value = before + emoji + after;
    const pos = start + emoji.length;
    input.focus();
    input.setSelectionRange(pos, pos);
    input.dispatchEvent(new Event("input"));
  }

  function toggle() {
    const pop = document.getElementById("emoji-popover");
    const input = document.getElementById("message-input");
    if (!pop || !input) return;

    if (!pop.classList.contains("hidden")) {
      close();
      return;
    }

    if (!pop.dataset.built) {
      pop.dataset.built = "1";
      pop.innerHTML = "";
      CATEGORIES.forEach((cat) => {
        const title = document.createElement("div");
        title.className = "emoji-cat-title";
        title.textContent = cat.label;
        pop.appendChild(title);

        const grid = document.createElement("div");
        grid.className = "emoji-grid";
        cat.emojis.forEach((em) => {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "emoji-cell";
          btn.textContent = em;
          btn.addEventListener("click", () => {
            insertAtCursor(input, em);
          });
          grid.appendChild(btn);
        });
        pop.appendChild(grid);
      });
    }

    pop.classList.remove("hidden");
  }

  document.addEventListener("click", (e) => {
    const pop = document.getElementById("emoji-popover");
    if (pop && !pop.classList.contains("hidden") && !pop.contains(e.target) && !e.target.closest("#emoji-btn")) {
      close();
    }
  });

  ns.emojiPicker = { toggle, close };
})(window.LanApp);
