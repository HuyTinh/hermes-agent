"""Shared command handlers for token-efficiency benchmark harnesses."""

from __future__ import annotations

import importlib
import json
from typing import Any


def _fail(parser: Any, message: str) -> None:
    if parser is not None:
        parser.error(message)
    raise ValueError(message)


def _run_suite(
    *,
    args: Any,
    parser: Any,
    dry_run_report,
    provider_pilot_report,
) -> int:
    if bool(getattr(args, "dry_run", False)) == bool(getattr(args, "provider_pilot", False)):
        _fail(parser, "choose exactly one of --dry-run or --provider-pilot")
    if getattr(args, "dry_run", False):
        print(json.dumps(dry_run_report(), sort_keys=True))
        return 0
    if not getattr(args, "acknowledge_provider_cost", False):
        _fail(parser, "--provider-pilot requires --acknowledge-provider-cost")
    model = getattr(args, "model", None)
    provider = getattr(args, "provider", None)
    if not model or not provider:
        _fail(parser, "--provider-pilot requires explicit --model and --provider")
    print(json.dumps(provider_pilot_report(model=model, provider=provider), sort_keys=True))
    return 0


def cmd_benchmark(args: Any) -> int:
    """Dispatch a benchmark suite selected by the CLI subcommand parser."""
    suite = getattr(args, "benchmark_suite", None)
    parser = getattr(args, "_benchmark_parser", None)
    token_efficiency = importlib.import_module("scripts.benchmark_token_efficiency")
    skill_index_compaction = importlib.import_module("scripts.benchmark_skill_index_compaction")
    if suite == "token-efficiency":
        return _run_suite(
            args=args,
            parser=parser,
            dry_run_report=token_efficiency.build_dry_run_report,
            provider_pilot_report=token_efficiency.build_provider_pilot_report,
        )
    if suite == "skill-index-compaction":
        return _run_suite(
            args=args,
            parser=parser,
            dry_run_report=skill_index_compaction.build_dry_run_report,
            provider_pilot_report=skill_index_compaction.build_provider_pilot_report,
        )
    _fail(parser, f"unknown benchmark suite: {suite!r}")
    return 1
