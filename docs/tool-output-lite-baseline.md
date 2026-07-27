# Tool-output-lite P0 baseline protocol

`python scripts/tool_output_lite_baseline.py --usage-file RECEIPT ... --fixture-manifest tests/fixtures/tool_output_lite/manifest.json`

The script is **read-only**: it only reads existing `hermes -z --usage-file` JSON receipts and the versioned synthetic fixture manifest, then writes one redacted JSON report to stdout. It never reads `state.db`, invokes Hermes, calls a provider, writes files, or changes runtime/configuration.

## Accounting contract

Each receipt must supply the following non-negative integer fields as written by the
existing one-shot writer:

- `input_tokens`, `cache_read_tokens`, `cache_write_tokens`, `output_tokens`, and
  `reasoning_tokens` — retained as separately reported receipt fields;
- `total_tokens` and `api_calls` — also retained as independently reported
  receipt fields.

`hermes -z --usage-file` is a pass-through writer, so P0 intentionally imposes
no arithmetic relationship between `total_tokens` and the component fields.
`total_tokens` is aggregated and reported exactly as written, rather than
recomputed. The `derived.prompt_tokens` field is only the mechanical sum of the
three input/cache fields; it does not reconcile, replace, or validate the
writer-reported total.

The receipt reports aggregates only. `cache_condition` is always
`not_inferred`: receipt values do not prove a requested cold/warm condition.
`cost_attribution` is always `not_calculated`; no pricing table, cache discount,
or synthetic cost is applied. P0 makes no claim about whether the writer's
`total_tokens` includes reasoning tokens.

## Fixture protocol

The cohort is versioned, synthetic, redacted, and side-effect-free. Each manifest case names only its category/risk/expected safety signals and a future tokenization marker (`provider-reported-only` for P0). It contains no user prompt, production transcript, credential, or session identifier. Fixtures cover terminal build/test/git, `read_file`, valid/malformed JSON, and persisted-output shapes. P0 does not reduce or tokenize fixture content; it records the future pilot’s frozen cohort boundary only.
