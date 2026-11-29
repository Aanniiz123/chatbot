from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Path, Request, Response
from langchain_core.messages import HumanMessage
from sqlalchemy import select

from app.models.model import ChatMessageRecord
from app.models.schemas import (
    ChatHistoryResponse,
    ChatMessage,
    ChatRequest,
    ChatResponse,
)
from app.services.chat import archive_chat_turn
from core.chat_graph import postgres_chat_graph
from core.config import settings
from database import SessionLocal, engine, initialize_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    try:
        initialize_database()
        with postgres_chat_graph(settings.DATABASE_URL) as chat_graph:
            app.state.chat_graph = chat_graph
            yield
    finally:
        engine.dispose()


app = FastAPI(title="Chatbot API", lifespan=lifespan)


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Welcome to the Chatbot API!"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request) -> ChatResponse:
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    result = http_request.app.state.chat_graph.invoke(
        {"messages": [HumanMessage(content=message)]},
        config={
            "configurable": {
                "thread_id": request.session_id,
            },
        },
    )

    reply = result["messages"][-1].content

    if not isinstance(reply, str):
        raise HTTPException(
            status_code=500,
            detail="The chatbot returned an unsupported response format.",
        )

    archive_chat_turn(request.session_id, message, reply)
    return ChatResponse(reply=reply)


@app.get("/chat/{session_id}/history", response_model=ChatHistoryResponse)
def get_chat_history(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
    http_request: Request,
) -> ChatHistoryResponse:
    checkpoint = http_request.app.state.chat_graph.get_state(
        {"configurable": {"thread_id": session_id}},
    )
    checkpoint_messages = checkpoint.values.get("messages", [])

    with SessionLocal.begin() as db:
        history_query = (
            select(ChatMessageRecord)
            .where(ChatMessageRecord.session_id == session_id)
            .order_by(ChatMessageRecord.id)
        )
        records = db.scalars(history_query).all()

        # Preserve conversations created before the ORM archive was added.
        if len(records) < len(checkpoint_messages):
            missing_messages = checkpoint_messages[len(records):]
            backfill_records = []
            for message in missing_messages:
                if message.type not in {"human", "ai"}:
                    raise HTTPException(
                        status_code=500,
                        detail="The checkpoint contains an unsupported message type.",
                    )
                if not isinstance(message.content, str):
                    raise HTTPException(
                        status_code=500,
                        detail="The checkpoint contains an unsupported message format.",
                    )

                backfill_records.append(
                    ChatMessageRecord(
                        session_id=session_id,
                        role="user" if message.type == "human" else "assistant",
                        content=message.content,
                    ),
                )

            db.add_all(backfill_records)
            db.flush()
            records = db.scalars(history_query).all()

    messages: list[ChatMessage] = []
    for record in records:
        if record.role == "user":
            role = "user"
        elif record.role == "assistant":
            role = "assistant"
        else:
            raise HTTPException(
                status_code=500,
                detail="The archive contains an unsupported message role.",
            )

        messages.append(
            ChatMessage(
                role=role,
                content=record.content,
                created_at=record.created_at,
            ),
        )

    return ChatHistoryResponse(messages=messages)


@app.delete("/chat/{session_id}/checkpoint", status_code=204)
def clear_chat_checkpoint(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
    http_request: Request,
) -> Response:
    http_request.app.state.chat_graph.checkpointer.delete_thread(session_id)
    return Response(status_code=204)
