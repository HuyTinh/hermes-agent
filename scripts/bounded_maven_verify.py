#!/usr/bin/env python
"""Run Maven with bounded model-facing output and a retrievable redacted log.

This opt-in pilot does not modify pom.xml or Hermes runtime behavior. It runs a
Maven wrapper, stores the complete secret-redacted combined output under an
explicit log directory, and renders a compact summary from Surefire XML reports.
"""

from __future__ import annotations

import argparse
import fnmatch
import hashlib
import itertools
import os
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Sequence

# Support direct ``python scripts/bounded_maven_verify.py`` invocation from any
# working directory, matching the other Hermes utility scripts.
_REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
if str(_REPOSITORY_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPOSITORY_ROOT))

from agent.redact import redact_sensitive_text


_MAX_FAILED_TESTS = 12
_MAX_REPORT_FILES = 2048
_MAX_REPORT_BYTES = 16 * 1024 * 1024
_MAX_TOTAL_REPORT_BYTES = 64 * 1024 * 1024
_MAX_TESTCASES = 200_000
_MAX_XML_NODES = 400_000
_MAX_XML_DEPTH = 64
_PREVIEW_CHARS = 160


class _ReportTooLarge(ValueError):
    pass


class _ReportBudgetExceeded(ValueError):
    pass


class _InvalidReport(ValueError):
    pass


class _ForbiddenXml(ValueError):
    pass


class _ReportChanged(ValueError):
    pass


class _ReportProcessingError(Exception):
    """Carry consumed resource counts when snapshot processing fails."""

    def __init__(
        self,
        copied_size: int,
        cause: Exception,
        *,
        testcase_count: int = 0,
        node_count: int = 0,
    ) -> None:
        super().__init__(str(cause))
        self.copied_size = copied_size
        self.testcase_count = testcase_count
        self.node_count = node_count
        self.cause = cause


class _ValidatedXmlCopy:
    __slots__ = ("stream", "size", "digest")

    def __init__(
        self,
        stream: tempfile.SpooledTemporaryFile[bytes],
        size: int,
        digest: str,
    ) -> None:
        self.stream = stream
        self.size = size
        self.digest = digest


def _module_root(project_dir: Path, module: str) -> Path:
    project_dir = project_dir.resolve()
    root = project_dir if not module or module == "." else (project_dir / module).resolve()
    if not root.is_relative_to(project_dir):
        raise ValueError(f"Maven module escapes project directory: {module}")
    return root


def _validated_module(project_dir: Path, module: str) -> str:
    """Return a normalized module directory, never a Maven coordinate selector."""
    raw = (module or ".").replace("\\", "/")
    if raw == ".":
        return raw
    if any(character in raw for character in (":", ",", "!")):
        raise ValueError(f"Maven module must be a relative directory: {module}")
    root = _module_root(project_dir, raw)
    if not root.is_dir() or not (root / "pom.xml").is_file():
        raise ValueError(f"Maven module directory must contain pom.xml: {module}")
    return root.relative_to(project_dir.resolve()).as_posix()


def _report_paths(project_dir: Path, *, module: str, kind: str) -> list[Path]:
    report_dir = "failsafe-reports" if kind == "integration" else "surefire-reports"
    root = _module_root(project_dir, module)
    if module and module != ".":
        reports = root / "target" / report_dir
        iterator = reports.glob("TEST-*.xml") if reports.exists() else iter(())
    else:
        iterator = root.glob(f"**/target/{report_dir}/TEST-*.xml")
    paths = list(itertools.islice(iterator, _MAX_REPORT_FILES + 1))
    if len(paths) > _MAX_REPORT_FILES:
        raise _ReportBudgetExceeded("too many Maven XML reports")
    return sorted(paths)


def _report_fingerprint(path: Path) -> tuple[int, int, str]:
    stat = path.stat()
    if stat.st_size > _MAX_REPORT_BYTES:
        raise _ReportTooLarge(str(path))
    hasher = hashlib.sha256()
    total = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            total += len(chunk)
            if total > _MAX_REPORT_BYTES:
                raise _ReportTooLarge(str(path))
            hasher.update(chunk)
    digest = hasher.hexdigest()
    return stat.st_mtime_ns, stat.st_size, digest


