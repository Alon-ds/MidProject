import pytest
from langchain_core.messages import AIMessage

from services.ai_service.agent.context import AgentContext
from services.ai_service.agent.graph import run_agent
from tests.ai_service.conftest import BEARER
from tests.ai_service.fakes import LISTING_ID, QUOTE_ID, MockServices, ScriptedChatModel, tool_call

START, END = "2030-01-02T10:00:00+02:00", "2030-01-02T12:00:00+02:00"

GOLDEN_CASES = [
    {
        "input": "אני מחפש חניה ליד דיזנגוף מחר ב-10 בבוקר",
        "expected_tools": ["search_parking"],
        "script": [
            tool_call(
                "search_parking",
                destination_lat=32.0753,
                destination_lon=34.7747,
                radius_m=800,
                start_at=START,
                end_at=END,
            ),
            AIMessage(content="מצאתי חניון דיזנגוף סנטר, פנוי."),
        ],
    },
    {
        "input": "כמה עולה חניון גורדון?",
        "expected_tools": ["get_tariff_rules"],
        "script": [
            tool_call("get_tariff_rules", lot_id="lot-unknown", lot_name="גורדון"),
            AIMessage(content="תעריף היום 10 ש״ח."),
        ],
    },
    {
        "input": "מה השגרה שלי?",
        "expected_tools": ["get_routine"],
        "script": [tool_call("get_routine"), AIMessage(content="ביום ראשון ב-08:30 לעבודה.")],
    },
    {
        "input": "תזמין לי את החניה הזו",
        "expected_tools": ["get_quote", "create_hold"],
        "script": [
            tool_call("get_quote", listing_id=LISTING_ID, start_at=START, end_at=END),
            tool_call("create_hold", quote_id=QUOTE_ID),
            AIMessage(content="הכנתי הצעת מחיר. לאשר הזמנה?"),
        ],
    },
]


@pytest.mark.parametrize("case", GOLDEN_CASES, ids=[c["expected_tools"][0] for c in GOLDEN_CASES])
async def test_tool_routing(case: dict, ctx: AgentContext) -> None:
    llm = ScriptedChatModel(script=case["script"])
    result = await run_agent(case["input"], ctx, llm=llm)
    assert result.tools_called == case["expected_tools"]
    assert result.response == case["script"][-1].content
    assert result.conversation_id
    assert result.trace_id


