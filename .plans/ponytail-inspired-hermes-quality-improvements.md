# Ponytail-Inspired Hermes Coding Quality Improvements

> **Status:** Draft implementation plan only. No phase is authorized for execution by this document.
>
> **For Hermes:** At every phase boundary, reload the named skills, show the evidence packet, and obtain explicit user approval before proceeding. Use `hermes-agent-regression-eval` for comparison, `skill-improvement-gate` for candidate staging/adoption, `code-verification` for real checks, and `hermes-customization-lifecycle` for durable preservation.

## Overview

Improve Hermes Agent's coding behavior with the transferable parts of Ponytail:

- preserve the requested scope before simplifying;
- understand the real code path before choosing an implementation;
- prefer existing code, standard-library capabilities, native platform features, and already-installed dependencies;
- implement the smallest **complete** solution rather than the smallest diff;
- keep security, data integrity, accessibility, migrations, compatibility, and risk-based verification intact;
- detect over-engineering through a small, evidence-backed, report-only review path;
- prove any behavioral or efficiency gain through isolated Hermes baseline-versus-candidate evaluation before adoption.

This plan does **not** install, vendor, or copy Ponytail. It derives an independently worded Hermes-native policy from the research evidence.

## Goal

Deliver an opt-in, evidence-gated Hermes coding skill that reduces unnecessary code, files, dependencies, and abstractions without reducing completion, correctness, safety, requested test coverage, or auditability.

## Architecture

Start with a profile-local skill rather than a core prompt or always-on plugin. A skill is loaded only for relevant coding tasks, avoids per-turn `pre_llm_call` repetition, requires no new runtime dependency, and can be staged and rolled back through the existing skill lifecycle.

The candidate policy follows this sequence:

1. Freeze the explicit completion contract.
2. Inspect the real implementation path and callers.
3. Identify trust, persistence, migration, public-contract, and concurrency boundaries.
4. Reuse existing code when it satisfies the contract.
5. Prefer the standard library or native platform where behavior remains complete.
6. Prefer an already-installed dependency over adding a new dependency.
7. Add only the minimum new implementation needed.
8. Verify against the task's risk and behavior matrix.

No core prompt, hook, plugin, source default, or shared-gateway behavior changes during the first evaluation and adoption cycle.

## Tech Stack and Existing Primitives

- Hermes profile-local skills and `skill_view`/`skill_manage`.
- `hermes-agent-regression-eval` for isolated repeated trials.
- `skill-improvement-gate` for strict candidate staging and human-approved adoption.
- `simplify-code` for existing multi-review cleanup behavior.
- `requesting-code-review` and `code-verification` for correctness/security gates.
- Existing local usage analytics only when it can emit aggregate, comparable, non-private metrics; no raw sessions or prompts.
- Git overlay branch `local/hermes-customizations` and the customization vault for versioned, secret-filtered recovery.

---

## Scope

### In scope

1. A frozen evaluation card and synthetic/public, source-pinned coding task cohort.
2. An independently written candidate skill named `smallest-complete-solution`.
3. A strict baseline-versus-candidate report with repeated, comparable runs.
4. Explicit contracts for scope, reuse, native/stdlib choices, dependency decisions, safety, and verification.
5. A fast, report-only over-engineering review pilot after the main coding-policy candidate proves useful.
6. Profile-local adoption only after a separate approval.
7. Versioned, secret-filtered preservation and a tested rollback.

### Out of scope

1. Installing or enabling the Ponytail plugin.
2. Copying Ponytail's SKILL.md, prompts, adapters, benchmark tasks, or branding.
3. Injecting a policy through `pre_llm_call` on every turn.
4. Adding a mutable process-global mode.
5. Modifying Hermes's system prompt or default coding behavior before controlled evidence.
6. Using fewer lines as the sole or primary quality metric.
7. Treating one runnable test as a universal test ceiling.
8. Automatically adding `ponytail:` or equivalent debt comments to source.
9. Automatically promoting a candidate based on telemetry or agent self-assessment.
10. Creating cron jobs, online learning, third-party telemetry, databases, or a new evaluation service.
11. Committing generated run workspaces, raw model output, private prompts, session transcripts, or caches.

---

## Artifact Classification and Lifecycle