def snapshot_test_reports(
    project_dir: Path, *, module: str = ".", kind: str = "unit"
) -> dict[str, tuple[int, int, str]]:
    """Capture report identity before Maven runs so stale XML can be excluded."""
    snapshot: dict[str, tuple[int, int, str]] = {}
    try:
        reports = _report_paths(project_dir, module=module, kind=kind)
    except _ReportBudgetExceeded:
        return snapshot
    total_bytes = 0
    for report in reports:
        try:
            total_bytes += report.stat().st_size
            if total_bytes > _MAX_TOTAL_REPORT_BYTES:
                break
            snapshot[str(report.resolve())] = _report_fingerprint(report)
        except (OSError, _ReportTooLarge):
            continue
    return snapshot


def _scan_xml(path: Path) -> tuple[bool, int, str]:
    """Scan a report for forbidden declarations with a strict byte bound."""
    overlap = b""
    total = 0
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(64 * 1024), b""):
            total += len(chunk)
            if total > _MAX_REPORT_BYTES:
                raise _ReportTooLarge(str(path))
            hasher.update(chunk)
            candidate = (overlap + chunk).upper()
            if b"<!DOCTYPE" in candidate or b"<!ENTITY" in candidate:
                return True, total, hasher.hexdigest()
            overlap = candidate[-16:]
    return False, total, hasher.hexdigest()


def _contains_forbidden_xml(path: Path) -> bool:
    """Scan a bounded report for DTD/entity declarations without loading it whole."""
    forbidden, _, _ = _scan_xml(path)
    return forbidden


def _validated_xml_copy(
    path: Path,
    *,
    byte_budget: int,
) -> _ValidatedXmlCopy:
    """Copy and validate XML while preserving exact spool-byte accounting."""
    copy = tempfile.SpooledTemporaryFile(max_size=64 * 1024, mode="w+b")
    copied_size = 0
    overlap = b""
    hasher = hashlib.sha256()
    try:
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(64 * 1024), b""):
                next_size = copied_size + len(chunk)
                if next_size > _MAX_REPORT_BYTES:
                    raise _ReportTooLarge(str(path))
                if next_size > byte_budget:
                    raise _ReportBudgetExceeded(
                        "Maven XML aggregate bytes exceed limit"
                    )
                written = copy.write(chunk)
                copied_size += written
                if written != len(chunk):
                    raise OSError("short write while snapshotting Maven XML")
                hasher.update(chunk)
                candidate = (overlap + chunk).upper()
                if b"<!DOCTYPE" in candidate or b"<!ENTITY" in candidate:
                    raise _ForbiddenXml(
                        "DOCTYPE and ENTITY declarations are not allowed"
                    )
                overlap = candidate[-16:]
        copy.seek(0)
        return _ValidatedXmlCopy(copy, copied_size, hasher.hexdigest())
    except Exception as cause:
        copy.close()
        raise _ReportProcessingError(copied_size, cause) from cause
    except BaseException:
        copy.close()
        raise


