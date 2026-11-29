import logging
import operator
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, TypedDict
from zoneinfo import ZoneInfo

from langchain_anthropic import ChatAnthropic
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.places import TEL_AVIV_PLACES
from services.ai_service.agent.prompts import build_system_prompt
from services.ai_service.agent.tools import ERROR_PREFIX, build_tools
from services.shared.config import settings

logger = logging.getLogger(__name__)

MAX_GRAPH_STEPS = 16  # agent<->tools round trips are bounded, a looping model cannot run away
LLM_TIMEOUT_S = 60
ISRAEL_TZ = ZoneInfo("Asia/Jerusalem")

# One process-wide in-memory checkpointer: conversation_id -> LangGraph thread (lost on restart).
_checkpointer = InMemorySaver()


class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    sources: Annotated[list[str], operator.add]
    tool_calls: Annotated[list[str], operator.add]  # names, in call order
    pending_action: dict[str, Any] | None


@dataclass
class AgentResult:
    response: str
    sources: list[str] = field(default_factory=list)
    tools_called: list[str] = field(default_factory=list)
    trace_id: str = ""
    conversation_id: str = ""
    pending_action: dict[str, Any] | None = None


def build_llm() -> BaseChatModel:
    return ChatAnthropic(  # type: ignore[call-arg]
        model_name=settings.ANTHROPIC_MODEL,
        api_key=settings.ANTHROPIC_API_KEY,  # type: ignore[arg-type]
        temperature=0,
        timeout=LLM_TIMEOUT_S,
        max_retries=1,
    )


def _text(message: BaseMessage) -> str:
    content = message.content
    if isinstance(content, str):
        return content
    return "".join(
        block.get("text", "") if isinstance(block, dict) else str(block) for block in content
    )


def build_graph(llm: BaseChatModel, ctx: AgentContext) -> Any:
    tools = build_tools(ctx)
    bound = llm.bind_tools(list(tools.values()))

    async def agent(state: AgentState) -> dict[str, Any]:
        now = datetime.now(ISRAEL_TZ)
        system = SystemMessage(build_system_prompt(now, TEL_AVIV_PLACES))
        reply = await bound.ainvoke([system, *state["messages"]])
        return {"messages": [reply]}

    async def run_tools(state: AgentState) -> dict[str, Any]:
        last = state["messages"][-1]
        assert isinstance(last, AIMessage)
        out_messages: list[BaseMessage] = []
        sources: list[str] = []
        names: list[str] = []
        pending: dict[str, Any] | None = None
        for call in last.tool_calls:
            names.append(call["name"])
            tool = tools.get(call["name"])
            artifact: dict[str, Any]
            if tool is None:
                content, artifact = f"{ERROR_PREFIX}: כלי לא מוכר '{call['name']}'", {}
            else:
                try:
                    message = await tool.ainvoke(call)
                    content = str(message.content)
                    artifact = message.artifact or {}
                except Exception:  # invalid LLM-supplied arguments must not kill the graph
                    logger.warning("tool %s rejected its arguments", call["name"], exc_info=True)
                    content, artifact = f"{ERROR_PREFIX}: הארגומנטים של הכלי אינם תקינים", {}
            sources.extend(artifact.get("sources", []))
            pending = artifact.get("pending_action", pending)
            out_messages.append(
                ToolMessage(content=content, tool_call_id=call["id"], name=call["name"])
            )
        return {
            "messages": out_messages,
            "sources": sources,
            "tool_calls": names,
            "pending_action": pending,
        }

    def route(state: AgentState) -> str:
        last = state["messages"][-1]
        return "tools" if isinstance(last, AIMessage) and last.tool_calls else END

    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", run_tools)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", route, {"tools": "tools", END: END})
    graph.add_edge("tools", "agent")
    return graph.compile(checkpointer=_checkpointer)


def _tracing(trace_id: str) -> list[Any]:
    """Langfuse callback, only when keys are configured; tracing must never break a request."""
    if not (settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY):
        return []
    try:
        from langfuse import Langfuse
        from langfuse.langchain import CallbackHandler

        Langfuse(
            public_key=settings.LANGFUSE_PUBLIC_KEY,
            secret_key=settings.LANGFUSE_SECRET_KEY,
            host=settings.LANGFUSE_HOST,
        )
        return [
            CallbackHandler(
                public_key=settings.LANGFUSE_PUBLIC_KEY, trace_context={"trace_id": trace_id}
            )
        ]
    except Exception:
        logger.warning("langfuse tracing disabled", exc_info=True)
        return []


def _new_trace_id() -> str:
    if settings.LANGFUSE_PUBLIC_KEY and settings.LANGFUSE_SECRET_KEY:
        try:
            from langfuse import Langfuse

            return Langfuse.create_trace_id()
        except Exception:
            logger.warning("langfuse trace id unavailable", exc_info=True)
    return uuid.uuid4().hex


async def run_agent(
    message: str,
    ctx: AgentContext,
    llm: BaseChatModel | None = None,
    conversation_id: str | None = None,
) -> AgentResult:
    """Run one user turn. Raises on LLM/graph failure (the route maps that to AI_UNAVAILABLE)."""
    conversation_id = conversation_id or uuid.uuid4().hex
    trace_id = _new_trace_id()
    graph = build_graph(llm or build_llm(), ctx)
    config: RunnableConfig = {
        # scoped by user so a guessed conversation_id cannot read another user's history
        "configurable": {"thread_id": f"{ctx.user_id}:{conversation_id}"},
        "recursion_limit": MAX_GRAPH_STEPS,
        "callbacks": _tracing(trace_id),
    }
    # sources/tool_calls accumulate in the checkpointed thread; report only this turn's share
    prior = (await graph.aget_state(config)).values
    seen_sources, seen_calls = len(prior.get("sources", [])), len(prior.get("tool_calls", []))
    state = await graph.ainvoke(
        {
            "messages": [HumanMessage(message)],
            "sources": [],
            "tool_calls": [],
            "pending_action": None,
        },
        config,
    )
    return AgentResult(
        response=_text(state["messages"][-1]),
        sources=list(dict.fromkeys(state["sources"][seen_sources:])),
        tools_called=state["tool_calls"][seen_calls:],
        trace_id=trace_id,
        conversation_id=conversation_id,
        pending_action=state["pending_action"],
    )