async def test_authorization_forwarded_on_every_downstream_call(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    script = [
        tool_call("get_routine"),
        tool_call(
            "search_parking",
            destination_lat=32.07,
            destination_lon=34.77,
            radius_m=500,
            start_at=START,
            end_at=END,
        ),
        tool_call("get_quote", listing_id=LISTING_ID, start_at=START, end_at=END),
        tool_call("get_tariff_rules", lot_id="lot-near"),
        AIMessage(content="סיימתי"),
    ]
    await run_agent("הכל", ctx, llm=ScriptedChatModel(script=script))
    assert len(mock_services.requests) >= 5
    assert {r.headers["authorization"] for r in mock_services.requests} == {BEARER}


async def test_create_hold_returns_pending_action_and_never_books(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    script = [
        tool_call("get_quote", listing_id=LISTING_ID, start_at=START, end_at=END),
        tool_call("create_hold", quote_id=QUOTE_ID),
        AIMessage(content="לאשר?"),
    ]
    result = await run_agent("תזמין", ctx, llm=ScriptedChatModel(script=script))
    assert result.pending_action == {"type": "confirm_booking", "quote_id": QUOTE_ID}
    assert "/v1/bookings" not in mock_services.paths()
    assert mock_services.paths("POST") == ["/v1/quotes"]


async def test_no_pending_action_without_create_hold(ctx: AgentContext) -> None:
    script = [tool_call("get_routine"), AIMessage(content="הנה")]
    result = await run_agent("שגרה", ctx, llm=ScriptedChatModel(script=script))
    assert result.pending_action is None


async def test_downstream_5xx_becomes_tool_error_and_agent_still_answers(
    ctx: AgentContext, mock_services: MockServices
) -> None:
    mock_services.failing_prefixes.add("/v1/routines")
    llm = ScriptedChatModel(
        script=[tool_call("get_routine"), AIMessage(content="לא הצלחתי לטעון את השגרה")]
    )
    result = await run_agent("מה השגרה שלי?", ctx, llm=llm)
    assert result.tools_called == ["get_routine"]
    assert result.response == "לא הצלחתי לטעון את השגרה"
    tool_message = llm.seen[-1][-1]
    assert tool_message.type == "tool"
    assert str(tool_message.content).startswith("שגיאה")


async def test_unknown_tool_name_does_not_kill_the_graph(ctx: AgentContext) -> None:
    llm = ScriptedChatModel(
        script=[tool_call("drop_database"), AIMessage(content="אין לי כלי כזה")]
    )
    result = await run_agent("x", ctx, llm=llm)
    assert result.response == "אין לי כלי כזה"
    assert str(llm.seen[-1][-1].content).startswith("שגיאה")


async def test_invalid_tool_arguments_do_not_kill_the_graph(ctx: AgentContext) -> None:
    llm = ScriptedChatModel(
        script=[tool_call("create_hold", quote_id="not-a-uuid"), AIMessage(content="סליחה")]
    )
    result = await run_agent("x", ctx, llm=llm)
    assert result.pending_action is None
    assert str(llm.seen[-1][-1].content).startswith("שגיאה")


async def test_sources_collected_from_tools(ctx: AgentContext) -> None:
    script = [tool_call("get_tariff_rules", lot_id="lot-near"), AIMessage(content="12 ש״ח")]
    result = await run_agent("תעריף", ctx, llm=ScriptedChatModel(script=script))
    assert "lot:lot-near" in result.sources
    assert "lots.md" in result.sources


async def test_system_prompt_is_hebrew_and_forbids_inventing_availability(
    ctx: AgentContext,
) -> None:
    llm = ScriptedChatModel(script=[AIMessage(content="שלום")])
    await run_agent("היי", ctx, llm=llm)
    first = llm.seen[0][0]
    assert first.type == "system"
    assert "אין נתון" in str(first.content)
    assert "אישור" in str(first.content)


async def test_conversation_id_continues_history(ctx: AgentContext) -> None:
    llm = ScriptedChatModel(script=[AIMessage(content="א"), AIMessage(content="ב")])
    first = await run_agent("הודעה ראשונה", ctx, llm=llm)
    second = await run_agent("הודעה שנייה", ctx, llm=llm, conversation_id=first.conversation_id)
    assert second.conversation_id == first.conversation_id
    texts = [str(m.content) for m in llm.seen[1]]
    assert "הודעה ראשונה" in texts and "הודעה שנייה" in texts


async def test_conversation_is_scoped_to_the_user(ctx: AgentContext) -> None:
    import uuid

    llm = ScriptedChatModel(script=[AIMessage(content="א"), AIMessage(content="ב")])
    first = await run_agent("סוד של משתמש א", ctx, llm=llm)
    other = AgentContext(
        authorization=ctx.authorization,
        user_id=uuid.uuid4(),
        transport=ctx.transport,
        retriever=ctx.retriever,
    )
    await run_agent("שלום", other, llm=llm, conversation_id=first.conversation_id)
    assert "סוד של משתמש א" not in [str(m.content) for m in llm.seen[1]]


async def test_per_turn_results_do_not_leak_across_turns(ctx: AgentContext) -> None:
    llm = ScriptedChatModel(
        script=[
            tool_call("create_hold", quote_id=QUOTE_ID),
            AIMessage(content="לאשר?"),
            AIMessage(content="בסדר"),
        ]
    )
    first = await run_agent("תזמין", ctx, llm=llm)
    second = await run_agent("עוד משהו", ctx, llm=llm, conversation_id=first.conversation_id)
    assert first.pending_action is not None and first.tools_called == ["create_hold"]
    assert second.pending_action is None
    assert second.tools_called == [] and second.sources == []


def test_langfuse_handler_only_attached_when_keys_are_set(monkeypatch: pytest.MonkeyPatch) -> None:
    from services.ai_service.agent import graph
    from services.shared.config import settings

    monkeypatch.setattr(settings, "LANGFUSE_PUBLIC_KEY", "")
    monkeypatch.setattr(settings, "LANGFUSE_SECRET_KEY", "")
    assert graph._tracing("t") == []
    assert len(graph._new_trace_id()) == 32