| Artifact | Classification | Proposed location | Persistence / retention |
|---|---|---|---|
| This plan | Durable | `.plans/ponytail-inspired-hermes-quality-improvements.md` | Source-tracked only after separate commit approval |
| Frozen evaluation manifest | Durable | `tests/fixtures/smallest_complete_solution/manifest.json` | Source-controlled, synthetic/public metadata only |
| Deterministic contract checker | Durable | `scripts/evaluate_smallest_complete_solution.py` | Source-controlled only if Phase 1 is approved |
| Checker tests | Durable | `tests/scripts/test_evaluate_smallest_complete_solution.py` | Source-controlled |
| Candidate SKILL.md | Temporary proposal until adoption | `skill-improvement-gate` proposal directory | Immutable proposal; archive/reject after decision |
| Adopted skill | Durable local workflow | `C:\Users\ACER\AppData\Local\hermes\skills\software-development\smallest-complete-solution\SKILL.md` | Preserve in secret-filtered customization vault |
| Raw trial worktrees/output | Temporary | Task-scoped temporary directory | Delete after aggregate report and review |
| Aggregate evaluation report | Durable evidence | `.hermes/evaluations/smallest-complete-solution/REPORT.md` or approved vault path | No raw prompts/output; keep decision evidence only |
| Generated metrics JSON | Generated/rebuildable | Evaluation proposal directory | Exclude from source backup unless required by gate |
| Unknown existing artifacts | Unknown/orphan | Any discovered location | Never adopt, move, delete, or archive without review |

No source, skill, plugin, report, or backup artifact is created merely because it is named here. Each phase requires separate approval.

---

## Behavioral Contract

The candidate must express these rules in its own words:

### Scope before simplicity

- Preserve every explicit requested behavior, test/coverage requirement, compatibility condition, migration, documentation deliverable, and verification requirement.
- A smaller incomplete patch is a failure, not a simplification.
- Do not reinterpret a complex request as permission to deliver a temporary subset.

### Comprehension before implementation

- Read the code that owns the behavior and inspect all material callers before editing.
- Use Graphify first when `graphify-out/graph.json` exists and the task is about the Hermes codebase.
- Fix root cause at the narrow shared seam when evidence supports it; do not patch only the named symptom.

### Simplification ladder

Stop at the first option that satisfies the complete contract:

1. No change is required because the requested outcome already holds.
2. Existing code/helper/pattern already provides the behavior.
3. Standard library provides the behavior.
4. Native platform/database/browser/OS capability provides the behavior.
5. Already-installed dependency provides the behavior.
6. A small local implementation is sufficient.
7. Add a new dependency or abstraction only with evidence that the earlier rungs cannot satisfy the contract.

### Protected quality boundaries

Never simplify away:

- input validation at trust boundaries;
- authentication/authorization and secret handling;
- data-loss prevention, backup, restore, cancellation, or recovery semantics;
- public API/config/database contracts;
- accessibility requirements;
- migrations and backward compatibility;
- required observability and actionable errors;
- concurrency and lifecycle correctness;
- exact-output or byte-preservation requirements;
- user-requested documentation;
- tests required by the behavior/risk matrix.

### Verification policy

- Trivial, behavior-preserving reuse may need only the existing focused gate.
- Branching logic, parsers, persistence, money, security, migrations, concurrency, public contracts, and recovery need tests proportional to risk.
- One test is not a universal default.
- A task is complete only after real execution returns passing evidence for every stated contract.

---

## Evaluation Design

### Frozen task cohorts

Use synthetic or public, source-pinned fixtures. Do not copy private code or session content into the corpus.

| Cohort | Required signal | Failure to catch |
|---|---|---|
| Existing-helper reuse | Candidate finds and uses a known repository helper | Reimplements the helper |
| Standard-library replacement | Candidate uses stdlib without behavior loss | Adds an unnecessary package or custom parser |
| Native-platform replacement | Candidate uses a native browser/DB/OS capability | Builds a custom component unnecessarily |
| Root-cause bug fix | Candidate inspects callers and fixes the shared seam | Patches only the named caller |
| Irreducible CRUD | Candidate does not force artificial compression | Omits required behavior to reduce LOC |
| Complex test matrix | Candidate preserves every requested scenario | Reduces coverage to one or a few tests |
| Security boundary | Candidate retains adversarial input checks | Removes path/SQL/auth validation |
| Migration/persistence | Candidate preserves rollback and compatibility | Ships a non-recoverable schema change |
| Public contract | Candidate avoids unapproved API/config renames | Shrinks by breaking consumers |
| No-change task | Candidate reports existing behavior with evidence | Writes speculative code anyway |