def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _stream_report(
    path: Path,
    *,
    record_observation: bool,
    testcase_budget: int,
    node_budget: int,
    byte_budget: int,
    validated_copy: _ValidatedXmlCopy | None = None,
) -> tuple[
    dict[str, int],
    dict[str, int],
    set[tuple[str, str, bool]],
    list[str],
    int,
    int,
    int,
]:
    """Parse one immutable Maven report snapshot with bounded resources."""
    snapshot = validated_copy or _validated_xml_copy(path, byte_budget=byte_budget)
    xml_copy = snapshot.stream
    copied_size = snapshot.size
    copied_digest = snapshot.digest
    declared: dict[str, int] | None = None
    suite_name = "unknown"
    actual = {"total": 0, "failures": 0, "errors": 0, "skipped": 0}
    observations: set[tuple[str, str, bool]] = set()
    failed_tests: list[str] = []
    testcase_count = 0
    node_count = 0
    stack: list[ET.Element] = []
    testcase_outcomes: dict[int, set[str]] = {}

    try:
        for event, element in ET.iterparse(xml_copy, events=("start", "end")):
            if event == "start":
                stack.append(element)
                node_count += 1
                if node_count > node_budget:
                    raise _ReportBudgetExceeded("Maven XML node count exceeds limit")
                if len(stack) > _MAX_XML_DEPTH:
                    raise _ReportBudgetExceeded("Maven XML nesting exceeds depth limit")
                if declared is None:
                    declared = {}
                    suite_name = element.attrib.get("name", "unknown")
                    for field, attribute in (
                        ("total", "tests"),
                        ("failures", "failures"),
                        ("errors", "errors"),
                        ("skipped", "skipped"),
                    ):
                        try:
                            value = int(element.attrib[attribute])
                        except (KeyError, ValueError) as exc:
                            raise _InvalidReport(
                                "Maven XML report has invalid counters"
                            ) from exc
                        if value < 0:
                            raise _InvalidReport("Maven XML report has invalid counters")
                        declared[field] = value
                if _local_tag(element.tag) == "testcase":
                    testcase_count += 1
                    if testcase_count > testcase_budget:
                        raise _ReportBudgetExceeded(
                            "Maven XML testcase count exceeds limit"
                        )
                    testcase_outcomes[id(element)] = set()
                continue

            parent = stack[-2] if len(stack) > 1 else None
            tag = _local_tag(element.tag)
            if (
                parent is not None
                and _local_tag(parent.tag) == "testcase"
                and tag in {"failure", "error", "skipped"}
            ):
                testcase_outcomes[id(parent)].add(tag)
            if tag == "testcase":
                children = testcase_outcomes.pop(id(element), set())
                failed = "failure" in children or "error" in children
                skipped = "skipped" in children
                actual["total"] += 1
                actual["failures"] += "failure" in children
                actual["errors"] += "error" in children
                actual["skipped"] += skipped
                class_name = element.attrib.get("classname", suite_name)
                case_name = element.attrib.get("name", "unknown")
                if record_observation:
                    observations.add((class_name, case_name, skipped))
                if failed and len(failed_tests) < _MAX_FAILED_TESTS:
                    failed_tests.append(f"{class_name}#{case_name}")

            stack.pop()
            if parent is not None:
                try:
                    parent.remove(element)
                except ValueError:
                    pass
            element.clear()

        current_fingerprint = _report_fingerprint(path)
    except Exception as exc:
        raise _ReportProcessingError(
            copied_size,
            exc,
            testcase_count=testcase_count,
            node_count=node_count,
        ) from exc
    finally:
        xml_copy.close()

    if current_fingerprint[1:] != (copied_size, copied_digest):
        cause = _ReportChanged("Maven XML report changed while being parsed")
        raise _ReportProcessingError(
            copied_size,
            cause,
            testcase_count=testcase_count,
            node_count=node_count,
        ) from cause
    if declared is None:
        cause = _InvalidReport("Maven XML report has no root element")
        raise _ReportProcessingError(
            copied_size,
            cause,
            testcase_count=testcase_count,
            node_count=node_count,
        ) from cause
    return (
        declared,
        actual,
        observations,
        failed_tests,
        testcase_count,
        node_count,
        copied_size,
    )


