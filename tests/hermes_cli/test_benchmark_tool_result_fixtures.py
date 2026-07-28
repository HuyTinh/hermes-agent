"""Private, synthetic fixture boundary for the lite benchmark child."""

from hermes_cli.benchmark_tool_result_fixtures import apply_fixture_variant


def test_lite_fixture_preserves_canonical_and_adds_only_derived_sidecar():
    baseline = apply_fixture_variant("oversized_success", "baseline")
    candidate = apply_fixture_variant("oversized_success", "lite")

    assert baseline["canonical"] == candidate["canonical"]
    assert "api_content" not in baseline
    assert candidate["api_content"] != candidate["canonical"]
    assert baseline["quality_passed"] is True
    assert candidate["quality_passed"] is True


def test_unknown_fixture_fails_closed():
    assert apply_fixture_variant("not-allowlisted", "lite")["quality_passed"] is False
