from typing import Annotated
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException, Path, Request, Response

from app.models.schemas import ChatHistoryResponse, ChatRequest, ChatResponse
from app.services.chat import clear_chat_memory, invoke_chat, load_chat_history

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("/create_session", response_model=UUID)
def create_session() -> UUID:
    return uuid4()


@router.post("", response_model=ChatResponse)
def chat(request: ChatRequest, http_request: Request) -> ChatResponse:
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    reply = invoke_chat(
        http_request.app.state.chat_graph,
        request.session_id,
        message,
    )
    return ChatResponse(reply=reply)


@router.get("/{session_id}/history", response_model=ChatHistoryResponse)
def get_chat_history(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
) -> ChatHistoryResponse:
    return ChatHistoryResponse(messages=load_chat_history(session_id))


@router.delete("/{session_id}/checkpoint", status_code=204)
def clear_chat_checkpoint(
    session_id: Annotated[str, Path(min_length=1, max_length=255)],
) -> Response:
    clear_chat_memory(session_id)
    return Response(status_code=204)