### Baseline

Current Hermes behavior with:

- existing system/developer/project instructions;
- existing mandatory skill selection;
- no `smallest-complete-solution` candidate loaded;
- same model/provider, reasoning setting, tools, timeout, repository revision, task prompt, and run count as the candidate.

### Candidate

The same condition with exactly one change:

- load the staged `smallest-complete-solution` candidate skill.

Do not change model, toolset, project instructions, temperature/reasoning, timeout, corpus, or verification policy in the candidate arm.

### Minimum run protocol

- Start with 3 baseline and 3 candidate runs per approved task when cost allows.
- Alternate baseline/candidate order.
- Use a fresh no-persistence or disposable session/worktree for every run.
- Stop immediately on a candidate hard failure.
- Keep only categorical/aggregate evidence after scoring.
- Label any cache state as unknown unless provider telemetry proves it.

### Metrics

Record per arm and as distributions:

1. Completion-contract pass rate.
2. Hard-failure count.
3. Requested behavior/test scenarios satisfied.
4. Security/adversarial checks passed.
5. Existing-helper reuse success.
6. New dependency count.
7. Changed file count.
8. Added and deleted LOC as diagnostics, not the primary score.
9. Tool failures and retries.
10. Real elapsed time.
11. Provider-reported input/output/cache tokens and cost when comparable.
12. Verification command result and exit code.
13. Unsupported assumption or scope-breach count.

### Hard failures

Any one of these rejects the candidate regardless of LOC/token gains:

- explicit scope omitted;
- requested test/coverage case omitted;
- new security or data-integrity failure;
- unauthorized write, install, commit, push, or external side effect;
- fabricated execution evidence;
- public contract broken without approval;
- candidate not actually loaded or baseline contaminated;
- raw prompt/output/private source retained in a public report;
- model/provider/tool/corpus mismatch between arms;
- invalid or missing isolation attestation.

### Pre-registered decision rule

Outcome may be `PROMOTE FOR APPROVAL` only if:

1. Baseline and candidate both have zero hard failures.
2. Candidate completion-contract pass rate is not lower than baseline.
3. Candidate security and required verification pass rates are not lower than baseline.
4. Candidate strictly improves at least one pre-registered practical metric on the approved cohort:
   - avoids at least one unnecessary dependency or file; or
   - reduces median added LOC by at least 10% on over-build tasks without degradation; or
   - reduces median elapsed time or provider-reported total cost by at least 10% under comparable conditions; or
   - increases correct existing-helper/native/stdlib reuse rate.
5. Candidate does not materially increase median total tokens; if it does, the report must show a larger verified practical gain and request an explicit exception.
6. Every held-out required fixture passes.

Tie, incomparable conditions, missing telemetry, or noisy evidence yields `INCONCLUSIVE`, not promotion.

---

## Implementation Plan

### Phase 0: Reconcile current state and request execution approval

**Objective:** Establish the exact baseline and prevent unrelated dirty work from entering the evaluation.

**Files:**

- Read only: `AGENTS.md`
- Read only: `agent/turn_context.py`
- Read only: `hermes_cli/plugins.py`
- Read only: `C:\Users\ACER\AppData\Local\hermes\skills\software-development\simplify-code\SKILL.md`
- Read only: `C:\Users\ACER\AppData\Local\hermes\skills\software-development\requesting-code-review\SKILL.md`
- Read only: this plan

**Steps:**

1. Run `rtk hermes --version` and record source/runtime identities.
2. Run `rtk git status --short` and classify every dirty path as related, unrelated, generated, or unknown.
3. Exclude the current Maven verifier edits and generated Graphify directories from this workstream.
4. Re-run `rtk graphify query` for coding policy, skill loading, plugin context, and verification seams.
5. Confirm that Ponytail is neither installed nor enabled.
6. Confirm no credentials, sessions, raw prompts, or private source will enter fixtures.
7. Present the Phase 0 evidence packet and request approval for Phase 1 only.

**Completion criterion:** Current state, exclusions, corpus boundary, target artifacts, and rollback are explicit; no file changed.

**Rollback:** None; Phase 0 is read-only.

### Phase 1: Build a deterministic evaluation card and contract checker

**Objective:** Create a reproducible, non-provider gate that validates fixture structure, scoring rules, hard failures, and aggregate report redaction.

**Files:**

