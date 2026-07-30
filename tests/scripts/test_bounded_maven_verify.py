"""Behavior contracts for the opt-in bounded Maven verification pilot."""

from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


REPO = Path(__file__).parents[2]
SCRIPT = REPO / "scripts" / "bounded_maven_verify.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("bounded_maven_verify", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_surefire_report(reports: Path, *, suite: str, tests: int, failures: int, errors: int, skipped: int, failure_name: str | None = None) -> None:
    reports.mkdir(parents=True, exist_ok=True)
    class_name = suite if "." in suite else f"com.example.{suite}"
    cases: list[str] = []
    for index in range(tests):
        name = failure_name if index == 0 and failure_name else f"test{index + 1}"
        if index < failures:
            body = '<failure message="expected failure">short stack</failure>'
        elif index < failures + errors:
            body = '<error message="expected error">short stack</error>'
        elif index < failures + errors + skipped:
            body = "<skipped/>"
        else:
            body = ""
        cases.append(f'<testcase name="{name}" classname="{class_name}">{body}</testcase>')
    (reports / f"TEST-{suite}.xml").write_text(
        f'<testsuite name="{class_name}" tests="{tests}" failures="{failures}" errors="{errors}" skipped="{skipped}">{"".join(cases)}</testsuite>',
        encoding="utf-8",
    )


def test_cli_can_import_hermes_modules_when_invoked_by_script_path(tmp_path):
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--help"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )

    assert completed.returncode == 0, completed.stderr
    assert "--project" in completed.stdout
    assert "--module" in completed.stdout
    assert "--kind" in completed.stdout


def test_reactor_unit_command_builds_dependencies_and_tolerates_non_target_modules(tmp_path):
    module = _load_module()
    project = tmp_path / "project"

    command = module._default_command(
        project,
        "ApiControllerTest",
        module="modules/api",
        kind="unit",
    )

    assert command == [
        str(project / ("mvnw.cmd" if sys.platform == "win32" else "mvnw")),
        "-pl",
        "modules/api",
        "-am",
        "-Dtest=ApiControllerTest",
        "-Dsurefire.failIfNoSpecifiedTests=false",
        "test",
    ]


def test_reactor_integration_command_uses_failsafe_verify_and_compatible_no_match_flags(tmp_path):
    module = _load_module()
    project = tmp_path / "project"

    command = module._default_command(
        project,
        "OrderFlowIT",
        module="services/orders",
        kind="integration",
    )

    assert command == [
        str(project / ("mvnw.cmd" if sys.platform == "win32" else "mvnw")),
        "-pl",
        "services/orders",
        "-am",
        "-Dit.test=OrderFlowIT",
        "-Dfailsafe.failIfNoSpecifiedTests=false",
        "-Dit.failIfNoSpecifiedTests=false",
        "verify",
    ]


def test_verification_summary_keeps_full_redacted_log_off_stdout_and_reports_surefire_failure(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="ImportReceiptServiceImplTest",
        tests=4,
        failures=1,
        errors=0,
        skipped=0,
        failure_name="rejectsDuplicateReuseReceipt",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("mvnw.cmd", "-Dtest=ImportReceiptServiceImplTest", "test"),
        raw_output="line one\nOPENAI_API_KEY=sk-should-not-leak\n" + ("noisy line\n" * 300),
        exit_code=1,
        elapsed_ms=1250,
        log_dir=tmp_path / "logs",
    )

    assert result["status"] == "FAIL"
    assert result["scope"] == "focused"
    assert result["elapsed_ms"] == 1250
    assert result["tests"] == {"total": 4, "failures": 1, "errors": 0, "skipped": 0}
    assert result["failed_tests"] == ["com.example.ImportReceiptServiceImplTest#rejectsDuplicateReuseReceipt"]
    assert result["full_log"]["path"].endswith(".log")
    assert result["full_log"]["redacted"] is True
    assert result["full_log"]["omitted_characters"] > 0
    persisted = Path(result["full_log"]["path"]).read_text(encoding="utf-8")
    assert "sk-should-not-leak" not in persisted
    assert "OPENAI_API_KEY=***" in persisted


