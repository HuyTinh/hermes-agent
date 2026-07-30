"""Behavior contracts for the opt-in bounded Maven verification pilot."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace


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
