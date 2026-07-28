"""No-persistence benchmark-child stdin/stdout protocol tests."""

import io
import json

from hermes_cli import benchmark_child


def test_benchmark_child_emits_allowlisted_receipt_without_response(monkeypatch):
    def fake_run(prompt, *, model, provider, benchmark_conversation_history=None):
        print("private child log")
        assert prompt == "fixed read-only prompt"
        assert model == "test-model"
        assert provider == "test-provider"
        return "private model response", {
            "model": model,
            "provider": provider,
            "input_tokens": 11,
            "output_tokens": 7,
            "cache_read_tokens": 3,
            "cache_write_tokens": 2,
            "total_tokens": 23,
            "api_calls": 1,
            "completed": True,
            "failed": False,
            "session_id": "must-not-leave-child",
            "final_response": "must-not-leave-child",
        }

    monkeypatch.setattr(benchmark_child, "run_internal_benchmark_child", fake_run)
    output = io.StringIO()
    monkeypatch.setattr(benchmark_child.sys, "stdout", output)

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({"prompt": "fixed read-only prompt", "model": "test-model", "provider": "test-provider"})),
        stdout=output,
    )

    receipt = json.loads(output.getvalue())
    assert code == 0
    assert receipt == {
        "protocol_version": 1,
        "isolation_attested": True,
        "candidate_attested": False,
        "representation_applied": False,
        "result": {
            "model": "test-model",
            "provider": "test-provider",
            "input_tokens": 11,
            "output_tokens": 7,
            "cache_read_tokens": 3,
            "cache_write_tokens": 2,
            "total_tokens": 23,
            "api_calls": 1,
            "completed": True,
            "failed": False,
        },
    }
    assert "private" not in output.getvalue()
    assert "session" not in output.getvalue()





def test_fixture_descriptor_attests_candidate_without_leaking_fixture(monkeypatch):
    monkeypatch.setattr(benchmark_child, "apply_fixture_variant", lambda fixture_id, variant: {"quality_passed": True, "model_content": "synthetic"})
    monkeypatch.setattr(benchmark_child, "run_internal_benchmark_child", lambda *_args, **_kwargs: ("private", {"completed": True, "failed": False}))
    output = io.StringIO()

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({"prompt": "fixed", "model": "m", "provider": "p", "variant": "lite", "fixture_id": "oversized_success"})),
        stdout=output,
    )

    assert code == 0
    receipt = json.loads(output.getvalue())
    assert receipt["candidate_attested"] is True
    assert receipt["representation_applied"] is True
    assert "oversized_success" not in output.getvalue()

def test_benchmark_child_rejects_lite_until_runtime_application_exists(monkeypatch):
    monkeypatch.setattr(benchmark_child, "run_internal_benchmark_child", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("must not run")))
    output = io.StringIO()

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({"prompt": "fixed", "model": "m", "provider": "p", "variant": "lite"})),
        stdout=output,
    )

    receipt = json.loads(output.getvalue())
    assert code == 2
    assert receipt["failure_type"] == "ValueError"
    assert receipt["isolation_attested"] is False

def test_benchmark_child_rejects_unknown_variant_without_running_agent(monkeypatch):
    monkeypatch.setattr(benchmark_child, "run_internal_benchmark_child", lambda *_args, **_kwargs: (_ for _ in ()).throw(AssertionError("must not run")))
    output = io.StringIO()

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({"prompt": "fixed", "model": "m", "provider": "p", "variant": "unsafe"})),
        stdout=output,
    )

    assert code == 2
    receipt = json.loads(output.getvalue())
    assert receipt["failure_type"] == "ValueError"
    assert receipt["isolation_attested"] is False
    assert receipt["result"] == {"completed": False, "failed": True}

def test_benchmark_child_fails_closed_for_malformed_descriptor():
    output = io.StringIO()

    code = benchmark_child.main(stdin=io.StringIO("not-json"), stdout=output)

    assert code == 2
    assert json.loads(output.getvalue()) == {
        "protocol_version": 1,
        "isolation_attested": False,
        "failure_type": "JSONDecodeError",
        "result": {"completed": False, "failed": True},
    }
