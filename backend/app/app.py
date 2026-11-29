from fastapi import FastAPI, HTTPException
from langchain_core.messages import HumanMessage

from app.models.schemas import ChatRequest, ChatResponse
from core.chat_graph import chat_graph


app = FastAPI(title="Chatbot API")


@app.get("/")
def read_root() -> dict[str, str]:
    return {"message": "Welcome to the Chatbot API!"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    message = request.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty.",
        )

    result = chat_graph.invoke(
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

    return ChatResponse(reply=reply)