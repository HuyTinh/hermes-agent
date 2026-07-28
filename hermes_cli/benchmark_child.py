"""Private stdin/stdout entrypoint for token-efficiency benchmark children.

It is deliberately not exposed through the public ``hermes`` CLI or config.
The parent owns subprocess lifetime and reads this one, allowlisted JSON receipt
from stdout; prompts, responses, paths, session IDs, and error text never leave
the child process.
"""

from __future__ import annotations

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from typing import TextIO

from hermes_cli.oneshot import run_internal_benchmark_child
from hermes_cli.benchmark_tool_result_fixtures import apply_fixture_variant

_PROTOCOL_VERSION = 1
_ALLOWED_RESULT_FIELDS = (
    "model",
    "provider",
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "total_tokens",
    "api_calls",
    "completed",
    "failed",
)


def _failure_receipt(failure_type: str, *, missing_module: str | None = None) -> dict[str, object]:
    receipt: dict[str, object] = {
        "protocol_version": _PROTOCOL_VERSION,
        "isolation_attested": False,
        # A class name is actionable for the parent but reveals neither prompt,
        # output, path, provider diagnostic, nor exception message.
        "failure_type": failure_type,
        "result": {"completed": False, "failed": True},
    }
    if missing_module:
        receipt["missing_module"] = missing_module
    return receipt


def _safe_result(result: dict[str, object]) -> dict[str, object]:
    return {field: result[field] for field in _ALLOWED_RESULT_FIELDS if field in result}


def main(*, stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    """Read a transient descriptor and emit a single privacy-safe receipt."""
    try:
        descriptor = json.loads(stdin.read())
        if not isinstance(descriptor, dict):
            raise ValueError("descriptor must be an object")
        prompt = descriptor.get("prompt")
        model = descriptor.get("model")
        provider = descriptor.get("provider")
        variant = descriptor.get("variant", "baseline")
        if variant not in {"baseline", "lite"}:
            raise ValueError("unsupported benchmark variant")
        fixture_id = descriptor.get("fixture_id")
        if variant == "lite" and not isinstance(fixture_id, str):
            raise ValueError("lite benchmark fixture required")
        fixture_result = None
        if isinstance(fixture_id, str):
            fixture_result = apply_fixture_variant(fixture_id, variant)
            if fixture_result.get("quality_passed") is not True:
                raise ValueError("invalid benchmark fixture")
        if not isinstance(prompt, str) or not prompt:
            raise ValueError("prompt required")
        if model is not None and not isinstance(model, str):
            raise ValueError("model must be string or null")
        if provider is not None and not isinstance(provider, str):
            raise ValueError("provider must be string or null")
        benchmark_history = None
        if fixture_result is not None:
            model_content = fixture_result.get("model_content")
            if not isinstance(model_content, str):
                raise ValueError("fixture representation unavailable")
            benchmark_history = [{"role": "tool", "tool_name": "terminal", "content": model_content}]
        # Providers and agent initialization may emit diagnostics; stdout is a
        # single-record protocol and diagnostics can contain private context.
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            _response, result = run_internal_benchmark_child(
                prompt, model=model, provider=provider,
                benchmark_conversation_history=benchmark_history,
            )
        receipt: dict[str, object] = {
            "protocol_version": _PROTOCOL_VERSION,
            "isolation_attested": True,
            "candidate_attested": fixture_result is not None,
            "representation_applied": benchmark_history is not None,
            "result": _safe_result(result),
        }
        code = 0
    except Exception as exc:
        receipt = _failure_receipt(
            type(exc).__name__,
            missing_module=exc.name if isinstance(exc, ModuleNotFoundError) else None,
        )
        code = 2
    stdout.write(json.dumps(receipt, sort_keys=True) + "\n")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
