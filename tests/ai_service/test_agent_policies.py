"""Tests for DF-070 (policies), DF-071 (state machine), DF-072 (privacy), DF-074 (cost control)."""

import uuid

from services.ai_service.agent.cost_control import (
    DEFAULT_LIMITS,
    CostLimits,
    estimate_turn_cost,
    is_within_limits,
)
from services.ai_service.agent.policies import (
    POLICIES,
    TOOL_TO_ACTION,
    ActionType,
    ConfirmationLevel,
    get_policy,
    is_destructive,
    is_financial,
    requires_confirmation,
)
from services.ai_service.agent.privacy import (
    NEVER_PERSIST,
    RETENTION_POLICIES,
    DataCategory,
    scrub_user_data_from_response,
    validate_user_isolation,
)
from services.ai_service.agent.state_machine import (
    ConversationContext,
    ConversationState,
    MissingField,
    compute_missing_fields,
    transition,
)


# ---------------------------------------------------------------------------
# DF-070: Policies
# ---------------------------------------------------------------------------
class TestPolicies:
    def test_all_actions_have_policies(self):
        for action in ActionType:
            assert action in POLICIES

    def test_search_no_confirmation(self):
        assert not requires_confirmation("search_parking")

    def test_hold_requires_confirmation(self):
        assert requires_confirmation("create_hold")

    def test_hold_is_financial(self):
        assert is_financial("create_hold")

    def test_search_not_financial(self):
        assert not is_financial("search_parking")

    def test_cancel_policy_is_destructive(self):
        policy = POLICIES[ActionType.CANCEL_BOOKING]
        assert policy.is_destructive

    def test_search_not_destructive(self):
        assert not is_destructive("search_parking")

    def test_unknown_tool_returns_none(self):
        assert get_policy("nonexistent_tool") is None

    def test_all_tools_mapped(self):
        for tool_name in TOOL_TO_ACTION:
            policy = get_policy(tool_name)
            assert policy is not None

    def test_financial_actions_require_explicit_confirmation(self):
        for action, policy in POLICIES.items():
            if policy.is_financial:
                assert (
                    policy.confirmation == ConfirmationLevel.EXPLICIT
                ), f"{action} is financial but doesn't require explicit confirmation"

    def test_destructive_actions_require_explicit_confirmation(self):
        for action, policy in POLICIES.items():
            if policy.is_destructive:
                assert (
                    policy.confirmation == ConfirmationLevel.EXPLICIT
                ), f"{action} is destructive but doesn't require explicit confirmation"

    def test_all_actions_require_auth(self):
        for action, policy in POLICIES.items():
            assert policy.requires_auth, f"{action} should require auth"


