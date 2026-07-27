"""Experimental, in-memory-only shadow measurements for terminal tool results.

This module is intentionally observational: it never assigns to a message,
returns a candidate, performs I/O, or persists telemetry.  The executor calls
it only after canonical persistence and aggregate budget enforcement.
"""

from __future__ import annotations

from time import monotonic
from typing import Any, Mapping, Sequence, TypedDict

from agent.tool_result_reduction import reduce_tool_result
from tools.tool_result_storage import PERSISTED_OUTPUT_TAG

_SHADOW_MODE = "shadow"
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
        "observer_error",
    }
)


class ShadowTelemetry(TypedDict):
    """The complete allowlisted in-memory aggregate for one executor batch."""

    eligible: int
    bypass_reasons: dict[str, int]
    canonical_chars: int
    reduced_chars: int
    elapsed_ms: int


def _content_size(content: object) -> int:
    return len(content) if isinstance(content, str) else 0


def shadow_enabled(agent: Any) -> bool:
    """Return whether this agent explicitly opted into experimental shadow mode."""
    return getattr(agent, "_tool_result_reduction_mode", "off") == _SHADOW_MODE


def clear_shadow_telemetry(agent: Any) -> None:
    """Remove stale private metrics when shadow observation is not active."""
    try:
        delattr(agent, "_tool_result_shadow_telemetry")
    except (AttributeError, TypeError):
        pass
    except Exception:
        # Telemetry cleanup must not affect tool execution either.
        pass


def _safe_bypass_reason(reason: object) -> str:
    """Project reducer output onto the closed telemetry reason vocabulary."""
    return reason if isinstance(reason, str) and reason in _SAFE_BYPASS_REASONS else "unknown_bypass"


def derive_shadow_tool_results(agent: Any, tool_messages: Sequence[Mapping[str, object]]) -> None:
    """Measure P2 lite candidates without changing canonical tool messages.

    ``shadow`` is deliberately a private, experimental per-agent opt-in rather
    than a provider/config feature.  Any reducer or telemetry failure is
    swallowed: the canonical message list remains the only runtime result.
    """
    if not shadow_enabled(agent):
        clear_shadow_telemetry(agent)
        return

    eligible = canonical_chars = reduced_chars = 0
    bypass_reasons: dict[str, int] = {}
    started = monotonic()
    try:
        for message in tool_messages:
            if message.get("role") != "tool" or message.get("tool_name") != _TERMINAL_TOOL:
                continue

            canonical = message.get("content")
            eligible += 1
            canonical_size = _content_size(canonical)
            canonical_chars += canonical_size
            reduced_size = canonical_size

            # Storage envelopes are already a canonical persistence/budget
            # decision.  Do not even derive a candidate from their preview.
            if isinstance(canonical, str) and PERSISTED_OUTPUT_TAG in canonical:
                bypass_reasons["persisted_output"] = bypass_reasons.get("persisted_output", 0) + 1
            else:
                try:
                    outcome = reduce_tool_result(canonical, mode="lite", tool_name=_TERMINAL_TOOL)
                    reduced_size = _content_size(outcome.content)
                    if outcome.bypassed:
                        reason = _safe_bypass_reason(outcome.reason)
                        bypass_reasons[reason] = bypass_reasons.get(reason, 0) + 1
                except Exception:
                    # Do not expose exception text: it may carry raw tool data.
                    bypass_reasons["observer_error"] = bypass_reasons.get("observer_error", 0) + 1

            reduced_chars += reduced_size
    except Exception:
        # The observer itself must never change dispatch, persistence, or wire
        # behavior.  Preserve only an aggregate categorical failure signal.
        bypass_reasons["observer_error"] = bypass_reasons.get("observer_error", 0) + 1
    finally:
        telemetry: ShadowTelemetry = {
            "eligible": eligible,
            "bypass_reasons": bypass_reasons,
            "canonical_chars": canonical_chars,
            "reduced_chars": reduced_chars,
            "elapsed_ms": int((monotonic() - started) * 1000),
        }
        try:
            # One bounded, in-memory batch per agent execution boundary.  No
            # raw content, IDs, paths, candidates, or durable writes.
            agent._tool_result_shadow_telemetry = telemetry
        except Exception:
            pass
