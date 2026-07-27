"""Pure, fail-closed contracts for future tool-result reduction.

This module is deliberately not wired into dispatch, persistence, providers, or
configuration. Its only responsibility is to classify immutable protected
substrings and validate any future derived candidate against them.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Literal


_KNOWN_TOOL_NAMES = frozenset({"terminal", "read_file", "skill_view"})
_URL = re.compile(r"https?://[^\s<>`]+")
_PATH = re.compile(r"(?:[A-Za-z]:\\(?:[^\\\s]+\\)*[^\\\s]+|/(?:[^\s/]+/)*[^\s/]+)")
_HASH_OR_ID = re.compile(
    r"\b(?:[a-fA-F0-9]{7,64}|[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}|(?:call|toolu|req)_[A-Za-z0-9_-]+)\b"
)
_COMMAND = re.compile(
    r"(?m)^(?:[$#>]\s+|(?:git|python|pytest|npm|pnpm|yarn|uv|pip|docker|kubectl|hermes)\b).+$"
)
_NUMBER_UNIT = re.compile(r"\b(?:\d+(?:\.\d+)?)\s*(?:ms|s|MiB|MB|GiB|GB|KiB|KB|%|px)\b")
_NUMBER = re.compile(r"\b\d+(?:\.\d+)?\b")
_EXIT_MARKER = re.compile(r"\bexit\s+code\s*[:=]?\s*\d+\b", re.IGNORECASE)
_ERROR_MARKER = re.compile(r"\b(?:ERROR|FATAL|Exception|Traceback|FAILED)\b")
_LITE_TERMINAL_TOOL = "terminal"


@dataclass(frozen=True)
class ProtectedSpan:
    """A half-open range whose source substring must be copied unchanged."""

    start: int
    end: int
    kind: str


@dataclass(frozen=True)
class ScanResult:
    spans: tuple[ProtectedSpan, ...]
    bypassed: bool = False
    reason: str | None = None

    def protected_texts(self, content: str) -> tuple[str, ...]:
        """Return source substrings exactly as the scanner observed them."""
        return tuple(content[span.start : span.end] for span in self.spans)


@dataclass(frozen=True)
class ReductionOutcome:
    content: object
    mode: str
    bypassed: bool
    reason: str | None
    scan: ScanResult


def _overlaps(span: ProtectedSpan, spans: list[ProtectedSpan]) -> bool:
    return any(span.start < other.end and other.start < span.end for other in spans)


def _add_match(spans: list[ProtectedSpan], start: int, end: int, kind: str) -> None:
    candidate = ProtectedSpan(start, end, kind)
    if not _overlaps(candidate, spans):
        spans.append(candidate)


def _scan_fences(content: str, spans: list[ProtectedSpan]) -> str | None:
    """Protect complete fences and reject every unmatched opening fence."""
    offset = 0
    opening: tuple[str, int, int] | None = None
    for line in content.splitlines(keepends=True):
        stripped = line.rstrip("\r\n")
        if opening is None:
            match = re.match(r"(?P<char>`|~)(?P=char){2,}", stripped)
            if match:
                opening = (match.group("char"), len(match.group(0)), offset)
        else:
            char, minimum, start = opening
            if re.fullmatch(re.escape(char) + "{" + str(minimum) + ",}[ \t]*", stripped):
                _add_match(spans, start, offset + len(stripped), "fenced_code")
                opening = None
        offset += len(line)
    return "unclosed_fence" if opening is not None else None


def _scan_persisted_output(content: str, spans: list[ProtectedSpan]) -> str | None:
    """Protect complete envelopes and reject every unmatched tag."""
    opening = "<persisted-output>"
    closing = "</persisted-output>"
    cursor = 0
    while cursor < len(content):
        next_open = content.find(opening, cursor)
        next_close = content.find(closing, cursor)
        if next_close >= 0 and (next_open < 0 or next_close < next_open):
            return "unmatched_persisted_output_close"
        if next_open < 0:
            return None
        end = content.find(closing, next_open + len(opening))
        if end < 0:
            return "unclosed_persisted_output"
        _add_match(spans, next_open, end + len(closing), "persisted_output")
        cursor = end + len(closing)
    return None


def _scan_inline_code(
    content: str, spans: list[ProtectedSpan], ignored_ranges: tuple[tuple[int, int], ...]
) -> bool:
    """Protect complete inline code and detect unmatched delimiters outside ANSI.

    ANSI is lexed first, so a final byte such as ``ESC SP ` `` is never treated
    as Markdown punctuation. Existing fenced/enveloped spans are also skipped.
    """
    index = 0
    opener: int | None = None
    while index < len(content):
        ansi_end = next((end for start, end in ignored_ranges if start <= index < end), None)
        if ansi_end is not None:
            index = ansi_end
            continue
        protected_end = next((span.end for span in spans if span.start <= index < span.end), None)
        if protected_end is not None:
            index = protected_end
            continue
        if content[index] == "`":
            backslashes = 0
            probe = index - 1
            while probe >= 0 and content[probe] == "\\":
                backslashes += 1
                probe -= 1
            if backslashes % 2 == 0:
                if opener is None:
                    opener = index
                else:
                    if opener + 1 < index and "\n" not in content[opener + 1 : index]:
                        _add_match(spans, opener, index + 1, "inline_code")
                    opener = None
        index += 1
    return opener is not None


