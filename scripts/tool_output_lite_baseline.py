#!/usr/bin/env python
"""Create a read-only, redacted accounting receipt for the tool-output-lite pilot.

The input is one or more JSON receipts created by ``hermes -z --usage-file``.
This utility never opens ``state.db``, runs Hermes, contacts a provider, writes
artifacts, infers cache state, or estimates cost. It only validates and sums
writer-reported token fields, then emits a JSON report to stdout.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence


SCHEMA_VERSION = "tool-output-lite-baseline-v1"
REQUIRED_BUCKETS = (
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "reasoning_tokens",
    "total_tokens",
    "api_calls",
)


def _non_negative_int(receipt: dict[str, Any], field: str, path: Path) -> int:
    value = receipt.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise ValueError(f"{path}: {field} must be a non-negative integer")
    return value


def _read_usage_receipt(path: Path) -> dict[str, int]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{path}: invalid usage receipt") from exc
    if not isinstance(payload, dict):
        raise ValueError(f"{path}: usage receipt must be a JSON object")

    # ``hermes -z --usage-file`` is a pass-through writer: it serializes these
    # result fields independently. In particular, it does not define a total as
    # an arithmetic sum of the bucket fields, so preserve its reported total.
    return {field: _non_negative_int(payload, field, path) for field in REQUIRED_BUCKETS}


def _fixture_cohort(manifest_path: Path) -> dict[str, object]:
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"{manifest_path}: invalid fixture manifest") from exc
    if not isinstance(manifest, dict):
        raise ValueError(f"{manifest_path}: fixture manifest must be a JSON object")

    version = manifest.get("version")
    side_effect_free = manifest.get("side_effect_free")
    cases = manifest.get("cases")
    if not isinstance(version, str) or not version:
        raise ValueError(f"{manifest_path}: version must be a non-empty string")
    if side_effect_free is not True:
        raise ValueError(f"{manifest_path}: side_effect_free must be true")
    if not isinstance(cases, list) or not cases:
        raise ValueError(f"{manifest_path}: cases must be a non-empty list")

    categories: set[str] = set()
    for index, case in enumerate(cases):
        if not isinstance(case, dict):
            raise ValueError(f"{manifest_path}: cases[{index}] must be an object")
        category = case.get("category")
        if not isinstance(category, str) or not category:
            raise ValueError(f"{manifest_path}: cases[{index}].category must be a non-empty string")
        if case.get("redacted") is not True:
            raise ValueError(f"{manifest_path}: cases[{index}].redacted must be true")
        categories.add(category)

    return {
        "version": version,
        "case_count": len(cases),
        "categories": sorted(categories),
        "side_effect_free": True,
    }


def build_baseline_report(
    usage_paths: Sequence[Path], *, fixture_manifest: Path
) -> dict[str, object]:
    """Validate receipts and return aggregate buckets without retaining payloads."""
    if not usage_paths:
        raise ValueError("at least one --usage-file is required")

    totals = {field: 0 for field in REQUIRED_BUCKETS}
    for path in usage_paths:
        receipt = _read_usage_receipt(Path(path))
        for field, value in receipt.items():
            totals[field] += value

    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "read_only_baseline",
        "provider_contacted": False,
        "cache_condition": "not_inferred",
        "cost_attribution": "not_calculated",
        "token_buckets": totals,
        "derived": {
            "prompt_tokens": (
                totals["input_tokens"]
                + totals["cache_read_tokens"]
                + totals["cache_write_tokens"]
            ),
            "non_cached_input_tokens": totals["input_tokens"],
        },
        "fixture_cohort": _fixture_cohort(fixture_manifest),
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usage-file", type=Path, action="append", required=True)
    parser.add_argument("--fixture-manifest", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = build_baseline_report(args.usage_file, fixture_manifest=args.fixture_manifest)
    except ValueError as exc:
        print(f"tool_output_lite_baseline: {exc}", file=sys.stderr)
        return 2
    sys.stdout.write(json.dumps(report, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
