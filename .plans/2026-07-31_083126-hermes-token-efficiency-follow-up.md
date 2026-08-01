# Hermes Token-Efficiency Follow-up Implementation Plan

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** Demonstrate one practical, provider-measured reduction in Hermes fresh-input tokens or wall time without reducing task quality, losing tools/skills, weakening safety, or breaking the per-conversation prompt-cache invariant.

**Architecture:** Use a bounded decision pipeline rather than opening another broad optimization program. First reconcile the active configuration with previously recorded NO-GO evidence. Then close the active `tool_result_reduction: lite` question. If that candidate remains a NO-GO, evaluate the already-existing launch-time `agent.coding_context: focus` mode on representative coding work. Promote at most one candidate, only after cold/warm provider measurements, deterministic quality checks, rollback verification, and explicit user approval.

**Tech Stack:** Python 3.11, Hermes v0.19.1 source, OpenAI Codex provider, `gpt-5.6-sol` for the first new pilot, `pytest`, `hermes prompt-size`, `hermes insights`, existing benchmark children and quality oracle, temporary usage receipts under `%LOCALAPPDATA%\Temp`.

**Repository root:** `C:\Users\ACER\AppData\Local\hermes\hermes-agent`

**Artifact classification:** This plan is a durable project document under `.plans/`. Temporary provider usage files and verifier scripts are temporary/generated and must be deleted after aggregate extraction. Benchmark reports under `docs/benchmarks/` are durable only after review and separate commit approval.

---

## 1. Current decision ledger — authoritative starting point

Observed on 2026-07-31:

| Area | Current evidence | Decision at plan start |
|---|---|---|
| Runtime | Hermes Agent v0.19.1; active branch `local/hermes-customizations`; working tree clean before this plan | Preserve current source and branch; plan only in this turn |
| Fixed prompt | System prompt 36,531 B; tool schemas 36,827 B; total fixed prompt plus schemas 72,839 B | Large enough to justify measurement, not enough to justify blind trimming |
| Skills index | 16,119 B; 167 enabled skills | Do not bulk-disable or hide skills |
| 30-day usage | Fresh input 49,945,832; output 4,953,795; cache read 1,158,501,376 | Treat fresh input/output separately from cache; never call all-bucket total fresh or directly billable |
| Tool-result reduction | Source default is `off`; active profile resolves to `lite` | Configuration/evidence mismatch is the first blocker; do not silently keep or disable it |
| Prior `lite` pilot | `gpt-5.6-terra`: baseline 809.125 total tokens/run; lite 811.125; delta +2.0; quality passed | NO-GO for Terra; do not claim current benefit |
| Skill-index compaction | Active config `enabled: false`; prior provider pilot failed quality/token promotion gates | Keep disabled; do not rerun/tune the rejected `creative` candidate in this plan |
| Tool-schema inventory | 16 visible core tools; previous inventory found no safe deferral candidate | Do not invent a generic discovery bridge or hide individual core tools |
| Coding focus mode | Existing `agent.coding_context: focus` resolves once at launch, uses coding toolset plus enabled MCP, and demotes non-coding skills to names-only without hiding them | Eligible as the only new candidate after the `lite` decision closes |
| Model identity | Current conversation uses `gpt-5.6-sol`; configured CLI default shown by `prompt-size` is `gpt-5.6-terra` | Every comparison must pin model/provider explicitly; never mix Sol and Terra runs |
| RTK | RTK is installed and manually prefixed, but reports no global hook; prior automatic rewrite integration failed byte-equivalence | Keep manual use; hook enablement is out of scope unless a separate byte-equivalence plan is approved |

### Superseded work that must not be duplicated

- Phase 0 accounting and `hermes insights` bucket presentation already exist.
- Deterministic quality oracle and isolated benchmark child already exist.
- Tool-result reduction implementation and full-output preservation tests already exist.
- Generic schema-deferral inventory concluded that no current core tool was eligible.
- The `creative` skill-index compaction candidate concluded NO-GO and remains disabled.

Canonical prior evidence:

- `docs/benchmarks/token-efficiency-release-2026-07-28.md`
- `docs/benchmarks/tool-output-lite-p4-report.md`
- `docs/tool-schema-inventory.md`
- `.hermes/plans/2026-07-28_220000-skill-index-production-validation.md`
- Vault copy: `C:\Users\ACER\hermes-customizations-vault\plans\2026-07-24_131521-hermes-token-efficiency-done.md`

---

## 2. Non-goals and hard constraints

