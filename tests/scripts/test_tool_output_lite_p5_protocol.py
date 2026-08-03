"""Contracts for the P5.1 shadow evidence protocol pre-registration."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).parents[2]
SCRIPT = REPO / "scripts" / "benchmark_tool_output_lite_p5_protocol.py"
MANIFEST = REPO / "tests" / "fixtures" / "tool_output_lite" / "manifest.json"
DOC = REPO / "docs" / "benchmarks" / "tool-output-lite-p5-protocol.md"


def _load_module():
    spec = importlib.util.spec_from_file_location("benchmark_tool_output_lite_p5_protocol", SCRIPT)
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
    return values


def test_protocol_is_deterministic_and_only_reports_allowlisted_aggregates():
    module = _load_module()

    first = module.build_protocol_report(
        MANIFEST,
        planned_observations=30,
        minimum_observations=20,
        maximum_observations=50,
    )
    second = module.build_protocol_report(
        MANIFEST,
        planned_observations=30,
        minimum_observations=20,
        maximum_observations=50,
    )

    assert first == second
    assert first["schema_version"] == "tool-output-lite-p5-protocol-v1"
    assert first["mode"] == "shadow_evidence_protocol"
    assert first["provider_contacted"] is False
    assert first["runtime_integration"] is False
    assert first["default_mode"] == "off"
    assert first["shadow_only"] is True
    assert first["planned_cohort"]["minimum_observations"] == 20
    assert first["planned_cohort"]["maximum_observations"] == 50
    assert first["planned_cohort"]["target_observations"] == 30
    assert first["planned_cohort"]["tokenizer_model_id"] == "provider-reported-only"
    assert first["planned_cohort"]["side_effect_free"] is True
    assert first["planned_cohort"]["case_count"] == 7
    assert first["collection_policy"]["cache_state"] == "requested/unverified"
    assert first["collection_policy"]["allowed_buckets"] == [
        "input_tokens",
        "cache_read_tokens",
        "cache_write_tokens",
        "output_tokens",
        "reasoning_tokens",
        "total_tokens",
        "api_calls",
    ]
    assert first["collection_policy"]["excluded_material"] == [
        "credentials",
        "session_ids",
        "tool_ids",
        "paths",
        "payload_raw",
        "protected_span_ambiguity",
        "persisted_output",
    ]
    assert first["decision"] == "NO_PROMOTION_NO_PILOT"


def test_protocol_report_and_doc_are_redacted_and_boundary_scoped():
    module = _load_module()
    report = module.build_protocol_report(
        MANIFEST,
        planned_observations=25,
        minimum_observations=20,
        maximum_observations=50,
    )
    rendered = module.render_markdown_protocol(report)
    doc = DOC.read_text(encoding="utf-8")
    serialized = json.dumps(report, sort_keys=True) + rendered + doc

    for sensitive in _fixture_sensitive_values():
        assert sensitive not in serialized
    for forbidden in (
        "tool_name",
        "fixture_path",
        '"session_id"',
        "api_key",
        "authorization:",
        "bearer ",
        "estimated_cost_usd",
        "state.db",
    ):
        assert forbidden not in serialized.lower()
    for required in (
        "synthetic cohort only",
        "no provider",
        "no runtime integration",
        "requested/unverified",
        "allowlisted aggregates",
        "NO promotion",
        "NO send-mode enable",
        "P5.1",
    ):
        assert required.lower() in serialized.lower()


@pytest.mark.parametrize("planned_observations", [19, 51])
def test_protocol_rejects_out_of_window_planned_observation_counts(planned_observations):
    module = _load_module()

    with pytest.raises(ValueError, match="planned_observations"):
        module.build_protocol_report(
            MANIFEST,
            planned_observations=planned_observations,
            minimum_observations=20,
            maximum_observations=50,
        )


def test_protocol_rejects_malformed_manifest(tmp_path):
    module = _load_module()
    bad_manifest = tmp_path / "bad-manifest.json"
    bad_manifest.write_text('{"version": "wrong"}', encoding="utf-8")

    with pytest.raises(ValueError, match="fixture manifest"):
        module.build_protocol_report(
            bad_manifest,
            planned_observations=20,
            minimum_observations=20,
            maximum_observations=50,
        )


def test_cli_writes_only_explicit_redacted_markdown_protocol(tmp_path):
    output = tmp_path / "p5-protocol.md"
    completed = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "--fixture-manifest",
            str(MANIFEST),
            "--planned-observations",
            "30",
            "--output",
            str(output),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert completed.stdout == ""
    rendered = output.read_text(encoding="utf-8")
    assert "P5.1" in rendered
    assert "NO promotion" in rendered
    assert "NO send-mode enable" in rendered
    for sensitive in _fixture_sensitive_values():
        assert sensitive not in rendered


def test_script_source_has_no_runtime_or_network_surface():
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
