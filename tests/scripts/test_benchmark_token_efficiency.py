"""Contract tests for the report-only token-efficiency benchmark runner."""

import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "scripts" / "benchmark_token_efficiency.py"
sys.path.insert(0, str(ROOT))
from scripts.benchmark_token_efficiency import (
    build_provider_pilot_report,
    check_benchmark_runtime,
    normalize_child_receipt,
    run_benchmark_child,
)


def test_dry_run_emits_redacted_report_with_required_fields():
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--dry-run"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(completed.stdout)

    assert report["mode"] == "dry_run"
    assert report["provider_contacted"] is False
    assert report["promotion_eligible"] is False
    assert len(report["runs"]) == 4
    for run in report["runs"]:
        assert set(run) >= {
            "model",
            "provider",
            "prompt_hash",
            "toolset",
            "fresh_input_tokens",
            "output_tokens",
            "cache_read_tokens",
            "cache_write_tokens",
            "total_tokens",
            "api_calls",
            "quality_oracle",
            "elapsed_ms",
            "exit_status",
        }
        assert run["quality_oracle"]["passed"] is True


def test_normalize_child_receipt_allowlists_usage_and_redacts_private_fields():
    receipt = normalize_child_receipt(
        {
            "model": "test-model",
            "provider": "test-provider",
            "input_tokens": 11,
            "output_tokens": 7,
            "cache_read_tokens": 3,
            "cache_write_tokens": 2,
            "total_tokens": 23,
            "api_calls": 1,
            "completed": True,
            "failed": False,
            "session_id": "private-session",
            "final_response": "private output",
            "prompt": "private prompt",
            "path": "C:/private/path",
        },
        variant="baseline",
        cache_condition="requested_cold_unverified",
        elapsed_ms=42,
        isolation_attested=True,
        candidate_attested=True,
        representation_applied=True,
    )

    assert receipt == {
        "variant": "baseline",
        "cache_condition": "requested_cold_unverified",
        "model": "test-model",
        "provider": "test-provider",
        "fresh_input_tokens": 11,
        "output_tokens": 7,
        "cache_read_tokens": 3,
        "cache_write_tokens": 2,
        "total_tokens": 23,
        "api_calls": 1,
        "elapsed_ms": 42,
        "exit_status": "completed",
        "isolation_status": "attested",
    }


def test_normalize_child_receipt_fails_closed_without_isolation_attestation():
    receipt = normalize_child_receipt(
        {"completed": True, "failed": False},
        variant="candidate",
        cache_condition="requested_warm_unverified",
        elapsed_ms=0,
        isolation_attested=False,
    )

    assert receipt["exit_status"] == "invalid_not_comparable"
    assert receipt["isolation_status"] == "missing"


def test_run_benchmark_child_uses_private_module_and_returns_allowlisted_aggregate(monkeypatch):
    captured = {}

    class Completed:
        returncode = 0
        stdout = json.dumps(
            {
                "protocol_version": 1,
                "isolation_attested": True,
                "candidate_attested": True,
                "representation_applied": True,
                "result": {
                    "model": "test-model",
                    "provider": "test-provider",
                    "input_tokens": 5,
                    "output_tokens": 2,
                    "cache_read_tokens": 0,
                    "cache_write_tokens": 0,
                    "total_tokens": 7,
                    "api_calls": 1,
                    "completed": True,
                    "failed": False,
                    "final_response": "must-not-be-accepted",
                },
            }
        )
        stderr = "private process log"

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["input"] = kwargs["input"]
        return Completed()

    monkeypatch.setattr("scripts.benchmark_token_efficiency.subprocess.run", fake_run)
    receipt = run_benchmark_child(
        prompt="fixed private prompt",
        model="test-model",
        provider="test-provider",
        variant="baseline",
        cache_condition="requested_cold_unverified",
        fixture_id="oversized_success",
    )

    assert captured["command"][1:] == ["-m", "hermes_cli.benchmark_child"]
    assert Path(captured["command"][0]).name.lower() == "python.exe"
    descriptor = json.loads(captured["input"])
    assert descriptor["prompt"] == "fixed private prompt"
    assert descriptor["variant"] == "baseline"
    assert descriptor["fixture_id"] == "oversized_success"
    assert receipt["total_tokens"] == 7
    assert receipt["exit_status"] == "completed"
    assert "private" not in json.dumps(receipt)


def test_runtime_preflight_blocks_pilot_before_provider_when_dependency_missing(monkeypatch):
    class Completed:
        returncode = 1

    monkeypatch.setattr(
        "scripts.benchmark_token_efficiency.subprocess.run", lambda *_args, **_kwargs: Completed()
    )

    assert check_benchmark_runtime() == {
        "ready": False,
        "missing_dependency": "concurrent_log_handler",
    }


def test_provider_pilot_requires_explicit_cost_acknowledgement():
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--provider-pilot", "--model", "test", "--provider", "test"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 2
    assert "--acknowledge-provider-cost" in completed.stderr


def test_provider_pilot_builds_eight_report_only_runs_and_never_promotes(monkeypatch):
    calls = []

    def fake_child(**kwargs):
        calls.append(kwargs)
        return {
            "variant": kwargs["variant"],
            "cache_condition": kwargs["cache_condition"],
            "model": kwargs["model"],
            "provider": kwargs["provider"],
            "fresh_input_tokens": 1,
            "output_tokens": 1,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "total_tokens": 2,
            "api_calls": 1,
            "elapsed_ms": 1,
            "exit_status": "completed",
            "isolation_status": "attested",
        }

    monkeypatch.setattr("scripts.benchmark_token_efficiency.run_benchmark_child", fake_child)
    report = build_provider_pilot_report(model="test-model", provider="test-provider")

    assert report["mode"] == "provider_pilot_report_only"
    assert report["provider_contacted"] is True
    assert report["promotion_eligible"] is False
    assert report["comparability_attestation"]["passed"] is True
    assert len(report["runs"]) == 16
    assert len(calls) == 16
    assert {run["variant"] for run in report["runs"]} == {"baseline", "lite"}
    assert {run["cache_condition"] for run in report["runs"]} == {
        "requested_cold_unverified",
        "requested_warm_unverified",
    }
    assert {run["trial"] for run in report["runs"]} == {1, 2}
    assert "fixed read-only prompt" not in json.dumps(report)
