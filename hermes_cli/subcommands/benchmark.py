"""``hermes benchmark`` subcommand parser."""

from __future__ import annotations

from typing import Callable

import argparse


def _add_suite_flags(parser: argparse.ArgumentParser) -> None:
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--dry-run",
        action="store_true",
        help="Emit a comparable report without contacting a provider",
    )
    group.add_argument(
        "--provider-pilot",
        action="store_true",
        help="Run the provider-backed pilot (approval-gated)",
    )
    parser.add_argument("--model", help="Model identifier for provider-pilot mode")
    parser.add_argument("--provider", help="Provider identifier for provider-pilot mode")
    parser.add_argument(
        "--acknowledge-provider-cost",
        action="store_true",
        help="Explicitly acknowledge provider cost before a provider-backed pilot",
    )


def build_benchmark_parser(subparsers, *, cmd_benchmark: Callable) -> None:
    """Attach the ``benchmark`` command and its benchmark suites."""
    benchmark_parser = subparsers.add_parser(
        "benchmark",
        help="Run token-efficiency benchmark harnesses",
        description=(
            "Run the read-only baseline or approval-gated provider pilots for "
            "Hermes token-efficiency experiments."
        ),
    )
    benchmark_parser.set_defaults(_benchmark_parser=benchmark_parser)
    benchmark_subparsers = benchmark_parser.add_subparsers(dest="benchmark_suite", required=True)

    token_efficiency_parser = benchmark_subparsers.add_parser(
        "token-efficiency",
        help="Benchmark deferred tool loading, prompt caching, and tool-result reduction",
    )
    _add_suite_flags(token_efficiency_parser)
    token_efficiency_parser.set_defaults(func=cmd_benchmark)

    skill_index_parser = benchmark_subparsers.add_parser(
        "skill-index-compaction",
        help="Benchmark compacted skill-index rendering and state preservation",
    )
    _add_suite_flags(skill_index_parser)
    skill_index_parser.set_defaults(func=cmd_benchmark)
