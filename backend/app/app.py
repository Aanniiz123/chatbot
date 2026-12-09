from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routers import auth_router, chat_router, root_router
from core.chat_graph import build_chat_graph
from database import engine, initialize_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    try:
        initialize_database()
        app.state.chat_graph = build_chat_graph()
        yield
    finally:
        engine.dispose()


app = FastAPI(title="Chatbot API", lifespan=lifespan)
app.include_router(root_router)
app.include_router(auth_router)
app.include_router(chat_router)
