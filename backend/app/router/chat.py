from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from core.chat_graph import chat_graph


app = FastAPI(title="AI Chatbot API")


class ChatRequest(BaseModel):
    session_id: str = Field(default="default")
    message: str = Field(min_length=1)


class ChatResponse(BaseModel):
    reply: str


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    if not request.message.strip():
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    try:
        result = chat_graph.invoke(
            {
                "messages": [
                    HumanMessage(content=request.message),
                ],
            },
            config={
                "configurable": {
                    "thread_id": request.session_id,
                },
            },
        )

        reply = result["messages"][-1].content

        if not isinstance(reply, str):
            reply = str(reply)

        return ChatResponse(reply=reply)

    except Exception as error:
        raise HTTPException(
            status_code=500,
            detail=f"Chat failed: {error}",
        ) from error