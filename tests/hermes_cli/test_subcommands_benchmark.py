"""Smoke tests for the token-efficiency benchmark subcommand."""

from __future__ import annotations

import argparse
import json
from types import SimpleNamespace

from hermes_cli.benchmark import cmd_benchmark
from hermes_cli.subcommands.benchmark import build_benchmark_parser


def test_benchmark_subcommands_parse_and_wire_handler():
    parser = argparse.ArgumentParser(prog="hermes")
    subparsers = parser.add_subparsers(dest="command")
    build_benchmark_parser(subparsers, cmd_benchmark=cmd_benchmark)

    ns = parser.parse_args(["benchmark", "token-efficiency", "--dry-run"])
    assert ns.func is cmd_benchmark
    assert ns.benchmark_suite == "token-efficiency"
    assert ns.dry_run is True
    assert ns.provider_pilot is False

    ns = parser.parse_args(
        [
            "benchmark",
            "skill-index-compaction",
            "--provider-pilot",
            "--model",
            "test-model",
            "--provider",
            "test-provider",
            "--acknowledge-provider-cost",
        ]
    )
    assert ns.func is cmd_benchmark
    assert ns.benchmark_suite == "skill-index-compaction"
    assert ns.provider_pilot is True
    assert ns.dry_run is False


def test_cmd_benchmark_routes_to_token_efficiency_dry_run(monkeypatch, capsys):
    def fake_import(name):
        if name == "scripts.benchmark_token_efficiency":
            return SimpleNamespace(
                build_dry_run_report=lambda: {"suite": "token-efficiency", "mode": "dry_run"},
                build_provider_pilot_report=lambda **kwargs: {"suite": "token-efficiency", **kwargs},
            )
        if name == "scripts.benchmark_skill_index_compaction":
            return SimpleNamespace(
                build_dry_run_report=lambda: {"suite": "skill-index-compaction", "mode": "dry_run"},
                build_provider_pilot_report=lambda **kwargs: {"suite": "skill-index-compaction", **kwargs},
            )
        raise AssertionError(f"unexpected import {name!r}")

    monkeypatch.setattr("hermes_cli.benchmark.importlib.import_module", fake_import)

    args = SimpleNamespace(
        benchmark_suite="token-efficiency",
        dry_run=True,
        provider_pilot=False,
        acknowledge_provider_cost=False,
        model=None,
        provider=None,
        _benchmark_parser=argparse.ArgumentParser(prog="hermes benchmark token-efficiency"),
    )

    rc = cmd_benchmark(args)
    assert rc == 0
    assert json.loads(capsys.readouterr().out) == {"mode": "dry_run", "suite": "token-efficiency"}


def test_cmd_benchmark_routes_to_skill_index_provider_pilot(monkeypatch, capsys):
    calls = []

    def fake_import(name):
        if name == "scripts.benchmark_token_efficiency":
            return SimpleNamespace(
                build_dry_run_report=lambda: {"suite": "token-efficiency", "mode": "dry_run"},
                build_provider_pilot_report=lambda **kwargs: {"suite": "token-efficiency", **kwargs},
            )
        if name == "scripts.benchmark_skill_index_compaction":
            return SimpleNamespace(
                build_dry_run_report=lambda: {"suite": "skill-index-compaction", "mode": "dry_run"},
                build_provider_pilot_report=lambda **kwargs: {"suite": "skill-index-compaction", **kwargs},
            )
        raise AssertionError(f"unexpected import {name!r}")

    monkeypatch.setattr("hermes_cli.benchmark.importlib.import_module", fake_import)

    args = SimpleNamespace(
        benchmark_suite="skill-index-compaction",
        dry_run=False,
        provider_pilot=True,
        acknowledge_provider_cost=True,
        model="test-model",
        provider="test-provider",
        _benchmark_parser=argparse.ArgumentParser(prog="hermes benchmark skill-index-compaction"),
    )

    rc = cmd_benchmark(args)
    assert rc == 0
    assert json.loads(capsys.readouterr().out) == {
        "model": "test-model",
        "provider": "test-provider",
        "suite": "skill-index-compaction",
    }
