"""In-memory, allowlisted synthetic tool-result fixtures for private benchmarks."""
from __future__ import annotations

from types import SimpleNamespace
from agent.tool_result_send_view import apply_tool_result_send_view

_FIXTURES = {
    "oversized_success": "line\n" * 200,
    "oversized_failure": ("trace\n" * 200) + "Traceback: final failure\n",
}


def apply_fixture_variant(fixture_id: str, variant: str) -> dict[str, object]:
    """Apply the real send-view boundary without tools, persistence, or I/O."""
    content = _FIXTURES.get(fixture_id)
    if content is None or variant not in {"baseline", "lite"}:
        return {"quality_passed": False}
    message: dict[str, object] = {"role": "tool", "tool_name": "terminal", "content": content}
    agent = SimpleNamespace(_tool_result_reduction_mode=variant)
    if variant == "lite":
        apply_tool_result_send_view(agent, [message])
    model_content = message.get("api_content") if variant == "lite" else message["content"]
    if not isinstance(model_content, str):
        return {"quality_passed": False}
    result: dict[str, object] = {
        "canonical": message["content"],
        "model_content": model_content,
        "quality_passed": (
            message["content"] == content
            and (variant != "lite" or isinstance(message.get("api_content"), str))
            and (fixture_id != "oversized_failure" or "Traceback: final failure" in content)
        ),
    }
    if isinstance(message.get("api_content"), str):
        result["api_content"] = message["api_content"]
    return result