def _test_summary(
    project_dir: Path,
    *,
    module: str = ".",
    kind: str = "unit",
    report_snapshot: dict[str, tuple[int, int, str]] | None = None,
    observed_module: str | None = None,
) -> tuple[dict[str, int], list[str], set[tuple[str, str, bool]], int, int, int, int]:
    totals = {"total": 0, "failures": 0, "errors": 0, "skipped": 0}
    failed_tests: list[str] = []
    observed_tests: set[tuple[str, str, bool]] = set()
    unreadable_reports = 0
    invalid_reports = 0
    oversized_reports = 0
    resource_budget_exceeded = 0
    try:
        reports = _report_paths(project_dir, module=module, kind=kind)
    except _ReportBudgetExceeded:
        reports = []
        resource_budget_exceeded = 1
    observed_root = _module_root(project_dir, observed_module or module)
    report_dir_name = "failsafe-reports" if kind == "integration" else "surefire-reports"
    observed_report_dir = (observed_root / "target" / report_dir_name).resolve()
    total_snapshot_bytes = 0
    stale_fingerprint_bytes = 0
    total_testcases = 0
    total_nodes = 0
    for report in reports:
        previous = None
        try:
            stat = report.stat()
            if stat.st_size > _MAX_REPORT_BYTES:
                oversized_reports += 1
                continue
            if report_snapshot is not None:
                previous = report_snapshot.get(str(report.resolve()))
                if previous is not None and previous[:2] == (
                    stat.st_mtime_ns,
                    stat.st_size,
                ):
                    stale_fingerprint_bytes += stat.st_size
                    if stale_fingerprint_bytes > _MAX_TOTAL_REPORT_BYTES:
                        resource_budget_exceeded = 1
                        break
                    fingerprint = _report_fingerprint(report)
                    if previous[1:] == fingerprint[1:]:
                        continue
        except _ReportTooLarge:
            oversized_reports += 1
            continue
        except OSError:
            unreadable_reports += 1
            continue

        record_observation = report.parent.resolve() == observed_report_dir
        validated_copy: _ValidatedXmlCopy | None = None
        try:
            validated_copy = _validated_xml_copy(
                report,
                byte_budget=_MAX_TOTAL_REPORT_BYTES - total_snapshot_bytes,
            )
            total_snapshot_bytes += validated_copy.size
            if previous is not None and previous[1:] == (
                validated_copy.size,
                validated_copy.digest,
            ):
                validated_copy.stream.close()
                continue
            (
                counters,
                actual,
                observations,
                report_failures,
                testcase_count,
                node_count,
                _,
            ) = _stream_report(
                report,
                record_observation=record_observation,
                testcase_budget=_MAX_TESTCASES - total_testcases,
                node_budget=_MAX_XML_NODES - total_nodes,
                byte_budget=_MAX_TOTAL_REPORT_BYTES - total_snapshot_bytes,
                validated_copy=validated_copy,
            )
        except _ReportProcessingError as error:
            if validated_copy is None:
                total_snapshot_bytes += error.copied_size
            total_testcases += error.testcase_count
            total_nodes += error.node_count
            cause = error.cause
            if isinstance(cause, _ReportBudgetExceeded):
                resource_budget_exceeded = 1
                break
            if isinstance(cause, _ReportTooLarge):
                oversized_reports += 1
                continue
            if isinstance(cause, _InvalidReport):
                invalid_reports += 1
                continue
            if isinstance(
                cause, (_ForbiddenXml, _ReportChanged, ET.ParseError, OSError)
            ):
                unreadable_reports += 1
                continue
            raise
        total_testcases += testcase_count
        total_nodes += node_count
        if counters != actual:
            invalid_reports += 1
            continue
        for field in totals:
            totals[field] += counters[field]
        observed_tests.update(observations)
        remaining_failures = _MAX_FAILED_TESTS - len(failed_tests)
        if remaining_failures > 0:
            failed_tests.extend(report_failures[:remaining_failures])
    return (
        totals,
        failed_tests,
        observed_tests,
        unreadable_reports,
        invalid_reports,
        oversized_reports,
        resource_budget_exceeded,
    )


def _class_matches(class_name: str, pattern: str) -> bool:
    if "." in pattern:
        return fnmatch.fnmatchcase(class_name, pattern)
    return fnmatch.fnmatchcase(class_name.rsplit(".", 1)[-1], pattern)


def _selector_item_was_observed(
    class_pattern: str,
    method_patterns: list[str],
    observed_tests: set[tuple[str, str, bool]],
    *,
    include_skipped: bool,
) -> bool:
    matching_methods: set[str] = set()
    class_observed = False
    for class_name, method_name, skipped in observed_tests:
        if skipped and not include_skipped:
            continue
        if not _class_matches(class_name, class_pattern):
            continue
        class_observed = True
        matching_methods.update(
            {
                method_name,
                method_name.split("(", 1)[0],
                method_name.split("[", 1)[0],
            }
        )
    if not method_patterns:
        return class_observed
    return all(
        any(fnmatch.fnmatchcase(method_name, pattern) for method_name in matching_methods)
        for pattern in method_patterns
    )