- Do not install Token Savior, another MCP server, vector memory, semantic cache, external telemetry, or a second compaction runtime.
- Do not alter compression thresholds or semantics in this plan.
- Do not remove safety/developer instructions, loaded skill bodies, memory, user profile, or project rules to manufacture savings.
- Do not mutate toolsets or rebuild the system prompt inside an active conversation.
- Do not rerun the rejected `creative` skill-index experiment with changed fixtures/oracles after seeing its result.
- Do not expose raw prompts, model outputs, session transcripts, credentials, private paths, or raw tool output in benchmark artifacts.
- Do not use `total_tokens` as fresh input or direct cost; report all provider buckets separately.
- Do not change live config, commit, push, merge, or release without a separate explicit approval naming the exact phase and files.
- A safety/quality failure overrides token or latency improvement.

---

## 3. Predeclared practical outcome gate

A candidate is eligible for promotion only when all conditions pass on the same pinned model/provider and source revision:

1. Deterministic quality oracle: every required check passes; no missing/`unknown` required evidence.
2. Completion: all comparable provider runs complete successfully.
3. Isolation: candidate and baseline differ only in the tested representation or launch-time mode.
4. Fresh-input improvement: median fresh-input tokens decrease by at least 3% across the representative cohort.
5. Absolute value: the reduction is not confined to a single tiny fixture and is visible in at least two task categories.
6. Output/tool-call guard: output tokens and tool-call count do not materially increase enough to erase the input saving.
7. Latency guard: median wall time does not regress by more than 10%; report p75 as supporting evidence.
8. Fallback: every task requiring an excluded/demoted capability either succeeds directly or exercises a verified full-capability fallback.
9. Cache safety: system prompt and tool schema bytes remain stable for the life of each conversation.
10. Rollback: disable/revert path is exercised in a fresh process and returns to baseline behavior.

If a candidate misses any condition, record **NO-GO** and stop that lane. Do not tune thresholds, fixtures, or the oracle after observing results without a new pre-registered and separately approved phase.

---

## Phase A — Reconcile live state before any provider call

### Task A1: Capture a redacted aggregate baseline

**Objective:** Freeze the exact source/config/model boundary without reading secrets or persisting raw session content.

**Files:**
- Inspect: `agent/insights.py`
- Inspect: `hermes_cli/prompt_size.py`
- Inspect: `hermes_cli/config_defaults.py`
- Inspect: `agent/agent_init.py`
- Inspect: `agent/tool_result_send_view.py`
- Create only after execution approval: `docs/benchmarks/hermes-token-efficiency-follow-up-2026-07-31.md`

**Steps:**

1. Confirm source and cleanliness:

   ```bash
   rtk git status --short
   rtk git branch --show-current
   rtk git rev-parse HEAD
   rtk hermes --version
   ```

2. Capture aggregate prompt and usage evidence without copying full skill listings into model context:

   ```bash
   rtk hermes prompt-size --platform cli --json
   rtk hermes insights --days 30 --source cli
   ```

   Parse in-process and retain only: model, system-prompt bytes, skill-index bytes, memory/profile bytes, tool count/schema bytes, sessions/messages/tool calls, named token buckets, and period.

3. Read only targeted configuration keys:

   ```bash
   rtk hermes config get agent.tool_result_reduction
   rtk hermes config get agent.skill_index_compaction.enabled
   rtk hermes config get agent.coding_context
   ```

4. Verify source defaults without reading the whole active config or any secret store.

5. Record limitations: the current conversation model can differ from the configured CLI default; `prompt-size` reports the simulated/default model, not necessarily this active session.

**Verification:**

- Aggregate fields reconcile with the public CLI output.
- No credential, prompt text, output text, session ID, or raw transcript is written.
- Repository and live config remain unchanged.

**Gate A1:** Continue only if baseline collection is read-only and all model/provider/config identities are explicit.

### Task A2: Explain why `lite` is active despite the recorded NO-GO

**Objective:** Establish provenance and ownership of the active override before proposing any change.

**Files:**
- Inspect: `hermes_cli/config_defaults.py:31-43`
- Inspect: `agent/agent_init.py:2009-2016`
- Inspect: `agent/tool_executor.py`
- Inspect: `agent/tool_result_send_view.py`
- Inspect history: commits touching `tool_result_reduction`
- Do not read full `config.yaml`; use targeted `hermes config get` only.

**Steps:**

1. Confirm source default `off` and active resolved value `lite`.
2. Use Git history to identify when the local feature and default were introduced:

   ```bash
   rtk git log -S 'tool_result_reduction' --oneline -- agent hermes_cli tests docs
   ```