def _scan_ansi_sequences(content: str) -> tuple[tuple[tuple[int, int], ...], str | None]:
    """Lex complete CSI, OSC, and two-byte generic ANSI escapes.

    A raw ESC is valid only when it begins a complete recognized sequence.
    CSI and OSC introducers are handled before generic two-byte escapes so a
    bare ``ESC [`` / ``ESC ]`` cannot be accepted as a generic sequence.
    """
    ranges: list[tuple[int, int]] = []
    index = 0
    while index < len(content):
        if content[index] != "\x1b":
            index += 1
            continue

        start = index
        index += 1
        if index == len(content):
            return (), "malformed_ansi"

        introducer = content[index]
        if introducer == "[":
            index += 1
            while index < len(content) and "0" <= content[index] <= "?":
                index += 1
            while index < len(content) and " " <= content[index] <= "/":
                index += 1
            if index == len(content) or not ("@" <= content[index] <= "~"):
                return (), "malformed_ansi"
            index += 1
        elif introducer == "]":
            index += 1
            while index < len(content):
                if content[index] == "\x07":
                    index += 1
                    break
                if content[index] == "\x1b":
                    if index + 1 < len(content) and content[index + 1] == "\\":
                        index += 2
                        break
                    return (), "malformed_ansi"
                index += 1
            else:
                return (), "malformed_ansi"
        # Match ansi_strip.py's generic ECMA-48 branches: nF sequences have
        # one or more intermediates followed by a final byte, while Fp/Fe/Fs
        # sequences are a single final byte. CSI and OSC remain special cases
        # above so incomplete introducers cannot be accepted generically.
        elif " " <= introducer <= "/":
            index += 1
            while index < len(content) and " " <= content[index] <= "/":
                index += 1
            if index == len(content) or not ("0" <= content[index] <= "~"):
                return (), "malformed_ansi"
            index += 1
        elif "0" <= introducer <= "~":
            index += 1
        else:
            return (), "malformed_ansi"

        ranges.append((start, index))
    return tuple(ranges), None


