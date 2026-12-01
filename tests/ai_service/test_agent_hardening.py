"""Tests for agent hardening: tool timeouts, consecutive error breaking, empty RAG index."""

import asyncio

from langchain_core.messages import AIMessage

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.graph import (
    MAX_CONSECUTIVE_ERRORS,
    run_agent,
)
from services.ai_service.rag.retriever import retrieve
from tests.ai_service.fakes import MockServices, ScriptedChatModel, tool_call


async def test_tool_timeout_returns_error_message(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    """A tool that takes too long returns a timeout error, not a crash."""
    mock_services.failing_prefixes.add("/v1/routines")

    llm = ScriptedChatModel(
        script=[
            tool_call("get_routine"),
            AIMessage(content="\u05dc\u05d0 \u05d4\u05e6\u05dc\u05d7\u05ea\u05d9"),
        ]
    )
    result = await run_agent("routine", ctx, llm=llm)
    assert result.tools_called == ["get_routine"]
    assert result.response == "\u05dc\u05d0 \u05d4\u05e6\u05dc\u05d7\u05ea\u05d9"


async def test_tool_timeout_exercises_asyncio_wait_for(
    ctx: AgentContext, mock_services: MockServices, monkeypatch
) -> None:
    """Actually trigger asyncio.wait_for TimeoutError with a shortened timeout."""
    import services.ai_service.agent.graph as graph_mod

    monkeypatch.setattr(graph_mod, "TOOL_TIMEOUT_S", 0.05)

    async def slow_ainvoke(tool_input, config=None, **kwargs):
        await asyncio.sleep(10)
        raise AssertionError("should have timed out before reaching here")

    llm = ScriptedChatModel(
        script=[
            tool_call("get_routine"),
            AIMessage(content="\u05d4\u05db\u05dc\u05d9 \u05dc\u05d0 \u05d4\u05d2\u05d9\u05d1"),
        ]
    )

    from services.ai_service.agent import tools as tools_mod

    real_build = tools_mod.build_tools

    def patched_build(ctx_arg):
        t = real_build(ctx_arg)
        for _name, tool in t.items():
            tool.ainvoke = slow_ainvoke
        return t

    monkeypatch.setattr(tools_mod, "build_tools", patched_build)

    result = await run_agent("test timeout", ctx, llm=llm)
    assert result.tools_called == ["get_routine"]
    assert result.response == "\u05d4\u05db\u05dc\u05d9 \u05dc\u05d0 \u05d4\u05d2\u05d9\u05d1"


async def test_consecutive_errors_break_tool_loop_with_fallback(ctx: AgentContext) -> None:
    """After MAX_CONSECUTIVE_ERRORS rounds the graph stops with a nonempty fallback response."""
    error_calls = [tool_call("drop_database") for _ in range(MAX_CONSECUTIVE_ERRORS + 2)]
    llm = ScriptedChatModel(
        script=[*error_calls, AIMessage(content="\u05e1\u05d9\u05d9\u05de\u05ea\u05d9")]
    )
    result = await run_agent("x", ctx, llm=llm)
    assert len(result.tools_called) <= MAX_CONSECUTIVE_ERRORS + 1
    assert result.response, "response must not be empty after error loop break"
    assert len(result.response) > 0


async def test_successful_tool_resets_error_counter(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    """A successful tool call resets the consecutive error counter."""
    llm = ScriptedChatModel(
        script=[
            tool_call("drop_database"),  # error round 1
            tool_call("drop_database"),  # error round 2
            tool_call("get_routine"),  # success resets counter
            tool_call("drop_database"),  # error round 1 again
            tool_call("drop_database"),  # error round 2 again
            AIMessage(content="\u05e1\u05d9\u05d9\u05de\u05ea\u05d9"),
        ]
    )
    result = await run_agent("x", ctx, llm=llm)
    assert "get_routine" in result.tools_called


async def test_empty_rag_index_returns_empty_result(db_session) -> None:
    """Retrieving from an empty index returns empty, no crash."""
    result = await retrieve(
        "\u05d7\u05e0\u05d9\u05d4 \u05d1\u05ea\u05dc \u05d0\u05d1\u05d9\u05d1",
        session=db_session,
    )
    assert result.chunks == []
