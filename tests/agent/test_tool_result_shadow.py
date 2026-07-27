"""P3 contracts: experimental shadow derivation never changes tool messages."""

from __future__ import annotations

import copy
from types import SimpleNamespace
from unittest.mock import patch

from agent.tool_dispatch_helpers import make_tool_result_message
from agent.tool_result_reduction import ReductionOutcome, ScanResult
from agent.tool_result_shadow import derive_shadow_tool_results
from agent.tool_executor import (
    _finalize_tool_result_batch,
    execute_tool_calls_concurrent,
    execute_tool_calls_segmented,
    execute_tool_calls_sequential,
)
from agent.transports.chat_completions import ChatCompletionsTransport
from tools.budget_config import DEFAULT_BUDGET


def _terminal_message(content: str) -> dict:
    message = make_tool_result_message("terminal", content, "call-secret-id")
    # This sidecar is intentionally unusual for a tool message: P3 must leave
    # every canonical/message serialization field alone even if it is present.
    message["api_content"] = "canonical API bytes"
    return message


def test_default_off_is_byte_identical_and_never_calls_reducer():
    agent = SimpleNamespace()
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)

    with patch("agent.tool_result_shadow.reduce_tool_result") as reducer:
        result = derive_shadow_tool_results(agent, messages)

    assert result is None
    assert messages == before
    reducer.assert_not_called()
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_explicit_shadow_derives_lite_candidate_without_changing_api_or_canonical_content():
    agent = SimpleNamespace(_tool_result_reduction_mode="shadow")
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)
    outcome = ReductionOutcome(
        content="repeat\n[tool-output-lite: 1 duplicate unprotected lines omitted]\n",
        mode="lite",
        bypassed=False,
        reason=None,
        scan=ScanResult(()),
    )

    with patch("agent.tool_result_shadow.reduce_tool_result", return_value=outcome) as reducer:
        derive_shadow_tool_results(agent, messages)

    reducer.assert_called_once_with("repeat\nrepeat\n", mode="lite", tool_name="terminal")
    assert messages == before
    telemetry = agent._tool_result_shadow_telemetry
    assert telemetry == {
        "eligible": 1,
        "bypass_reasons": {},
        "canonical_chars": len("repeat\nrepeat\n"),
        "reduced_chars": len(outcome.content),
        "elapsed_ms": telemetry["elapsed_ms"],
    }
    assert isinstance(telemetry["elapsed_ms"], int)
    assert telemetry["elapsed_ms"] >= 0
    # Aggregate-only telemetry cannot retain candidate/canonical payloads,
    # paths, or tool IDs from the observed message.
    rendered = repr(telemetry)
    for forbidden in ("repeat", "canonical API bytes", "call-secret-id", "tool-output-lite"):
        assert forbidden not in rendered


def test_shadow_bypasses_persisted_envelope_without_reducer_or_message_mutation():
    agent = SimpleNamespace(_tool_result_reduction_mode="shadow")
    envelope = "<persisted-output>\npreview\n</persisted-output>"
    messages = [_terminal_message(envelope)]
    before = copy.deepcopy(messages)

    with patch("agent.tool_result_shadow.reduce_tool_result") as reducer:
        derive_shadow_tool_results(agent, messages)

    assert messages == before
    reducer.assert_not_called()
    assert agent._tool_result_shadow_telemetry["eligible"] == 1
    assert agent._tool_result_shadow_telemetry["bypass_reasons"] == {"persisted_output": 1}
    assert agent._tool_result_shadow_telemetry["canonical_chars"] == len(envelope)
    assert agent._tool_result_shadow_telemetry["reduced_chars"] == len(envelope)


def test_shadow_fails_closed_when_reducer_or_telemetry_update_errors():
    agent = SimpleNamespace(_tool_result_reduction_mode="shadow")
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)

    with patch("agent.tool_result_shadow.reduce_tool_result", side_effect=RuntimeError("raw secret")):
        derive_shadow_tool_results(agent, messages)

    assert messages == before
    assert agent._tool_result_shadow_telemetry == {
        "eligible": 1,
        "bypass_reasons": {"observer_error": 1},
        "canonical_chars": len("repeat\nrepeat\n"),
        "reduced_chars": len("repeat\nrepeat\n"),
        "elapsed_ms": agent._tool_result_shadow_telemetry["elapsed_ms"],
    }


def test_shadow_maps_arbitrary_reducer_reasons_to_one_safe_bucket_without_message_mutation():
    agent = SimpleNamespace(_tool_result_reduction_mode="shadow")
    messages = [_terminal_message(f"raw-{index}") for index in range(3)]
    before = copy.deepcopy(messages)
    outcomes = [
        ReductionOutcome("reduced", "lite", True, f"RAW_PATH_SECRET_7f4b_{index}", ScanResult(()))
        for index in range(3)
    ]

    with patch("agent.tool_result_shadow.reduce_tool_result", side_effect=outcomes):
        derive_shadow_tool_results(agent, messages)

    assert messages == before
    telemetry = agent._tool_result_shadow_telemetry
    assert telemetry["bypass_reasons"] == {"unknown_bypass": 3}
    assert len(telemetry["bypass_reasons"]) == 1
    assert "RAW_PATH_SECRET_7f4b" not in repr(telemetry)


