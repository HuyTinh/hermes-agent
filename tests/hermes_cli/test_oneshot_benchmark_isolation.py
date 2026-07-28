"""Internal benchmark-child isolation contract tests."""

from hermes_cli.oneshot import (
    _benchmark_child_runtime,
    _run_agent,
    run_internal_benchmark_child,
)


def test_benchmark_child_uses_no_session_store_and_empty_toolset():
    session_db, toolsets = _benchmark_child_runtime(
        benchmark_child=True,
        session_db=object(),
        toolsets=["terminal", "web"],
    )

    assert session_db is None
    assert toolsets == []


def test_normal_oneshot_keeps_its_existing_runtime_inputs():
    session = object()
    toolsets = ["terminal"]

    actual_session, actual_toolsets = _benchmark_child_runtime(
        benchmark_child=False,
        session_db=session,
        toolsets=toolsets,
    )

    assert actual_session is session
    assert actual_toolsets is toolsets


def test_benchmark_child_applies_privacy_flags_before_conversation(monkeypatch):
    captured = {}

    class FakeAgent:
        def __init__(self, **kwargs):
            captured["kwargs"] = kwargs

        def run_conversation(self, prompt, conversation_history=None):
            captured["conversation_history"] = conversation_history
            captured["persist_disabled_at_run"] = self._persist_disabled
            return {"final_response": "ok"}

        def shutdown_memory_provider(self, *args):
            return None

        def close(self):
            return None

    import run_agent

    monkeypatch.setattr(run_agent, "AIAgent", FakeAgent)
    monkeypatch.setattr(
        "hermes_cli.oneshot._create_session_db_for_oneshot",
        lambda: (_ for _ in ()).throw(AssertionError("must not open state.db")),
    )
    monkeypatch.setattr("hermes_cli.oneshot.get_fallback_chain", lambda _cfg: None)
    monkeypatch.setattr(
        "hermes_cli.runtime_provider.resolve_runtime_provider",
        lambda **_kwargs: {"provider": "test", "api_key": None, "base_url": None},
    )

    response, _result = _run_agent(
        "safe fixed prompt", model="test-model", provider="test", benchmark_child=True
    )

    assert response == "ok"
    assert captured["kwargs"]["session_db"] is None
    assert captured["kwargs"]["enabled_toolsets"] == []
    assert captured["kwargs"]["skip_context_files"] is True
    assert captured["kwargs"]["load_soul_identity"] is False
    assert captured["kwargs"]["skip_memory"] is True
    assert captured["persist_disabled_at_run"] is True



def test_benchmark_history_is_only_forwarded_in_private_child(monkeypatch):
    captured = {}
    monkeypatch.setattr("hermes_cli.oneshot._run_agent", lambda prompt, **kwargs: (captured.update(kwargs) or ("ok", {})))
    history = [{"role": "tool", "tool_name": "terminal", "content": "synthetic"}]

    run_internal_benchmark_child("prompt", benchmark_conversation_history=history)

    assert captured["benchmark_conversation_history"] is history

def test_internal_benchmark_entry_forces_private_child_mode(monkeypatch):
    captured = {}

    def fake_run_agent(prompt, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return "ok", {"completed": True, "model": "test", "provider": "test"}

    monkeypatch.setattr("hermes_cli.oneshot._run_agent", fake_run_agent)

    response, result = run_internal_benchmark_child("fixed read-only prompt")

    assert response == "ok"
    assert result["completed"] is True
    assert captured["prompt"] == "fixed read-only prompt"
    assert captured["kwargs"]["benchmark_child"] is True
    assert captured["kwargs"]["toolsets"] == []
    assert captured["kwargs"]["use_config_toolsets"] is False