# ---------------------------------------------------------------------------
# DF-071: State machine
# ---------------------------------------------------------------------------
class TestStateMachine:
    def test_initial_state(self):
        ctx = ConversationContext()
        assert ctx.state == ConversationState.INITIAL

    def test_search_requested_transitions(self):
        ctx = ConversationContext(state=ConversationState.INITIAL)
        new_state = transition(ctx, "search_requested")
        assert new_state == ConversationState.SEARCHING

    def test_results_received(self):
        ctx = ConversationContext(state=ConversationState.SEARCHING)
        assert transition(ctx, "results_received") == ConversationState.RESULTS

    def test_quote_flow(self):
        ctx = ConversationContext(state=ConversationState.RESULTS)
        assert transition(ctx, "quote_requested") == ConversationState.QUOTING
        ctx.state = ConversationState.QUOTING
        assert transition(ctx, "quote_received") == ConversationState.PENDING_CONFIRMATION

    def test_confirmation_flow(self):
        ctx = ConversationContext(state=ConversationState.PENDING_CONFIRMATION)
        assert transition(ctx, "user_confirmed") == ConversationState.ACTION_SUCCESS
        ctx.state = ConversationState.PENDING_CONFIRMATION
        assert transition(ctx, "user_declined") == ConversationState.RESULTS

    def test_destination_change_resets(self):
        ctx = ConversationContext(state=ConversationState.RESULTS)
        assert transition(ctx, "destination_changed") == ConversationState.INITIAL

    def test_budget_change_re_searches(self):
        ctx = ConversationContext(state=ConversationState.RESULTS)
        assert transition(ctx, "budget_changed") == ConversationState.SEARCHING

    def test_unknown_event_stays(self):
        ctx = ConversationContext(state=ConversationState.RESULTS)
        assert transition(ctx, "unknown_event") == ConversationState.RESULTS

    def test_expired_session(self):
        from datetime import UTC, datetime, timedelta

        ctx = ConversationContext(
            state=ConversationState.RESULTS,
            session_started_at=datetime.now(UTC) - timedelta(hours=2),
        )
        assert transition(ctx, "search_requested") == ConversationState.EXPIRED

    def test_missing_fields_all(self):
        ctx = ConversationContext()
        missing = compute_missing_fields(ctx)
        assert MissingField.DESTINATION in missing
        assert MissingField.START_TIME in missing
        assert MissingField.END_TIME in missing

    def test_missing_fields_partial(self):
        ctx = ConversationContext(
            destination_lat=32.0, destination_lon=34.0, start_at="2026-12-04T10:00"
        )
        missing = compute_missing_fields(ctx)
        assert MissingField.DESTINATION not in missing
        assert MissingField.START_TIME not in missing
        assert MissingField.END_TIME in missing

    def test_has_search_params(self):
        ctx = ConversationContext(
            destination_lat=32.0,
            destination_lon=34.0,
            start_at="2026-12-04T10:00",
            end_at="2026-12-04T12:00",
        )
        assert ctx.has_search_params

    def test_stale_results(self):
        from datetime import UTC, datetime, timedelta

        ctx = ConversationContext(last_search_at=datetime.now(UTC) - timedelta(minutes=15))
        assert ctx.are_results_stale

    def test_fresh_results(self):
        from datetime import UTC, datetime

        ctx = ConversationContext(last_search_at=datetime.now(UTC))
        assert not ctx.are_results_stale


# ---------------------------------------------------------------------------
# DF-072: Privacy
# ---------------------------------------------------------------------------
class TestPrivacy:
    def test_all_categories_have_policies(self):
        for cat in DataCategory:
            assert cat in RETENTION_POLICIES

    def test_conversation_not_persisted(self):
        policy = RETENTION_POLICIES[DataCategory.CONVERSATION_HISTORY]
        assert not policy.persisted
        assert not policy.cross_session

    def test_routines_persisted(self):
        policy = RETENTION_POLICIES[DataCategory.EXPLICIT_ROUTINES]
        assert policy.persisted
        assert policy.user_editable
        assert policy.user_deletable

    def test_preferences_not_implemented(self):
        policy = RETENTION_POLICIES[DataCategory.SAVED_PREFERENCES]
        assert not policy.persisted

    def test_user_isolation_valid(self):
        uid = uuid.uuid4()
        assert validate_user_isolation(uid, f"{uid}:conv123")

    def test_user_isolation_invalid(self):
        uid = uuid.uuid4()
        other = uuid.uuid4()
        assert not validate_user_isolation(uid, f"{other}:conv123")

    def test_scrub_user_id(self):
        uid = uuid.uuid4()
        response = f"Your ID is {uid} and your parking is ready"
        scrubbed = scrub_user_data_from_response(response, uid)
        assert str(uid) not in scrubbed
        assert "[user]" in scrubbed

    def test_never_persist_includes_sensitive_data(self):
        assert "payment_details" in NEVER_PERSIST
        assert "vehicle_registration" in NEVER_PERSIST
        assert "location_history" in NEVER_PERSIST


# ---------------------------------------------------------------------------
# DF-074: Cost control
# ---------------------------------------------------------------------------
class TestCostControl:
    def test_default_limits(self):
        assert DEFAULT_LIMITS.max_input_tokens == 4096
        assert DEFAULT_LIMITS.max_graph_steps == 16

    def test_within_limits(self):
        assert is_within_limits(2000, 1000, 3)

    def test_exceeds_input_tokens(self):
        assert not is_within_limits(5000, 1000, 3)

    def test_exceeds_output_tokens(self):
        assert not is_within_limits(2000, 3000, 3)

    def test_exceeds_tool_calls(self):
        assert not is_within_limits(2000, 1000, 10)

    def test_estimate_cost(self):
        cost = estimate_turn_cost(1000, 500, 2)
        assert cost > 0
        assert cost < 0.1

    def test_custom_limits(self):
        limits = CostLimits(max_input_tokens=1000)
        assert not is_within_limits(2000, 500, 1, limits)
