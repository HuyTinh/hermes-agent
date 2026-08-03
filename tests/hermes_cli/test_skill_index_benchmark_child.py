import io
import json
from pathlib import Path

import pytest

from hermes_cli import benchmark_child
import hermes_cli.oneshot as oneshot


def test_skill_index_catalogue_context_is_private_restores_lookups_and_removes_root():
    from agent import prompt_builder

    original_local = prompt_builder.get_skills_dir
    original_all = prompt_builder.get_all_skills_dirs
    with oneshot._benchmark_skill_index_catalogue("creative_compact") as catalogue:
        root = catalogue.root
        assert prompt_builder.get_skills_dir() == root
        assert prompt_builder.get_all_skills_dirs() == [root]
        rendered = prompt_builder.build_skills_system_prompt(
            available_tools={"skills_list", "skill_view"},
            compact_categories=frozenset({"creative"}),
            compact_skill_tags=catalogue.skill_tags,
        )
        assert "creative [compact]" in rendered
        assert "Synthetic benchmark skill for architecture-diagram" not in rendered

    assert prompt_builder.get_skills_dir is original_local
    assert prompt_builder.get_all_skills_dirs is original_all
    assert not root.exists()


def test_internal_child_rejects_external_skill_root_and_marks_skill_index_policy(monkeypatch):
    captured = {}

    def fake_run_agent(prompt, **kwargs):
        captured["prompt"] = prompt
        captured.update(kwargs)
        return "", {"completed": True}

    monkeypatch.setattr(oneshot, "_run_agent", fake_run_agent)
    response, result = oneshot.run_internal_benchmark_child(
        "synthetic task", benchmark_skill_index_variant="creative_compact"
    )

    assert response == ""
    assert result == {"completed": True}
    assert captured["benchmark_child"] is True
    assert captured["toolsets"] == []
    assert captured["use_config_toolsets"] is False
    assert captured["benchmark_skill_index_variant"] == "creative_compact"

    with pytest.raises(TypeError, match="unexpected keyword argument 'skill_root'"):
        oneshot.run_internal_benchmark_child(
            "synthetic task",
            benchmark_skill_index_variant="creative_compact",
            skill_root=Path("external"),
        )


def test_internal_child_rejects_unknown_skill_index_variant():
    with pytest.raises(ValueError, match="unsupported skill-index benchmark variant"):
        oneshot.run_internal_benchmark_child(
            "synthetic task", benchmark_skill_index_variant="other"
        )


def test_skill_index_descriptor_attests_private_catalogue_without_path_or_content(monkeypatch):
    captured = {}

    def fake_run(prompt, **kwargs):
        captured["prompt"] = prompt
        captured.update(kwargs)
        return "private response", {
            "model": "m",
            "provider": "p",
            "completed": True,
            "failed": False,
            "benchmark_catalogue_identity": "catalogue-id",
            "benchmark_isolation_attested": True,
            "session_id": "must-not-leave-child",
            "final_response": "must-not-leave-child",
        }

    monkeypatch.setattr(benchmark_child, "run_internal_benchmark_child", fake_run)
    output = io.StringIO()

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({
            "benchmark_kind": "skill_index",
            "prompt": "synthetic task",
            "expected_skill": "architecture-diagram",
            "model": "m",
            "provider": "p",
            "variant": "creative_compact",
        })),
        stdout=output,
    )

    receipt = json.loads(output.getvalue())
    assert code == 0
    assert captured["benchmark_skill_index_variant"] == "creative_compact"
    assert receipt["catalogue_identity"] == "catalogue-id"
    assert receipt["candidate_attested"] is True
    assert receipt["representation_applied"] is True
    assert "private" not in output.getvalue()
    assert "session" not in output.getvalue()
    assert "synthetic task" not in output.getvalue()


def test_skill_index_descriptor_attests_deterministic_name_oracle_inside_child(monkeypatch):
    monkeypatch.setattr(
        benchmark_child,
        "run_internal_benchmark_child",
        lambda *_args, **_kwargs: ("Architecture Diagram", {
            "model": "m", "provider": "p", "completed": True, "failed": False,
            "benchmark_catalogue_identity": "catalogue-id",
            "benchmark_isolation_attested": True,
        }),
    )
    output = io.StringIO()

    code = benchmark_child.main(
        stdin=io.StringIO(json.dumps({
            "benchmark_kind": "skill_index",
            "prompt": "synthetic task",
            "expected_skill": "architecture-diagram",
            "model": "m", "provider": "p", "variant": "baseline",
        })),
        stdout=output,
    )

    receipt = json.loads(output.getvalue())
    assert code == 0
    assert receipt["quality_passed"] is True
    assert "architecture-diagram" not in output.getvalue()
