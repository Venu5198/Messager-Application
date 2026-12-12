/* Reconnecting WebSocket client with exponential backoff and event bus */
window.LanApp = window.LanApp || {};

(function (ns) {
  class WSClient {
    constructor() {
      this.ws = null;
      this.listeners = new Map();
      this.reconnectAttempts = 0;
      this.shouldReconnect = false;
      this.reconnectTimer = null;
      this.pingTimer = null;
    }

    on(event, handler) {
      if (!this.listeners.has(event)) {
        this.listeners.set(event, new Set());
      }
      this.listeners.get(event).add(handler);
    }

    emit(event, data, timestamp) {
      const set = this.listeners.get(event);
      if (set) {
        set.forEach((fn) => fn(data, timestamp));
      }
    }

    setStatus(state, label) {
      const dot = document.getElementById("ws-dot");
      const text = document.getElementById("ws-label");
      if (dot) {
        dot.className = "status-dot" + (state === "online" ? " online" : state === "reconnecting" ? " reconnecting" : "");
      }
      if (text) text.textContent = label;
    }

    connect() {
      const token = ns.api.getToken();
      if (!token) return;
      this.shouldReconnect = true;
      if (this.reconnectTimer) {
        clearTimeout(this.reconnectTimer);
        this.reconnectTimer = null;
      }

      const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
      const url = `${proto}//${window.location.host}/ws?token=${encodeURIComponent(token)}`;
      this.setStatus("reconnecting", "Connecting...");

      const ws = new WebSocket(url);
      this.ws = ws;

      ws.onopen = () => {
        this.reconnectAttempts = 0;
        this.setStatus("online", "Connected");
        this.emit("ws.open", {});
        this.startPing();
      };

      ws.onmessage = (evt) => {
        try {
          const envelope = JSON.parse(evt.data);
          this.emit(envelope.event, envelope.data, envelope.timestamp);
        } catch (err) {
          console.error("Invalid WS message", err);
        }
      };

      ws.onclose = (evt) => {
        this.stopPing();
        this.ws = null;
        if (evt.code === 4001) {
          this.shouldReconnect = false;
          ns.api.setToken(null);
          window.location.href = "/login";
          return;
        }
        this.setStatus("offline", "Disconnected");
        this.scheduleReconnect();
      };

      ws.onerror = () => {
        ws.close();
      };
    }

    startPing() {
      this.stopPing();
      this.pingTimer = setInterval(() => {
        this.send("ping", {});
      }, 25000);
    }

    stopPing() {
      if (this.pingTimer) {
        clearInterval(this.pingTimer);
        this.pingTimer = null;
      }
    }

    scheduleReconnect() {
      if (!this.shouldReconnect) return;
      const delay = Math.min(1000 * Math.pow(2, this.reconnectAttempts), 15000);
      this.reconnectAttempts += 1;
      this.setStatus("reconnecting", `Reconnecting in ${Math.round(delay / 1000)}s`);
      this.reconnectTimer = setTimeout(() => this.connect(), delay);
    }

    send(event, data = {}) {
      if (this.ws && this.ws.readyState === WebSocket.OPEN) {
        this.ws.send(JSON.stringify({ event, data }));
        return true;
      }
      return false;
    }

    disconnect() {
      this.shouldReconnect = false;
      this.stopPing();
      if (this.reconnectTimer) clearTimeout(this.reconnectTimer);
      if (this.ws) this.ws.close();
    }
  }

  ns.ws = new WSClient();
})(window.LanApp);
