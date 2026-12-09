from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response

from app.models.model import User
from app.models.schemas import (
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    ChatSessionListResponse,
)
from app.services.chat import (
    clear_chat_memory,
    create_chat_thread,
    invoke_chat,
    list_chat_threads,
    load_chat_history,
)
from core.dependencies import get_current_user

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/create_session", response_model=UUID)
def create_session(user: Annotated[User, Depends(get_current_user)]) -> UUID:
    return UUID(create_chat_thread(user.id))


@router.get("/sessions", response_model=ChatSessionListResponse)
def list_sessions(
    user: Annotated[User, Depends(get_current_user)],
) -> ChatSessionListResponse:
    return ChatSessionListResponse(sessions=list_chat_threads(user.id))


@router.post("", response_model=ChatResponse)
def chat(
    request: ChatRequest,
    http_request: Request,
    user: Annotated[User, Depends(get_current_user)],
) -> ChatResponse:
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    reply = invoke_chat(
        http_request.app.state.chat_graph,
        user.id,
        request.session_id,
        message,
    )
    return ChatResponse(reply=reply)


@router.get("/{session_id}/history", response_model=ChatHistoryResponse)
def get_chat_history(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
    user: Annotated[User, Depends(get_current_user)],
) -> ChatHistoryResponse:
    return ChatHistoryResponse(messages=load_chat_history(user.id, session_id))


@router.delete("/{session_id}/checkpoint", status_code=204)
def clear_chat_checkpoint(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
    user: Annotated[User, Depends(get_current_user)],
) -> Response:
    clear_chat_memory(user.id, session_id)
    return Response(status_code=204)
