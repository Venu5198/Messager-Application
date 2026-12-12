we have a

# LAN Messenger & Personal AI Agent — Application Guide & QA Report

A self-hosted, real-time **LAN Messenger** built with **FastAPI**, **MongoDB + Beanie ODM (PyMongo `AsyncMongoClient`)**, **WebSockets**, **Docker Compose**, and a responsive **Vanilla JavaScript** frontend, paired with an isolated **Personal AI Agent** (`✨`) for every registered user.

---

## 1. System Architecture

- **Core Messaging (`backend/app/`):** `users`, `user_sessions`, `conversations`, `messages`, `message_states`, `message_reactions`, `message_receipts`, `attachments`.
- **Personal AI Agent (`backend/app/models/agent/`, `services/agent/`, `agent_tools/`):** `user_agents`, `agent_memories`, `agent_sessions`, `agent_tasks`, `agent_executions`, `agent_permissions`.
- **Storage (`./storage/`):** Stored outside the public static directory and served exclusively through authenticated `/api/attachments/{attachment_id}` checks.

---

## 2. Authentication & Themes (`/login`)

- Argon2 password hashing and HMAC-SHA256 hashed opaque session tokens (Bearer + `HttpOnly` cookie).
- Accessible `role="alert"` invalid login feedback, username validation, and persisted Light/Dark themes.

|              Login (Dark Theme)              |                Register (Light Theme)                |
| :------------------------------------------: | :--------------------------------------------------: |
| ![Login Dark](screenshots/01_login_dark.png) | ![Register Light](screenshots/02_register_light.png) |

---

## 3. Desktop Messaging, Media, Receipts & Group Chat (`1440x900`)

- **Live Receipts & Presence:** Single `✓` (sent) -> gray `✓✓` (delivered) -> blue `✓✓` (read), plus live typing indicators.
- **Context Menu & Live Sync:** Reply (click quote to jump), `👍` reactions, Star/Unstar, Pin/Unpin, live Edit (bubble, pinned banner, and reply quotes update immediately), Forward to group, Copy toast, Delete for me, Delete for everyone (tombstone), Message Info modal, Conversation Info panel (Disappearing Messages + Group Members), and attachment upload/download.

|                     Desktop Chat (Light)                     |                    Desktop Chat (Dark)                    |
| :----------------------------------------------------------: | :--------------------------------------------------------: |
| ![Desktop Chat Light](screenshots/03_desktop_chat_light.png) | ![Desktop Chat Dark](screenshots/04_desktop_chat_dark.png) |

|                   Message Context Menu                   |                   Message Info Modal                   |                  Conversation Info Panel                  |
| :------------------------------------------------------: | :----------------------------------------------------: | :--------------------------------------------------------: |
| ![Context Menu](screenshots/05_message_context_menu.png) | ![Message Info](screenshots/06_message_info_modal.png) | ![Conversation Info](screenshots/07_conversation_info.png) |

---

## 4. Personal AI Agent (`✨`)

1. **Chat Tab:** Summarizes conversations, generates **Draft Ready** cards (`Insert into Composer`), and queues **Approval required: `send_message`** cards (`Approve & Send` / `Reject`).
2. **Memory Tab:** Stores user-scoped preferences, facts, and notes (`agent_memories`).
3. **Tasks Tab:** Manages reminders and follow-ups (`agent_tasks`) with due-time WebSocket notifications (`agent.reminder_due`).
4. **Settings & Audit Tab:** Configures assistant model/personality/timezone, 7 granular permission toggles, and recent tool execution audit logs (`agent_executions`).

|                  AI Chat & Draft Ready                  |                  AI Approval Gate                  |
| :------------------------------------------------------: | :-------------------------------------------------: |
| ![AI Chat Draft](screenshots/08_ai_chat_draft_ready.png) | ![AI Approval](screenshots/09_ai_chat_approval.png) |

|                   Memory Tab                   |                   Tasks Tab                   |                  Settings & Audit Log                  |
| :---------------------------------------------: | :-------------------------------------------: | :-----------------------------------------------------: |
| ![Memory Tab](screenshots/10_ai_memory_tab.png) | ![Tasks Tab](screenshots/11_ai_tasks_tab.png) | ![Settings Audit](screenshots/12_ai_settings_audit.png) |

---

## 5. Mobile Responsive Layout (`390x844`)

Mobile-first layout with `0px` horizontal overflow (`scrollWidth === 390`), slide-in chat screen with `←` Back navigation, and full-screen Personal AI Assistant drawer.

|              Mobile Conversation List              |                  Mobile Chat View                  |                 Mobile AI Drawer                 |
| :-------------------------------------------------: | :-------------------------------------------------: | :-----------------------------------------------: |
| ![Mobile List](screenshots/13_mobile_conv_list.png) | ![Mobile Chat](screenshots/14_mobile_chat_view.png) | ![Mobile AI](screenshots/15_mobile_ai_drawer.png) |

---

## 6. Verification Summary

- **Backend Automated Suite:** `17 / 17` `pytest` tests passed (`test_auth.py`, `test_messaging.py`, `test_attachments.py`, `test_websocket.py`, `test_reliability_and_persistence.py`, `test_agent.py`).
- **Frontend JS Syntax:** `10 / 10` JS files passed `node --check`.
- **Live Browser QA (`http://localhost:8000/`):** Verified end-to-end across `1440x900` desktop and `390x844` mobile with live Groq (`openai/gpt-oss-20b`) tool execution and zero JS runtime errors.
