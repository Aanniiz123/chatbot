from collections.abc import Sequence
from uuid import UUID, uuid4

from fastapi import HTTPException
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from sqlalchemy import delete, select

from app.models.model import ChatMessageRecord, ChatThread
from app.models.schemas import ChatMessage, ChatSession
from database import SessionLocal

DEFAULT_CHAT_TITLE = "New chat"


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


def title_from_message(message: str) -> str:
    compact = " ".join(message.split())
    if not compact:
        return DEFAULT_CHAT_TITLE
    if len(compact) <= 42:
        return compact
    return f"{compact[:41]}…"


def create_chat_thread(user_id: UUID) -> str:
    session_id = str(uuid4())
    with SessionLocal.begin() as db:
        db.add(
            ChatThread(
                session_id=session_id,
                user_id=user_id,
                title=DEFAULT_CHAT_TITLE,
            ),
        )
    return session_id


def list_chat_threads(user_id: UUID) -> list[ChatSession]:
    with SessionLocal() as db:
        threads = db.scalars(
            select(ChatThread)
            .where(ChatThread.user_id == user_id)
            .order_by(ChatThread.created_at.desc()),
        ).all()
        return [
            ChatSession(
                session_id=thread.session_id,
                title=thread.title,
                created_at=thread.created_at,
            )
            for thread in threads
        ]


def require_owned_thread(user_id: UUID, session_id: str) -> ChatThread:
    with SessionLocal() as db:
        thread = db.scalar(
            select(ChatThread).where(
                ChatThread.session_id == session_id,
                ChatThread.user_id == user_id,
            ),
        )
        if thread is None:
            raise HTTPException(status_code=404, detail="Chat not found.")
        db.expunge(thread)
        return thread


def maybe_set_thread_title(user_id: UUID, session_id: str, message: str) -> None:
    with SessionLocal.begin() as db:
        thread = db.scalar(
            select(ChatThread).where(
                ChatThread.session_id == session_id,
                ChatThread.user_id == user_id,
            ),
        )
        if thread is None:
            raise HTTPException(status_code=404, detail="Chat not found.")
        if thread.title in {None, "", DEFAULT_CHAT_TITLE}:
            thread.title = title_from_message(message)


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


def invoke_chat(chat_graph: object, user_id: UUID, thread_id: str, message: str) -> str:
    require_owned_thread(user_id, thread_id)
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
    maybe_set_thread_title(user_id, thread_id, message)
    return reply


def load_chat_history(user_id: UUID, thread_id: str) -> list[ChatMessage]:
    require_owned_thread(user_id, thread_id)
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


def clear_chat_memory(user_id: UUID, thread_id: str) -> None:
    require_owned_thread(user_id, thread_id)
    with SessionLocal.begin() as db:
        db.execute(
            delete(ChatMessageRecord).where(
                ChatMessageRecord.session_id == thread_id,
            ),
        )
        thread = db.scalar(
            select(ChatThread).where(
                ChatThread.session_id == thread_id,
                ChatThread.user_id == user_id,
            ),
        )
        if thread is not None:
            thread.title = DEFAULT_CHAT_TITLE
