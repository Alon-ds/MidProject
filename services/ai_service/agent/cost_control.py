"""DF-074: Provider-independent AI cost controls.

Limits on tokens, tool calls, retries, and request deadlines. Identifies where
deterministic logic can replace LLM calls.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CostLimits:
    max_input_tokens: int = 4096
    max_output_tokens: int = 2048
    max_tool_calls_per_turn: int = 6
    max_consecutive_errors: int = 3
    max_graph_steps: int = 16
    llm_timeout_s: int = 60
    tool_timeout_s: int = 30
    max_retries: int = 1
    max_history_messages: int = 20
    max_threads: int = 500


DEFAULT_LIMITS = CostLimits()


DETERMINISTIC_REPLACEMENTS: list[dict[str, str]] = [
    {
        "current": "LLM parses 'tomorrow at 10' into ISO 8601",
        "replacement": "Regex + dateutil for Hebrew relative time expressions",
        "savings": "1 LLM call per time parsing",
        "risk": "Hebrew time expressions are complex; partial coverage acceptable",
    },
    {
        "current": "LLM resolves destination names to coordinates",
        "replacement": "TEL_AVIV_PLACES lookup table (already implemented)",
        "savings": "0 (already deterministic)",
        "risk": "None",
    },
    {
        "current": "LLM formats search results for display",
        "replacement": "Template-based formatting in _lot_line/_listing_line (already done)",
        "savings": "0 (already deterministic)",
        "risk": "None",
    },
    {
        "current": "LLM decides whether to search or ask for clarification",
        "replacement": "State machine transition (DF-071) can pre-check required fields",
        "savings": "1 LLM call when fields are obviously missing",
        "risk": "May miss nuanced user intent; use as pre-filter only",
    },
]


def estimate_turn_cost(
    input_tokens: int,
    output_tokens: int,
    tool_calls: int,
    input_price_per_mtok: float = 3.0,
    output_price_per_mtok: float = 15.0,
) -> float:
    """Estimate cost in USD for a single agent turn."""
    input_cost = (input_tokens / 1_000_000) * input_price_per_mtok
    output_cost = (output_tokens / 1_000_000) * output_price_per_mtok
    return input_cost + output_cost


def is_within_limits(
    input_tokens: int,
    output_tokens: int,
    tool_calls: int,
    limits: CostLimits = DEFAULT_LIMITS,
) -> bool:
    if input_tokens > limits.max_input_tokens:
        return False
    if output_tokens > limits.max_output_tokens:
        return False
    if tool_calls > limits.max_tool_calls_per_turn:
        return False
    return True