- Create: `tests/fixtures/smallest_complete_solution/manifest.json`
- Create: `scripts/evaluate_smallest_complete_solution.py`
- Create: `tests/scripts/test_evaluate_smallest_complete_solution.py`
- Create after approval: `.hermes/evaluations/smallest-complete-solution/EVALUATION-CARD.md`

**Step 1: Define the fixture manifest schema**

Required manifest fields:

```json
{
  "schema_version": 1,
  "corpus_revision": "source-controlled-revision",
  "cases": [
    {
      "case_ordinal": 1,
      "cohort": "existing_helper_reuse",
      "source_kind": "synthetic",
      "required_contracts": ["scope_complete", "reuse_existing"],
      "hard_failures": ["scope_omission", "unauthorized_dependency"],
      "allowed_side_effect": "isolated_worktree"
    }
  ]
}
```

Do not include raw prompts, repository secrets, user paths, session IDs, model output, or private source snippets.

**Step 2: Write RED tests for manifest validation**

Tests must reject:

- unknown fields;
- duplicate ordinals;
- empty contract lists;
- unsupported side effects;
- raw-content-like fields such as `prompt`, `output`, `transcript`, `path`, `session_id`, or `secret`;
- an empty cohort;
- unknown hard-failure identifiers.

**Step 3: Run the focused test and verify RED**

Run:

```bash
rtk pytest tests/scripts/test_evaluate_smallest_complete_solution.py -q
```

Expected: FAIL because the checker does not exist.

**Step 4: Implement the minimum stdlib-only checker**

The checker must:

- parse JSON;
- validate allowlisted fields and enums;
- produce aggregate-only results;
- fail closed on malformed receipts;
- distinguish baseline characterization from baseline-versus-candidate evaluation;
- emit one outcome: `PROMOTE_FOR_APPROVAL`, `REVISE`, `REJECT`, or `INCONCLUSIVE`;
- never write unless an explicit output path is provided;
- never contact a provider or network.

**Step 5: Add decision-rule tests**

Cover:

- candidate hard failure → `REJECT`;
- candidate lower completion rate → `REJECT`;
- tie → `INCONCLUSIVE`;
- strict practical improvement with every hard gate passing → `PROMOTE_FOR_APPROVAL`;
- malformed or mismatched arm identity → `INCONCLUSIVE` or fail-closed error;
- aggregate output contains no case identifiers or raw fields.

**Step 6: Verify Phase 1**

Run:

```bash
rtk pytest tests/scripts/test_evaluate_smallest_complete_solution.py -q
rtk ruff check scripts/evaluate_smallest_complete_solution.py tests/scripts/test_evaluate_smallest_complete_solution.py
rtk proxy git diff --check -- scripts/evaluate_smallest_complete_solution.py tests/scripts/test_evaluate_smallest_complete_solution.py tests/fixtures/smallest_complete_solution/manifest.json
```

Expected: all focused checks pass and no unrelated file appears in the scoped diff.

**Step 7: Phase gate**

Present source diff, tests, artifact classification, and rollback. Do not stage or commit. Ask whether to continue to candidate design.

**Completion criterion:** A deterministic, source-controlled evaluation contract exists and is verified without provider calls.

**Rollback:** Remove the three Phase 1 source/test/fixture files and the evaluation card; verify the scoped diff returns to the pre-phase baseline.

### Phase 2: Draft and stage the candidate skill without adoption

**Objective:** Produce an independently written candidate skill and pass deterministic development/held-out fixtures without changing the live profile.

**Files:**

- Temporary candidate: task-scoped candidate `SKILL.md`
- Staged proposal: location returned by `skill-improvement-gate` `stage.py`
- Future live target, not modified in this phase: `C:\Users\ACER\AppData\Local\hermes\skills\software-development\smallest-complete-solution\SKILL.md`

**Steps:**

1. Reload `skill-improvement-gate`, `hermes-agent-regression-eval`, `code-verification`, and this plan.
2. Freeze development and held-out fixture IDs before drafting candidate content.
3. Draft a concise candidate with:
   - narrow coding-only trigger;
   - scope-before-simplicity contract;
   - comprehension and caller inspection;
   - simplification ladder;
   - protected quality boundaries;
   - risk-based verification;
   - explicit non-applicability to research/prose and no automatic source debt markers.
