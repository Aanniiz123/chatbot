from collections.abc import Generator
from contextlib import contextmanager

from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from core.llm import LLM
from core.state import ChatState


def chatbot(state: ChatState) -> ChatState:
    response = LLM().get_llm().invoke(state["messages"])
    return {"messages": [response]}


ChatGraph = CompiledStateGraph[ChatState, None, ChatState, ChatState]


@contextmanager
def postgres_chat_graph(
    database_url: str,
) -> Generator[ChatGraph, None, None]:
    with PostgresSaver.from_conn_string(database_url) as checkpointer:
        checkpointer.setup()

        builder = StateGraph(ChatState)
        builder.add_node("chatbot", chatbot)
        builder.add_edge(START, "chatbot")
        builder.add_edge("chatbot", END)

        yield builder.compile(checkpointer=checkpointer)
