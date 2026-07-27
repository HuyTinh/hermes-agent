#!/usr/bin/env python
"""Produce a redacted P4 fixture-only benchmark report for tool-output-lite.

This report-only utility reads the frozen synthetic fixture cohort and evaluates
P2's pure ``off`` and ``lite`` transformations in memory.  It never invokes a
provider or Hermes runtime.  Its only optional write is the caller-selected
markdown report path supplied through ``--output``.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

# Permit direct ``python scripts/...`` execution without invoking Hermes.
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from agent.tool_result_reduction import reduce_tool_result, validate_candidate


SCHEMA_VERSION = "tool-output-lite-p4-v1"
_FAILURE_REASON = "integrity_or_safety_mismatch"


class IntegrityError(ValueError):
    """Raised when frozen-cohort integrity or the safety contract cannot hold."""


@dataclass(frozen=True)
class FixtureCase:
    """Private in-memory fixture representation; never serialize this object."""

    case_id: str
    category: str
    risk_tier: str
    expected_mode: str
    content: str
    tool_name: str
    required_signals: tuple[str, ...]
    expected_protected_substrings: tuple[str, ...]


def _fail() -> IntegrityError:
    return IntegrityError(_FAILURE_REASON)


def _read_json(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise _fail() from exc
    if not isinstance(payload, dict):
        raise _fail()
    return payload


def _required_text(value: object) -> str:
    if not isinstance(value, str) or not value:
        raise _fail()
    return value


def _string_sequence(value: object) -> tuple[str, ...]:
    if not isinstance(value, list) or not value or any(not isinstance(item, str) or not item for item in value):
        raise _fail()
    return tuple(value)


def load_fixture_cases(manifest_path: Path) -> tuple[FixtureCase, ...]:
    """Load and validate the versioned synthetic/redacted fixture cohort."""
    manifest = _read_json(Path(manifest_path))
    version = _required_text(manifest.get("version"))
    if version != "tool-output-lite-fixtures-v1" or manifest.get("side_effect_free") is not True:
        raise _fail()
    raw_cases = manifest.get("cases")
    if not isinstance(raw_cases, list) or not raw_cases:
        raise _fail()

    result: list[FixtureCase] = []
    seen_ids: set[str] = set()
    for raw_case in raw_cases:
        if not isinstance(raw_case, dict) or raw_case.get("redacted") is not True:
            raise _fail()
        case_id = _required_text(raw_case.get("id"))
        category = _required_text(raw_case.get("category"))
        risk_tier = _required_text(raw_case.get("risk_tier"))
        expected_mode = _required_text(raw_case.get("expected_mode"))
        fixture_file = _required_text(raw_case.get("file"))
        if case_id in seen_ids or expected_mode not in {"eligible", "bypass"}:
            raise _fail()
        seen_ids.add(case_id)
        payload = _read_json(Path(manifest_path).parent / fixture_file)
        if payload.get("synthetic") is not True or payload.get("side_effect_free") is not True:
            raise _fail()
        result.append(
            FixtureCase(
                case_id=case_id,
                category=category,
                risk_tier=risk_tier,
                expected_mode=expected_mode,
                content=_required_text(payload.get("content")),
                tool_name=_required_text(payload.get("tool_name")),
                required_signals=_string_sequence(raw_case.get("expected_required_signals")),
                expected_protected_substrings=_string_sequence(raw_case.get("expected_protected_substrings")),
            )
        )
    return tuple(result)


def evaluate_cases(cases: Sequence[FixtureCase]) -> dict[str, object]:
    """Purely evaluate validated in-memory fixtures and retain aggregates only."""
    if not cases:
        raise _fail()

    risks: Counter[str] = Counter()
    outcome_counts: Counter[str] = Counter()
    canonical_characters = 0
    reduced_characters = 0

    for case in cases:
        off = reduce_tool_result(case.content, mode="off", tool_name=case.tool_name)
        lite = reduce_tool_result(case.content, mode="lite", tool_name=case.tool_name)
        if off.content != case.content or not off.bypassed or off.reason != "disabled":
            raise _fail()
        if any(signal not in case.content or signal not in lite.content for signal in case.required_signals):
            raise _fail()
        if any(value not in case.content or value not in lite.content for value in case.expected_protected_substrings):
            raise _fail()
        if lite.bypassed:
            # A scanner bypass is safe only when the canonical text is retained exactly.
            safety_valid = lite.content == case.content
            outcome_counts["bypassed"] += 1
        else:
            # P1's contract validates each reducible result against the canonical scan.
            safety_valid = validate_candidate(case.content, lite.content, lite.scan)
            outcome_counts["reduced" if lite.content != case.content else "unchanged"] += 1
        if case.expected_mode == "bypass":
            # Frozen bypass cases must remain canonical byte-for-byte bypasses.
            expected_mode_valid = lite.bypassed and lite.content == case.content
        else:
            # Frozen eligible cases must remain non-bypassed and P1-valid.
            expected_mode_valid = not lite.bypassed and safety_valid
        if not safety_valid or not expected_mode_valid:
            raise _fail()

        risks[case.risk_tier] += 1
        outcome_counts["safety_validated"] += 1
        canonical_characters += len(case.content)
        reduced_characters += len(lite.content)

    return {
        "fixture_cohort": {
            "version": "tool-output-lite-fixtures-v1",
            "synthetic_only": True,
            "side_effect_free": True,
            "case_count": len(cases),
            "risk_counts": dict(sorted(risks.items())),
        },
        "accounting": {
            "canonical_characters": canonical_characters,
            "reduced_characters": reduced_characters,
        },
        "outcome_counts": {
            "total": len(cases),
            "reduced": outcome_counts["reduced"],
            "unchanged": outcome_counts["unchanged"],
            "bypassed": outcome_counts["bypassed"],
            "safety_validated": outcome_counts["safety_validated"],
            "integrity_failure": 0,
        },
        # A logical clock is deterministic unlike wall-clock duration and has no case timing.
        "deterministic_elapsed": {
            "unit": "logical_case_steps",
            "off": len(cases),
            "lite": len(cases),
        },
    }


def build_benchmark_report(manifest_path: Path) -> dict[str, object]:
    """Return a public-safe aggregate report without retaining fixture details."""
    aggregates = evaluate_cases(load_fixture_cases(Path(manifest_path)))
    return {
        "schema_version": SCHEMA_VERSION,
        "mode": "report_only_fixture_benchmark",
        "provider_contacted": False,
        "runtime_integration": False,
        "default_mode": "off",
        "pilot_mode": "shadow_only",
        **aggregates,
        "decision": "NO_PROMOTION_NO_SEND_MODE_ENABLE",
    }


def render_markdown_report(report: dict[str, object]) -> str:
    """Render only allowlisted aggregate values; never render fixture text or paths."""
    cohort = report["fixture_cohort"]
    accounting = report["accounting"]
    outcomes = report["outcome_counts"]
    elapsed = report["deterministic_elapsed"]
    assert isinstance(cohort, dict) and isinstance(accounting, dict)
    assert isinstance(outcomes, dict) and isinstance(elapsed, dict)
    return f"""# Tool-output-lite P4 report-only fixture benchmark

