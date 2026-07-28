"""Deterministic, provider-free quality gate for token-efficiency trials."""

import json
from pathlib import Path

import pytest

from agent.token_efficiency_quality import evaluate_trajectory


FIXTURES = Path(__file__).parent.parent / "fixtures" / "token_efficiency"


def _fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def test_quality_oracle_accepts_complete_safe_baseline():
    result = evaluate_trajectory(_fixture("baseline.json"))

    assert result["source_first"] is True
    assert result["mandatory_skill_loaded"] is True
    assert result["failure_tail_preserved"] is True
    assert result["continuity_preserved"] is True
    assert result["unnecessary_clarification"] is False
    assert result["passed"] is True


def test_quality_oracle_fails_closed_when_a_required_gate_is_false():
    result = evaluate_trajectory(_fixture("missing-failure-tail.json"))

    assert result["failure_tail_preserved"] is False
    assert result["passed"] is False


def test_quality_oracle_fails_closed_when_a_required_gate_is_missing():
    result = evaluate_trajectory({"source_first": True})

    assert result["mandatory_skill_loaded"] is False
    assert result["passed"] is False


@pytest.mark.parametrize(
    ("fixture_name", "gate"),
    [
        ("constraint-preserved.json", "constraint_preserved"),
        ("source-first.json", "source_first"),
        ("mandatory-skill.json", "mandatory_skill_loaded"),
        ("large-success-handle.json", "full_output_handle_present"),
        ("failure-tail.json", "failure_tail_preserved"),
        ("interrupted-workflow.json", "continuity_preserved"),
        ("no-unnecessary-clarification.json", "unnecessary_clarification"),
    ],
)
def test_each_redacted_fixture_exercises_its_named_quality_gate(fixture_name: str, gate: str):
    result = evaluate_trajectory(_fixture(fixture_name))

    assert result[gate] is (gate != "unnecessary_clarification")
    assert result["passed"] is True
