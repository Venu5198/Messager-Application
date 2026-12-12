# LAN Messenger

A self-hosted, real-time, WhatsApp-inspired **LAN Messenger** built with **FastAPI**, **MongoDB + Beanie ODM (PyMongo AsyncMongoClient)**, **WebSockets**, and a **mobile-first Vanilla JS** web interface. Operates completely locally over Wi-Fi or Ethernet with zero cloud dependencies.

---

## Architecture Overview

- **Modular Monolith** under `backend/app/`:
  - `api/` — REST route handlers (`auth`, `users`, `conversations`, `messages`, `attachments`, `reactions`, `search`)
  - `services/` — Business logic, authorization checks, receipt tracking, and background expiration cleanup
  - `repositories/` — MongoDB data access via Beanie + PyMongo async API (`AsyncMongoClient`, no Motor)
  - `models/` — 8 MongoDB collections (`users`, `user_sessions`, `conversations`, `messages`, `message_states`, `message_reactions`, `message_receipts`, `attachments`) with explicit indexes
  - `websocket/` — Single-process `WebSocketManager` supporting multiple devices per user, presence, typing indicators, offline sync, and client-acknowledged receipts
- **Frontend** under `frontend/`:
  - Mobile-first HTML5/CSS3/Vanilla JS (`index.html`, `login.html`), light/dark themes, responsive chat view + back navigation on Android Chrome
- **Storage** under `storage/`:
  - Stored outside the static frontend directory; downloads and previews require authenticated conversation membership via `/api/attachments/{attachment_id}`

### Implemented Messaging Features (18/18)

1. **Send message** (length-validated, persisted before broadcast)
2. **Receive message** (real-time WebSocket + missed-message sync on reconnect)
3. **Edit message** (sender-only, sets `edited_at`, real-time update)
4. **Delete for me** (per-user `MessageState.is_hidden`, other members unaffected)
5. **Delete for everyone** (sender-only within configurable time window, soft-delete tombstone `"This message was deleted"`, cleans up attachments)
6. **Reply** (`reply_to_id`, quoted excerpt, click-to-scroll/highlight original)
7. **Forward** (`forwarded_from_id`, preserves original sender attribution, validates access to both conversations, clones attachments safely)
8. **Copy** (Clipboard API with `execCommand` fallback for HTTP LAN origins + toast)
9. **React** (emoji reactions per user/message, real-time add/change/remove)
10. **Star** (private per-user starred messages + Starred panel)
11. **Pin** (shared conversation pins: any member in private chats, group admins only in group chats)
12. **Search** (MongoDB `$text` index + regex fallback, filterable by conversation & sender, paginated)
13. **Mark unread** (per-user read position + `marked_unread` flag)
14. **View info** (sender, timestamps, edit status, per-recipient delivery/read timestamps)
15. **Share media/documents** (100 MB default limit, streaming upload, MIME/extension validation, UUID storage names, inline image preview & authorized download)
16. **Voice messages** (MediaRecorder API with record/cancel/preview/playback, graceful fallback if browser/HTTP context blocks mic)
17. **Disappearing messages** (per-conversation duration, `expires_at` TTL index + background cleanup loop broadcasting `message.expired`)
18. **Delivery & read receipts** (Sent on DB persist; Delivered on explicit client WS/REST ack; Read on explicit conversation open/ack)

---

## Setup & Running Locally

### Option 1: MongoDB Installed Directly on the Host

- **Windows:** Install MongoDB Community Server and verify the `MongoDB` Windows service is running:

  ```powershell
  Get-Service MongoDB
  ```

  If stopped:
  ```powershell
  Start-Service MongoDB
  ```
- **Linux (Ubuntu/Debian):**

  ```bash
  sudo systemctl start mongod
  sudo systemctl status mongod
  ```
- **macOS (Homebrew):**

  ```bash
  brew services start mongodb-community
  ```

### Option 2: MongoDB via Docker Compose