3. Search session history only for prior user approval of enabling `lite`; treat it as secondary context, not proof of current config contents.
4. Run focused tests proving current implementation remains fail-closed and canonical content is preserved:

   ```bash
   rtk pytest tests/agent/test_tool_result_reduction.py tests/agent/test_tool_result_send_view.py tests/hermes_cli/test_tool_result_reduction_config.py -q
   ```

5. Write one decision note in the benchmark report:
   - `explicitly approved override`, if primary/traceable evidence exists; or
   - `unexplained active override`, if it does not.

**Gate A2:** Do not change the active key. Present the provenance result and request a separate choice: keep `lite` for the Sol pilot, or restore `off` immediately. If provenance is unexplained, recommendation defaults to restore `off`, but execution still requires approval.

---

## Phase B — Close the `tool_result_reduction: lite` lane

**Entry approval required:** Explicit provider-cost approval naming `openai-codex / gpt-5.6-sol` and permission to run the bounded report-only pilot. Approval to write this plan does not approve provider calls.

### Task B1: Revalidate the existing harness without provider contact

**Objective:** Prove the benchmark/oracle still matches the current source before spending provider tokens.

**Files:**
- Inspect: `scripts/benchmark_token_efficiency.py`
- Inspect: `hermes_cli/benchmark_child.py`
- Inspect: `hermes_cli/benchmark_tool_result_fixtures.py`
- Test: `tests/scripts/test_benchmark_token_efficiency.py`
- Test: `tests/hermes_cli/test_benchmark_child_protocol.py`
- Test: `tests/hermes_cli/test_oneshot_benchmark_isolation.py`
- Test: `tests/agent/test_token_efficiency_quality_oracle.py`

**Steps:**

1. Run focused tests:

   ```bash
   rtk pytest tests/scripts/test_benchmark_token_efficiency.py tests/hermes_cli/test_benchmark_child_protocol.py tests/hermes_cli/test_oneshot_benchmark_isolation.py tests/agent/test_token_efficiency_quality_oracle.py -q
   ```

2. Run dry-run:

   ```bash
   rtk python scripts/benchmark_token_efficiency.py --dry-run
   ```

3. Assert dry-run reports `provider_contacted=false`, both variants, all required receipt fields, and `promotion_eligible=false`.
4. Confirm baseline/candidate fixtures remain source-controlled, synthetic, redacted, and identical except representation.

**Gate B1:** Any missing attestation, changed fixture identity, or failing quality check blocks the provider pilot.

### Task B2: Run the pre-registered Sol provider pilot

**Objective:** Determine whether `lite` has practical value on the currently selected Sol model rather than transferring the prior Terra result.

**Command:**

```bash
rtk python scripts/benchmark_token_efficiency.py \
  --provider-pilot \
  --model gpt-5.6-sol \
  --provider openai-codex \
  --acknowledge-provider-cost
```

**Steps:**

1. Before invoking, append model/provider, source SHA, cohort identity, trial ordering, and the Section 3 thresholds to the report.
2. Execute exactly once under the approved protocol.
3. Retain only aggregate token buckets, completion/quality/isolation flags, elapsed milliseconds, and variant labels.
4. Validate that every comparison uses the same model/provider and completed run count.
5. Mark cache conditions `requested/unverified` unless provider receipts explicitly establish cache evidence.
6. Delete temporary child/usage reports after aggregate extraction.

**Decision:**

- **GO:** only if all Section 3 gates pass. Continue to Task B3.
- **NO-GO:** record the result, recommend `agent.tool_result_reduction: off`, and stop this lane. Restoring config requires separate approval and a new-session verification.

### Task B3: If and only if GO, validate a real-workflow pilot

**Objective:** Show value beyond synthetic fixtures before retaining `lite` in the active profile.

**Cohort:** Three side-effect-free coding workflows, fixed before execution:

1. targeted source lookup plus bounded file read;
2. intentionally failing focused test with failure tail preserved;
3. successful test/build output containing duplicate progress/ANSI noise.

**Requirements:**

- Use isolated temporary workspace fixtures, not private repositories or session transcripts.
- Run baseline and `lite` with identical prompt, model, provider, toolsets, and source revision.
- At least three cold and three warm trials per variant.
- Preserve full-output handles and verify exact recovery.
- Run the deterministic quality oracle on every trajectory.

**Gate B3:** Retain `lite` only if Section 3 passes again on this cohort. Otherwise revert recommendation to `off`.

---

## Phase C — Evaluate existing `coding_context: focus` as the only new candidate

**Entry condition:** Phase B is closed with a documented GO/NO-GO. Do not start this phase merely because fixed prompt size is large.