def _selector_was_observed(
    selector: str,
    observed_tests: set[tuple[str, str, bool]],
) -> bool:
    required: list[tuple[bool, str, list[str]]] = []
    for item in selector.split(","):
        pattern = item.strip()
        if not pattern:
            continue
        excluded = pattern.startswith("!")
        pattern = pattern[1:] if excluded else pattern
        class_pattern, separator, method_expression = pattern.partition("#")
        class_pattern = class_pattern.removesuffix(".java").replace("/", ".")
        methods = method_expression.split("+") if separator else []
        required.append((excluded, class_pattern, [method for method in methods if method]))
    if not required:
        return bool(observed_tests)

    has_positive = False
    for excluded, class_pattern, method_patterns in required:
        observed = _selector_item_was_observed(
            class_pattern,
            method_patterns,
            observed_tests,
            include_skipped=excluded,
        )
        if excluded and observed:
            return False
        if not excluded:
            has_positive = True
            if not observed:
                return False
    return has_positive or bool(observed_tests)


def _preview(content: str, *, max_chars: int = _PREVIEW_CHARS) -> str:
    if len(content) <= max_chars:
        return content
    head = max_chars // 2
    tail = max_chars - head
    return content[:head] + "\n… [log preview truncated] …\n" + content[-tail:]


def build_verification_result(
    *,
    project_dir: Path,
    command: Sequence[str],
    raw_output: str,
    exit_code: int,
    elapsed_ms: int,
    log_dir: Path,
    report_snapshot: dict[str, tuple[int, int, str]] | None = None,
    module: str = ".",
    kind: str = "unit",
    expected_selector: str | None = None,
) -> dict[str, Any]:
    """Persist redacted output once and return a compact, structured result."""
    project_dir = Path(project_dir).resolve()
    log_dir = Path(log_dir).resolve()
    # A persisted verification log is a stricter safety boundary than ordinary
    # terminal display: redact assignment/config-shaped secrets and URL
    # credentials even if the user disabled display redaction.
    redacted_output = redact_sensitive_text(
        raw_output,
        force=True,
        code_file=False,
        redact_url_credentials=True,
    )
    log_dir.mkdir(parents=True, exist_ok=True)
    log_path = log_dir / f"hermes-maven-{int(time.time() * 1000)}.log"
    log_path.write_text(redacted_output, encoding="utf-8", newline="\n")
    (
        tests,
        failed_tests,
        observed_tests,
        unreadable_reports,
        invalid_reports,
        oversized_reports,
        resource_budget_exceeded,
    ) = _test_summary(
        project_dir,
        module=".",
        kind=kind,
        report_snapshot=report_snapshot,
        observed_module=module,
    )
    focused = any(
        str(argument).startswith(("-Dtest=", "-Dit.test="))
        for argument in command
    )
    verification_error = None
    status = "PASS" if exit_code == 0 else "FAIL"
    report_name = "Failsafe" if kind == "integration" else "Surefire"
    if resource_budget_exceeded:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"{freshness}{report_name} reports exceed resource budget"
    elif oversized_reports:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"{freshness}{report_name} reports exceed size limit"
    elif unreadable_reports:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"{freshness}{report_name} reports contain unreadable XML"
    elif invalid_reports:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"{freshness}{report_name} reports contain invalid counters"
    elif tests["failures"] or tests["errors"]:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"{freshness}{report_name} reports contain test failures"
    elif exit_code == 0 and expected_selector and not _selector_was_observed(
        expected_selector, observed_tests
    ):
        status = "FAIL"
        verification_error = (
            f"selected tests were not observed in fresh {report_name} reports"
        )
    elif exit_code == 0 and tests["total"] <= tests["skipped"]:
        status = "FAIL"
        freshness = "fresh " if report_snapshot is not None else ""
        verification_error = f"no executed tests were observed in {freshness}{report_name} reports"
    return {
        "status": status,
        "scope": "focused" if focused else "full",
        "module": module,
        "kind": kind,
        "command": list(command),
        "elapsed_ms": elapsed_ms,
        "tests": tests,
        "failed_tests": failed_tests,
        "verification_error": verification_error,
        "full_log": {
            "path": str(log_path),
            "redacted": True,
            "omitted_characters": len(redacted_output),
        },
        "preview": _preview(redacted_output),
    }


