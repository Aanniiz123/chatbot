from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from core.state import ChatState

from core.llm import LLM




def chatbot(state: ChatState) -> ChatState:
    response = LLM().get_llm().invoke(state["messages"])
    return {"messages": [response]}


builder = StateGraph(ChatState)
builder.add_node("chatbot", chatbot)
builder.add_edge(START, "chatbot")
builder.add_edge("chatbot", END)

chat_graph = builder.compile(checkpointer=InMemorySaver())