### Task C1: Verify the focus-mode contract in source

**Objective:** Confirm the candidate is launch-time, cache-safe, capability-preserving, and test-covered before measurement.

**Files:**
- Inspect: `agent/coding_context.py:1-50, 336-353, 474-579`
- Inspect: `agent/system_prompt.py`
- Inspect: `agent/prompt_builder.py`
- Inspect: CLI/TUI toolset selection call sites found from `RuntimeMode.toolset_selection()`
- Test: `tests/agent/test_coding_context.py`
- Test: `tests/agent/test_system_prompt.py`

**Steps:**

1. Verify `RuntimeMode` resolves once and is immutable.
2. Verify `focus` collapses only at launch and does not override an explicit `--toolsets` selection.
3. Verify enabled MCP servers are preserved.
4. Verify non-coding skills are demoted to names-only, never hidden.
5. Verify GitHub/devops/software-development/data-science categories remain fully described.
6. Verify a new session is required to enable/disable focus.
7. Run focused tests:

   ```bash
   rtk pytest tests/agent/test_coding_context.py tests/agent/test_system_prompt.py -q
   ```

**Gate C1:** Any mid-session mutation, hidden skill, lost explicit tool pin, or missing fallback blocks the candidate.

### Task C2: Add a report-only focus benchmark boundary, if missing

**Objective:** Compare `auto` and `focus` without modifying the active profile or introducing another core tool.

**Files:**
- Modify: `hermes_cli/benchmark_child.py`
- Create: `scripts/benchmark_coding_focus.py`
- Create: `tests/hermes_cli/test_coding_focus_benchmark_child.py`
- Create: `tests/scripts/test_benchmark_coding_focus.py`
- Reuse without changing its public contract: `agent/token_efficiency_quality.py`
- Do not modify live config.

**TDD steps:**

1. Write failing tests requiring variants exactly `auto` and `focus`.
2. Require the child receipt to attest:
   - same synthetic coding workspace;
   - same model/provider/task order;
   - launch-time mode fixed for the run;
   - visible tool names/tool schema hash;
   - skill-index representation hash;
   - no prompts, outputs, paths, session IDs, or credentials in the receipt.
3. Implement the minimum private benchmark seam.
4. Run dry-run and assert no provider contact or profile persistence.
5. Keep `promotion_eligible=false` in the runner; only the reviewed report can decide.

**Verification:**

```bash
rtk pytest tests/hermes_cli/test_coding_focus_benchmark_child.py tests/scripts/test_benchmark_coding_focus.py -q
rtk python scripts/benchmark_coding_focus.py --dry-run
rtk proxy python -m py_compile hermes_cli/benchmark_child.py scripts/benchmark_coding_focus.py tests/hermes_cli/test_coding_focus_benchmark_child.py tests/scripts/test_benchmark_coding_focus.py
rtk proxy git diff --check
```

**Gate C2:** No provider pilot until the dry-run, privacy allowlist, isolation, rollback, and quality-oracle tests pass.

### Task C3: Run paired focus-mode provider measurements

**Entry approval required:** Separate provider-cost approval for this phase.

**Representative task categories:**

1. Python source inspection and focused test planning;
2. Java/Spring direct-test selection using existing bounded Maven guidance;
3. GitHub/source review requiring web + file + terminal + skills;
4. one task requiring a normally demoted non-coding skill, to verify discovery/fallback.

**Protocol:**

- Pin `gpt-5.6-sol` / `openai-codex`.
- Use identical source revision, synthetic fixtures, prompts, ordering, and tool requirements.
- Run at least three cold and three warm trials per mode.
- Record fresh input, output, cache read/write, tool calls, elapsed, completion, quality gates, fallback events, prompt bytes, and tool-schema bytes.
- Treat names-only index byte reduction as structural evidence only; provider receipts determine token results.

**Decision:** Apply Section 3 unchanged. A candidate that saves prompt bytes but causes an extra discovery turn, misses a skill, or loses a tool is NO-GO.

### Task C4: If and only if GO, propose a session-start pilot

**Objective:** Validate usability on real coding sessions without changing the global default.

**Boundaries:**

- Use an isolated named profile or explicit launch option only after the user approves the exact target.
- Do not mutate the default profile during the pilot.
- Require a fresh session for enable and another fresh session for rollback.
- Pilot five real coding tasks with aggregate-only metadata.
- Stop immediately on missing tool/skill, extra correction, verification regression, or cache instability.

**Promotion gate:** A successful session pilot permits only a proposal to make `focus` opt-in for selected coding sessions. It does not authorize changing global `agent.coding_context` from `auto` to `focus`.