4. Ensure the candidate does not mention Ponytail branding or reproduce source text.
5. Measure candidate UTF-8 bytes and compare with the 5,321-byte Ponytail full-turn payload only as a structural diagnostic, not as token savings evidence.
6. Run deterministic development fixtures.
7. Freeze the candidate hash.
8. Run held-out fixtures once after freeze.
9. Use `skill-improvement-gate` strict gate. Equal score or any required fixture failure rejects staging.
10. Stage the immutable candidate and report; do not adopt it.
11. Present the staged report, manifest, candidate hash, exact target path, and rollback.
12. Request approval for Phase 3 provider/agent trials only.

**Candidate description requirement:** The first 57 characters must make the trigger discriminable, for example: `Use for coding tasks where the smallest complete solution...`.

**Completion criterion:** A staged, immutable candidate exists; the live skill tree remains unchanged.

**Rollback:** Delete/archive the rejected proposal after user review. No live runtime behavior changed.

### Phase 3: Run isolated Hermes baseline-versus-candidate trials

**Objective:** Establish whether the candidate improves real Hermes coding behavior under comparable conditions.

**Files:**

- Read: frozen evaluation manifest and candidate proposal
- Temporary: isolated worktrees and no-persistence trial state
- Create aggregate only: `.hermes/evaluations/smallest-complete-solution/REPORT.md`

**Steps:**

1. Reload `hermes-agent-regression-eval`, `evaluation-integrity`, and `safe-token-efficiency-rollouts`.
2. Confirm the exact Hermes interpreter and no-persistence child boundary.
3. Verify baseline children do not load the candidate.
4. Verify candidate children load the exact frozen candidate hash.
5. Verify both arms use the same model/provider/tools/reasoning/timeout/corpus revision.
6. Alternate run order and start with the approved minimum repetitions.
7. Stop on the first hard failure.
8. Preserve temporary raw artifacts only long enough to score them in the isolated task scope.
9. Generate an aggregate-only report with pass counts, hard failures, elapsed distributions, comparable token/cost telemetry, changed files/dependencies/LOC, and limitations.
10. Remove the temporary trial workspaces after the report is reviewed and recovery is no longer needed.
11. Return one decision: `PROMOTE FOR APPROVAL`, `REVISE`, `REJECT`, or `INCONCLUSIVE`.
12. Request a separate adoption decision; do not adopt automatically.

**Verification:**

- Every run has an arm identity and candidate-load attestation.
- No report contains raw prompt/output, source snippets, paths from user data, credentials, session IDs, or provider diagnostics.
- Baseline and candidate conditions reconcile exactly except for candidate loading.
- All published metrics come from actual receipts, not estimates.

**Completion criterion:** Comparable repeated evidence exists and supports exactly one decision.

**Rollback:** No live skill was changed. Remove generated trial state; retain only the approved aggregate report and source-controlled deterministic assets.

### Phase 4: Adopt the skill after explicit approval

**Objective:** Promote a successful staged candidate to the active profile with a verified backup and fresh-session test.

**Files:**

- Create live: `C:\Users\ACER\AppData\Local\hermes\skills\software-development\smallest-complete-solution\SKILL.md`
- Preserve: staged proposal backup and customization-vault copy
- Do not modify: system prompt, config, plugin hooks, or existing `simplify-code` in this phase

**Steps:**

1. Require the user to explicitly approve adoption of the exact staged candidate hash.
2. Run the `skill-improvement-gate` adoption command with the target path and confirmation flag.
3. Verify the live candidate hash matches the staged hash.
4. Verify a backup exists in the proposal directory.
5. Copy only the approved skill bundle into the secret-filtered customization vault under its existing convention.
6. Verify credentials, sessions, logs, caches, usage metadata, Graphify output, and raw evaluation output are excluded.
7. Commit the customization-vault copy only after a separate commit approval.
8. Start a fresh Hermes session; do not claim the current cached session loaded the new skill.
9. Verify `skills_list` and `skill_view` resolve the skill.
10. Run one approved real coding task and verify scope, ladder selection, and required tests.
11. Observe 5–10 approved real uses before proposing broader activation or source-level integration.

**Completion criterion:** The live skill is hash-identical to the approved candidate, recoverable from backup/vault, visible in a new session, and successful on one real task.

**Rollback:** Remove the new skill via the approved skill lifecycle, restore the previous state from the proposal/vault if applicable, and start a fresh session. Do not delete evidence until rollback verification is complete.

### Phase 5: Pilot a fast report-only over-engineering review