def test_successful_full_suite_summary_has_no_failure_details(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    _write_surefire_report(
        project / "target" / "surefire-reports",
        suite="SmokeTest",
        tests=9,
        failures=0,
        errors=0,
        skipped=1,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
    )

    assert result["status"] == "PASS"
    assert result["scope"] == "full"
    assert result["failed_tests"] == []
    assert result["tests"] == {"total": 9, "failures": 0, "errors": 0, "skipped": 1}


def test_full_reactor_summary_aggregates_surefire_reports_from_all_modules(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    _write_surefire_report(
        project / "modules" / "core" / "target" / "surefire-reports",
        suite="CoreTest",
        tests=2,
        failures=0,
        errors=0,
        skipped=0,
    )
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="ApiTest",
        tests=3,
        failures=0,
        errors=0,
        skipped=1,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
    )

    assert result["tests"] == {"total": 5, "failures": 0, "errors": 0, "skipped": 1}


def test_stale_report_cannot_satisfy_a_focused_reactor_selector(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    before = module.snapshot_test_reports(
        project,
        module="modules/api",
        kind="unit",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-pl", "modules/api", "-am", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["tests"] == {"total": 0, "failures": 0, "errors": 0, "skipped": 0}
    assert result["verification_error"] == "selected tests were not observed in fresh Surefire reports"


def test_fresh_matching_report_proves_the_focused_reactor_selector(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(
        project,
        module="modules/api",
        kind="unit",
    )
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=3,
        failures=0,
        errors=0,
        skipped=1,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-pl", "modules/api", "-am", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "PASS"
    assert result["verification_error"] is None
    assert result["tests"] == {"total": 3, "failures": 0, "errors": 0, "skipped": 1}


def test_fresh_failure_report_fails_even_when_maven_exit_code_is_zero(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(
        project,
        module="modules/api",
        kind="unit",
    )
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=1,
        failures=1,
        errors=0,
        skipped=0,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS because test failures were ignored\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports contain test failures"


def test_method_selector_requires_the_requested_method_in_fresh_report(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(
        project,
        module="modules/api",
        kind="unit",
    )
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-ApiControllerTest.xml").write_text(
        '<testsuite name="ApiControllerTest" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="com.example.ApiControllerTest" name="differentMethod"/>'
        "</testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=ApiControllerTest#requestedMethod", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest#requestedMethod",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "selected tests were not observed in fresh Surefire reports"


def test_method_selector_passes_when_requested_method_is_in_fresh_report(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(
        project,
        module="modules/api",
        kind="unit",
    )
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-ApiControllerTest.xml").write_text(
        '<testsuite name="ApiControllerTest" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="com.example.ApiControllerTest" name="requestedMethod(String)[1]"/>'
        "</testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=ApiControllerTest#requestedMethod", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest#requestedMethod",
    )

    assert result["status"] == "PASS"
    assert result["verification_error"] is None


def test_fully_qualified_selector_does_not_accept_same_simple_name(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module="modules/api", kind="unit")
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="com.other.ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=com.expected.ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="com.expected.ApiControllerTest",
    )

    assert result["status"] == "FAIL"


def test_excluded_selector_must_not_appear_in_fresh_reports(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module="modules/api", kind="unit")
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    _write_surefire_report(reports, suite="FooTest", tests=1, failures=0, errors=0, skipped=0)
    _write_surefire_report(reports, suite="BarTest", tests=1, failures=0, errors=0, skipped=0)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=FooTest,!BarTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="FooTest,!BarTest",
    )

    assert result["status"] == "FAIL"


def test_fresh_malformed_report_fails_full_verification(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-Broken.xml").write_text("<testsuite", encoding="utf-8")

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports contain unreadable XML"


def test_zero_test_suite_does_not_prove_class_selector(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module="modules/api", kind="unit")
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-ApiControllerTest.xml").write_text(
        '<testsuite name="ApiControllerTest" tests="0" failures="0" errors="0" skipped="0"/>',
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "selected tests were not observed in fresh Surefire reports"


def test_testcase_failure_cannot_be_hidden_by_zero_aggregate_counter(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-ApiControllerTest.xml").write_text(
        '<testsuite name="ApiControllerTest" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="ApiControllerTest" name="fails"><failure/></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports contain invalid counters"


def test_non_numeric_report_counter_fails_closed(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-ApiControllerTest.xml").write_text(
        '<testsuite name="ApiControllerTest" tests="many" failures="0" errors="0" skipped="0">'
        '<testcase classname="ApiControllerTest" name="passes"/>'
        "</testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports contain invalid counters"


def test_report_over_size_limit_fails_closed(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_REPORT_BYTES", 64)
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-Oversized.xml").write_text(
        '<testsuite name="Oversized" tests="0" failures="0" errors="0" skipped="0"/>' + " " * 64,
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports exceed size limit"


def test_full_verification_requires_fresh_executed_test_evidence(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "no executed tests were observed in fresh Surefire reports"


def test_skipped_testcase_does_not_prove_focused_selector(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module="modules/api", kind="unit")
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=1,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "selected tests were not observed in fresh Surefire reports"


def test_touching_identical_report_content_does_not_create_fresh_evidence(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    reports = project / "modules" / "api" / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    report = reports / "TEST-ApiControllerTest.xml"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    stat = report.stat()
    report.touch()
    report_stat = report.stat()
    if report_stat.st_mtime_ns == stat.st_mtime_ns:
        report.touch()

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-pl", "modules/api", "-am", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "selected tests were not observed in fresh Surefire reports"


def test_aggregate_report_budget_exhaustion_fails_closed(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_TOTAL_REPORT_BYTES", 100)
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    _write_surefire_report(
        project / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


def test_testcase_budget_is_enforced_during_report_parsing(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_TESTCASES", 1)
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    _write_surefire_report(
        project / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=2,
        failures=0,
        errors=0,
        skipped=0,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


def test_xml_depth_budget_is_enforced_during_parsing(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_XML_DEPTH", 4)
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-Deep.xml").write_text(
        '<testsuite name="Deep" tests="0" failures="0" errors="0" skipped="0">'
        "<a><b><c><d/></c></b></a></testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


def test_doctype_and_entity_declarations_are_rejected_before_parsing(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    (reports / "TEST-Entity.xml").write_text(
        '<!DOCTYPE testsuite [<!ENTITY x "expanded">]>'
        '<testsuite name="Entity" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="Entity" name="&x;"/>'
        "</testsuite>",
        encoding="utf-8",
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module=".",
        kind="unit",
    )

    assert result["status"] == "FAIL"
    assert result["verification_error"] == "fresh Surefire reports contain unreadable XML"


def test_forbidden_xml_scan_enforces_report_byte_limit(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_REPORT_BYTES", 32)
    report = tmp_path / "TEST-Growing.xml"
    report.write_bytes(b"<testsuite>" + (b" " * 64) + b"</testsuite>")

    with pytest.raises(module._ReportTooLarge):
        module._contains_forbidden_xml(report)


def test_report_replaced_after_scan_fails_closed(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="RaceTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    report = reports / "TEST-RaceTest.xml"
    original_iterparse = module.ET.iterparse

    def replace_before_parse(source, **kwargs):
        report.write_text(
            '<!DOCTYPE testsuite [<!ENTITY x "expanded">]>'
            '<testsuite name="RaceTest" tests="1" failures="0" errors="0" skipped="0">'
            '<testcase classname="RaceTest" name="&x;"/></testsuite>',
            encoding="utf-8",
        )
        return original_iterparse(source, **kwargs)

    monkeypatch.setattr(module.ET, "iterparse", replace_before_parse)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=RaceTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        expected_selector="RaceTest",
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["total"] == 0
    assert result["verification_error"] == "fresh Surefire reports contain unreadable XML"


def test_report_growth_after_scan_fails_closed(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="GrowthTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    report = reports / "TEST-GrowthTest.xml"
    monkeypatch.setattr(module, "_MAX_REPORT_BYTES", report.stat().st_size + 32)
    original_iterparse = module.ET.iterparse

    def append_before_parse(source, **kwargs):
        with report.open("ab") as stream:
            stream.write(b" " * 64)
        return original_iterparse(source, **kwargs)

    monkeypatch.setattr(module.ET, "iterparse", append_before_parse)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=GrowthTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        expected_selector="GrowthTest",
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["total"] == 0
    assert result["verification_error"] == "fresh Surefire reports exceed size limit"


def test_aggregate_byte_budget_uses_validated_snapshot_sizes(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="AlphaTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    (reports / "TEST-AlphaTest.xml").rename(reports / "TEST-01-AlphaTest.xml")
    _write_surefire_report(
        reports,
        suite="BetaTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    second = reports / "TEST-BetaTest.xml"
    second.rename(reports / "TEST-02-BetaTest.xml")
    second = reports / "TEST-02-BetaTest.xml"
    initial_bytes = sum(path.stat().st_size for path in reports.glob("TEST-*.xml"))
    monkeypatch.setattr(module, "_MAX_TOTAL_REPORT_BYTES", initial_bytes + 32)
    original_copy = module._validated_xml_copy

    def grow_before_copy(path, *args, **kwargs):
        if path == second:
            with path.open("ab") as stream:
                stream.write(b" " * 64)
        return original_copy(path, *args, **kwargs)

    monkeypatch.setattr(module, "_validated_xml_copy", grow_before_copy)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=AlphaTest,BetaTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["total"] == 1
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


@pytest.mark.parametrize(
    "report_body",
    [
        '<testsuite name="Invalid" failures="0" errors="0" skipped="0"/>',
        '<testsuite name="Malformed" tests="0" failures="0" errors="0" skipped="0">',
    ],
)
def test_aggregate_snapshot_bytes_are_charged_on_parse_exceptions(
    monkeypatch, tmp_path, report_body
):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    paths = [reports / "TEST-01.xml", reports / "TEST-02.xml"]
    for path in paths:
        path.write_text(report_body, encoding="utf-8")
    initial_bytes = sum(path.stat().st_size for path in paths)
    monkeypatch.setattr(module, "_MAX_TOTAL_REPORT_BYTES", initial_bytes + 96)
    original_copy = module._validated_xml_copy

    def grow_before_copy(path, *args, **kwargs):
        with path.open("ab") as stream:
            stream.write(b" " * 96)
        return original_copy(path, *args, **kwargs)

    monkeypatch.setattr(module, "_validated_xml_copy", grow_before_copy)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=Invalid", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["total"] == 0
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


def test_validated_copy_error_carries_bytes_written_before_read_failure():
    module = _load_module()

    class FailingStream:
        def __init__(self):
            self.calls = 0

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _size):
            self.calls += 1
            if self.calls == 1:
                return b"<testsuite"
            raise OSError("read failed")

    class FakePath:
        def open(self, _mode):
            return FailingStream()

    with pytest.raises(module._ReportProcessingError) as error:
        module._validated_xml_copy(FakePath(), byte_budget=1024)

    assert error.value.copied_size == len(b"<testsuite")
    assert isinstance(error.value.cause, OSError)


@pytest.mark.parametrize(
    ("report_limit", "byte_budget", "cause_name"),
    [(3, 1024, "_ReportTooLarge"), (1024, 3, "_ReportBudgetExceeded")],
)
def test_validated_copy_limit_error_carries_exact_written_bytes(
    monkeypatch, report_limit, byte_budget, cause_name
):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_REPORT_BYTES", report_limit)

    class ChunkedStream:
        def __init__(self):
            self.chunks = iter((b"abc", b"def", b""))

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self, _size):
            return next(self.chunks)

    class FakePath:
        def open(self, _mode):
            return ChunkedStream()

        def __str__(self):
            return "TEST-Limit.xml"

    with pytest.raises(module._ReportProcessingError) as error:
        module._validated_xml_copy(FakePath(), byte_budget=byte_budget)

    assert error.value.copied_size == 3
    assert isinstance(error.value.cause, getattr(module, cause_name))


def test_forbidden_copy_bytes_reduce_budget_for_later_fresh_report(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    reports = project / "target" / "surefire-reports"
    reports.mkdir(parents=True)
    forbidden = reports / "TEST-01-Forbidden.xml"
    forbidden.write_text(
        '<!DOCTYPE testsuite><testsuite name="Forbidden" tests="0" failures="0" '
        'errors="0" skipped="0"/>',
        encoding="utf-8",
    )
    _write_surefire_report(
        reports,
        suite="FreshTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    fresh = reports / "TEST-FreshTest.xml"
    fresh.rename(reports / "TEST-02-FreshTest.xml")
    initial_bytes = sum(path.stat().st_size for path in reports.glob("TEST-*.xml"))
    monkeypatch.setattr(module, "_MAX_TOTAL_REPORT_BYTES", initial_bytes + 128)
    original_copy = module._validated_xml_copy

    def grow_forbidden_before_copy(path, *args, **kwargs):
        if path == forbidden:
            with path.open("ab") as stream:
                stream.write(b" " * 160)
        return original_copy(path, *args, **kwargs)

    monkeypatch.setattr(module, "_validated_xml_copy", grow_forbidden_before_copy)

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=FreshTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        expected_selector="FreshTest",
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["total"] == 0
    assert result["verification_error"] == "fresh Surefire reports exceed resource budget"


def test_large_unchanged_stale_report_does_not_consume_fresh_copy_budget(
    monkeypatch, tmp_path
):
    module = _load_module()
    project = tmp_path / "project"
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="StaleTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    stale = reports / "TEST-StaleTest.xml"
    stale.write_bytes(stale.read_bytes() + (b" " * 512))
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    _write_surefire_report(
        reports,
        suite="FreshTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    fresh = reports / "TEST-FreshTest.xml"
    fresh.rename(reports / "TEST-ZZ-FreshTest.xml")
    fresh = reports / "TEST-ZZ-FreshTest.xml"
    monkeypatch.setattr(
        module,
        "_MAX_TOTAL_REPORT_BYTES",
        stale.stat().st_size + fresh.stat().st_size - 1,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=FreshTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        expected_selector="FreshTest",
    )

    assert result["status"] == "PASS"
    assert result["tests"]["total"] == 1


def test_same_size_same_mtime_content_change_is_not_treated_as_stale(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="OldTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    report = reports / "TEST-OldTest.xml"
    original_stat = report.stat()
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    original = report.read_text(encoding="utf-8")
    changed = original.replace("OldTest", "NewTest")
    assert len(changed) == len(original)
    report.write_text(changed, encoding="utf-8", newline="\n")
    os.utime(
        report,
        ns=(original_stat.st_atime_ns, original_stat.st_mtime_ns),
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-Dtest=NewTest", "test"),
        raw_output="BUILD SUCCESS\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        expected_selector="NewTest",
    )

    assert result["status"] == "PASS"
    assert result["tests"]["total"] == 1


def test_xml_node_budget_is_enforced_during_streaming_parse(tmp_path):
    module = _load_module()
    report = tmp_path / "TEST-Nodes.xml"
    report.write_text(
        '<testsuite name="Nodes" tests="0" failures="0" errors="0" skipped="0">'
        "<properties><property/></properties></testsuite>",
        encoding="utf-8",
    )

    with pytest.raises(module._ReportProcessingError) as error:
        module._stream_report(
            report,
            record_observation=False,
            testcase_budget=1,
            node_budget=2,
            byte_budget=report.stat().st_size,
        )

    assert isinstance(error.value.cause, module._ReportBudgetExceeded)


def test_partial_testcase_is_charged_when_xml_fails_before_end(tmp_path):
    module = _load_module()
    report = tmp_path / "TEST-Partial.xml"
    report.write_text(
        '<testsuite name="Partial" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase classname="Partial" name="unfinished">',
        encoding="utf-8",
    )

    with pytest.raises(module._ReportProcessingError) as error:
        module._stream_report(
            report,
            record_observation=False,
            testcase_budget=1,
            node_budget=10,
            byte_budget=report.stat().st_size,
        )

    assert isinstance(error.value.cause, module.ET.ParseError)
    assert error.value.testcase_count == 1


def test_testcase_children_are_removed_incrementally_without_losing_outcomes(
    monkeypatch, tmp_path
):
    module = _load_module()
    report = tmp_path / "TEST-BoundedChildren.xml"
    report.write_text(
        '<testsuite name="BoundedChildren" tests="1" failures="1" errors="0" skipped="0">'
        '<testcase classname="BoundedChildren" name="fails">'
        '<failure message="boom"/><system-out>details</system-out>'
        "</testcase></testsuite>",
        encoding="utf-8",
    )
    real_iterparse = module.ET.iterparse
    retained_children = []

    def observing_iterparse(source, **kwargs):
        for event, element in real_iterparse(source, **kwargs):
            if event == "end" and module._local_tag(element.tag) == "testcase":
                retained_children.append(len(element))
            yield event, element

    monkeypatch.setattr(module.ET, "iterparse", observing_iterparse)

    declared, actual, _, failed, _, _, _ = module._stream_report(
        report,
        record_observation=False,
        testcase_budget=1,
        node_budget=10,
        byte_budget=report.stat().st_size,
    )

    assert retained_children == [0]
    assert declared == actual
    assert actual["failures"] == 1
    assert failed == ["BoundedChildren#fails"]


def test_streaming_parser_preserves_suite_name_fallback_for_testcase_class(tmp_path):
    module = _load_module()
    report = tmp_path / "TEST-FallbackTest.xml"
    report.write_text(
        '<testsuite name="FallbackTest" tests="1" failures="0" errors="0" skipped="0">'
        '<testcase class="UnexpectedClass" name="works"/></testsuite>',
        encoding="utf-8",
    )

    _, _, observations, _, _, _, _ = module._stream_report(
        report,
        record_observation=True,
        testcase_budget=1,
        node_budget=10,
        byte_budget=report.stat().st_size,
    )

    assert observations == {("FallbackTest", "works", False)}


def test_summary_passes_remaining_streaming_budgets(monkeypatch, tmp_path):
    module = _load_module()
    monkeypatch.setattr(module, "_MAX_TESTCASES", 2)
    monkeypatch.setattr(module, "_MAX_XML_NODES", 20)
    project = tmp_path / "project"
    reports = project / "target" / "surefire-reports"
    _write_surefire_report(
        reports,
        suite="AlphaTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    (reports / "TEST-AlphaTest.xml").rename(reports / "TEST-01-AlphaTest.xml")
    _write_surefire_report(
        reports,
        suite="BetaTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )
    (reports / "TEST-BetaTest.xml").rename(reports / "TEST-02-BetaTest.xml")

    budgets = []
    real_stream_report = module._stream_report

    def recording_stream_report(path, **kwargs):
        budgets.append(
            (
                kwargs["testcase_budget"],
                kwargs["node_budget"],
                kwargs["byte_budget"],
            )
        )
        return real_stream_report(path, **kwargs)

    monkeypatch.setattr(module, "_stream_report", recording_stream_report)

    summary = module._test_summary(project, module=".", kind="unit")

    assert summary[0]["total"] == 2
    assert budgets[0][:2] == (2, 20)
    assert budgets[1][0] == 1
    assert budgets[1][1] < 20
    assert budgets[1][2] < budgets[0][2]


def test_fresh_upstream_failure_fails_module_scoped_reactor_verification(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    before = module.snapshot_test_reports(project, module=".", kind="unit")
    _write_surefire_report(
        project / "modules" / "core" / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=1,
        failures=1,
        errors=0,
        skipped=0,
    )
    _write_surefire_report(
        project / "modules" / "api" / "target" / "surefire-reports",
        suite="ApiControllerTest",
        tests=1,
        failures=0,
        errors=0,
        skipped=0,
    )

    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "-pl", "modules/api", "-am", "-Dtest=ApiControllerTest", "test"),
        raw_output="BUILD SUCCESS because failures were ignored\n",
        exit_code=0,
        elapsed_ms=42,
        log_dir=tmp_path / "logs",
        report_snapshot=before,
        module="modules/api",
        kind="unit",
        expected_selector="ApiControllerTest",
    )

    assert result["status"] == "FAIL"
    assert result["tests"]["failures"] == 1


def test_module_traversal_is_rejected_before_subprocess(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    project.mkdir()
    wrapper = project / ("mvnw.cmd" if sys.platform == "win32" else "mvnw")
    wrapper.write_text("placeholder", encoding="utf-8")

    def unexpected_run(*args, **kwargs):
        raise AssertionError("subprocess must not run for an escaping module path")

    monkeypatch.setattr(module.subprocess, "run", unexpected_run)

    try:
        module.run_verification(
            project,
            test_selector="ApiControllerTest",
            module="../outside",
            kind="unit",
            log_dir=tmp_path / "logs",
        )
    except ValueError as exc:
        assert "escapes project directory" in str(exc)
    else:
        raise AssertionError("escaping module path must be rejected")


def test_maven_coordinate_module_selector_is_rejected_before_subprocess(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    project.mkdir()
    wrapper = project / ("mvnw.cmd" if sys.platform == "win32" else "mvnw")
    wrapper.write_text("placeholder", encoding="utf-8")

    def unexpected_run(*args, **kwargs):
        raise AssertionError("subprocess must not run for Maven coordinate selectors")

    monkeypatch.setattr(module.subprocess, "run", unexpected_run)

    for unsafe_module in (":api", "modules/api,modules/core", "!modules/api"):
        try:
            module.run_verification(
                project,
                test_selector="ApiControllerTest",
                module=unsafe_module,
                kind="unit",
                log_dir=tmp_path / "logs",
            )
        except ValueError:
            continue
        raise AssertionError(f"unsafe Maven module selector was accepted: {unsafe_module}")


def test_run_verification_captures_fresh_failsafe_evidence(monkeypatch, tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    project.mkdir()
    module_dir = project / "services" / "orders"
    module_dir.mkdir(parents=True)
    (module_dir / "pom.xml").write_text("<project/>", encoding="utf-8")
    wrapper = project / ("mvnw.cmd" if sys.platform == "win32" else "mvnw")
    wrapper.write_text("placeholder", encoding="utf-8")
    reports = module_dir / "target" / "failsafe-reports"

    def fake_run(command, **kwargs):
        _write_surefire_report(
            reports,
            suite="OrderFlowIT",
            tests=2,
            failures=0,
            errors=0,
            skipped=0,
        )
        return SimpleNamespace(returncode=0, stdout="BUILD SUCCESS\n")

    monkeypatch.setattr(module.subprocess, "run", fake_run)

    result = module.run_verification(
        project,
        test_selector="OrderFlowIT",
        module="services/orders",
        kind="integration",
        log_dir=tmp_path / "logs",
    )

    assert result["status"] == "PASS"
    assert result["module"] == "services/orders"
    assert result["kind"] == "integration"
    assert result["tests"] == {"total": 2, "failures": 0, "errors": 0, "skipped": 0}
    assert result["command"][-1] == "verify"


def test_rendered_envelope_is_bounded_and_contains_retrieval_path(tmp_path):
    module = _load_module()
    project = tmp_path / "project"
    result = module.build_verification_result(
        project_dir=project,
        command=("./mvnw", "test"),
        raw_output=("maven output\n" * 2000),
        exit_code=1,
        elapsed_ms=7,
        log_dir=tmp_path / "logs",
    )

    rendered = module.render_envelope(result, max_chars=900)

    assert len(rendered) <= 900
    assert "VERIFY: FAIL" in rendered
    assert "Full redacted log:" in rendered
    assert result["full_log"]["path"] in rendered
    assert "maven output\n" * 20 not in rendered
