"""Tests for agent hardening: tool timeouts, consecutive error breaking, empty RAG index."""

import asyncio

from langchain_core.messages import AIMessage, ToolMessage

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.graph import (
    MAX_CONSECUTIVE_ERRORS,
    run_agent,
)
from services.ai_service.rag.retriever import retrieve
from tests.ai_service.fakes import MockServices, ScriptedChatModel, tool_call


async def test_tool_http_error_returns_error_message(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    """A tool that gets an HTTP 503 returns an error message, not a crash."""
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
    """A real asyncio.sleep tool is cancelled by wait_for; the graph emits the specific
    timeout ToolMessage and the model's follow-up becomes the final response.

    Must fail if the wait_for wrapper is removed: the sleep would hang the run, or the
    AssertionError in slow_ainvoke would surface.
    """
    import services.ai_service.agent.graph as graph_mod
    from services.ai_service.agent import tools as tools_mod
    from services.ai_service.agent.tools import ERROR_PREFIX

    monkeypatch.setattr(graph_mod, "TOOL_TIMEOUT_S", 0.05)

    cancelled = asyncio.Event()

    async def slow_ainvoke(tool_input, config=None, **kwargs):
        try:
            await asyncio.sleep(10)
        except asyncio.CancelledError:
            cancelled.set()
            raise
        raise AssertionError("should have timed out before reaching here")

    # graph.py imports build_tools by name, so the graph module's binding is what runs;
    # patching tools_mod.build_tools would miss the actual call site.
    real_build = tools_mod.build_tools

    def patched_build(ctx_arg):
        t = real_build(ctx_arg)
        for tool in t.values():
            # StructuredTool is a Pydantic model: bypass field validation.
            object.__setattr__(tool, "ainvoke", slow_ainvoke)
        return t

    monkeypatch.setattr(graph_mod, "build_tools", patched_build)

    llm = ScriptedChatModel(
        script=[
            tool_call("get_routine"),
            AIMessage(content="\u05d4\u05db\u05dc\u05d9 \u05dc\u05d0 \u05d4\u05d2\u05d9\u05d1"),
        ],
        seen=[],
    )

    result = await run_agent("test timeout", ctx, llm=llm)

    assert cancelled.is_set(), "slow tool must be cancelled by asyncio.wait_for"
    assert result.tools_called == ["get_routine"]
    assert result.response == "\u05d4\u05db\u05dc\u05d9 \u05dc\u05d0 \u05d4\u05d2\u05d9\u05d1"

    # The second LLM call must have been shown a ToolMessage with the specific timeout text.
    assert len(llm.seen) >= 2, "model should be called at least twice"
    tool_msgs = [m for m in llm.seen[1] if isinstance(m, ToolMessage)]
    assert tool_msgs, "second LLM call must include a ToolMessage from the timed-out tool"
    timeout_fragment = "\u05d4\u05db\u05dc\u05d9 \u05dc\u05d0 \u05d4\u05e1\u05e4\u05d9\u05e7"
    assert any(
        ERROR_PREFIX in str(m.content) and timeout_fragment in str(m.content) for m in tool_msgs
    ), f"expected specific timeout ToolMessage, got: {[m.content for m in tool_msgs]}"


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
    """A successful tool call resets the consecutive error counter, so the loop keeps
    running past what would otherwise be MAX_CONSECUTIVE_ERRORS."""
    llm = ScriptedChatModel(
        script=[
            tool_call("drop_database"),  # error round 1
            tool_call("drop_database"),  # error round 2
            tool_call("get_routine"),  # success resets counter
            tool_call("drop_database"),  # error round 1 again
            tool_call("drop_database"),  # error round 2 again
            AIMessage(content="\u05e1\u05d9\u05d9\u05de\u05ea\u05d9"),
        ],
        seen=[],
    )
    result = await run_agent("x", ctx, llm=llm)
    # Exact tool-call sequence must reach the resetting success and the second error streak.
    assert result.tools_called == [
        "drop_database",
        "drop_database",
        "get_routine",
        "drop_database",
        "drop_database",
    ]
    # The model's final AIMessage becomes the response (no fallback was needed).
    assert result.response == "\u05e1\u05d9\u05d9\u05de\u05ea\u05d9"


async def test_followup_turn_after_fallback_has_no_dangling_tool_calls(
    ctx: AgentContext,
) -> None:
    """After a fallback-terminated turn, a second user turn must start clean: every
    tool_call id in an AIMessage the LLM is shown must have a matching ToolMessage reply
    in that same prompt."""
    error_calls = [tool_call("drop_database") for _ in range(MAX_CONSECUTIVE_ERRORS + 2)]
    llm = ScriptedChatModel(
        script=[
            *error_calls,
            AIMessage(content="\u05e2\u05e0\u05d9\u05ea\u05d9"),  # turn 2 final answer
        ],
        seen=[],
    )
    first = await run_agent("x", ctx, llm=llm)
    assert first.response  # fallback kicked in
    # Capture prompt count before second turn so the slice is exact.
    before_followup = len(llm.seen)
    # Second turn with the same conversation_id.
    second = await run_agent("thanks", ctx, llm=llm, conversation_id=first.conversation_id)
    assert second.response == "\u05e2\u05e0\u05d9\u05ea\u05d9"
    followup_prompts = llm.seen[before_followup:]
    assert followup_prompts, "follow-up turn must invoke the model at least once"
    # Walk every AIMessage with tool_calls the LLM was shown on the follow-up: each call id
    # must be answered by a later ToolMessage in that same prompt.
    for prompt in followup_prompts:
        tool_ids = {m.tool_call_id for m in prompt if isinstance(m, ToolMessage)}
        for m in prompt:
            if isinstance(m, AIMessage):
                for call in m.tool_calls:
                    assert (
                        call["id"] in tool_ids
                    ), f"dangling tool_call {call['id']} ({call['name']}) in follow-up prompt"


async def test_empty_rag_index_returns_empty_result(db_session) -> None:
    """Retrieving from an empty index returns empty, no crash."""
    result = await retrieve(
        "\u05d7\u05e0\u05d9\u05d4 \u05d1\u05ea\u05dc \u05d0\u05d1\u05d9\u05d1",
        session=db_session,
    )
    assert result.chunks == []
