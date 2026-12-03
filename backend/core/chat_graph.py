from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from core.llm import LLM
from core.state import ChatState

_llm = LLM().get_llm()


def chatbot(state: ChatState) -> ChatState:
    response = _llm.invoke(state["messages"])
    return {"messages": [response]}


ChatGraph = CompiledStateGraph[ChatState, None, ChatState, ChatState]


def build_chat_graph() -> ChatGraph:
    builder = StateGraph(ChatState)
    builder.add_node("chatbot", chatbot)
    builder.add_edge(START, "chatbot")
    builder.add_edge("chatbot", END)
    return builder.compile()
