"""Fail-closed, terminal-only derived model send-views for tool results.

Canonical tool messages are never changed.  When explicitly enabled, this
module may attach an ``api_content`` sidecar with a scanner-validated reduced
terminal view.  Persistence continues to retain canonical content.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence, TypedDict

from agent.tool_result_reduction import reduce_tool_result
from tools.tool_result_storage import PERSISTED_OUTPUT_TAG, TRUSTED_PERSISTENCE_KEY

_MODE = "lite"
_TERMINAL_TOOL = "terminal"
_SAFE_BYPASS_REASONS = frozenset(
    {
        "persisted_output",
        "unclosed_fence",
        "unmatched_persisted_output_close",
        "unclosed_persisted_output",
        "ambiguous_json",
        "unsupported_tool",
        "validation_failed",
        "disabled",
        "unknown_bypass",
        "reducer_error",
    }
)


class SendViewTelemetry(TypedDict):
    """Bounded aggregate telemetry without raw terminal content."""

    eligible: int
    applied: int
    bypass_reasons: dict[str, int]
    canonical_chars: int
    reduced_chars: int


def send_view_enabled(agent: Any) -> bool:
    return getattr(agent, "_tool_result_reduction_mode", "off") == _MODE


def clear_send_view_telemetry(agent: Any) -> None:
    try:
        delattr(agent, "_tool_result_send_view_telemetry")
    except (AttributeError, TypeError):
        pass
    except Exception:
        pass


def _content_size(content: object) -> int:
    return len(content) if isinstance(content, str) else 0


def _safe_bypass_reason(reason: object) -> str:
    return reason if isinstance(reason, str) and reason in _SAFE_BYPASS_REASONS else "unknown_bypass"


def _add_reason(reasons: dict[str, int], reason: str) -> None:
    reasons[reason] = reasons.get(reason, 0) + 1


def apply_tool_result_send_view(agent: Any, tool_messages: Sequence[Mapping[str, object]]) -> None:
    """Attach derived terminal API sidecars without modifying canonical content.

    This is intentionally post-persistence/budget.  A storage envelope, a
    non-string payload, an unsupported tool, or any reducer error remains raw.
    """
    if not send_view_enabled(agent):
        clear_send_view_telemetry(agent)
        return

    eligible = applied = canonical_chars = reduced_chars = 0
    bypass_reasons: dict[str, int] = {}
    for message in tool_messages:
        if message.get("role") != "tool" or message.get("tool_name") != _TERMINAL_TOOL:
            continue
        eligible += 1
        canonical = message.get("content")
        canonical_size = _content_size(canonical)
        canonical_chars += canonical_size
        reduced_size = canonical_size
        if not isinstance(canonical, str):
            _add_reason(bypass_reasons, "unsupported_tool")
        elif PERSISTED_OUTPUT_TAG in canonical:
            if message.get(TRUSTED_PERSISTENCE_KEY):
                try:
                    message["api_content"] = canonical  # type: ignore[index]
                except Exception:
                    _add_reason(bypass_reasons, "reducer_error")
            else:
                _add_reason(bypass_reasons, "persisted_output")
        else:
            try:
                outcome = reduce_tool_result(canonical, mode=_MODE, tool_name=_TERMINAL_TOOL)
            except Exception:
                _add_reason(bypass_reasons, "reducer_error")
            else:
                if outcome.bypassed or not isinstance(outcome.content, str):
                    _add_reason(bypass_reasons, _safe_bypass_reason(outcome.reason))
                elif outcome.content != canonical:
                    # Mapping is mutable for real message dicts; keep the type
                    # boundary narrow so observational callers cannot crash dispatch.
                    try:
                        message["api_content"] = outcome.content  # type: ignore[index]
                        applied += 1
                        reduced_size = len(outcome.content)
                    except Exception:
                        _add_reason(bypass_reasons, "reducer_error")
        reduced_chars += reduced_size

    telemetry: SendViewTelemetry = {
        "eligible": eligible,
        "applied": applied,
        "bypass_reasons": bypass_reasons,
        "canonical_chars": canonical_chars,
        "reduced_chars": reduced_chars,
    }
    try:
        agent._tool_result_send_view_telemetry = telemetry
    except Exception:
        pass
