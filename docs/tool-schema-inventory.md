# Tool Schema Inventory

Generated from `compute_prompt_breakdown()` on the CLI platform. This is diagnostic-only; it does not change the active toolset or model contract.

- Model-visible tools: 16
- Schema JSON array bytes: 36,318
- Sum of individual tool serializations: 36,286
- Difference: 32 bytes of JSON array framing (`2 × tool count`)
- Deferral candidates: none. Every currently visible tool is an enabled core built-in toolset and therefore remains direct-visible.

| Tool | Toolset | Schema bytes | Owner | Deferral | Fallback |
|---|---|---:|---|---|---|
| `clarify` | `clarify` | 2,414 | core | no | direct-visible |
| `execute_code` | `code_execution` | 2,864 | core | no | direct-visible |
| `memory` | `memory` | 2,833 | core | no | direct-visible |
| `patch` | `file` | 1,928 | core | no | direct-visible |
| `process` | `terminal` | 1,270 | core | no | direct-visible |
| `read_file` | `file` | 1,064 | core | no | direct-visible |
| `search_files` | `file` | 1,783 | core | no | direct-visible |
| `session_search` | `session_search` | 6,457 | core | no | direct-visible |
| `skill_manage` | `skills` | 4,398 | core | no | direct-visible |
| `skill_view` | `skills` | 929 | core | no | direct-visible |
| `skills_list` | `skills` | 305 | core | no | direct-visible |
| `terminal` | `terminal` | 5,612 | core | no | direct-visible |
| `todo` | `todo` | 1,372 | core | no | direct-visible |
| `web_extract` | `web` | 1,116 | core | no | direct-visible |
| `web_search` | `web` | 794 | core | no | direct-visible |
| `write_file` | `file` | 1,147 | core | no | direct-visible |

## Classification rule

Only a `plugins` or `mcp*` toolset is marked a possible future deferral candidate, with `tool_search_bridge` as the required fallback. This is a conservative inventory classification, not a runtime selection. Core, file, terminal, search, skill, memory, safety, and planning capabilities stay directly visible.

## Decision

No Phase 3.2 progressive-disclosure candidate exists in the current enabled CLI toolset. Do not implement or benchmark a schema-diet mode from this inventory; it would hide core capabilities without evidence. Re-run this inventory only after an optional plugin or MCP toolset is enabled.