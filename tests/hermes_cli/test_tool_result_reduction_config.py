from types import SimpleNamespace

from agent.tool_result_send_view import apply_tool_result_send_view
from agent.tool_result_shadow import derive_shadow_tool_results
from hermes_cli.config import DEFAULT_CONFIG


def _terminal_message(content: str) -> dict[str, object]:
    return {"role": "tool", "tool_name": "terminal", "content": content}


def test_tool_result_reduction_defaults_to_lite():
    assert DEFAULT_CONFIG["agent"]["tool_result_reduction"] == "lite"


def test_explicit_off_keeps_canonical_tool_message_raw():
    agent = SimpleNamespace(_tool_result_reduction_mode="off")
    messages = [_terminal_message("repeat\nrepeat\n")]

    derive_shadow_tool_results(agent, messages)
    apply_tool_result_send_view(agent, messages)

    assert messages == [_terminal_message("repeat\nrepeat\n")]
    assert not hasattr(agent, "_tool_result_shadow_telemetry")
    assert not hasattr(agent, "_tool_result_send_view_telemetry")
