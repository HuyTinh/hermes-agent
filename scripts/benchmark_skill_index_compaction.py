"""Aggregate-only dry-run harness for skill-index compaction benchmarks."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


from hermes_cli.benchmark_skill_index_fixtures import CREATIVE_SKILL_TAGS


_TASK_IDS = tuple(CREATIVE_SKILL_TAGS)
_CACHE_CONDITIONS = ("requested_cold_unverified", "requested_warm_unverified")
_VARIANTS = ("baseline", "creative_compact")
_USAGE_FIELDS = (
    "input_tokens", "output_tokens", "cache_read_tokens", "cache_write_tokens",
    "total_tokens", "api_calls",
)


def _format_allowed_skill_answers() -> str:
    return "; ".join(
        f"{name} [{', '.join(tags)}]"
        for name, tags in CREATIVE_SKILL_TAGS.items()
    )


def _task_hash() -> str:
    return hashlib.sha256(",".join(_TASK_IDS).encode("utf-8")).hexdigest()


def _number(result: dict[str, object], field: str) -> int | None:
    value = result.get(field)
    return value if isinstance(value, int) and value >= 0 else None


def normalize_skill_index_receipt(
    result: dict[str, object], *, variant: str, cache_condition: str,
    elapsed_ms: int, isolation_attested: bool, representation_applied: bool,
    catalogue_identity: str | None,
) -> dict[str, object]:
    """Project a child receipt to the public aggregate allowlist."""
    comparable = (
        isolation_attested
        and representation_applied
        and isinstance(catalogue_identity, str)
        and bool(catalogue_identity)
    )
    completed = result.get("completed") is True and result.get("failed") is not True
    return {
        "variant": variant,
        "cache_condition": cache_condition,
        "model": result.get("model") if isinstance(result.get("model"), str) else None,
        "provider": result.get("provider") if isinstance(result.get("provider"), str) else None,
        "fresh_input_tokens": _number(result, "input_tokens"),
        "output_tokens": _number(result, "output_tokens"),
        "cache_read_tokens": _number(result, "cache_read_tokens"),
        "cache_write_tokens": _number(result, "cache_write_tokens"),
        "total_tokens": _number(result, "total_tokens"),
        "api_calls": _number(result, "api_calls"),
        "elapsed_ms": max(0, elapsed_ms),
        "catalogue_identity": catalogue_identity if isinstance(catalogue_identity, str) else None,
        "isolation_status": "attested" if isolation_attested else "missing",
        "exit_status": "completed" if comparable and completed else "invalid_not_comparable",
    }


def run_skill_index_child(
    *, synthetic_task_id: str, model: str | None, provider: str | None,
    variant: str, cache_condition: str,
) -> dict[str, object]:
    """Run one private child; no receipt data beyond the allowlist is retained."""
    started = time.monotonic()
    result: dict[str, object] = {"completed": False, "failed": True}
    isolation_attested = False
    representation_applied = False
    quality_passed = False
    catalogue_identity: str | None = None
    trigger_tags = CREATIVE_SKILL_TAGS.get(synthetic_task_id, ("synthetic",))
    allowed_answers = _format_allowed_skill_answers()
    prompt = (
        "Choose the exact full skill name for trigger tags: "
        + ", ".join(trigger_tags)
        + ". You must answer with exactly one value from this allowed list and copy it verbatim: "
        + allowed_answers
        + ". Do not answer with a tag, category, or alias."
    )
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "hermes_cli.benchmark_child"],
            input=json.dumps({
                "benchmark_kind": "skill_index",
                "prompt": prompt,
                "expected_skill": synthetic_task_id,
                "model": model,
                "provider": provider,
                "variant": variant,
            }),
            text=True,
            capture_output=True,
            cwd=ROOT,
            check=False,
        )
        payload = json.loads(completed.stdout)
        child_result = payload.get("result") if isinstance(payload, dict) else None
        if isinstance(child_result, dict):
            result = child_result
        if isinstance(payload, dict):
            identity = payload.get("catalogue_identity")
            catalogue_identity = identity if isinstance(identity, str) else None
            isolation_attested = (
                completed.returncode == 0
                and payload.get("protocol_version") == 1
                and payload.get("isolation_attested") is True
            )
            representation_applied = payload.get("representation_applied") is True
            quality_passed = payload.get("quality_passed") is True
    except Exception:
        pass
    normalized = normalize_skill_index_receipt(
        result,
        variant=variant,
        cache_condition=cache_condition,
        elapsed_ms=int((time.monotonic() - started) * 1000),
        isolation_attested=isolation_attested,
        representation_applied=representation_applied,
        catalogue_identity=catalogue_identity,
    )
    normalized["quality_passed"] = quality_passed
    return normalized


def build_provider_pilot_report(*, model: str, provider: str) -> dict[str, object]:
    """Run the fixed 19-case paired pilot; callers must provide cost approval."""
    runs: list[dict[str, object]] = []
    for case_ordinal, task_id in enumerate(_TASK_IDS, 1):
        for cache_condition in _CACHE_CONDITIONS:
            variants = _VARIANTS if case_ordinal % 2 else tuple(reversed(_VARIANTS))
            for variant in variants:
                run = run_skill_index_child(
                    synthetic_task_id=task_id,
                    model=model,
                    provider=provider,
                    variant=variant,
                    cache_condition=cache_condition,
                )
                run["case_ordinal"] = case_ordinal
                # The source case ID stays inside the child descriptor; only an
                # ordinal crosses the aggregate reporting boundary.
                run["quality_passed"] = run.get("quality_passed") is True
                runs.append(run)
    comparable = all(
        run["model"] == model
        and run["provider"] == provider
        and run["exit_status"] == "completed"
        and run["isolation_status"] == "attested"
        and run["quality_passed"] is True
        for run in runs
    )
    return {
        "mode": "provider_pilot_report_only",
        "provider_contacted": True,
        "promotion_eligible": False,
        "synthetic_cohort_hash": _task_hash(),
        "comparability_attestation": {
            "catalogue_shared": len({run["catalogue_identity"] for run in runs}) == 1,
            "model_provider_shared": all(
                run["model"] == model and run["provider"] == provider for run in runs
            ),
            "all_child_receipts_attested": all(
                run["isolation_status"] == "attested" for run in runs
            ),
            "quality_oracle_passed": all(run["quality_passed"] is True for run in runs),
            "passed": comparable,
        },
        "runs": runs,
    }


def build_dry_run_report() -> dict[str, object]:
    """Return comparable placeholders without a child process or provider call."""
    catalogue_identity = "synthetic-creative-v1"
    runs = [
        {
            "variant": variant,
            "cache_condition": cache_condition,
            "model": "not_run",
            "provider": "not_run",
            "fresh_input_tokens": 0,
            "output_tokens": 0,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "total_tokens": 0,
            "api_calls": 0,
            "elapsed_ms": 0,
            "catalogue_identity": catalogue_identity,
            "isolation_status": "attested",
            "exit_status": "not_run",
        }
        for cache_condition in _CACHE_CONDITIONS
        for variant in _VARIANTS
    ]
    return {
        "mode": "dry_run",
        "provider_contacted": False,
        "promotion_eligible": False,
        "synthetic_cohort_hash": _task_hash(),
        "comparability_attestation": {
            "catalogue_shared": len({run["catalogue_identity"] for run in runs}) == 1,
            "requested_conditions_unverified": True,
            "quality_oracle": "deterministic_skill_discovery_pending_provider_run",
            "passed": True,
        },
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
    print(json.dumps(build_provider_pilot_report(model=args.model, provider=args.provider), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
