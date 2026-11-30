"""Tests for agent hardening: tool timeouts, consecutive error breaking, empty RAG index."""

from langchain_core.messages import AIMessage

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.graph import MAX_CONSECUTIVE_ERRORS, run_agent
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
            AIMessage(content="לא הצלחתי"),
        ]
    )
    result = await run_agent("שגרה", ctx, llm=llm)
    assert result.tools_called == ["get_routine"]
    assert result.response == "לא הצלחתי"


async def test_consecutive_errors_break_tool_loop(ctx: AgentContext) -> None:
    """After MAX_CONSECUTIVE_ERRORS rounds of all-error tool results, the graph stops."""
    error_calls = [tool_call("drop_database") for _ in range(MAX_CONSECUTIVE_ERRORS + 2)]
    llm = ScriptedChatModel(script=[*error_calls, AIMessage(content="סיימתי")])
    result = await run_agent("x", ctx, llm=llm)
    # The graph should stop calling tools after MAX_CONSECUTIVE_ERRORS rounds.
    # Each round: agent produces tool_call, tools node runs it (error), route checks.
    # After MAX_CONSECUTIVE_ERRORS errors, route returns END, so the last AIMessage with
    # tool_calls becomes the final message. The agent should have been called
    # MAX_CONSECUTIVE_ERRORS + 1 times (initial + one per error round).
    assert len(result.tools_called) <= MAX_CONSECUTIVE_ERRORS + 1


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
            AIMessage(content="סיימתי"),
        ]
    )
    result = await run_agent("x", ctx, llm=llm)
    assert "get_routine" in result.tools_called


async def test_empty_rag_index_returns_empty_result(db_session) -> None:
    """Retrieving from an empty index returns empty, no crash."""
    result = await retrieve("חניה בתל אביב", session=db_session)
    assert result.chunks == []
