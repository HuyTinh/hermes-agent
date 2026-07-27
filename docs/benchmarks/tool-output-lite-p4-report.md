# Tool-output-lite P4 report-only fixture benchmark

## Scope and boundary

- **Synthetic cohort only**: 7 versioned, redacted, side-effect-free cases.
- **No provider** was contacted; no Hermes runtime path was invoked.
- The default remains off. The experiment is shadow-only and does not enable a send mode.
- This is character accounting only. It makes no modeled-accounting, cost, cache, semantic-quality, user-preference, or production-benefit claim.

## Cohort

- Version: `tool-output-lite-fixtures-v1`
- Risk counts: high=6, low=1

## Aggregate result

| Measurement | Value |
| --- | ---: |
| Canonical characters | 712 |
| Reduced characters | 694 |
| Reduced outcomes | 1 |
| Unchanged outcomes | 0 |
| Bypassed outcomes | 6 |
| Safety validations | 7 |
| Integrity failures | 0 |
| Deterministic elapsed off steps | 7 |
| Deterministic elapsed lite steps | 7 |

The elapsed values are deterministic logical-case steps, not wall-clock measurements and not individual-case timing.

## Decision

**NO promotion and NO send-mode enable.** Keep the default off and shadow-only pending real provider-reported accounting plus semantic and human evidence.
