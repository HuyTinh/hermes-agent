"""Contracts for the terminal-only derived model send-view."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from unittest.mock import patch

from agent.tool_dispatch_helpers import make_tool_result_message
from agent.tool_result_reduction import ReductionOutcome, ScanResult


def _terminal_message(content: str) -> dict:
    return make_tool_result_message("terminal", content, "call-secret-id")


def test_lite_send_view_keeps_canonical_terminal_message_and_sets_only_api_sidecar():
    from agent.tool_result_send_view import apply_tool_result_send_view

    agent = SimpleNamespace(_tool_result_reduction_mode="lite")
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)
    candidate = "repeat\n[tool-output-lite: 1 duplicate unprotected lines omitted]\n"
    outcome = ReductionOutcome(candidate, "lite", False, None, ScanResult(()))

    with patch("agent.tool_result_send_view.reduce_tool_result", return_value=outcome) as reducer:
        apply_tool_result_send_view(agent, messages)

    reducer.assert_called_once_with(before[0]["content"], mode="lite", tool_name="terminal")
    assert messages[0]["content"] == before[0]["content"]
    assert messages[0]["api_content"] == candidate
    telemetry = agent._tool_result_send_view_telemetry
    assert telemetry == {
        "eligible": 1,
        "applied": 1,
        "bypass_reasons": {},
        "canonical_chars": len(before[0]["content"]),
        "reduced_chars": len(candidate),
    }
    rendered = repr(telemetry)
    for forbidden in ("repeat", "call-secret-id", "tool-output-lite"):
        assert forbidden not in rendered


def test_lite_send_view_never_reduces_persisted_output_envelope():
    from agent.tool_result_send_view import apply_tool_result_send_view

    envelope = "<persisted-output>\npreview\n</persisted-output>"
    agent = SimpleNamespace(_tool_result_reduction_mode="lite")
    messages = [_terminal_message(envelope)]

    with patch("agent.tool_result_send_view.reduce_tool_result") as reducer:
        apply_tool_result_send_view(agent, messages)

    reducer.assert_not_called()
    assert messages[0]["content"] == envelope
    assert "api_content" not in messages[0]
    assert agent._tool_result_send_view_telemetry == {
        "eligible": 1,
        "applied": 0,
        "bypass_reasons": {"persisted_output": 1},
        "canonical_chars": len(envelope),
        "reduced_chars": len(envelope),
    }


def test_lite_send_view_fails_closed_when_reducer_raises():
    from agent.tool_result_send_view import apply_tool_result_send_view

    agent = SimpleNamespace(_tool_result_reduction_mode="lite")
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)

    with patch("agent.tool_result_send_view.reduce_tool_result", side_effect=RuntimeError("raw-secret")):
        apply_tool_result_send_view(agent, messages)

    assert messages == before
    assert agent._tool_result_send_view_telemetry == {
        "eligible": 1,
        "applied": 0,
        "bypass_reasons": {"reducer_error": 1},
        "canonical_chars": len(before[0]["content"]),
        "reduced_chars": len(before[0]["content"]),
    }


def test_historical_tool_api_content_sidecar_is_applied_to_outgoing_copy_only():
    from agent.api_content_sidecar import apply_historical_api_content_sidecar

    source = _terminal_message("canonical\ncanonical\n")
    source["api_content"] = "canonical\n[tool-output-lite: 1 duplicate unprotected lines omitted]\n"
    outgoing = source.copy()
    outgoing.pop("api_content")

    assert apply_historical_api_content_sidecar(outgoing, source, source["api_content"])
    assert outgoing["content"] == source["api_content"]
    assert source["content"] == "canonical\ncanonical\n"


def test_executor_finalizer_attaches_lite_sidecar_only_after_budgeting():
    from agent.tool_executor import _finalize_tool_result_batch
    from tools.budget_config import DEFAULT_BUDGET

    agent = SimpleNamespace(
        _tool_result_reduction_mode="lite",
        _apply_pending_steer_to_tool_results=lambda *_args: None,
    )
    messages = [_terminal_message("repeat\nrepeat\n")]
    canonical = messages[0]["content"]

    with patch("agent.tool_executor.enforce_turn_budget") as budget:
        _finalize_tool_result_batch(agent, messages, 1, "task", DEFAULT_BUDGET)

    budget.assert_called_once()
    assert messages[0]["content"] == canonical
    assert messages[0]["api_content"] != canonical
    assert agent._tool_result_send_view_telemetry["applied"] == 1
