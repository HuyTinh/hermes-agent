"""Contracts for the future tool-output-lite protected-span boundary.

This module intentionally tests only pure scanning and validation.  It does
not enable a reducer or touch runtime/persistence surfaces.
"""

from __future__ import annotations

import pytest


def test_off_outcome_is_byte_identical_and_has_no_protected_span_loss():
    from agent.tool_result_reduction import reduce_tool_result

    content = "before\n```python\nprint('exact')\n```\nafter\n"

    outcome = reduce_tool_result(content, mode="off")

    assert outcome.content == content
    assert isinstance(outcome.content, str)
    assert outcome.content.encode("utf-8") == content.encode("utf-8")
    assert outcome.mode == "off"
    assert outcome.bypassed is True
    assert outcome.reason == "disabled"
    assert outcome.scan.protected_texts(content) == ("```python\nprint('exact')\n```",)


def test_scanner_preserves_every_recognized_protected_span_in_source_order():
    from agent.tool_result_reduction import scan_protected_spans, validate_candidate

    content = (
        "git status --short\n"
        "inline `--exact-flag` and https://example.test/a?x=1\n"
        "{\"id\": \"call_Ab9\", \"value\": 12.5}\n"
        "path /tmp/build/output.log and C:\\work\\app.py\n"
        "commit deadbeef, took 12.5 MiB; exit code 1: ERROR\n"
        "<persisted-output>handle: full-output-123</persisted-output>\n"
        "```json\n{\"do_not\": \"rewrite\"}\n```\n"
    )

    scan = scan_protected_spans(content, tool_name="terminal")

    assert not scan.bypassed
    assert scan.protected_texts(content) == (
        "git status --short",
        "`--exact-flag`",
        "https://example.test/a?x=1",
        '{"id": "call_Ab9", "value": 12.5}',
        "/tmp/build/output.log",
        "C:\\work\\app.py",
        "deadbeef",
        "12.5 MiB",
        "exit code 1",
        "ERROR",
        "<persisted-output>handle: full-output-123</persisted-output>",
        "```json\n{\"do_not\": \"rewrite\"}\n```",
    )
    assert validate_candidate(content, "summary\n" + content + "\nend", scan)
    assert not validate_candidate(content, content.replace("deadbeef", "cafebabe"), scan)


def test_validator_preserves_repeated_protected_values_in_order():
    from agent.tool_result_reduction import scan_protected_spans, validate_candidate

    canonical = "ERROR first\nERROR second\n"
    scan = scan_protected_spans(canonical, tool_name="terminal")

    assert validate_candidate(canonical, "prefix\n" + canonical + "suffix", scan)
    assert not validate_candidate(canonical, "ERROR second\n", scan)


def test_ambiguous_or_unknown_input_fails_closed_without_io(monkeypatch):
    from agent.tool_result_reduction import scan_protected_spans

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("scanner must not perform I/O")

    monkeypatch.setattr("builtins.open", fail_if_called)

    malformed = scan_protected_spans('{"unfinished": ', tool_name="terminal")
    unknown = scan_protected_spans("ordinary text", tool_name="unregistered_plugin")
    unclosed_envelope = scan_protected_spans("<persisted-output>handle", tool_name="read_file")

    assert malformed.bypassed and malformed.reason == "ambiguous_json"
    assert unknown.bypassed and unknown.reason == "unknown_tool"
    assert unclosed_envelope.bypassed and unclosed_envelope.reason == "unclosed_persisted_output"


def test_scanner_bypasses_when_an_unclosed_fence_follows_a_closed_fence():
    from agent.tool_result_reduction import scan_protected_spans

    scan = scan_protected_spans("```txt\nclosed\n```\n```txt\nunclosed\n", tool_name="terminal")

    assert scan.bypassed
    assert scan.reason == "unclosed_fence"


def test_scanner_bypasses_when_an_unclosed_persisted_output_follows_a_closed_envelope():
    from agent.tool_result_reduction import scan_protected_spans

    scan = scan_protected_spans(
        "<persisted-output>closed</persisted-output>\n<persisted-output>unclosed",
        tool_name="read_file",
    )

    assert scan.bypassed
    assert scan.reason == "unclosed_persisted_output"


def test_scanner_bypasses_when_unclosed_inline_code_follows_a_valid_fence():
    from agent.tool_result_reduction import scan_protected_spans

    scan = scan_protected_spans("```txt\nclosed\n```\nthen `unclosed", tool_name="terminal")

    assert scan.bypassed
    assert scan.reason == "unclosed_inline_code"


