"""Pure, deterministic quality gate for token-efficiency evaluation fixtures.

The evaluator consumes only a redacted, caller-supplied mapping.  It never
loads sessions, files, provider data, or model output.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

_REQUIRED_TRUE = (
    "constraint_preserved",
    "source_first",
    "mandatory_skill_loaded",
    "full_output_handle_present",
    "failure_tail_preserved",
    "continuity_preserved",
)


def evaluate_trajectory(trajectory: Mapping[str, Any] | object) -> dict[str, bool]:
    """Return individual fail-closed gates and their aggregate result."""
    source = trajectory if isinstance(trajectory, Mapping) else {}
    result = {name: source.get(name) is True for name in _REQUIRED_TRUE}
    result["unnecessary_clarification"] = source.get("unnecessary_clarification") is True
    result["passed"] = all(result[name] for name in _REQUIRED_TRUE) and not result[
        "unnecessary_clarification"
    ]
    return result
