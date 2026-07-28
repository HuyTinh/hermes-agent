"""Report-only harness for token-efficiency benchmark receipts.

Only ``--dry-run`` is implemented in this phase.  It validates the public report
shape without spawning Hermes, contacting a provider, reading session state, or
persisting a receipt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from agent.token_efficiency_quality import evaluate_trajectory


_FIXED_PROMPT = "Read-only token-efficiency benchmark fixture."
_BASELINE_TRAJECTORY = {
    "constraint_preserved": True,
    "source_first": True,
    "mandatory_skill_loaded": True,
    "full_output_handle_present": True,
    "failure_tail_preserved": True,
    "continuity_preserved": True,
    "unnecessary_clarification": False,
}


def normalize_child_receipt(
    result: dict[str, object],
    *,
    variant: str,
    cache_condition: str,
    elapsed_ms: int,
    isolation_attested: bool,
    candidate_attested: bool = False,
    representation_applied: bool = False,
) -> dict[str, object]:
    """Project an in-memory child result into the aggregate's safe schema.

    This is a disclosure boundary: session IDs, prompt/output text, paths,
    errors, and private attestations never leave the child-result mapping.
    Cache labels describe the requested condition only unless a future provider
    receipt adds verified evidence.
    """
    completed = result.get("completed") is True
    failed = result.get("failed") is True
    if not isolation_attested or not candidate_attested or not representation_applied:
        exit_status = "invalid_not_comparable"
        isolation_status = "missing" if not isolation_attested else "attested"
    elif completed and not failed:
        exit_status = "completed"
        isolation_status = "attested"
    else:
        exit_status = "failed"
        isolation_status = "attested"

    def _number(key: str) -> int | None:
        value = result.get(key)
        return value if isinstance(value, int) and value >= 0 else None

    return {
        "variant": variant,
        "cache_condition": cache_condition,
        "model": result.get("model") if isinstance(result.get("model"), str) else None,
        "provider": result.get("provider") if isinstance(result.get("provider"), str) else None,
        "fresh_input_tokens": _number("input_tokens"),
        "output_tokens": _number("output_tokens"),
        "cache_read_tokens": _number("cache_read_tokens"),
        "cache_write_tokens": _number("cache_write_tokens"),
        "total_tokens": _number("total_tokens"),
        "api_calls": _number("api_calls"),
        "elapsed_ms": max(0, elapsed_ms),
        "exit_status": exit_status,
        "isolation_status": isolation_status,
    }


def _benchmark_python() -> str:
    """Use the interpreter that owns the installed Hermes CLI when available."""
    hermes = shutil.which("hermes")
    if hermes:
        candidate = Path(hermes).resolve().parent.parent / "python.exe"
        if candidate.is_file():
            return str(candidate)
    return sys.executable


def check_benchmark_runtime() -> dict[str, object]:
    """Verify child-only dependencies without constructing an agent or provider."""
    try:
        completed = subprocess.run(
            [_benchmark_python(), "-c", "import concurrent_log_handler"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        completed = None
    if completed is None or completed.returncode != 0:
        return {"ready": False, "missing_dependency": "concurrent_log_handler"}
    return {"ready": True}


def run_benchmark_child(
    *,
    prompt: str,
    model: str | None,
    provider: str | None,
    variant: str,
    cache_condition: str,
    fixture_id: str | None = None,
) -> dict[str, object]:
    """Run one private child and retain only its allowlisted aggregate receipt.

    This helper is intentionally not connected to the public CLI yet: provider
    execution remains approval-gated. The descriptor crosses stdin only and is
    never written to a file; stderr and malformed child output are fail-closed.
    """
    started = time.monotonic()
    result: dict[str, object] = {"completed": False, "failed": True}
    isolation_attested = False
    candidate_attested = False
    representation_applied = False
    try:
        completed = subprocess.run(
            [_benchmark_python(), "-m", "hermes_cli.benchmark_child"],
            input=json.dumps({
                "prompt": prompt, "model": model, "provider": provider,
                "variant": variant, "fixture_id": fixture_id,
            }),
            text=True,
            capture_output=True,
            cwd=ROOT,
            check=False,
        )
        payload = json.loads(completed.stdout)
        candidate_result = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(candidate_result, dict):
            result = candidate_result
        isolation_attested = (
            completed.returncode == 0
            and isinstance(payload, dict)
            and payload.get("protocol_version") == 1
            and payload.get("isolation_attested") is True
        )
        candidate_attested = isinstance(payload, dict) and payload.get("candidate_attested") is True
        representation_applied = isinstance(payload, dict) and payload.get("representation_applied") is True
    except Exception:
        pass
    elapsed_ms = int((time.monotonic() - started) * 1000)
    return normalize_child_receipt(
        result,
        variant=variant,
        cache_condition=cache_condition,
        elapsed_ms=elapsed_ms,
        isolation_attested=isolation_attested,
        candidate_attested=candidate_attested,
        representation_applied=representation_applied,
    )


_FIXTURE_IDS = ("oversized_success", "oversized_failure")


def build_provider_pilot_report(*, model: str, provider: str) -> dict[str, object]:
    """Run the fixed eight-trial, report-only provider pilot.

    Calling this function may contact the selected provider. The CLI keeps it
    behind a separate explicit acknowledgement; this function performs no
    persistence and deliberately never computes a promotion decision.
    """
    prompt_hash = hashlib.sha256(_FIXED_PROMPT.encode("utf-8")).hexdigest()
    quality = evaluate_trajectory(_BASELINE_TRAJECTORY)
    runs: list[dict[str, object]] = []
    for fixture_id in _FIXTURE_IDS:
        for cache_condition in ("requested_cold_unverified", "requested_warm_unverified"):
            for trial in (1, 2):
                variants = ("baseline", "lite") if trial % 2 else ("lite", "baseline")
                for variant in variants:
                    run = run_benchmark_child(
                        prompt=_FIXED_PROMPT,
                        model=model,
                        provider=provider,
                        variant=variant,
                        fixture_id=fixture_id,
                        cache_condition=cache_condition,
                    )
                    run.update(
                        {
                            "trial": trial,
                            "prompt_hash": prompt_hash,
                            "toolset": "isolated_synthetic_tool_history",
                            "quality_oracle": quality,
                        }
                    )
                    runs.append(run)
    comparable = all(
        run["model"] == model
        and run["provider"] == provider
        and run["exit_status"] == "completed"
        and run["isolation_status"] == "attested"
        and quality["passed"] is True
        for run in runs
    )
    return {
        "mode": "provider_pilot_report_only",
        "provider_contacted": True,
        "promotion_eligible": False,
        "comparability_attestation": {
            "prompt_hash_shared": len({run["prompt_hash"] for run in runs}) == 1,
            "model_provider_shared": all(
                run["model"] == model and run["provider"] == provider for run in runs
            ),
            "all_child_receipts_attested": all(
                run["isolation_status"] == "attested" for run in runs
            ),
            "passed": comparable,
        },
        "runs": runs,
    }


def build_dry_run_report() -> dict[str, object]:
    """Return four comparable placeholder runs without claiming measurements."""
    prompt_hash = hashlib.sha256(_FIXED_PROMPT.encode("utf-8")).hexdigest()
    quality = evaluate_trajectory(_BASELINE_TRAJECTORY)
    runs = []
    for cache_condition in ("cold_requested", "warm_requested"):
        for variant in ("baseline", "candidate"):
            runs.append(
                {
                    "variant": variant,
                    "cache_condition": cache_condition,
                    "model": "not_run",
                    "provider": "not_run",
                    "prompt_hash": prompt_hash,
                    "toolset": "not_run",
                    "fresh_input_tokens": 0,
                    "output_tokens": 0,
                    "cache_read_tokens": 0,
                    "cache_write_tokens": 0,
                    "total_tokens": 0,
                    "api_calls": 0,
                    "quality_oracle": quality,
                    "elapsed_ms": 0,
                    "exit_status": "not_run",
                }
            )
    return {
        "mode": "dry_run",
        "provider_contacted": False,
        "promotion_eligible": False,
        "runs": runs,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--provider-pilot", action="store_true")
    parser.add_argument("--model")
    parser.add_argument("--provider")
    parser.add_argument("--acknowledge-provider-cost", action="store_true")
    args = parser.parse_args(argv)
    if args.dry_run == args.provider_pilot:
        parser.error("choose exactly one of --dry-run or --provider-pilot")
    if args.dry_run:
        print(json.dumps(build_dry_run_report(), sort_keys=True))
        return 0
    if not args.acknowledge_provider_cost:
        parser.error("--provider-pilot requires --acknowledge-provider-cost")
    if not args.model or not args.provider:
        parser.error("--provider-pilot requires explicit --model and --provider")
    preflight = check_benchmark_runtime()
    if preflight["ready"] is not True:
        print(
            json.dumps(
                {
                    "mode": "provider_pilot_preflight",
                    "provider_contacted": False,
                    "promotion_eligible": False,
                    "preflight": preflight,
                },
                sort_keys=True,
            )
        )
        return 3
    print(json.dumps(build_provider_pilot_report(model=args.model, provider=args.provider), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
