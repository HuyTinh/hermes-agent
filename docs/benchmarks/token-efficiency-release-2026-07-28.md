# Token-Efficiency Release Evidence

**Scope:** completed Phase 0–3 plan gates. This report does not enable any optimization or mutate active configuration.

## Decisions

| Area | Result | Default / rollback |
|---|---|---|
| Token accounting | Fresh input, output, cache read/write, and all-bucket total are visible in `hermes insights`. | Presentation/docs only; existing storage retained. |
| Quality/benchmark harness | Deterministic redacted oracle and isolated benchmark child are verified. | Report-only; no promotion path is automatic. |
| Tool-result `lite` | Provider pilot completed and quality/isolation/comparability passed, but lite averaged **+2.0 tokens/run** versus baseline. | `agent.tool_result_reduction: off`; no promotion. |
| Tool-schema disclosure | 16 visible tools / 36,318 schema array bytes. No enabled plugin/MCP candidate is eligible for deferral. | Full core tool visibility retained; no experiment enabled. |

## Phase 2 provider evidence

- Provider/model: `openai-codex` / `gpt-5.6-terra`
- Cohort: two source-controlled synthetic fixtures × requested cold/warm × two trials × baseline/lite = 16 isolated child runs.
- Completion/isolation/comparability/quality: 16/16 pass.
- Baseline average: 809.125 total tokens/run.
- Lite average: 811.125 total tokens/run.
- Delta: +2.0 tokens/run for lite.
- Cache conditions remain `requested_*_unverified`; reported cache buckets were zero.
- Decision: no material saving; retain default-off.

## Final local verification

- Focused release suite: `216 passed in 19.17s`.
- `hermes config check`: PASS (config version 33).
- `hermes prompt-size --json`: 16 tools, 36,318 schema JSON bytes; inventory reconciles to per-tool bytes plus 32 bytes framing; zero deferral candidates.
- `hermes insights --days 30`: PASS; reports all accounting buckets.
- `git diff --check`: PASS.
- `graphify update . --no-cluster`: PASS; 21,712 nodes and 55,747 edges.

## Release conclusion

The plan is complete as a safety-first optimization effort: accounting and guardrails were delivered, and candidates with non-material benefit were explicitly not promoted. No configuration default, commit, push, or external telemetry was changed by this release gate.
