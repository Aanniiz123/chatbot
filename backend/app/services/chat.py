from collections.abc import Sequence

from fastapi import HTTPException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import delete, select

from app.models.model import ChatMessageRecord
from app.models.schemas import ChatMessage
from database import SessionLocal


def message_content_as_text(content: object) -> str | None:
    if isinstance(content, str):
        return content

    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        if parts:
            return "".join(parts)

    return None


def _load_thread_records(thread_id: str) -> list[ChatMessageRecord]:
    with SessionLocal.begin() as db:
        records = db.scalars(
            select(ChatMessageRecord)
            .where(ChatMessageRecord.session_id == thread_id)
            .order_by(ChatMessageRecord.id),
        ).all()
        return list(records)


def _records_to_graph_messages(
    records: Sequence[ChatMessageRecord],
) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for record in records:
        if record.role == "user":
            messages.append(HumanMessage(content=record.content))
        elif record.role == "assistant":
            messages.append(AIMessage(content=record.content))
        else:
            raise HTTPException(
                status_code=500,
                detail="The archive contains an unsupported message role.",
            )
    return messages


def archive_chat_turn(
    thread_id: str,
    user_message: str,
    assistant_message: str,
) -> None:
    with SessionLocal.begin() as db:
        db.add_all(
            [
                ChatMessageRecord(
                    session_id=thread_id,
                    role="user",
                    content=user_message,
                ),
                ChatMessageRecord(
                    session_id=thread_id,
                    role="assistant",
                    content=assistant_message,
                ),
            ],
        )


def invoke_chat(chat_graph: object, thread_id: str, message: str) -> str:
    history = _records_to_graph_messages(_load_thread_records(thread_id))
    result = chat_graph.invoke(
        {"messages": [*history, HumanMessage(content=message)]},
    )

    reply = message_content_as_text(result["messages"][-1].content)
    if reply is None:
        raise HTTPException(
            status_code=500,
            detail="The chatbot returned an unsupported response format.",
        )

    archive_chat_turn(thread_id, message, reply)
    return reply


def load_chat_history(thread_id: str) -> list[ChatMessage]:
    history: list[ChatMessage] = []
    for record in _load_thread_records(thread_id):
        if record.role == "user":
            role = "user"
        elif record.role == "assistant":
            role = "assistant"
        else:
            raise HTTPException(
                status_code=500,
                detail="The archive contains an unsupported message role.",
            )

        history.append(
            ChatMessage(
                role=role,
                content=record.content,
                created_at=record.created_at,
            ),
        )

    return history


def clear_chat_memory(thread_id: str) -> None:
    with SessionLocal.begin() as db:
        db.execute(
            delete(ChatMessageRecord).where(
                ChatMessageRecord.session_id == thread_id,
            ),
        )
