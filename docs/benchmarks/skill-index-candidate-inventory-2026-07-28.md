# Skill-Index Candidate Inventory — 2026-07-28

Status: research-only. This manifest does not enable compaction, alter a profile, contact a provider, or record skill bodies.

## Method and privacy boundary

The inventory scans local `SKILL.md` frontmatter only and records aggregate category counts plus rendered-entry-byte approximations (`name` + one-line `description`). It deliberately excludes skill bodies, individual names, prompts, sessions, usage, credentials, and raw transcripts. It is a discovery baseline, not an estimate of provider-token savings.

The active prompt-size baseline remains authoritative for the current model-visible prompt: 162 indexed skills / 15,867 index bytes. This filesystem aggregate found 174 local `SKILL.md` files across 23 categories; the difference is expected because prompt eligibility/platform/toolset filtering is applied at render time.

## Aggregate inventory

| Category | Local skills | Entry bytes | Eligibility now |
|---|---:|---:|---|
| software-development | 54 | 8,202 | No — no curated complete tag manifest; high workflow/safety sensitivity |
| autonomous-ai-agents | 17 | 2,421 | No — no curated complete tag manifest; orchestration sensitivity |
| creative | 19 | 1,489 | No — no curated complete tag manifest |
| openclaw-imports | 17 | 1,444 | No — no curated complete tag manifest |
| productivity | 15 | 1,282 | No — no curated complete tag manifest |
| product-management | 4 | 1,102 | No — no curated complete tag manifest |
| research | 9 | 1,087 | No — no curated complete tag manifest |
| github | 7 | 740 | No — no curated complete tag manifest; workflow/security sensitivity |
| general | 6 | 650 | No — no curated complete tag manifest |
| devops | 3 | 530 | No — no curated complete tag manifest; operational sensitivity |
| apple | 4 | 290 | No — no curated complete tag manifest |
| media | 4 | 284 | No — no curated complete tag manifest |
| coding-agents-ides | 1 | 201 | No — insufficient possible saving |
| mlops/models | 2 | 185 | No — insufficient possible saving |
| mlops/evaluation | 2 | 171 | No — insufficient possible saving |
| mlops | 2 | 168 | No — insufficient possible saving |
| mlops/inference | 2 | 160 | No — insufficient possible saving |
| data-science | 1 | 79 | No — insufficient possible saving |
| note-taking | 1 | 76 | No — insufficient possible saving |
| smart-home | 1 | 74 | No — insufficient possible saving |
| social-media | 1 | 73 | No — insufficient possible saving |
| email | 1 | 61 | No — insufficient possible saving |
| cli-utilities | 1 | 47 | No — insufficient possible saving |

## Decision

There is **no eligible runtime candidate yet**. No category has a complete, reviewed, source-controlled trigger-tag inventory, so enabling `skill_index_compaction` would be premature. In particular, the large categories are only byte opportunities, not safety-qualified candidates.

A future candidate must satisfy all gates:

1. Explicit category approval and a full visible-skill inventory after runtime eligibility filtering.
2. Curated short tags for every visible skill; no generated or description-derived tags.
3. Mandatory, update, security, safety, and broad-trigger skills excluded or kept full-description.
4. Rendered full-vs-compact byte reduction measured from the exact runtime view.
5. Default-off and request/session full-index override tests pass.
6. Only after deterministic gates and material savings: bounded report-only paired quality/token pilot.