def _in_ranges(index: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(start <= index < end for start, end in ranges)


def _overlaps_ranges(start: int, end: int, ranges: tuple[tuple[int, int], ...]) -> bool:
    return any(start < range_end and range_start < end for range_start, range_end in ranges)


def _scan_json(
    content: str, spans: list[ProtectedSpan], ignored_ranges: tuple[tuple[int, int], ...] = ()
) -> str | None:
    """Protect parser-verified JSON; fail closed for every exposed delimiter.

    A valid JSON value is protected as a whole. Therefore any remaining JSON
    delimiter outside an existing protected span is either a new value opening
    that must parse, or an unmatched/misordered closer and is ambiguous.
    """
    decoder = json.JSONDecoder()
    for index, char in enumerate(content):
        if _in_ranges(index, ignored_ranges) or _overlaps(ProtectedSpan(index, index + 1, ""), spans):
            continue
        if char in "}]":
            return "ambiguous_json"
        if char not in "[{":
            continue
        try:
            _value, end = decoder.raw_decode(content[index:])
        except json.JSONDecodeError:
            return "ambiguous_json"
        _add_match(spans, index, index + end, "json")
    return None


def scan_protected_spans(content: object, *, tool_name: str | None = None) -> ScanResult:
    """Classify protected text, bypassing whenever boundaries are uncertain.

    No input is modified, no filesystem/network/process operation occurs, and
    all accepted spans refer directly to indexes in the supplied ``content``.
    """
    if not isinstance(content, str):
        return ScanResult((), True, "non_text")
    if tool_name is not None and tool_name not in _KNOWN_TOOL_NAMES:
        return ScanResult((), True, "unknown_tool")
    spans: list[ProtectedSpan] = []
    ambiguous = _scan_fences(content, spans)
    if ambiguous:
        return ScanResult((), True, ambiguous)
    ambiguous = _scan_persisted_output(content, spans)
    if ambiguous:
        return ScanResult((), True, ambiguous)
    ansi_ranges, ambiguous = _scan_ansi_sequences(content)
    if ambiguous:
        return ScanResult((), True, ambiguous)
    if _scan_inline_code(content, spans, ansi_ranges):
        return ScanResult((), True, "unclosed_inline_code")

    ambiguous = _scan_json(content, spans, ansi_ranges)
    if ambiguous:
        return ScanResult((), True, ambiguous)

    for regex, kind in (
        (_COMMAND, "command"),
        (_URL, "url"),
        (_PATH, "path"),
        (_HASH_OR_ID, "hash_or_id"),
        (_NUMBER_UNIT, "number_unit"),
        (_EXIT_MARKER, "exit_marker"),
        (_ERROR_MARKER, "error_marker"),
        (_NUMBER, "number"),
    ):
        for match in regex.finditer(content):
            if _overlaps_ranges(match.start(), match.end(), ansi_ranges):
                continue
            _add_match(spans, match.start(), match.end(), kind)

    spans.sort(key=lambda span: span.start)
    return ScanResult(tuple(spans))


def _line_touches_protected_span(start: int, end: int, spans: tuple[ProtectedSpan, ...]) -> bool:
    """Return whether the half-open line range intersects any protected span."""
    return any(start < span.end and span.start < end for span in spans)


def _lite_omission_marker(omitted_count: int, line_ending: str) -> str:
    """Return the sole deterministic marker used for a duplicate-line run."""
    return f"[tool-output-lite: {omitted_count} duplicate unprotected lines omitted]{line_ending}"


def _remove_ansi_ranges(line: str, offset: int, ansi_ranges: tuple[tuple[int, int], ...]) -> str:
    """Drop complete ANSI ranges overlapping this source line."""
    end = offset + len(line)
    pieces: list[str] = []
    cursor = offset
    for start, range_end in ansi_ranges:
        if range_end <= offset or end <= start:
            continue
        overlap_start = max(start, offset)
        overlap_end = min(range_end, end)
        pieces.append(line[cursor - offset : overlap_start - offset])
        cursor = overlap_end
    pieces.append(line[cursor - offset :])
    return "".join(pieces)


def _reduce_lite_terminal(
    content: str, scan: ScanResult, ansi_ranges: tuple[tuple[int, int], ...]
) -> str:
    """Apply P2's two line-safe terminal transforms without touching spans."""
    lines = content.splitlines(keepends=True)
    rendered: list[tuple[str, bool]] = []
    offset = 0
    for line in lines:
        end = offset + len(line)
        protected = _line_touches_protected_span(offset, end, scan.spans)
        rendered.append((line if protected else _remove_ansi_ranges(line, offset, ansi_ranges), protected))
        offset = end

    output: list[str] = []
    index = 0
    while index < len(rendered):
        line, protected = rendered[index]
        if protected:
            output.append(line)
            index += 1
            continue

        run_end = index + 1
        while (
            run_end < len(rendered)
            and not rendered[run_end][1]
            and rendered[run_end][0] == line
        ):
            run_end += 1
        output.append(line)
        omitted_count = run_end - index - 1
        if omitted_count:
            line_ending = "\r\n" if line.endswith("\r\n") else "\r" if line.endswith("\r") else "\n"
            if not line.endswith(("\n", "\r")):
                output.append("\n")
                line_ending = ""
            output.append(_lite_omission_marker(omitted_count, line_ending))
        index = run_end
    return "".join(output)


def reduce_tool_result(
    content: object, *, mode: Literal["off", "lite"] = "off", tool_name: str | None = None
) -> ReductionOutcome:
    """Return a pure disabled outcome or a fail-closed terminal-only lite result.

    ``lite`` is intentionally not integrated with any runtime surface. It can
    reduce only scanner-approved terminal text; every other input returns the
    canonical object unchanged with a deterministic bypass reason.
    """
    if mode not in {"off", "lite"}:
        raise ValueError("supported reduction modes are 'off' and 'lite'")
    scan = scan_protected_spans(content, tool_name=tool_name)
    if mode == "off":
        return ReductionOutcome(content, mode, True, "disabled", scan)
    if scan.bypassed:
        return ReductionOutcome(content, mode, True, scan.reason, scan)
    if tool_name != _LITE_TERMINAL_TOOL:
        return ReductionOutcome(content, mode, True, "unsupported_tool", scan)

    # The scanner's non-bypassed contract proves this narrow cast is sound.
    assert isinstance(content, str)
    ansi_ranges, ambiguous = _scan_ansi_sequences(content)
    assert ambiguous is None
    candidate = _reduce_lite_terminal(content, scan, ansi_ranges)
    if not validate_candidate(content, candidate, scan):
        return ReductionOutcome(content, mode, True, "validation_failed", scan)
    return ReductionOutcome(candidate, mode, False, None, scan)


def validate_candidate(canonical: str, candidate: str, scan: ScanResult) -> bool:
    """Require protected source substrings with exact multiplicity and order."""
    if scan.bypassed or not isinstance(canonical, str) or not isinstance(candidate, str):
        return False
    expected_scan = scan_protected_spans(canonical)
    if expected_scan.bypassed or scan != expected_scan:
        return False
    protected_texts = [canonical[span.start : span.end] for span in scan.spans]
    for protected in set(protected_texts):
        if candidate.count(protected) != protected_texts.count(protected):
            return False

    cursor = 0
    for protected in protected_texts:
        position = candidate.find(protected, cursor)
        if position < cursor:
            return False
        cursor = position + len(protected)
    return True