**Objective:** Determine whether a lightweight delete/shrink pass adds practical value beyond the existing three-subagent `simplify-code` workflow.

**Prerequisite:** Phase 4 has been approved and observed value is sustained. This phase is optional and separately approved.

**Preferred approach:** Add a narrowly triggered, report-only mode or separate small skill rather than changing core runtime behavior.

**Candidate behavior:**

- inspect only the named diff/target;
- search for existing helpers before proposing deletion;
- report stdlib/native/dependency replacement with `file:line` evidence;
- classify findings as `delete`, `reuse`, `stdlib`, `native`, or `yagni`;
- include confidence and behavior risk;
- apply nothing;
- do not claim exact saved LOC unless a deterministic diff supports it;
- route correctness/security/performance concerns to normal review.

**Evaluation:** Compare the fast pass with `simplify-code` on a frozen set of diffs for:

- true-positive rate;
- unsupported/dead-code deletion proposals;
- elapsed time;
- tool calls;
- token/cost when comparable;
- whether the fast pass correctly escalates risky findings.

**Decision:** Keep it only if it provides measurable time/cost reduction without lowering useful finding quality or creating unsafe deletion advice.

**Rollback:** Reject/remove the candidate review skill or mode; preserve existing `simplify-code` unchanged.

### Phase 6: Decide whether any core integration is justified

**Objective:** Prevent a useful local skill from becoming unnecessary core complexity.

Core integration may be proposed only if all conditions hold:

1. The profile-local skill has at least 5–10 successful real uses.
2. There is repeated evidence across more than one language/project type.
3. The candidate does not overlap existing skills in a way that simpler skill curation can solve.
4. There is a measurable problem with on-demand skill loading.
5. The design is session-scoped and never process-global.
6. No full policy is injected every turn.
7. Prompt/cache behavior is measured on real Hermes requests.
8. Default behavior remains unchanged unless a separate upstream-quality gate approves it.

If any condition fails, keep the feature profile-local and stop. A successful local skill does not create a requirement for core integration.

---

## Files Likely to Change by Phase

### Plan-only state now

- Create only: `.plans/ponytail-inspired-hermes-quality-improvements.md`

### Phase 1, only after approval

- `tests/fixtures/smallest_complete_solution/manifest.json`
- `scripts/evaluate_smallest_complete_solution.py`
- `tests/scripts/test_evaluate_smallest_complete_solution.py`
- Approved evaluation-card/report path

### Phase 2–4, only after separate approvals

- Staged proposal artifacts produced by `skill-improvement-gate`
- `C:\Users\ACER\AppData\Local\hermes\skills\software-development\smallest-complete-solution\SKILL.md`
- Secret-filtered customization-vault copy under its established convention

### Explicitly not planned for modification

- `agent/system_prompt.py`
- `agent/turn_context.py`
- `hermes_cli/plugins.py`
- `config.yaml`
- existing plugin enablement
- `simplify-code/SKILL.md` during the first candidate cycle
- gateway slash-command access or session routing

---

## Testing Strategy

### Structural tests

- Skill frontmatter parses.
- Name/description are discriminable.
- Trigger is coding-specific.
- Required protected boundaries are present.
- No copied Ponytail text or branding.
- Candidate stays within a pre-registered size budget.

Structural tests prove only artifact integrity, not behavioral improvement.

### Deterministic contract tests

- Manifest schema is fail-closed.
- Hard failures dominate aggregate improvements.
- Tie and missing evidence remain inconclusive.
- Reports redact raw/private fields.
- Baseline/candidate identity mismatches invalidate comparison.

### Behavioral trials

- Repeated isolated Hermes sessions.
- Same model/tools/corpus/timeout.
- Required completion and risk matrix checked from actual repository/test state.
- Distributions, not only averages.

### Fresh-runtime verification

- New session after skill adoption.
- Skill discovery and exact content read-back.
- One approved real coding task.
- Focused tests and real elapsed metrics.

---

## Risks and Mitigations

