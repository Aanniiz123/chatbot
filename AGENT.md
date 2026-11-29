# Project Agent Guide

## Project overview

This repository contains a Flask/Jinja chat frontend and a FastAPI backend. The backend runs a LangGraph workflow with Groq and uses PostgreSQL for both active graph checkpoints and a separate ORM message archive.

Keep changes focused and preserve the existing folder structure unless a requested feature requires otherwise.

## Request and storage flow

1. The browser renders `frontend/templates/chat.html` through Flask in `frontend/app.py`.
2. The browser posts messages to Flask's `/chat` route. Flask forwards JSON, including the browser session's `session_id`, to FastAPI.
3. FastAPI's `/chat` route invokes the graph in `backend/core/chat_graph.py`. The `session_id` is the LangGraph `thread_id`, so the PostgreSQL checkpointer restores context from earlier turns.
4. After a successful graph response, `backend/app/services/chat.py` stores the user and assistant messages in the ORM archive.
5. Flask loads displayed messages from FastAPI's `/chat/{session_id}/history` endpoint.

The two PostgreSQL stores have different purposes:

- **LangGraph checkpointer:** active conversation context, persisted across requests and backend restarts. It is required by the current chat flow because archived ORM messages are not loaded into the graph for inference.
- **SQLAlchemy archive:** durable historical message records in `chat_message_history`, including role, content, session ID, and timestamp. History retrieval also backfills checkpoint-only messages from before ORM archiving was added.

Clearing a conversation deletes its active checkpoint and rotates the frontend session ID. It does not delete archived messages. A browser refresh triggers the same active-checkpoint clear. The frontend does not currently provide a page for browsing older archived sessions; archived history can be retrieved by its known session ID.

## PostgreSQL and local development

- `backend/docker-compose.yml` runs PostgreSQL 16, bound to localhost on port 5432.
- Compose bind-mounts PostgreSQL data to the repository-root `database` folder and creates that folder if needed.
- `/database/` is ignored by Git; do not commit database files.
- The backend initializes ORM tables at startup with `Base.metadata.create_all()` and initializes LangGraph's checkpoint tables through `PostgresSaver.setup()`.
- `backend/database.py` configures SQLAlchemy with the PostgreSQL psycopg driver. `DATABASE_URL` must be a PostgreSQL URL.

Start PostgreSQL from the repository root:

```powershell
docker compose -f backend\docker-compose.yml up -d
docker compose -f backend\docker-compose.yml ps
```

Start the backend in a separate terminal:

```powershell
cd backend
..\.venv\Scripts\python.exe main.py
```

Start the frontend in another terminal:

```powershell
cd frontend
..\.venv\Scripts\python.exe app.py
```

## Important files

- `frontend/app.py` — Flask routes, signed browser session IDs, backend proxy, and history loading.
- `frontend/templates/chat.html` — chat UI, message rendering, send/clear forms, and refresh-triggered clearing.
- `frontend/static/style.css` — responsive UI layout and conversation scrolling.
- `backend/main.py` — starts the active FastAPI application at `app.app:app`.
- `backend/app/app.py` — active FastAPI lifecycle and chat, history, and checkpoint-clear endpoints.
- `backend/app/models/model.py` — SQLAlchemy `ChatMessageRecord` model for archived messages.
- `backend/app/models/schemas.py` — FastAPI request and response schemas. Chat requests require a session ID of at most 255 characters.
- `backend/app/services/chat.py` — transactionally archives each successful user/assistant turn.
- `backend/database.py` — SQLAlchemy engine, session factory, declarative base, and schema initialization.
- `backend/core/chat_graph.py` — LangGraph node and PostgreSQL checkpointer lifecycle.
- `backend/core/state.py` — LangGraph state schema using `add_messages`.
- `backend/core/llm.py` — Groq chat model setup.
- `backend/core/config.py` — backend environment configuration.
- `backend/docker-compose.yml` — local PostgreSQL service and data mount.

Keep a single active FastAPI application. `backend/main.py` starts `app.app:app`; do not add another standalone FastAPI app for the same routes. If routing is reorganized, use an `APIRouter` and register it with the active application.

## Configuration and secrets

- Backend `.env` requires `DATABASE_URL` and `GROQ_API_KEY`; `GROQ_MODEL` is optional.
- Frontend `.env` requires `FLASK_SECRET_KEY`; `BACKEND_URL` is optional and defaults to `http://127.0.0.1:8000`.
- Keep secrets in ignored `.env` files or environment variables. Never print, commit, or include secret values in documentation or tests.
- If a credential has been exposed, revoke it and replace it.
- The frontend talks to FastAPI server-to-server. Do not add CORS middleware unless browser JavaScript begins calling FastAPI directly from another origin.