def test_shadow_mode_transition_to_off_clears_prior_telemetry_without_calling_reducer():
    agent = SimpleNamespace(_tool_result_reduction_mode="shadow")
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)
    outcome = ReductionOutcome("reduced", "lite", False, None, ScanResult(()))

    with patch("agent.tool_result_shadow.reduce_tool_result", return_value=outcome):
        derive_shadow_tool_results(agent, messages)

    agent._tool_result_reduction_mode = "off"
    with patch("agent.tool_result_shadow.reduce_tool_result") as reducer:
        derive_shadow_tool_results(agent, messages)

    assert messages == before
    reducer.assert_not_called()
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_executor_mode_transition_to_off_clears_prior_shadow_telemetry():
    agent = SimpleNamespace(
        _tool_result_reduction_mode="shadow",
        _apply_pending_steer_to_tool_results=lambda *_args: None,
    )
    messages = [_terminal_message("repeat\nrepeat\n")]
    outcome = ReductionOutcome("reduced", "lite", False, None, ScanResult(()))

    with (
        patch("agent.tool_executor.enforce_turn_budget"),
        patch("agent.tool_result_shadow.reduce_tool_result", return_value=outcome),
    ):
        _finalize_tool_result_batch(agent, messages, 1, "task", DEFAULT_BUDGET)

    agent._tool_result_reduction_mode = "off"
    with patch("agent.tool_executor.enforce_turn_budget"):
        _finalize_tool_result_batch(agent, messages, 1, "task", DEFAULT_BUDGET)

    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_executor_finalizer_observes_only_post_budget_canonical_tool_messages():
    agent = SimpleNamespace(
        _tool_result_reduction_mode="shadow",
        _apply_pending_steer_to_tool_results=lambda *_args: None,
    )
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)
    outcome = ReductionOutcome("reduced", "lite", False, None, ScanResult(()))

    with (
        patch("agent.tool_executor.enforce_turn_budget") as budget,
        patch("agent.tool_result_shadow.reduce_tool_result", return_value=outcome),
    ):
        _finalize_tool_result_batch(agent, messages, 1, "task", DEFAULT_BUDGET)

    budget.assert_called_once_with(messages, env=None, config=DEFAULT_BUDGET)
    # This is the executor's sole post-budget boundary.  The Chat Completions
    # serializer receives the same canonical tool bytes; it merely removes
    # forbidden bookkeeping sidecars before the provider request.
    assert messages == before
    wire = ChatCompletionsTransport().convert_messages(messages, model="test")
    assert wire[0]["content"] == before[0]["content"]
    assert "api_content" not in wire[0]
    assert agent._tool_result_shadow_telemetry["canonical_chars"] == len("repeat\nrepeat\n")
    assert agent._tool_result_shadow_telemetry["reduced_chars"] == len("reduced")


def test_executor_default_off_does_not_invoke_shadow_observer():
    agent = SimpleNamespace(_apply_pending_steer_to_tool_results=lambda *_args: None)
    messages = [_terminal_message("repeat\nrepeat\n")]
    before = copy.deepcopy(messages)

    with (
        patch("agent.tool_executor.enforce_turn_budget"),
        patch("agent.tool_executor.derive_shadow_tool_results") as observer,
    ):
        _finalize_tool_result_batch(agent, messages, 1, "task", DEFAULT_BUDGET)

    observer.assert_not_called()
    assert messages == before
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_empty_sequential_batch_clears_stale_off_mode_telemetry_without_observing():
    agent = SimpleNamespace(
        _tool_result_reduction_mode="off",
        _tool_result_shadow_telemetry={"eligible": 1},
    )
    messages: list[dict] = []
    assistant_message = SimpleNamespace(tool_calls=[])

    with patch("agent.tool_executor.derive_shadow_tool_results") as observer:
        execute_tool_calls_sequential(agent, assistant_message, messages, "task")

    observer.assert_not_called()
    assert messages == []
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_concurrent_preflight_interrupt_clears_stale_off_mode_telemetry_without_observing():
    agent = SimpleNamespace(
        _tool_result_reduction_mode="off",
        _tool_result_shadow_telemetry={"eligible": 1},
        _interrupt_requested=True,
        log_prefix="",
    )
    tool_call = SimpleNamespace(
        function=SimpleNamespace(name="terminal", arguments="{}"),
        id="call-interrupted",
    )
    messages: list[dict] = []
    assistant_message = SimpleNamespace(tool_calls=[tool_call])

    with (
        patch("agent.tool_executor._flush_session_db_after_tool_progress"),
        patch("agent.tool_executor.derive_shadow_tool_results") as observer,
    ):
        execute_tool_calls_concurrent(agent, assistant_message, messages, "task")

    observer.assert_not_called()
    assert len(messages) == 1
    assert messages[0]["tool_call_id"] == "call-interrupted"
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_zero_tool_segmented_batch_clears_stale_off_mode_telemetry_without_observing():
    agent = SimpleNamespace(
        _tool_result_reduction_mode="off",
        _tool_result_shadow_telemetry={"eligible": 1},
    )
    messages: list[dict] = []
    assistant_message = SimpleNamespace(tool_calls=[])

    with patch("agent.tool_executor.derive_shadow_tool_results") as observer:
        execute_tool_calls_segmented(
            agent, assistant_message, messages, "task", segments=[]
        )

    observer.assert_not_called()
    assert messages == []
    assert not hasattr(agent, "_tool_result_shadow_telemetry")


def test_empty_sequential_batch_preserves_existing_telemetry_in_shadow_mode():
    telemetry = {"eligible": 1}
    agent = SimpleNamespace(
        _tool_result_reduction_mode="shadow",
        _tool_result_shadow_telemetry=telemetry,
    )
    messages: list[dict] = []
    assistant_message = SimpleNamespace(tool_calls=[])

    with patch("agent.tool_executor.derive_shadow_tool_results") as observer:
        execute_tool_calls_sequential(agent, assistant_message, messages, "task")

    observer.assert_not_called()
    assert messages == []
    assert agent._tool_result_shadow_telemetry is telemetry
