# Project Agent Guide

## Project overview

This project is a small chatbot with a Flask/Jinja web interface and a FastAPI API. The frontend submits forms to Flask; Flask forwards chat requests to FastAPI; the backend runs the LangGraph workflow and calls Groq.

Keep the existing folder structure unless a requested feature requires a change.

## Current request flow

1. The browser renders `frontend/templates/chat.html` through Flask.
2. The Jinja form posts to Flask's `/chat` route in `frontend/app.py`.
3. Flask forwards JSON to the FastAPI `/chat` endpoint.
4. FastAPI invokes the LangGraph in `backend/core/chat_graph.py`.
5. The graph calls the configured Groq model and returns a reply.
6. Flask renders the conversation using Jinja.

The frontend uses a process-local history dictionary, and the graph uses an in-memory checkpointer. Neither provides persistent storage.

## Important files

- `frontend/app.py` — Flask routes, session IDs, backend proxy, and display history.
- `frontend/templates/chat.html` — Jinja-rendered chat page and form.
- `frontend/static/style.css` — frontend styling.
- `backend/main.py` — backend startup.
- `backend/app/app.py` — active FastAPI application and API endpoints.
- `backend/app/models/schemas.py` — chat request and response schemas.
- `backend/core/config.py` — backend environment configuration.
- `backend/core/llm.py` — Groq chat model setup.
- `backend/core/state.py` — LangGraph state.
- `backend/core/chat_graph.py` — chatbot graph and in-memory checkpointer.
- `backend/database.py` — database scaffold; verify implementation before relying on persistence.

`backend/app/router/chat.py` currently contains another FastAPI application. Do not assume it is active: `backend/main.py` starts `app.app:app`. Avoid creating duplicate FastAPI applications; if routing is reorganized, use an `APIRouter` and register it with the active app.

## Configuration and secrets

- Backend configuration reads `GROQ_API_KEY`, `GROQ_MODEL`, and optionally `DATABASE_URL`.
- Flask requires `FLASK_SECRET_KEY`; it also supports `BACKEND_URL`, which is the base URL without `/chat`.
- Keep secrets in ignored `.env` files or environment variables. Never print, commit, or include secret values in documentation or test output.
- If a credential has been exposed, revoke it and replace it.
- Do not add CORS middleware for the current server-to-server Flask proxy. Add it only if browser JavaScript will call FastAPI directly from another origin.

## Running locally on Windows

Start the backend in one terminal:

```powershell
cd backend
..\.venv\Scripts\python.exe main.py