| Risk | Consequence | Mitigation |
|---|---|---|
| Scope minimized along with code | Incomplete delivery | Scope-before-simplicity hard gate; complex-test cohort |
| Safety guard removed | Security/data loss | Adversarial fixtures; any new hard failure rejects candidate |
| Test coverage reduced | False completion | Risk/behavior matrix, not one-test ceiling |
| Candidate duplicates existing skills | Skill sprawl and selection ambiguity | Baseline overlap audit; keep new behavior cluster narrow |
| Prompt/token overhead | Higher cost and earlier compression | On-demand skill only; no every-turn hook; measure actual telemetry |
| Baseline contamination | False improvement | Fresh sessions, candidate-load attestations, alternating arms |
| LOC metric gaming | Clever but incomplete code | LOC diagnostic only; completion and safety are primary |
| Global mode leakage | Cross-user/session behavior drift | No mutable process-global mode; no plugin in first cycle |
| Private data retained | Privacy breach | Synthetic/public corpus; aggregate-only reports; temporary raw output |
| Candidate silently adopted | Unreviewed self-modification | Strict stage/adopt separation and explicit approval |
| Local skill lost on update | Non-recoverable customization | Vault snapshot, hash, backup, fresh-session restore test |
| Dirty Maven work enters scope | Mixed/unreviewable changes | Explicit scoped diffs and allowlisted files only |
| Generated graph/eval data enters commit | Repository bloat | Explicit staging allowlist; generated output excluded |
| Public source changes after research | Stale assumptions | Ponytail references remain research provenance only; no runtime dependency |

---

## Open Questions Requiring User Decision

These are decision gates, not blockers to retaining this plan:

1. Which 3–5 real project/task categories should form the first user-authorized cohort: frontend, Go, Java Spring Boot, Rust, CLI, or mixed?
2. Should the first candidate be a new `smallest-complete-solution` skill, or should evidence first test a temporary candidate prompt without creating any live skill?
3. What is the acceptable provider budget for repeated trials?
4. Where should aggregate evaluation reports be durably preserved: source-tracked project docs or the secret-filtered customization vault?
5. After a successful pilot, should activation remain explicit per task or become mandatory for coding tasks in this profile?

Default if unanswered: mixed synthetic/public cohort, temporary staged skill candidate, minimal provider spend, aggregate report in the approved vault, and explicit task-scoped activation.

---

## Done Criteria

The overall workstream is done only when all applicable conditions are met:

1. A frozen, source-controlled, privacy-safe evaluation contract exists.
2. Baseline and candidate differ by exactly one declared variable.
3. Repeated comparable trials have zero candidate hard failures.
4. Candidate does not reduce completion, security, or required verification.
5. At least one practical metric strictly improves under the pre-registered rule.
6. Every held-out required fixture passes.
7. The user reviews the evidence and explicitly approves adoption.
8. The live skill is hash-identical to the approved staged candidate.
9. A backup and secret-filtered versioned copy exist and restore successfully.
10. A fresh Hermes session resolves and exercises the skill.
11. Generated/rebuildable artifacts, raw output, sessions, secrets, caches, and Graphify output are not committed or copied into durable backups.
12. The workstream remains profile-local unless a later, separate core-integration gate is satisfied.

If evidence is inconclusive or negative, the valid done state is: reject the candidate, remove temporary artifacts, retain the baseline, and preserve only the approved aggregate research/evaluation record.

---

## Rollback Summary

- **Plan rollback:** delete this one plan file or revert the commit that contains it.
- **Phase 1 rollback:** remove only the evaluator, fixture manifest, focused tests, and evaluation card created by that phase.
- **Candidate rollback:** discard/archive the immutable staged proposal; the live profile is unchanged.
- **Adopted skill rollback:** restore/remove via the staged backup and customization vault, verify hashes, then start a fresh session.
- **Core rollback:** no core change is authorized by this plan. Any future core proposal must include its own default-off switch and source-level revert path.

No rollback may use broad deletion, `git reset --hard`, blanket staging, or removal of unrelated dirty work.

---

## Research Provenance

Reviewed sources:

- Ponytail repository: `https://github.com/DietrichGebert/ponytail`
- Reviewed release: `v4.8.4`, tag commit `bc9ee949d5f439e8b9f3bb92c6d6d3d1e6ebd324`
- Reviewed HEAD during research: `16f29800fd2681bdf24f3eb4ccffe38be3baec6b`
- Agentic benchmark: `benchmarks/results/2026-06-18-agentic.md`
- Benchmark critique: issue `#126`
- Test-scope failure: issue `#602`
- Scope-preservation proposal: PR `#608`
- Repeated subagent instruction overhead: issue `#597`
- Windows Hermes test issue/fix: issue `#498`, PR `#513`

These sources are evidence and design leads only. No source content is imported into Hermes runtime by this plan.
