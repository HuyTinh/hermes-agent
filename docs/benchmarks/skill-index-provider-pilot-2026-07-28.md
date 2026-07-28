# Skill-Index Compaction Provider Pilot — 2026-07-28

Status: pre-registered report-only pilot; provider execution approved.

## Fixed parameters

| Field | Value |
|---|---|
| Model | `gpt-5.6-terra` |
| Provider | `openai-codex` |
| Candidate | `creative_compact` versus full-index `baseline` |
| Cohort | 19 synthetic creative skills; opaque cohort identity emitted by the harness |
| Runs | 76 total: 19 cases × 2 requested cache labels × 2 paired variants |
| Ordering | Baseline then candidate for odd case ordinals; candidate then baseline for even ordinals |
| Cache labels | `requested_cold_unverified`, `requested_warm_unverified`; no cache-hit claim is permitted |
| Persistence | No SessionDB, context, memory, SOUL, toolsets, profile config mutation, prompt/output/session/path persistence, or public CLI command |
| Receipt | Aggregate usage, elapsed milliseconds, opaque catalogue identity, case ordinal, and boolean quality result only |

## Predeclared quality and promotion gates

The private child evaluates whether the model response contains the expected synthetic skill name for the source-controlled tag set. This is an automated deterministic name-selection gate, not human review or a general semantic-quality claim.

A run is comparable only if it has the configured model/provider, successful exit status, no-persistence isolation attestation, matching synthetic catalogue identity, and a passing name-selection gate.

The pilot remains report-only and `promotion_eligible: false` in the harness. A subsequent decision may be GO only if all 76 runs are comparable and:

1. every quality gate passes;
2. aggregate `creative_compact` fresh-input tokens are at least 1% lower than `baseline` for the same requested cache label; and
3. aggregate candidate total tokens are not greater than baseline.

Any missing usage field, failed comparison, token-neutral/worse result, or failed quality gate is NO-GO. No result authorizes a profile enablement, public command, commit, or push.

## Outcome

Executed once with the fixed configuration above. The 76 child runs completed with the configured model/provider, a shared opaque synthetic catalogue identity, and isolation attestation. No cache-read or cache-write tokens were reported; cache labels therefore remain requested/unverified.

The deterministic name-selection quality attestation did not pass, so the paired trial is **NO-GO**. The receipt is `promotion_eligible: false`. Reported fresh-input token values were not reduced for the compact candidate in the paired runs, and no aggregate promotion calculation is valid after the quality gate failed.

The pilot has not changed profile configuration, exposed a public command, committed, or pushed anything. This document intentionally contains no prompt text, model output, credentials, profile paths, session identifiers, or raw provider diagnostic data.