def test_scanner_protects_plain_numeric_literals():
    from agent.tool_result_reduction import scan_protected_spans, validate_candidate

    canonical = "retried 3 times; status 200; ratio 12.5\n"
    scan = scan_protected_spans(canonical, tool_name="terminal")

    assert not scan.bypassed
    assert scan.protected_texts(canonical) == ("3", "200", "12.5")
    assert not validate_candidate(canonical, "retried 4 times; status 201; ratio 12.6\n", scan)


def test_scanner_bypasses_for_unmatched_or_misordered_json_closers_outside_protected_spans():
    from agent.tool_result_reduction import scan_protected_spans

    for suffix in ("}", "]", "}]", "]}", "[}", "{]"):
        scan = scan_protected_spans('{"ok": 1}' + suffix, tool_name="terminal")

        assert scan.bypassed
        assert scan.reason == "ambiguous_json"


def test_scanner_bypasses_for_bounded_unbalanced_json_delimiter_suffixes():
    from itertools import product

    from agent.tool_result_reduction import scan_protected_spans

    def is_balanced(delimiters: str) -> bool:
        expected_close = {"{": "}", "[": "]"}
        stack: list[str] = []
        for delimiter in delimiters:
            if delimiter in expected_close:
                stack.append(expected_close[delimiter])
            elif not stack or delimiter != stack.pop():
                return False
        return not stack

    for length in range(1, 5):
        for delimiters in map("".join, product("{}[]", repeat=length)):
            if not is_balanced(delimiters):
                scan = scan_protected_spans('{"ok": 1}' + delimiters, tool_name="terminal")
                assert scan.bypassed, delimiters
                assert scan.reason == "ambiguous_json"


def test_json_delimiters_inside_existing_protected_spans_do_not_bypass():
    from agent.tool_result_reduction import scan_protected_spans

    content = "```text\n}]\n```\n<persisted-output>}]</persisted-output>\n"
    scan = scan_protected_spans(content, tool_name="terminal")

    assert not scan.bypassed


def test_validator_rejects_a_forged_empty_scan_for_protected_canonical_text():
    from agent.tool_result_reduction import ScanResult, validate_candidate

    canonical = "run `--exact-flag` with status 200\n"

    assert not validate_candidate(canonical, "summary only", ScanResult(()))


# P2: pure, deterministic terminal-only lite reduction.  These tests intentionally
# keep runtime, persistence, providers, and configuration out of scope.
def test_lite_strips_ansi_only_from_entirely_unprotected_terminal_lines():
    from agent.tool_result_reduction import reduce_tool_result

    content = "\x1b[1;31mplain status\x1b[0m\nERROR \x1b[1;31mkeep-exact\x1b[0m\n"

    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert outcome.content == "plain status\nERROR \x1b[1;31mkeep-exact\x1b[0m\n"
    assert outcome.mode == "lite"
    assert not outcome.bypassed
    assert outcome.reason is None


def test_lite_excludes_complete_ansi_ranges_from_generic_protected_token_scanners():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    content = "\x1b[1;31mplain status\x1b[0m\n"

    scan = scan_protected_spans(content, tool_name="terminal")
    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert scan.protected_texts(content) == ()
    assert outcome.content == "plain status\n"
    assert not outcome.bypassed


def test_lite_fails_closed_for_incomplete_or_malformed_ansi_sequences():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    for content in ("\x1b[", "\x1b]unterminated", "\x1b]title\x1bX"):
        scan = scan_protected_spans(content, tool_name="terminal")
        outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

        assert scan.bypassed, repr(content)
        assert scan.reason == "malformed_ansi"
        assert outcome.content == content
        assert outcome.bypassed
        assert outcome.reason == "malformed_ansi"


def test_lite_strips_a_complete_two_byte_generic_ansi_escape():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    content = "\x1bXplain\n"

    scan = scan_protected_spans(content, tool_name="terminal")
    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert not scan.bypassed
    assert scan.protected_texts(content) == ()
    assert outcome.content == "plain\n"
    assert not outcome.bypassed


@pytest.mark.parametrize(
    "intermediate",
    tuple(chr(code) for code in range(ord(" "), ord("/") + 1)),
    ids=lambda intermediate: f"0x{ord(intermediate):02x}",
)
def test_lite_lexes_every_complete_nF_ansi_sequence_ending_in_backtick_before_inline_code(
    intermediate: str,
):
    """All 16 ECMA-48 nF intermediates may legally precede a backtick final."""
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    content = f"plain \x1b{intermediate}`\n"

    scan = scan_protected_spans(content, tool_name="terminal")
    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert not scan.bypassed
    assert scan.protected_texts(content) == ()
    assert outcome.content == "plain \n"
    assert not outcome.bypassed


