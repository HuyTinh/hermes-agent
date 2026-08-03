# Token accounting

`hermes insights` reports usage as separate observable buckets:

- **Fresh input**: provider-reported input tokens excluding cache buckets.
- **Output**: provider-reported generated tokens.
- **Cache read**: provider-reported reused cached input tokens.
- **Cache write**: provider-reported cache-write tokens.
- **Total (all buckets)**: `fresh_input_tokens + output_tokens + cache_read_tokens + cache_write_tokens`.

The programmatic summary exposes these names plus legacy `total_*` aliases for callers. A token total is usage accounting, not a cost claim: cost depends on the provider/model pricing and cache policy. Missing provider usage is represented as zero in aggregate storage; the report must not infer a cache condition or currency cost from a total alone.

## Quality and benchmark reporting

Any token-efficiency candidate must carry a deterministic quality-oracle result
with separate gates for constraint preservation, source-first behavior, required
skill loading, full-output retrieval, failure-tail preservation, continuity, and
unnecessary clarification. A missing gate fails closed.

A benchmark receipt must report provider/model identity, prompt hash, toolset,
the token buckets above, API calls, elapsed time, exit status, and the complete
quality-oracle result. A dry run validates only receipt/report structure; it is
not provider, cache, latency, cost, or quality evidence.

Promotion requires all of: no failing quality gate, every required capability,
repeated provider-reported token reduction, no material completion/latency
regression, and a verified full-tools rollback path. A tie, incomplete receipt,
or dry run is never promotion evidence.

## Benchmark entrypoints

Use the report-only benchmark harnesses to establish a baseline before any
provider-backed pilot:

```bash
rtk python -m hermes_cli.main benchmark token-efficiency --dry-run
rtk python -m hermes_cli.main benchmark skill-index-compaction --dry-run
```

Both commands validate the report shape without contacting a provider, so they
are safe to use as the initial baseline and help/discoverability check. The
dry-run outputs are not cost or quality evidence.

Verification:

```bash
rtk pytest tests/agent/test_insights_token_accounting.py tests/agent/test_insights.py tests/test_sql_injection.py -q
rtk pytest tests/agent/test_token_efficiency_quality_oracle.py -q
rtk hermes insights --days 1
```