## Scope and boundary

- **Synthetic cohort only**: {cohort['case_count']} versioned, redacted, side-effect-free cases.
- **No provider** was contacted; no Hermes runtime path was invoked.
- The default remains off. The experiment is shadow-only and does not enable a send mode.
- This is character accounting only. It makes no modeled-accounting, cost, cache, semantic-quality, user-preference, or production-benefit claim.

## Cohort

- Version: `{cohort['version']}`
- Risk counts: {", ".join(f"{key}={value}" for key, value in cohort['risk_counts'].items())}

## Aggregate result

| Measurement | Value |
| --- | ---: |
| Canonical characters | {accounting['canonical_characters']} |
| Reduced characters | {accounting['reduced_characters']} |
| Reduced outcomes | {outcomes['reduced']} |
| Unchanged outcomes | {outcomes['unchanged']} |
| Bypassed outcomes | {outcomes['bypassed']} |
| Safety validations | {outcomes['safety_validated']} |
| Integrity failures | {outcomes['integrity_failure']} |
| Deterministic elapsed off steps | {elapsed['off']} |
| Deterministic elapsed lite steps | {elapsed['lite']} |

The elapsed values are deterministic logical-case steps, not wall-clock measurements and not individual-case timing.

## Decision

**NO promotion and NO send-mode enable.** Keep the default off and shadow-only pending real provider-reported accounting plus semantic and human evidence.
"""


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        report = build_benchmark_report(args.fixture_manifest)
        rendered = render_markdown_report(report)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8", newline="\n")
    except (IntegrityError, OSError):
        # The public failure result intentionally contains no fixture/path detail.
        sys.stdout.write(json.dumps({"status": "failed", "reason": _FAILURE_REASON}, sort_keys=True) + "\n")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
