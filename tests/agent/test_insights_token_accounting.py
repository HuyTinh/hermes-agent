"""Public token-accounting contract for InsightsEngine."""

from unittest.mock import MagicMock

from agent.insights import InsightsEngine


def test_overview_exposes_auditable_token_buckets_and_formula():
    engine = InsightsEngine(MagicMock())
    overview = engine._compute_overview(
        [
            {
                "input_tokens": 100,
                "output_tokens": 20,
                "cache_read_tokens": 900,
                "cache_write_tokens": 50,
            }
        ],
        {},
    )

    assert overview["fresh_input_tokens"] == 100
    assert overview["output_tokens"] == 20
    assert overview["cache_read_tokens"] == 900
    assert overview["cache_write_tokens"] == 50
    assert overview["total_tokens"] == 1070
    assert overview["total_tokens_formula"] == (
        "fresh_input_tokens + output_tokens + cache_read_tokens + "
        "cache_write_tokens"
    )


def test_terminal_format_labels_all_token_buckets():
    engine = InsightsEngine(MagicMock())
    report = {
        "empty": False,
        "days": 1,
        "overview": {
            "total_sessions": 1,
            "total_messages": 1,
            "total_tool_calls": 0,
            "user_messages": 1,
            "fresh_input_tokens": 100,
            "total_input_tokens": 100,
            "total_output_tokens": 20,
            "total_cache_read_tokens": 900,
            "total_cache_write_tokens": 50,
            "total_tokens": 1070,
            "total_hours": 0,
            "avg_messages_per_session": 1,
        },
        "models": [],
        "platforms": [],
        "tools": [],
        "skills": {},
        "activity": {},
        "top_sessions": [],
    }

    text = engine.format_terminal(report)
    for label in ("Fresh input:", "Output:", "Cache read:", "Cache write:", "Total (all buckets):"):
        assert label in text
