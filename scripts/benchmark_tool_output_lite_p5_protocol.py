#!/usr/bin/env python
"""Pre-register the P5.1 shadow evidence protocol for tool-output-lite.

This is a report-only, fail-closed utility. It never contacts a provider, never
invokes a Hermes runtime surface, and never persists raw fixture content. Its
job is to validate a redacted synthetic cohort manifest plus an approved
observation window, then write a markdown protocol summary to an explicit output
path.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

SCHEMA_VERSION = "tool-output-lite-p5-protocol-v1"
ALLOWED_BUCKETS = (
    "input_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "output_tokens",
    "reasoning_tokens",
    "total_tokens",
    "api_calls",
)
ALLOWED_AGGREGATES = (
    "eligible",
    "bypassed",
    "fallback",
    "canonical_vs_candidate_delta",
    "reducer_elapsed_ms_median",
    "reducer_elapsed_ms_p95",
    "categorical_safety_outcome",
)
EXCLUDED_MATERIAL = (
    "credentials",
    "session_ids",
    "tool_ids",
    "paths",
    "payload_raw",
    "protected_span_ambiguity",
    "persisted_output",
)


def _fail(message: str) -> ValueError:
    return ValueError(message)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _fail(f"{path}: invalid fixture manifest") from exc
    if not isinstance(payload, dict):
        raise _fail(f"{path}: fixture manifest must be a JSON object")
    return payload


def _required_text(value: object, field: str, path: Path) -> str:
    if not isinstance(value, str) or not value:
        raise _fail(f"{path}: {field} must be a non-empty string")
    return value


def _load_fixture_cohort(manifest_path: Path) -> dict[str, object]:
    manifest = _read_json(Path(manifest_path))
    version = _required_text(manifest.get("version"), "version", manifest_path)
    if version != "tool-output-lite-fixtures-v1" or manifest.get("side_effect_free") is not True:
        raise _fail(f"{manifest_path}: fixture manifest must be versioned and side_effect_free")
    raw_cases = manifest.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise _fail(f"{manifest_path}: cases must be a non-empty list")

    categories: set[str] = set()
    seen_ids: set[str] = set()
    for index, raw_case in enumerate(raw_cases):
        if not isinstance(raw_case, dict):
            raise _fail(f"{manifest_path}: cases[{index}] must be an object")
        if raw_case.get("redacted") is not True:
            raise _fail(f"{manifest_path}: cases[{index}].redacted must be true")
        case_id = _required_text(raw_case.get("id"), f"cases[{index}].id", manifest_path)
        if case_id in seen_ids:
            raise _fail(f"{manifest_path}: cases[{index}].id must be unique")
        seen_ids.add(case_id)
        category = _required_text(raw_case.get("category"), f"cases[{index}].category", manifest_path)
        expected_mode = _required_text(raw_case.get("expected_mode"), f"cases[{index}].expected_mode", manifest_path)
        if expected_mode not in {"eligible", "bypass"}:
            raise _fail(f"{manifest_path}: cases[{index}].expected_mode must be eligible or bypass")
        _required_text(raw_case.get("file"), f"cases[{index}].file", manifest_path)
        _required_text(raw_case.get("tokenizer_model_id"), f"cases[{index}].tokenizer_model_id", manifest_path)
        categories.add(category)

    return {
        "version": version,
        "case_count": len(raw_cases),
        "categories": sorted(categories),
        "side_effect_free": True,
    }


def build_protocol_report(
    manifest_path: Path,
    *,
    planned_observations: int,
    minimum_observations: int,
    maximum_observations: int,
) -> dict[str, object]:
    """Build a protocol pre-registration without retaining raw fixture content."""
    if any(isinstance(value, bool) for value in (planned_observations, minimum_observations, maximum_observations)):
        raise _fail("planned_observations, minimum_observations, and maximum_observations must be integers")
    if minimum_observations < 20 or maximum_observations > 50 or minimum_observations > maximum_observations:
        raise _fail("approved observation window must stay within 20-50 and be ordered")
    if not minimum_observations <= planned_observations <= maximum_observations:
        raise _fail("planned_observations must stay within the approved window")

    cohort = _load_fixture_cohort(manifest_path)
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "shadow_evidence_protocol",
        "provider_contacted": False,
        "runtime_integration": False,
        "default_mode": "off",
        "shadow_only": True,
        "planned_cohort": {
            "version": cohort["version"],
            "case_count": cohort["case_count"],
            "categories": cohort["categories"],
            "side_effect_free": cohort["side_effect_free"],
            "minimum_observations": minimum_observations,
            "target_observations": planned_observations,
            "maximum_observations": maximum_observations,
            "tokenizer_model_id": "provider-reported-only",
        },
        "collection_policy": {
            "cache_state": "requested/unverified",
            "allowed_buckets": list(ALLOWED_BUCKETS),
            "allowed_aggregates": list(ALLOWED_AGGREGATES),
            "excluded_material": list(EXCLUDED_MATERIAL),
        },
        "decision": "NO_PROMOTION_NO_PILOT",
    }


def render_markdown_protocol(report: dict[str, object]) -> str:
    cohort = report["planned_cohort"]
    collection = report["collection_policy"]
    assert isinstance(cohort, dict) and isinstance(collection, dict)
    categories = ", ".join(cohort["categories"])
    return f"""# Tool-output-lite P5.1 shadow evidence protocol

## Scope and boundary

- **Synthetic cohort only**: {cohort['case_count']} redacted, side-effect-free fixture cases used as the protocol taxonomy seed.
- **No provider** is contacted in this phase.
- **No runtime integration** is enabled in this phase.
- The default remains off; this is a pre-registration document, not a send-mode pilot.

## Planned cohort

- Version: `{cohort['version']}`
- Categories: {categories}
- Approved observation window: {cohort['minimum_observations']}–{cohort['maximum_observations']}
- Target observations: {cohort['target_observations']}
- Tokenizer model ID: `{cohort['tokenizer_model_id']}`
- Side effect free: {str(cohort['side_effect_free']).lower()}

## Allowlisted aggregates and collection

- Cache state: `{collection['cache_state']}`
- Allowed buckets: {", ".join(collection['allowed_buckets'])}
- Allowlisted aggregates: {", ".join(collection['allowed_aggregates'])}
- Excluded material: {", ".join(collection['excluded_material'])}

## Failure policy

- Fail closed if the manifest is malformed, the approved window is outside 20–50, or the target count falls outside the approved window.
- Fail closed if redaction cannot be proven for the cohort manifest.
- Fail closed if a receipt or aggregate field would require raw session IDs, tool IDs, paths, credentials, or raw payload retention.
- Cache evidence remains `requested/unverified` unless a later provider receipt explicitly proves otherwise.

## Decision

**NO promotion and NO send-mode enable.** This protocol only pre-registers a future shadow evidence run.
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-manifest", type=Path, required=True)
    parser.add_argument("--planned-observations", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--minimum-observations", type=int, default=20)
    parser.add_argument("--maximum-observations", type=int, default=50)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = build_protocol_report(
            args.fixture_manifest,
            planned_observations=args.planned_observations,
            minimum_observations=args.minimum_observations,
            maximum_observations=args.maximum_observations,
        )
        rendered = render_markdown_protocol(report)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    except ValueError as exc:
        print(f"benchmark_tool_output_lite_p5_protocol: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