def test_inline_code_outside_complete_ansi_remains_protected():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    content = "\x1b `prefix `code` suffix\n"

    scan = scan_protected_spans(content, tool_name="terminal")
    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert not scan.bypassed
    assert scan.protected_texts(content) == ("`code`",)
    assert outcome.content == content
    assert not outcome.bypassed


@pytest.mark.parametrize("invalid_final", ("\x7f", "\x1f"), ids=("above-final-range", "below-final-range"))
def test_lite_fails_closed_for_malformed_nF_neighbors_before_inline_code(invalid_final: str):
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    content = f"plain \x1b {invalid_final}`\n"

    scan = scan_protected_spans(content, tool_name="terminal")
    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert scan.bypassed
    assert scan.reason == "malformed_ansi"
    assert outcome.content == content
    assert outcome.bypassed
    assert outcome.reason == "malformed_ansi"


def test_lite_strips_complete_legacy_generic_ansi_escapes():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    for legacy_escape in ("\x1b7", "\x1b8", "\x1b=", "\x1b>", "\x1bc"):
        content = f"{legacy_escape}plain\n"

        scan = scan_protected_spans(content, tool_name="terminal")
        outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

        assert not scan.bypassed, repr(legacy_escape)
        assert scan.protected_texts(content) == ()
        assert outcome.content == "plain\n"
        assert not outcome.bypassed


def test_lite_fails_closed_for_incomplete_legacy_generic_ansi_escapes():
    from agent.tool_result_reduction import reduce_tool_result, scan_protected_spans

    for content in ("\x1b", "\x1b ", "\x1b(", "\x1b[", "\x1b]", "\x1b]title\x1bX"):
        scan = scan_protected_spans(content, tool_name="terminal")
        outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

        assert scan.bypassed, repr(content)
        assert scan.reason == "malformed_ansi"
        assert outcome.content == content
        assert outcome.bypassed
        assert outcome.reason == "malformed_ansi"


def test_lite_duplicate_marker_preserves_bare_cr_termination():
    from agent.tool_result_reduction import reduce_tool_result

    content = "progress\rprogress\rprogress\r"

    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert outcome.content == (
        "progress\r"
        "[tool-output-lite: 2 duplicate unprotected lines omitted]\r"
    )
    assert isinstance(outcome.content, str)
    assert "\n" not in outcome.content
    assert not outcome.bypassed


def test_lite_collapses_only_exact_consecutive_duplicate_unprotected_lines():
    from agent.tool_result_reduction import reduce_tool_result

    content = "progress\nprogress\nprogress\nnext\nprogress\n"

    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert outcome.content == (
        "progress\n"
        "[tool-output-lite: 2 duplicate unprotected lines omitted]\n"
        "next\n"
        "progress\n"
    )
    assert not outcome.bypassed


def test_lite_preserves_error_and_other_protected_lines_exactly():
    from agent.tool_result_reduction import reduce_tool_result

    content = (
        "ERROR retry failed\n"
        "ERROR retry failed\n"
        "path /tmp/exact.log\n"
        "path /tmp/exact.log\n"
        "plain\n"
        "plain\n"
    )

    outcome = reduce_tool_result(content, mode="lite", tool_name="terminal")

    assert outcome.content == (
        "ERROR retry failed\n"
        "ERROR retry failed\n"
        "path /tmp/exact.log\n"
        "path /tmp/exact.log\n"
        "plain\n"
        "[tool-output-lite: 1 duplicate unprotected lines omitted]\n"
    )


def test_lite_fails_closed_for_unknown_malformed_nontext_and_unsupported_tools(monkeypatch):
    from agent.tool_result_reduction import reduce_tool_result

    def fail_if_called(*_args, **_kwargs):
        raise AssertionError("reducer must not perform I/O")

    monkeypatch.setattr("builtins.open", fail_if_called)
    cases = (
        ("ordinary\nordinary\n", "unregistered_plugin", "unknown_tool"),
        ('{"unfinished": ', "terminal", "ambiguous_json"),
        (b"ordinary\nordinary\n", "terminal", "non_text"),
        ("ordinary\nordinary\n", "read_file", "unsupported_tool"),
    )

    for content, tool_name, reason in cases:
        outcome = reduce_tool_result(content, mode="lite", tool_name=tool_name)
        assert outcome.content == content
        assert outcome.bypassed
        assert outcome.reason == reason


def test_off_remains_byte_identical_for_terminal_content():
    from agent.tool_result_reduction import reduce_tool_result

    content = "\x1b[32mplain\x1b[0m\nplain\nplain\n"

    outcome = reduce_tool_result(content, mode="off", tool_name="terminal")

    assert outcome.content == content
    assert isinstance(outcome.content, str)
    assert outcome.content.encode() == content.encode()
    assert outcome.bypassed
    assert outcome.reason == "disabled"
