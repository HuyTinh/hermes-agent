# Tool-output-lite P5.1 Shadow Evidence Protocol

## Scope and boundary

- **Synthetic cohort only**: this protocol pre-registers a redacted, side-effect-free fixture taxonomy and never stores raw user transcripts.
- **No provider** is contacted during protocol pre-registration.
- **No runtime integration** is enabled during protocol pre-registration.
- The default remains off; this is a pre-registration document, not a send-mode pilot.

## Planned cohort

- Approved observation window: 20–50 observations.
- Target observations: 30 observations for the first shadow-only run unless a later human approval changes the target inside the approved window.
- Tokenizer model ID: `provider-reported-only` until a real provider receipt is available.
- Side effect free: true.
- Fixture taxonomy seed: `tool-output-lite-fixtures-v1`.
- Taxonomy categories: terminal_build, terminal_git, terminal_test, read_file, json_api.

## Allowlisted aggregates and collection

- Cache state: `requested/unverified`.
- Allowed buckets: input_tokens, cache_read_tokens, cache_write_tokens, output_tokens, reasoning_tokens, total_tokens, api_calls.
- Allowlisted aggregates: eligible, bypassed, fallback, canonical_vs_candidate_delta, reducer_elapsed_ms_median, reducer_elapsed_ms_p95, categorical_safety_outcome.
- Excluded material: credentials, session_ids, tool_ids, paths, payload_raw, protected_span_ambiguity, persisted_output.

## Failure policy

- Fail closed if the manifest is malformed, the approved window is outside 20–50, or the target count falls outside the approved window.
- Fail closed if redaction cannot be proven for the cohort manifest.
- Fail closed if a receipt or aggregate field would require raw session IDs, tool IDs, paths, credentials, or raw payload retention.
- Cache evidence remains `requested/unverified` unless a later provider receipt explicitly proves otherwise.

## Decision

**NO promotion and NO send-mode enable.** This protocol only pre-registers a future shadow evidence run.
