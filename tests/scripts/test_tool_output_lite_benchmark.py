"""Strict contracts for the P4 report-only tool-output-lite fixture benchmark."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import pytest


REPO = Path(__file__).parents[2]
SCRIPT = REPO / "scripts" / "benchmark_tool_output_lite.py"
MANIFEST = REPO / "tests" / "fixtures" / "tool_output_lite" / "manifest.json"


def _load_module():
    spec = importlib.util.spec_from_file_location("benchmark_tool_output_lite", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_sensitive_values() -> set[str]:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    values: set[str] = set()
    for case in manifest["cases"]:
        values.add(case["id"])
        values.add(case["file"])
        values.update(case["expected_protected_substrings"])
        values.update(case["expected_required_signals"])
        payload = json.loads((MANIFEST.parent / case["file"]).read_text(encoding="utf-8"))
        values.add(payload["content"])
        values.add(payload["tool_name"])
    return values


def test_benchmark_is_deterministic_and_only_reports_allowlisted_aggregates():
    module = _load_module()

    first = module.build_benchmark_report(MANIFEST)
    second = module.build_benchmark_report(MANIFEST)

    assert first == second
    assert first["schema_version"] == "tool-output-lite-p4-v1"
    assert first["mode"] == "report_only_fixture_benchmark"
    assert first["provider_contacted"] is False
    assert first["runtime_integration"] is False
    assert first["default_mode"] == "off"
    assert first["pilot_mode"] == "shadow_only"
    assert first["fixture_cohort"]["case_count"] == 7
    assert first["fixture_cohort"]["risk_counts"] == {"high": 6, "low": 1}
    assert first["accounting"]["canonical_characters"] >= first["accounting"]["reduced_characters"]
    assert first["deterministic_elapsed"]["unit"] == "logical_case_steps"
    assert first["deterministic_elapsed"]["off"] == 7
    assert first["deterministic_elapsed"]["lite"] == 7
    assert first["decision"] == "NO_PROMOTION_NO_SEND_MODE_ENABLE"


def test_every_lite_candidate_passes_p1_gate_and_mismatch_fails_closed(monkeypatch):
    module = _load_module()
    cases = module.load_fixture_cases(MANIFEST)

    report = module.evaluate_cases(cases)
    assert report["outcome_counts"]["integrity_failure"] == 0
    assert report["outcome_counts"]["safety_validated"] == len(cases)

    bad_cases = [replace(cases[0], required_signals=("not-present",)), *cases[1:]]
    with pytest.raises(module.IntegrityError, match="integrity_or_safety_mismatch"):
        module.evaluate_cases(bad_cases)

    reducible_case = replace(
        cases[0],
        content="repeat\nrepeat\n",
        tool_name="terminal",
        required_signals=("repeat",),
        expected_protected_substrings=(),
    )
    monkeypatch.setattr(module, "validate_candidate", lambda *_args: False)
    with pytest.raises(module.IntegrityError, match="integrity_or_safety_mismatch"):
        module.evaluate_cases([reducible_case])


def test_frozen_expected_mode_rejects_flipped_bypass_and_eligible_outcomes():
    module = _load_module()
    cases = module.load_fixture_cases(MANIFEST)

    expected_bypass = replace(
        cases[0],
        expected_mode="bypass",
        content="repeat\nrepeat\n",
        tool_name="terminal",
        required_signals=("repeat",),
        expected_protected_substrings=(),
    )
    with pytest.raises(module.IntegrityError, match="integrity_or_safety_mismatch"):
        module.evaluate_cases([expected_bypass])

    expected_eligible = replace(cases[0], expected_mode="eligible", tool_name="read_file")
    with pytest.raises(module.IntegrityError, match="integrity_or_safety_mismatch"):
        module.evaluate_cases([expected_eligible])


def test_report_and_markdown_are_redacted_and_exclude_unwarranted_claims(tmp_path):
    module = _load_module()
    report = module.build_benchmark_report(MANIFEST)
    rendered = module.render_markdown_report(report)
    serialized = json.dumps(report, sort_keys=True) + rendered

    for sensitive in _fixture_sensitive_values():
        assert sensitive not in serialized
    for forbidden in (
        "tool_name",
        "fixture_path",
        "elapsed_per_case",
        "token_buckets",
        "estimated_cost_usd",
        "session_id",
    ):
        assert forbidden not in serialized.lower()
    assert "synthetic cohort only" in rendered.lower()
    assert "no provider" in rendered.lower()
    assert "default remains off" in rendered.lower()
    assert "shadow-only" in rendered.lower()
    assert "no promotion" in rendered.lower()


def test_evaluator_is_pure_and_module_has_no_provider_or_runtime_effects(monkeypatch):
    module = _load_module()
    cases = module.load_fixture_cases(MANIFEST)

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("pure evaluator must not perform I/O")

    monkeypatch.setattr("builtins.open", fail_if_called)
    assert module.evaluate_cases(cases)["outcome_counts"]["total"] == 7

    source = SCRIPT.read_text(encoding="utf-8").lower()
    for forbidden in (
        "requests",
        "urllib",
        "http.client",
        "socket",
        "subprocess",
        "run_agent",
        "tool_executor",
        "state.db",
    ):
        assert forbidden not in source


def test_integrity_mismatch_has_a_redacted_fail_closed_cli_result(tmp_path, capsys):
    module = _load_module()
    bad_manifest = tmp_path / "bad-manifest.json"
    bad_manifest.write_text('{"version": "wrong"}', encoding="utf-8")
    output = tmp_path / "must-not-exist.md"

    assert module.main(["--fixture-manifest", str(bad_manifest), "--output", str(output)]) == 2
    assert json.loads(capsys.readouterr().out) == {
        "reason": "integrity_or_safety_mismatch",
        "status": "failed",
    }
    assert not output.exists()


def test_cli_writes_only_explicit_redacted_markdown_report(tmp_path):
    output = tmp_path / "p4-report.md"
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--fixture-manifest", str(MANIFEST), "--output", str(output)],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == ""
    rendered = output.read_text(encoding="utf-8")
    assert "Tool-output-lite P4" in rendered
    assert "NO promotion" in rendered
    for sensitive in _fixture_sensitive_values():
        assert sensitive not in rendered