---

## Phase D — Close the outcome and preserve only reviewed evidence

### Task D1: Produce one compact decision report

**Objective:** End with a practical GO/NO-GO instead of another open-ended optimization backlog.

**File:**
- Create/modify: `docs/benchmarks/hermes-token-efficiency-follow-up-2026-07-31.md`

**Required report fields:**

- source revision and Hermes version;
- active versus source-default config values;
- pinned model/provider;
- candidate and baseline definitions;
- trial counts and cold/warm ordering;
- fresh input, output, cache read/write, total formula, elapsed and tool calls;
- quality/oracle/fallback results;
- practical outcome threshold and pass/fail;
- exact rollback command/config and fresh-session requirement;
- limitations and unsupported extrapolations;
- final `GO`, `NO-GO`, or `BLOCKED`.

Do not attach raw usage files, prompts, model outputs, transcripts, credentials, private repository content, or session identifiers.

### Task D2: Verify source, config, graph and rollback

**Focused verification for unchanged source/report-only outcome:**

```bash
rtk hermes config check
rtk hermes prompt-size --platform cli
rtk hermes insights --days 30 --source cli
rtk proxy git diff --check -- .plans/2026-07-31_083126-hermes-token-efficiency-follow-up.md docs/benchmarks/hermes-token-efficiency-follow-up-2026-07-31.md
rtk git status --short
```

**If code changed:**

1. Run all focused tests for the touched candidate and benchmark protocol.
2. Run `py_compile` on changed Python files.
3. Run the affected Hermes CLI/config integration tests in a fresh temporary `HERMES_HOME`.
4. Run `rtk graphify update . --no-cluster` only after source changes.
5. Re-run `git diff --check` with RTK proxy where semantic flags must remain exact.
6. Present changed files, tests, benchmark decision, and rollback before requesting commit approval.

### Task D3: Integration and recovery boundary

No stage/commit/push is automatic.

If the user approves preserving the plan/report/source changes:

1. Confirm generated/rebuildable outputs, raw benchmark files, sessions, caches, `.serena/`, and graph backups are excluded.
2. Create a secret-filtered, versioned recovery snapshot or committed baseline according to the existing customization lifecycle.
3. Commit only reviewed durable paths.
4. Verify the commit and clean working tree.
5. Record rollback:
   - plan/report only: revert the documentation commit;
   - `lite`: `hermes config set agent.tool_result_reduction off`, start a new session;
   - focus pilot: restore `agent.coding_context auto` in the isolated target profile and start a new session;
   - source code: revert the scoped implementation commit or restore the approved customization backup.

Permanent deletion of rejected evidence or old artifacts is outside this plan and requires separate approval.

---

## 4. Stop conditions

Stop and report before continuing when any occurs:

- active config provenance cannot be established;
- baseline/candidate model or provider differs;
- provider receipt omits required token buckets or isolation attestation;
- a required quality check is false/missing;
- a full terminal result cannot be recovered exactly;
- candidate changes toolsets or prompt bytes mid-conversation;
- an explicitly required tool or skill becomes unavailable;
- benchmark requires reading raw private sessions or sending private source to an unapproved provider;
- a provider pilot would exceed the separately approved run count/cost boundary;
- repository has unrelated dirty files;
- rollback cannot be exercised in a fresh process;
- three failed fixes occur for the same implementation error.

---

## 5. Open questions requiring decisions at gates

1. Was active `tool_result_reduction: lite` explicitly enabled after the Terra NO-GO? Resolve in Task A2.
2. Should the Sol provider pilot be funded? Separate approval at Phase B.
3. If `lite` remains NO-GO, should focus-mode benchmark implementation/provider calls proceed? Separate approval at Phase C.
4. If focus passes, which isolated profile/workspace should host the five-task session pilot? Decide only at Task C4.
5. Which reviewed files should be committed and backed up? Decide only after final evidence.

---

## 6. Definition of done

This follow-up is complete when one of these bounded outcomes is recorded:

- **GO:** One candidate passes every practical, quality, privacy, cache and rollback gate, and the user explicitly approves its scoped opt-in rollout; or
- **NO-GO:** Both `lite` and focus fail predeclared gates, active config is restored to the approved safe baseline, and no further optimization lane remains open; or
- **BLOCKED:** Missing provider accounting, provenance, or quality evidence is documented with the smallest next measurement required.

Foundational tests or smaller prompt bytes alone do not satisfy the goal. The plan must end with direct provider-measured practical value or an explicit NO-GO/BLOCKED decision.
