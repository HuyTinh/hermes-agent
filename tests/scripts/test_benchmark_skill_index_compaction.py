import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).parents[2]
SCRIPT = ROOT / "scripts" / "benchmark_skill_index_compaction.py"
sys.path.insert(0, str(ROOT))
from scripts.benchmark_skill_index_compaction import (
    build_dry_run_report,
    build_provider_pilot_report,
    normalize_skill_index_receipt,
    run_skill_index_child,
)


def test_dry_run_is_report_only_and_uses_only_skill_index_variants():
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--dry-run"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(completed.stdout)

    assert report["mode"] == "dry_run"
    assert report["provider_contacted"] is False
    assert report["promotion_eligible"] is False
    assert {run["variant"] for run in report["runs"]} == {"baseline", "creative_compact"}
    assert {run["cache_condition"] for run in report["runs"]} == {
        "requested_cold_unverified", "requested_warm_unverified"
    }
    assert report["comparability_attestation"]["passed"] is True
    assert "skill-index-discovery" not in json.dumps(report)


def test_normalize_receipt_rejects_missing_attestations_and_private_fields():
    normalized = normalize_skill_index_receipt(
        {
            "model": "m",
            "provider": "p",
            "input_tokens": 12,
            "output_tokens": 4,
            "total_tokens": 16,
            "api_calls": 1,
            "completed": True,
            "failed": False,
            "session_id": "private",
            "final_response": "private",
        },
        variant="creative_compact",
        cache_condition="requested_cold_unverified",
        elapsed_ms=7,
        isolation_attested=False,
        representation_applied=True,
        catalogue_identity="fixture-id",
    )

    assert normalized["exit_status"] == "invalid_not_comparable"
    assert normalized["catalogue_identity"] == "fixture-id"
    assert "private" not in json.dumps(normalized)


def test_child_descriptor_is_private_and_requires_matching_catalogue_identity(monkeypatch):
    captured = {}

    class Completed:
        returncode = 0
        stdout = json.dumps({
            "protocol_version": 1,
            "isolation_attested": True,
            "candidate_attested": True,
            "representation_applied": True,
            "quality_passed": True,
            "catalogue_identity": "fixture-id",
            "result": {"model": "m", "provider": "p", "completed": True, "failed": False},
        })

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["descriptor"] = json.loads(kwargs["input"])
        return Completed()

    monkeypatch.setattr("scripts.benchmark_skill_index_compaction.subprocess.run", fake_run)
    run = run_skill_index_child(
        synthetic_task_id="case-1",
        model="m",
        provider="p",
        variant="creative_compact",
        cache_condition="requested_cold_unverified",
    )

    assert captured["command"][1:] == ["-m", "hermes_cli.benchmark_child"]
    assert captured["descriptor"] == {
        "benchmark_kind": "skill_index",
        "prompt": "Choose the exact full skill name for trigger tags: synthetic. You must answer with exactly one value from this allowed list and copy it verbatim: architecture-diagram [architecture, SVG, cloud]; ascii-art [ASCII, figlet, image]; ascii-video [ASCII, video, GIF]; baoyu-infographic [infographic, layouts, visualization]; claude-design [HTML, landing page, prototype]; code-flow-story [code flow, source, HTML]; comfyui [diffusion, image, video]; design-md [DESIGN.md, tokens, validation]; excalidraw [diagram, Excalidraw, JSON]; frontend-visual-preflight [frontend, visual QA, usability]; humanizer [writing, voice, AI-isms]; manim-video [Manim, math, animation]; p5js [p5.js, shaders, interactive]; popular-web-designs [design systems, HTML, CSS]; pretext [browser demo, text layout, creative]; short-form-video-production [TikTok, Reels, Shorts]; sketch [HTML mockup, variants, compare]; songwriting-and-ai-music [songwriting, Suno, music]; touchdesigner-mcp [TouchDesigner, MCP, visuals]. Do not answer with a tag, category, or alias.",
        "expected_skill": "case-1",
        "model": "m",
        "provider": "p",
        "variant": "creative_compact",
    }
    assert run["catalogue_identity"] == "fixture-id"
    assert run["exit_status"] == "completed"


def test_provider_pilot_is_paired_uses_only_aggregate_cases_and_never_promotes(monkeypatch):
    calls = []

    def fake_child(**kwargs):
        calls.append(kwargs)
        return {
            "variant": kwargs["variant"],
            "cache_condition": kwargs["cache_condition"],
            "model": kwargs["model"],
            "provider": kwargs["provider"],
            "fresh_input_tokens": 100 if kwargs["variant"] == "baseline" else 98,
            "output_tokens": 10,
            "cache_read_tokens": 0,
            "cache_write_tokens": 0,
            "total_tokens": 110 if kwargs["variant"] == "baseline" else 108,
            "api_calls": 1,
            "elapsed_ms": 1,
            "catalogue_identity": "fixture-id",
            "quality_passed": True,
            "isolation_status": "attested",
            "exit_status": "completed",
        }

    monkeypatch.setattr("scripts.benchmark_skill_index_compaction.run_skill_index_child", fake_child)
    report = build_provider_pilot_report(model="m", provider="p")

    assert report["provider_contacted"] is True
    assert report["promotion_eligible"] is False
    assert len(calls) == 76
    assert {run["case_ordinal"] for run in report["runs"]} == set(range(1, 20))
    assert {run["variant"] for run in report["runs"]} == {"baseline", "creative_compact"}
    assert report["comparability_attestation"]["passed"] is True
    assert "skill-index-discovery" not in json.dumps(report)


def test_provider_pilot_cli_requires_explicit_cost_acknowledgement():
    completed = subprocess.run(
        [sys.executable, str(SCRIPT), "--provider-pilot", "--model", "m", "--provider", "p"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )

    assert completed.returncode == 2
    assert "--acknowledge-provider-cost" in completed.stderr
