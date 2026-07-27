"""Contracts for the read-only tool-output-lite baseline receipt."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from hermes_cli.oneshot import _write_usage_file


REPO = Path(__file__).parents[2]
SCRIPT = REPO / "scripts" / "tool_output_lite_baseline.py"
FIXTURE_MANIFEST = REPO / "tests" / "fixtures" / "tool_output_lite" / "manifest.json"


def _load_module():
    spec = importlib.util.spec_from_file_location("tool_output_lite_baseline", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _usage(**overrides):
    receipt = {
        "input_tokens": 120,
        "output_tokens": 30,
        "cache_read_tokens": 80,
        "cache_write_tokens": 20,
        "reasoning_tokens": 7,
        "total_tokens": 250,
        "api_calls": 2,
        "session_id": "must-not-escape",
        "estimated_cost_usd": 9.99,
    }
    receipt.update(overrides)
    return receipt


def test_report_preserves_writer_fields_without_inventing_cache_or_cost(tmp_path):
    module = _load_module()
    first = tmp_path / "first.json"
    second = tmp_path / "second.json"
    first.write_text(json.dumps(_usage()), encoding="utf-8")
    second.write_text(json.dumps(_usage(input_tokens=50, output_tokens=10, cache_read_tokens=0, cache_write_tokens=0, reasoning_tokens=0, total_tokens=60, api_calls=1)), encoding="utf-8")

    report = module.build_baseline_report([first, second], fixture_manifest=FIXTURE_MANIFEST)

    assert report["schema_version"] == "tool-output-lite-baseline-v1"
    assert report["mode"] == "read_only_baseline"
    assert report["provider_contacted"] is False
    assert report["cache_condition"] == "not_inferred"
    assert report["cost_attribution"] == "not_calculated"
    assert report["token_buckets"] == {
        "input_tokens": 170,
        "cache_read_tokens": 80,
        "cache_write_tokens": 20,
        "output_tokens": 40,
        "reasoning_tokens": 7,
        "total_tokens": 310,
        "api_calls": 3,
    }
    assert report["derived"]["prompt_tokens"] == 270
    assert report["derived"]["non_cached_input_tokens"] == 170
    serialized = json.dumps(report)
    assert "must-not-escape" not in serialized
    assert "9.99" not in serialized
    assert "session_id" not in serialized
    assert "estimated_cost_usd" not in serialized


def test_accepts_and_reports_the_oneshot_writer_receipt_without_recomputing_total(tmp_path):
    """The oneshot writer passes through total_tokens independently of buckets."""
    module = _load_module()
    usage = tmp_path / "usage.json"
    _write_usage_file(
        str(usage),
        {
            "input_tokens": 1000,
            "cache_read_tokens": 800,
            "cache_write_tokens": 0,
            "output_tokens": 200,
            "reasoning_tokens": 50,
            "total_tokens": 1250,
            "api_calls": 3,
            "estimated_cost_usd": 0.1234,
            "session_id": "must-not-escape",
        },
    )

    report = module.build_baseline_report([usage], fixture_manifest=FIXTURE_MANIFEST)

    assert report["token_buckets"] == {
        "input_tokens": 1000,
        "cache_read_tokens": 800,
        "cache_write_tokens": 0,
        "output_tokens": 200,
        "reasoning_tokens": 50,
        "total_tokens": 1250,
        "api_calls": 3,
    }
    assert report["cache_condition"] == "not_inferred"
    assert report["cost_attribution"] == "not_calculated"
    assert "must-not-escape" not in json.dumps(report)
    assert "0.1234" not in json.dumps(report)


def test_rejects_malformed_receipts(tmp_path):
    module = _load_module()
    usage = tmp_path / "bad.json"
    usage.write_text(json.dumps(_usage(total_tokens="999")), encoding="utf-8")

    try:
        module.build_baseline_report([usage], fixture_manifest=FIXTURE_MANIFEST)
    except ValueError as exc:
        assert "total_tokens" in str(exc)
    else:
        raise AssertionError("malformed usage receipt must fail closed")


def test_cli_is_read_only_and_emits_redacted_json(tmp_path):
    usage = tmp_path / "usage.json"
    usage.write_text(json.dumps(_usage()), encoding="utf-8")

    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--usage-file", str(usage), "--fixture-manifest", str(FIXTURE_MANIFEST)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    report = json.loads(completed.stdout)
    assert report["provider_contacted"] is False
    assert report["fixture_cohort"] == {
        "version": "tool-output-lite-fixtures-v1",
        "case_count": 7,
        "categories": ["json_api", "read_file", "terminal_build", "terminal_git", "terminal_test"],
        "side_effect_free": True,
    }
    assert "must-not-escape" not in completed.stdout
    assert "9.99" not in completed.stdout


def test_fixture_manifest_is_versioned_redacted_and_side_effect_free():
    manifest = json.loads(FIXTURE_MANIFEST.read_text(encoding="utf-8"))

    assert manifest["version"] == "tool-output-lite-fixtures-v1"
    assert manifest["side_effect_free"] is True
    assert len(manifest["cases"]) == 7
    assert all(case["redacted"] is True for case in manifest["cases"])
    assert all(case["expected_mode"] in {"eligible", "bypass"} for case in manifest["cases"])
    assert all(case["tokenizer_model_id"] == "provider-reported-only" for case in manifest["cases"])
    raw = FIXTURE_MANIFEST.read_text(encoding="utf-8").lower()
    for forbidden in ("session_id", "api_key", "authorization:", "sk-", "bearer "):
        assert forbidden not in raw