def render_envelope(result: dict[str, Any], *, max_chars: int = 4096) -> str:
    """Render a bounded, truthful status envelope while retaining the full-log path."""
    tests = result["tests"]
    full_log = result["full_log"]
    lines = [
        f"VERIFY: {result['status']}",
        f"Scope: {result['scope']}",
        f"Module: {result.get('module', '.')}",
        f"Kind: {result.get('kind', 'unit')}",
        f"Elapsed: {result['elapsed_ms']} ms",
        "Tests: total={total}; failures={failures}; errors={errors}; skipped={skipped}".format(**tests),
    ]
    if result["failed_tests"]:
        lines.append("Failed tests: " + ", ".join(result["failed_tests"]))
    if result.get("verification_error"):
        lines.append(f"Verification error: {result['verification_error']}")
    lines.extend(
        [
            f"Full redacted log: {full_log['path']}",
            f"Omitted from model context: {full_log['omitted_characters']} chars",
        ]
    )
    prefix = "\n".join(lines)
    if len(prefix) > max_chars:
        raise ValueError("max_chars is too small to retain the full-log retrieval path")
    remaining = max_chars - len(prefix)
    preview = result.get("preview", "")
    if preview and remaining > 32:
        return prefix + "\nPreview:\n" + preview[: max(0, remaining - len("\nPreview:\n"))]
    return prefix


def _default_command(
    project_dir: Path,
    test_selector: str | None,
    *,
    module: str = ".",
    kind: str = "unit",
) -> list[str]:
    if kind not in {"unit", "integration"}:
        raise ValueError(f"unsupported Maven test kind: {kind}")
    wrapper = project_dir / ("mvnw.cmd" if os.name == "nt" else "mvnw")
    command = [str(wrapper)]
    reactor_scoped = bool(module and module != ".")
    if reactor_scoped:
        command.extend(["-pl", module, "-am"])
    if test_selector:
        property_name = "it.test" if kind == "integration" else "test"
        command.append(f"-D{property_name}={test_selector}")
        if reactor_scoped:
            if kind == "integration":
                command.extend(
                    [
                        "-Dfailsafe.failIfNoSpecifiedTests=false",
                        "-Dit.failIfNoSpecifiedTests=false",
                    ]
                )
            else:
                command.append("-Dsurefire.failIfNoSpecifiedTests=false")
    command.append("verify" if kind == "integration" else "test")
    return command


def run_verification(
    project_dir: Path,
    *,
    test_selector: str | None,
    module: str = ".",
    kind: str = "unit",
    log_dir: Path,
) -> dict[str, Any]:
    project_dir = Path(project_dir).resolve()
    if not project_dir.is_dir():
        raise ValueError(f"project directory does not exist: {project_dir}")
    module = _validated_module(project_dir, module)
    command = _default_command(
        project_dir,
        test_selector,
        module=module,
        kind=kind,
    )
    if not Path(command[0]).is_file():
        raise ValueError(f"Maven wrapper does not exist: {command[0]}")
    report_snapshot = snapshot_test_reports(
        project_dir,
        module=".",
        kind=kind,
    )
    started = time.monotonic()
    completed = subprocess.run(
        command,
        cwd=project_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    elapsed_ms = round((time.monotonic() - started) * 1000)
    return build_verification_result(
        project_dir=project_dir,
        command=command,
        raw_output=completed.stdout or "",
        exit_code=completed.returncode,
        elapsed_ms=elapsed_ms,
        log_dir=log_dir,
        report_snapshot=report_snapshot,
        module=module,
        kind=kind,
        expected_selector=test_selector,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument(
        "--test",
        dest="test_selector",
        help="Comma-separated Surefire/Failsafe selector",
    )
    parser.add_argument(
        "--module",
        default=".",
        help="Maven reactor module path for -pl (default: reactor root)",
    )
    parser.add_argument(
        "--kind",
        choices=("unit", "integration"),
        default="unit",
        help="Use Surefire/test or Failsafe/verify (default: unit)",
    )
    parser.add_argument(
        "--log-dir",
        type=Path,
        default=Path(tempfile.gettempdir()) / "hermes-maven-verify",
        help="Directory for the full redacted log (default: OS temp directory)",
    )
    parser.add_argument("--max-chars", type=int, default=4096)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        result = run_verification(
            args.project,
            test_selector=args.test_selector,
            module=args.module,
            kind=args.kind,
            log_dir=args.log_dir,
        )
        print(render_envelope(result, max_chars=args.max_chars))
    except (OSError, ValueError) as exc:
        print(f"bounded_maven_verify: {exc}", file=sys.stderr)
        return 2
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
