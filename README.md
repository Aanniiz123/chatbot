# Chatbot

Flask UI plus a FastAPI LangGraph backend. Sign in with email and password, then chat. Memory is PostgreSQL `chat_message_history`, keyed by thread id. Threads belong to the signed-in user.

## Setup

1. Copy secrets into `backend/.env` (`DATABASE_URL`, `GROQ_API_KEY`, `JWT_SECRET`) and `frontend/.env` (`FLASK_SECRET_KEY`).
2. Start Postgres and apply migrations:

```powershell
docker compose -f backend\docker-compose.yml up -d
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe main.py
```

3. Start the UI:

```powershell
cd frontend
..\.venv\Scripts\python.exe app.py
```

Open `http://127.0.0.1:5000`, create an account, then chat.

Install deps with `uv sync` or `pip install -r requirements.txt`.