```bash
docker compose up -d
```

Verify MongoDB is healthy:

```bash
docker compose ps
```

---

### Python Virtual Environment & Dependencies

#### Windows (PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` and set a strong random `SECRET_KEY`.

#### Linux / macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` and set a strong random `SECRET_KEY`.

---

### Starting, Stopping, and Restarting the Server

**Start (binds to `0.0.0.0:8000` for LAN access):**

- Windows PowerShell:

  ```powershell
  .\scripts\run_windows.ps1
  ```

  Or directly:
  ```powershell
  .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
  ```
- Linux / macOS:

  ```bash
  chmod +x scripts/run_linux.sh
  ./scripts/run_linux.sh
  ```

  Or directly:
  ```bash
  .venv/bin/python -m uvicorn backend.app.main:app --host 0.0.0.0 --port 8000
  ```

**Stop:** Press `Ctrl + C` in the terminal running Uvicorn.
**Restart:** Stop with `Ctrl + C`, then run the start command again. All users, conversations, messages, and attachments persist in MongoDB and `./storage/`.

---

## Connecting from Desktop & Android over LAN

1. **Find the host computer's LAN IP:**
   - Windows PowerShell:
     ```powershell
     ipconfig
     # Or use the helper:
     .\.venv\Scripts\python.exe scripts\get_lan_ip.py
     ```
   - Linux / macOS:
     ```bash
     hostname -I   # Linux
     ipconfig getifaddr en0   # macOS
     ```
2. **Allow port 8000 in Windows Firewall (if connecting from Android/other PCs):**
   Run PowerShell **as Administrator**:
   ```powershell
   New-NetFirewallRule -DisplayName "LAN Messenger 8000" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow -Profile Private
   ```

   Make sure your Wi-Fi network profile in Windows is set to **Private**, not Public.
3. **Open in Browser:**
   - On the host computer: `http://localhost:8000` (or `http://127.0.0.1:8000`)
   - On Android Chrome or another PC on the same Wi-Fi/LAN: `http://<HOST_LAN_IP>:8000` (for example, `http://192.168.1.100:8000`)

---

## Security, HTTPS/WSS, and Scaling Notes

1. **Plain HTTP/WS on LAN:** Traffic over `http://<LAN_IP>:8000` and `ws://` is unencrypted on the local Wi-Fi/LAN. On untrusted or shared networks, enable HTTPS/WSS using a local reverse proxy (e.g., Caddy or Nginx with a local/mkcert TLS certificate) and run Uvicorn behind it (`uvicorn ... --proxy-headers`), setting `COOKIE_SECURE=true` in `.env`.
2. **Voice Recording on Android Chrome over HTTP:** Modern browsers require a Secure Context (`https://` or `localhost`) for `navigator.mediaDevices.getUserMedia()`. If you open `http://192.168.x.x:8000` on Android without HTTPS, either serve via local HTTPS/mkcert or add your LAN origin to `chrome://flags/#unsafely-treat-insecure-origin-as-secure` on the Android device.
3. **Disappearing Messages & TTL Timing:** MongoDB's TTL monitor runs roughly every 60 seconds and is asynchronous. This app pairs the MongoDB `expires_at` TTL index with a fast background cleanup task (`EXPIRATION_CLEANUP_INTERVAL_SECONDS=5`) and filters out expired messages in queries so clients do not see expired messages and connected clients receive `message.expired` events promptly.
4. **Single-Process WebSocket Architecture:** `WebSocketManager` stores connections in memory inside one Uvicorn worker process (`--workers 1`, the default). To scale across multiple Uvicorn workers or machines later, add a Redis Pub/Sub event bus so workers publish and subscribe to user/conversation events across processes.

---

## Running Automated Tests

Tests use an isolated database (`lan_messenger_test`) and temporary storage directory:

```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```

(On Linux/macOS: `.venv/bin/python -m pytest backend/tests -v`)
