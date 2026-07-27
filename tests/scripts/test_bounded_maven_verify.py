"""Behavior contracts for the opt-in bounded Maven verification pilot."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path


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
    case = ""
    if failure_name:
        case = f'<testcase name="{failure_name}" classname="com.example.{suite}"><failure message="expected failure">short stack</failure></testcase>'
    (reports / f"TEST-{suite}.xml").write_text(
        f'<testsuite name="com.example.{suite}" tests="{tests}" failures="{failures}" errors="{errors}" skipped="{skipped}">{case}</testsuite>',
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
