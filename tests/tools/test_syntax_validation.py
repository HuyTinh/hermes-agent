"""Behavior tests for Tree-sitter patch candidate validation."""

from tools.syntax_validation import validate_syntax


def test_invalid_python_candidate_reports_parse_error():
    result = validate_syntax("example.py", "def broken(:\n")

    assert result.status == "invalid"
    assert result.language == "python"
    assert result.line == 1
    assert result.diagnostic
