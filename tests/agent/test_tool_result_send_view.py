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


def test_lite_batch_uses_distinct_trusted_handles_without_cross_message_sidecars(monkeypatch):
    from agent.tool_executor import _finalize_tool_result_batch
    from tools.budget_config import BudgetConfig
    from tools.tool_result_storage import TRUSTED_PERSISTENCE_KEY

    writes: list[str] = []
    def execute(command, **_kwargs):
        writes.append(command)
        return {"returncode": 0}

    monkeypatch.setattr("agent.tool_executor.get_active_env", lambda _task: SimpleNamespace(execute=execute))
    agent = SimpleNamespace(_tool_result_reduction_mode="lite", _apply_pending_steer_to_tool_results=lambda *_args: None)
    messages = [_terminal_message("first\n" * 100), _terminal_message("second\n" * 100)]

    _finalize_tool_result_batch(agent, messages, 2, "task", BudgetConfig(turn_budget=1, preview_size=16))

    handles = [message[TRUSTED_PERSISTENCE_KEY] for message in messages]
    assert len(writes) == 2
    assert len(set(handles)) == 2
    assert all("api_content" in message for message in messages)


def test_lite_persistence_failure_has_no_handle_or_api_sidecar(monkeypatch):
    from agent.tool_executor import _finalize_tool_result_batch
    from tools.budget_config import BudgetConfig
    from tools.tool_result_storage import TRUSTED_PERSISTENCE_KEY

    env = SimpleNamespace(execute=lambda *_args, **_kwargs: {"returncode": 1})
    monkeypatch.setattr("agent.tool_executor.get_active_env", lambda _task: env)
    agent = SimpleNamespace(
        _tool_result_reduction_mode="lite",
        _apply_pending_steer_to_tool_results=lambda *_args: None,
    )
    messages = [_terminal_message("repeat\n" * 100)]

    _finalize_tool_result_batch(agent, messages, 1, "task", BudgetConfig(turn_budget=1, preview_size=16))

    assert TRUSTED_PERSISTENCE_KEY not in messages[0]
    assert "api_content" not in messages[0]


def test_lite_persisted_result_keeps_authoritative_handle_sidecar(monkeypatch):
    from agent.tool_executor import _finalize_tool_result_batch
    from tools.budget_config import BudgetConfig
    from tools.tool_result_storage import TRUSTED_PERSISTENCE_KEY

    env = SimpleNamespace(execute=lambda *_args, **_kwargs: {"returncode": 0})
    monkeypatch.setattr("agent.tool_executor.get_active_env", lambda _task: env)
    agent = SimpleNamespace(
        _tool_result_reduction_mode="lite",
        _apply_pending_steer_to_tool_results=lambda *_args: None,
    )
    messages = [_terminal_message("repeat\n" * 100)]

    _finalize_tool_result_batch(agent, messages, 1, "task", BudgetConfig(turn_budget=1, preview_size=16))

    assert messages[0][TRUSTED_PERSISTENCE_KEY].endswith(".txt")
    assert "api_content" in messages[0]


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
