# Project Agent Guide

## Overview

Flask/Jinja frontend plus a FastAPI backend. The backend runs a LangGraph chatbot with Groq. Conversation memory is **only** `chat_message_history` in PostgreSQL, keyed by `session_id` (the thread id). There is no LangGraph Postgres checkpointer.

Users sign in with email and password. FastAPI issues a JWT. Flask stores the token in its signed cookie session and sends `Authorization: Bearer` on every backend call. Chat threads belong to the signed-in user (`chat_threads`).

Keep changes focused. Keep the current folder layout unless a feature needs a new path.

## Layout

- `frontend/` — Flask app, Jinja chat UI, static CSS
- `frontend/app.py` — Flask routes, login/register, flash/redirect
- `frontend/services/api.py` — HTTP client to FastAPI
- `frontend/services/auth.py` — register/login proxy
- `frontend/services/chat.py` — FastAPI proxy: create session, list, history, send, clear
- `backend/` — FastAPI app, LangGraph, SQLAlchemy, Alembic
- `backend/app/app.py` — FastAPI instance, lifespan, router registration
- `backend/app/routers/` — HTTP routes (`root.py`, `auth.py`, `chat.py`)
- `backend/app/services/auth.py` — password hash, JWT, register/login
- `backend/app/services/chat.py` — load/save/clear memory and invoke the graph
- `backend/core/dependencies.py` — `get_current_user`
- `backend/app/models/` — ORM (`model.py`) and Pydantic schemas (`schemas.py`)
- `backend/core/` — graph, LLM, state, settings, SQLAlchemy `Base`
- `backend/migrations/` — Alembic env and revisions
- `database/` — local Postgres data (gitignored)

## Request and memory flow

1. Unauthenticated browser hits Flask and is redirected to `/login` or `/register`.
2. Flask POSTs credentials to FastAPI `POST /auth/login` or `POST /auth/register` and stores the JWT in the cookie session.
3. Browser loads `frontend/templates/chat.html`. Flask lists threads from `GET /chat/sessions`.
4. New threads come from FastAPI `GET /chat/create_session`, which inserts `chat_threads` for that user.
5. Browser POSTs to Flask `/chat`. Flask forwards JSON `{ message, session_id }` to FastAPI `POST /chat` with the Bearer token.
6. `invoke_chat` checks thread ownership, loads `chat_message_history`, invokes the graph **without** a checkpointer, then archives the turn.
7. Flask GET `/` loads history from FastAPI `GET /chat/{session_id}/history`. `GET /?session_id=` switches to an owned thread.

Clear chat (`POST /clear` on Flask → `DELETE /chat/{session_id}/checkpoint` on FastAPI) deletes that thread’s message rows and resets the title. A page refresh does **not** clear memory.

## FastAPI routes

Registered from `backend/app/app.py` via `app.include_router`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Welcome JSON |
| POST | `/auth/register` | Create user; returns JWT |
| POST | `/auth/login` | Authenticate; returns JWT |
| GET | `/auth/me` | Current user |
| GET | `/chat/create_session` | New owned thread UUID |
| GET | `/chat/sessions` | Threads for the current user |
| POST | `/chat` | Chat; body `ChatRequest` (`message`, `session_id`) |
| GET | `/chat/{session_id}/history` | Messages for an owned thread |
| DELETE | `/chat/{session_id}/checkpoint` | Delete that thread’s `chat_message_history` rows |

Chat routes require `Authorization: Bearer <jwt>`. Keep a single FastAPI app (`app.app:app` from `backend/main.py`). Put new HTTP endpoints on an `APIRouter` and include it in `backend/app/app.py`.

## Database

- Table: `users` (`id`, `email` unique, `password_hash`, `display_name`, `created_at`, `updated_at`). Model: `User`.
- Table: `chat_threads` (`session_id`, `user_id`, `title`, `created_at`). Model: `ChatThread`.
- Table: `chat_message_history` (`id`, `session_id`, `role` user|assistant, `content`, `created_at`). Model: `ChatMessageRecord`.
- `backend/database.py` uses `postgresql+psycopg`. `DATABASE_URL` must be PostgreSQL.
- Startup still runs `Base.metadata.create_all()`. Schema source of truth for agents is Alembic: `backend/alembic.ini`, `backend/migrations/`, current revision `002_users_chat_threads`.
- After ORM changes, add a new revision; do not rewrite an applied revision.
- `backend/docker-compose.yml` — Postgres 16 on `127.0.0.1:5432`, data in repo-root `database/`. Do not commit that folder.

```powershell
docker compose -f backend\docker-compose.yml up -d

cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe main.py
```

```powershell
cd frontend
..\.venv\Scripts\python.exe app.py
```

Autogenerate later:

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic revision --autogenerate -m "describe the change"
..\.venv\Scripts\python.exe -m alembic upgrade head
```

## Important files

- `frontend/app.py` — Flask routes, JWT in cookie session, flash/redirect
- `frontend/services/api.py` — FastAPI HTTP helper
- `frontend/services/auth.py` — register/login
- `frontend/services/chat.py` — FastAPI chat proxy
- `frontend/templates/login.html` / `register.html` — auth UI
- `frontend/templates/chat.html` — sidebar, send, clear, sign out
- `frontend/static/style.css` — layout
- `backend/main.py` — uvicorn `app.app:app`
- `backend/app/app.py` — lifespan: init DB, `build_chat_graph()`, include routers
- `backend/app/routers/root.py` — `GET /`
- `backend/app/routers/auth.py` — register/login/me
- `backend/app/routers/chat.py` — chat/history/clear/create_session/sessions
- `backend/app/services/auth.py` — bcrypt + JWT
- `backend/app/services/chat.py` — owned threads, memory, graph invoke
- `backend/core/dependencies.py` — Bearer JWT → `User`
- `backend/app/models/model.py` — `User`, `ChatThread`, `ChatMessageRecord`
- `backend/app/models/schemas.py` — request/response; `session_id` max 255 chars
- `backend/database.py` — engine, `SessionLocal`, `create_all`
- `backend/core/base.py` — declarative `Base`
- `backend/core/chat_graph.py` — `build_chat_graph()` (no checkpointer)
- `backend/core/state.py` — `ChatState` with `add_messages`
- `backend/core/llm.py` — Groq `ChatGroq`
- `backend/core/config.py` — `DATABASE_URL`, `GROQ_API_KEY`, `JWT_SECRET`, optional `GROQ_MODEL` / `JWT_EXPIRE_MINUTES`
- `backend/docker-compose.yml` — local Postgres
- `backend/migrations/versions/001_create_chat_message_history.py` — initial messages table
- `backend/migrations/versions/002_create_users_and_chat_threads.py` — users and threads

## Config

- Backend `.env`: `DATABASE_URL`, `GROQ_API_KEY`, `JWT_SECRET`; `GROQ_MODEL` and `JWT_EXPIRE_MINUTES` optional.
- Frontend `.env`: `FLASK_SECRET_KEY`; `BACKEND_URL` optional (default `http://127.0.0.1:8000`).
- Do not print, commit, or paste secrets. Flask talks to FastAPI server-to-server; do not add CORS unless the browser calls FastAPI directly.

## Do not reintroduce

- LangGraph `PostgresSaver` or other checkpointer memory
- Dual stores (checkpoint vs archive) or checkpoint backfill
- Clearing the thread on browser refresh
- Unauthenticated chat routes
- Google-only `users` schema (`google_sub`) — auth is email/password + JWT
