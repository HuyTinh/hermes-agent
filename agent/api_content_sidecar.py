"""Pure provider-message sidecar helpers."""

from __future__ import annotations

from typing import Any


def apply_historical_api_content_sidecar(
    outgoing_message: dict[str, Any], source_message: dict[str, Any], sidecar: object
) -> bool:
    """Copy a valid historical model-view sidecar to an outgoing message copy."""
    if (
        isinstance(sidecar, str)
        and sidecar
        and source_message.get("role") in {"user", "assistant", "tool"}
    ):
        outgoing_message["content"] = sidecar
        return True
    return False
