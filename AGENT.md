# Project Agent Guide

## Overview

Flask/Jinja frontend plus a FastAPI backend. The backend runs a LangGraph chatbot with Groq. Conversation memory is **only** `chat_message_history` in PostgreSQL, keyed by `session_id` (the thread id). There is no LangGraph Postgres checkpointer.

Keep changes focused. Keep the current folder layout unless a feature needs a new path.

## Layout

- `frontend/` — Flask app, Jinja chat UI, static CSS
- `frontend/app.py` — Flask routes, chat list in cookie session, flash/redirect
- `frontend/services/chat.py` — FastAPI proxy: create session, history, send, clear
- `backend/` — FastAPI app, LangGraph, SQLAlchemy, Alembic
- `backend/app/app.py` — FastAPI instance, lifespan, router registration
- `backend/app/routers/` — HTTP routes (`root.py`, `chat.py`)
- `backend/app/services/chat.py` — load/save/clear memory and invoke the graph
- `backend/app/models/` — ORM (`model.py`) and Pydantic schemas (`schemas.py`)
- `backend/core/` — graph, LLM, state, settings, SQLAlchemy `Base`
- `backend/migrations/` — Alembic env and revisions
- `database/` — local Postgres data (gitignored)

## Request and memory flow

1. Browser loads `frontend/templates/chat.html` via Flask (`frontend/app.py`).
2. Flask keeps `chat_session_id` and a `chats` list in the signed cookie session. New threads come from FastAPI `GET /chat/create_session`, not a local UUID.
3. Browser POSTs to Flask `/chat`. Flask forwards JSON `{ message, session_id }` to FastAPI `POST /chat`.
4. `invoke_chat` loads that thread’s rows from `chat_message_history`, converts them to LangChain messages, and invokes the compiled graph with history plus the new user message. The graph is compiled **without** a checkpointer; it does not persist state.
5. After a reply, `archive_chat_turn` inserts the user and assistant rows into `chat_message_history`.
6. Flask GET `/` loads the UI from FastAPI `GET /chat/{session_id}/history`, which reads the same table. `GET /?session_id=` switches to a thread already in the cookie list.

New chat (`POST /new` on Flask → `GET /chat/create_session` on FastAPI) starts an empty thread and leaves other chats in place. Clear chat (`POST /clear` on Flask → `DELETE /chat/{session_id}/checkpoint` on FastAPI) deletes that thread’s rows and keeps the same `session_id`. A page refresh does **not** clear memory.

## FastAPI routes

Registered from `backend/app/app.py` via `app.include_router`.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/` | Welcome JSON |
| GET | `/chat/create_session` | New UUID (thread id) |
| POST | `/chat` | Chat; body `ChatRequest` (`message`, `session_id`) |
| GET | `/chat/{session_id}/history` | Messages for that thread |
| DELETE | `/chat/{session_id}/checkpoint` | Delete that thread’s `chat_message_history` rows |

Keep a single FastAPI app (`app.app:app` from `backend/main.py`). Put new HTTP endpoints on an `APIRouter` and include it in `backend/app/app.py`.

## Database

- Table: `chat_message_history` (`id`, `session_id`, `role` user|assistant, `content`, `created_at`). Model: `ChatMessageRecord`.
- `backend/database.py` uses `postgresql+psycopg`. `DATABASE_URL` must be PostgreSQL.
- Startup still runs `Base.metadata.create_all()`. Schema source of truth for agents is Alembic: `backend/alembic.ini`, `backend/migrations/`, current revision `001_chat_message_history`.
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

- `frontend/app.py` — Flask routes, chat list, flash/redirect
- `frontend/services/chat.py` — FastAPI proxy (create session, history, send, clear)
- `frontend/templates/chat.html` — sidebar (new chat + list), send, clear; no reload-clear
- `frontend/static/style.css` — layout
- `backend/main.py` — uvicorn `app.app:app`
- `backend/app/app.py` — lifespan: init DB, `build_chat_graph()`, include routers
- `backend/app/routers/root.py` — `GET /`
- `backend/app/routers/chat.py` — chat/history/clear/create_session
- `backend/app/services/chat.py` — memory by `session_id` and graph invoke
- `backend/app/models/model.py` — `ChatMessageRecord`
- `backend/app/models/schemas.py` — request/response; `session_id` max 255 chars
- `backend/database.py` — engine, `SessionLocal`, `create_all`
- `backend/core/base.py` — declarative `Base`
- `backend/core/chat_graph.py` — `build_chat_graph()` (no checkpointer)
- `backend/core/state.py` — `ChatState` with `add_messages`
- `backend/core/llm.py` — Groq `ChatGroq`
- `backend/core/config.py` — `DATABASE_URL`, `GROQ_API_KEY`, optional `GROQ_MODEL`
- `backend/docker-compose.yml` — local Postgres
- `backend/migrations/versions/001_create_chat_message_history.py` — initial table

## Config

- Backend `.env`: `DATABASE_URL`, `GROQ_API_KEY`; `GROQ_MODEL` optional.
- Frontend `.env`: `FLASK_SECRET_KEY`; `BACKEND_URL` optional (default `http://127.0.0.1:8000`).
- Do not print, commit, or paste secrets. Flask talks to FastAPI server-to-server; do not add CORS unless the browser calls FastAPI directly.

## Do not reintroduce

- LangGraph `PostgresSaver` or other checkpointer memory
- Dual stores (checkpoint vs archive) or checkpoint backfill
- Clearing the thread on browser refresh
