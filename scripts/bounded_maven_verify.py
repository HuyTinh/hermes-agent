#!/usr/bin/env python
"""Run Maven with bounded model-facing output and a retrievable redacted log.

This opt-in pilot does not modify pom.xml or Hermes runtime behavior. It runs a
Maven wrapper, stores the complete secret-redacted combined output under an
explicit log directory, and renders a compact summary from Surefire XML reports.
"""

from __future__ import annotations

import argparse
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
_PREVIEW_CHARS = 160


def _surefire_summary(project_dir: Path) -> tuple[dict[str, int], list[str]]:
    totals = {"total": 0, "failures": 0, "errors": 0, "skipped": 0}
    failed_tests: list[str] = []
    reports_dir = project_dir / "target" / "surefire-reports"
    for report in sorted(reports_dir.glob("TEST-*.xml")) if reports_dir.exists() else ():
        try:
            root = ET.parse(report).getroot()
        except ET.ParseError:
            continue
        for field, attribute in (("total", "tests"), ("failures", "failures"), ("errors", "errors"), ("skipped", "skipped")):
            try:
                totals[field] += int(root.attrib.get(attribute, "0"))
            except ValueError:
                continue
        for case in root.findall(".//testcase"):
            if case.find("failure") is None and case.find("error") is None:
                continue
            class_name = case.attrib.get("classname", root.attrib.get("name", "unknown"))
            case_name = case.attrib.get("name", "unknown")
            failed_tests.append(f"{class_name}#{case_name}")
            if len(failed_tests) >= _MAX_FAILED_TESTS:
                return totals, failed_tests
    return totals, failed_tests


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
    tests, failed_tests = _surefire_summary(project_dir)
    focused = any(str(argument).startswith("-Dtest=") for argument in command)
    return {
        "status": "PASS" if exit_code == 0 else "FAIL",
        "scope": "focused" if focused else "full",
        "command": list(command),
        "elapsed_ms": elapsed_ms,
        "tests": tests,
        "failed_tests": failed_tests,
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
        f"Elapsed: {result['elapsed_ms']} ms",
        "Tests: total={total}; failures={failures}; errors={errors}; skipped={skipped}".format(**tests),
    ]
    if result["failed_tests"]:
        lines.append("Failed tests: " + ", ".join(result["failed_tests"]))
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


def _default_command(project_dir: Path, test_selector: str | None) -> list[str]:
    wrapper = project_dir / ("mvnw.cmd" if os.name == "nt" else "mvnw")
    command = [str(wrapper)]
    if test_selector:
        command.append(f"-Dtest={test_selector}")
    command.append("test")
    return command


def run_verification(project_dir: Path, *, test_selector: str | None, log_dir: Path) -> dict[str, Any]:
    project_dir = Path(project_dir).resolve()
    command = _default_command(project_dir, test_selector)
    if not project_dir.is_dir():
        raise ValueError(f"project directory does not exist: {project_dir}")
    if not Path(command[0]).is_file():
        raise ValueError(f"Maven wrapper does not exist: {command[0]}")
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
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--test", dest="test_selector", help="Comma-separated Surefire -Dtest selector")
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
        result = run_verification(args.project, test_selector=args.test_selector, log_dir=args.log_dir)
        print(render_envelope(result, max_chars=args.max_chars))
    except (OSError, ValueError) as exc:
        print(f"bounded_maven_verify: {exc}", file=sys.stderr)
        return 2
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
