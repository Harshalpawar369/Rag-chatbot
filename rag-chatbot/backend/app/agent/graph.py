"""LangGraph pipeline:  guard -> (blocked? END) -> retrieve -> generate.

Nodes stream text through LangGraph's custom stream writer as {"delta": "..."}.
"""
from typing import TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph

from app.agent.prompts import SYSTEM_PROMPT, build_user_turn
from app.services.guardrails import REFUSAL, is_injection, leaks_secret
from app.services.llm import stream_answer
from app.services.retrieval import search


class State(TypedDict, total=False):
    user_id: str
    question: str
    history: list[dict]
    context: list[str]
    blocked: bool


async def guard(state: State) -> State:
    if is_injection(state["question"]):
        get_stream_writer()({"delta": REFUSAL})
        return {"blocked": True}
    return {"blocked": False}


async def retrieve(state: State) -> State:
    return {"context": await search(state["user_id"], state["question"])}


async def generate(state: State) -> State:
    write = get_stream_writer()
    seen = ""
    async for text in stream_answer(SYSTEM_PROMPT, state["history"], build_user_turn(state["question"], state["context"])):
        seen += text
        if leaks_secret(seen):  # output guard: never stream a leaked prompt
            write({"delta": "\n\n" + REFUSAL})
            break
        write({"delta": text})
    return {}


def _route(state: State) -> str:
    return END if state["blocked"] else "retrieve"


_builder = StateGraph(State)
_builder.add_node("guard", guard)
_builder.add_node("retrieve", retrieve)
_builder.add_node("generate", generate)
_builder.add_edge(START, "guard")
_builder.add_conditional_edges("guard", _route)
_builder.add_edge("retrieve", "generate")
_builder.add_edge("generate", END)

graph = _builder.compile()
