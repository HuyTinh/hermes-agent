# Controlled Artifact Storage and Backup Retention Implementation Plan

> **Status:** Draft implementation plan only. No phase is authorized by this document.
>
> **For Hermes:** Execute one approval gate at a time. Reload `artifact-lifecycle-management`, `hermes-customization-lifecycle`, `test-driven-development`, and `code-verification` before implementation. Use `subagent-driven-development` only if the approved phase is delegated; do not delegate the live backup, restore, quarantine, or deletion steps.

**Goal:** Stop uncontrolled artifact growth, prove recoverability, consolidate canonical storage conventions, and make future Hermes-created files intentional and manageable without deleting unknown or unverified recovery assets.

**Architecture:** First stop duplicate snapshot creation in the existing versioned safe-update workflow without touching the 54 historical snapshots. Then prove restore behavior in an isolated workspace, introduce dry-run retention with an explicit keep/pin/quarantine model, and only afterward seek separate approval for cleanup or legacy-root migration. Standardize plan and generated-output locations as policy before considering an optional report-only core write guard.

**Tech Stack:** Python 3.11 for Hermes runtime and tests; Bash/Git Bash safe-update wrapper; Git repositories at the Hermes source overlay, legacy customization vault, and active lifecycle vault; Windows filesystem; focused pytest and shell syntax checks.

---

## 1. Current evidence baseline

Evidence captured read-only on 2026-07-30:

| Group | Current root | Observed state | Initial class |
|---|---|---:|---|
| Customization snapshots | `C:\Users\ACER\.hermes\customizations\backups` | 54 snapshots; 8,359,601,592 bytes | Durable recovery candidates, mixed verification state |
| Hermes pre-update backups | `C:\Users\ACER\AppData\Local\hermes\backups` | 5 pre-update ZIPs plus one small RTK backup; 4,071,021,881 bytes | Durable bounded backups |
| Repository durable plans | `C:\Users\ACER\AppData\Local\hermes\hermes-agent\.plans` | 3 Markdown files; two tracked and one untracked | Durable project docs or candidate docs |
| Repository-local execution plans | `...\hermes-agent\.hermes\plans` | 10 Markdown files; Git-ignored | Local execution state |
| Legacy user-local plans | `C:\Users\ACER\.hermes\plans` | 15 Markdown files | Legacy/unknown until classified |
| Active Graphify output | `...\hermes-agent\graphify-out` | 781 files; 81,888,366 bytes | Generated/rebuildable active output |
| Full Graphify backup | `...\hermes-agent\graphify-out-full-backup-20260728` | 5,566 files; 450,892,459 bytes | Generated recovery snapshot |
| `.serena` | `...\hermes-agent\.serena` | 3 files; 10,215 bytes | Current-project mixed tool state; do not touch |
| Lifecycle decision vault | `C:\Users\ACER\AppData\Local\hermes\customization-vault` | Git repository; clean; aggregate policy/evidence | Durable local customization evidence |

The active Hermes home is:

```text
C:\Users\ACER\AppData\Local\hermes
```

The safe-update code repository is currently:

```text
C:\Users\ACER\.hermes\customizations
```

It is a separate clean Git repository. Its tracked files are:

```text
.gitignore
README.md
git/hermes-local-customizations.bundle
scripts/hermes-safe-update
scripts/restore-hermes-customizations
scripts/snapshot_customizations.py
```

### Verified root cause of snapshot growth

`C:\Users\ACER\.hermes\customizations\scripts\hermes-safe-update` invokes `snapshot()`:

- when a dirty-tree guard rejects an update;
- before the update transaction;
- again after focused verification.

`C:\Users\ACER\.hermes\customizations\scripts\snapshot_customizations.py` always creates a new timestamped directory and has no equivalent-state check, retention preview, pin model, or bounded cleanup operation.

The Hermes updater's `updates.backup_keep: 5` applies to pre-update ZIPs; it does not govern these customization snapshots.

---

## 2. Scope

### In scope

1. Prevent equivalent customization snapshots from being created repeatedly.
2. Reduce a successful safe-update transaction to one mandatory pre-mutation snapshot unless a materially different post-state needs preservation.
3. Add aggregate-only inventory, verification, retention preview, pin, and quarantine contracts.
4. Prove snapshot restore in an isolated temporary workspace before any historical snapshot is moved or deleted.
5. Establish one canonical snapshot root under active `HERMES_HOME` while preserving compatibility with the legacy root during migration.
6. Classify the three plan roots and establish a canonical plan-location policy.
7. Establish lifecycle handling for Graphify, caches, logs, and unknown project-local state.
8. Evaluate an optional report-only new-file warning in `write_file`; enforce nothing until evidence shows warnings and instruction policy are insufficient.
9. Preserve all approved changes in the correct Git repository with secret-filtered, verified rollback.

### Out of scope

1. Deleting, pruning, moving, compressing, or quarantining any existing snapshot during the first implementation phase.
2. Bulk-moving or deleting any of the 28 observed plans.
3. Deleting Graphify output, `.serena`, cache, logs, sessions, skills, plugins, state databases, credentials, or unknown files.
4. Replacing `hermes safe-update` with direct `hermes update`.
5. Removing or weakening `updates.safe_update_guard`.
6. Committing generated Graphify output, caches, logs, restored workspaces, raw inventories, or snapshot bodies.
7. Persisting credentials, raw config values, raw session transcripts, tool output, private prompts, skill bodies, or filenames not necessary for an approved recovery manifest.
8. Introducing automatic permanent deletion or a cleanup cron job.
9. Enforcing one universal output directory for source files and user-requested deliverables.
10. Migrating the legacy customization Git repository before its launchers, restore script, history, and rollback references are mapped.

---

## 3. Target lifecycle model

| Artifact class | Canonical handling | Retention / recovery |
|---|---|---|
| Durable project source/docs | Repository-owned path such as `.plans/`, `docs/`, source, or tests | Commit only after explicit approval; Git revert is rollback |
| Durable local customization | Active lifecycle vault and source-overlay branch | Secret-filtered, versioned, restore-tested |
| Customization snapshots | `C:\Users\ACER\AppData\Local\hermes\backups\customizations` after migration | Verified and bounded; pin support; cleanup only after restore proof |
| Temporary task work | Task-scoped OS temporary directory | Remove after verification; never silently promote to durable |
| Generated/rebuildable | Tool-owned ignored root such as `graphify-out/` or `HERMES_HOME\cache` | Rebuild path and bounded retention; no durable commit/backup by default |
| Local execution plan | `<workspace>\.hermes\plans` | Session/task handoff only; classify after completion |
| Durable project plan | `<workspace>\.plans` | Source-controlled only after approval |
| Unknown/orphan | Existing location | Do not move, adopt, archive, or delete until owner decision |

### Snapshot retention proposal to validate, not pre-approve

Normal unpinned target after successful restore proof:

- three newest verified snapshots;
- two verified monthly milestones;
- up to one explicitly pinned last-known-good snapshot;
- unknown, malformed, or unverified snapshots excluded from automatic action;
- all exceeding candidates appear only in `retention-preview` until separately approved.

The final counts and age thresholds must be approved from real inventory evidence. This document does not authorize the proposed values.

---

## 4. Artifact classification for this plan

| Planned artifact | Class | Proposed path | Lifecycle |
|---|---|---|---|
| This plan | Durable project doc | `.plans/controlled-artifact-storage-and-backup-retention.md` | Untracked until commit approval |
| Safe-update wrapper changes | Durable local workflow | Legacy customization Git repo initially | Focused commit; rollback with `git revert` |
| Snapshot management tests | Durable local workflow tests | `C:\Users\ACER\.hermes\customizations\tests\` | Commit with implementation |
| Isolated restore workspace | Temporary | `%LOCALAPPDATA%\Temp\hermes-artifact-restore-<id>` | Delete after aggregate verification |
| Snapshot inventory receipt | Generated/rebuildable | In-process output by default | Do not persist unless separately approved |
| Retention decision record | Durable aggregate evidence | Active lifecycle decision register | No raw snapshot contents or private filenames |
| Quarantine manifest | Durable recovery evidence | Canonical backup root, only after approval | Retain through quarantine review window |
| Core write-warning code/tests | Durable source overlay | Hermes source repository | Optional later phase, default-off/report-only |

---

# Phase 0 — Freeze scope and protect current recovery state

## Task 0.1: Reconfirm repository and runtime boundaries

**Objective:** Prevent edits in the wrong repository or profile.

**Read-only checks:**

```bash
rtk proxy python -c "from hermes_constants import get_hermes_home; print(get_hermes_home())"
rtk proxy git -C 'C:/Users/ACER/.hermes/customizations' status --short --branch
rtk proxy git -C 'C:/Users/ACER/AppData/Local/hermes/customization-vault' status --short --branch
rtk proxy git -C 'C:/Users/ACER/AppData/Local/hermes/hermes-agent' status --short --branch
rtk hermes config get updates
```

Expected:

- active Hermes home remains `C:\Users\ACER\AppData\Local\hermes`;
- both vault repositories are identifiable;
- existing unrelated Maven and generated paths are recorded but untouched;
- `updates.safe_update_guard` remains enabled.

**Stop conditions:**

- unknown active profile;
- dirty customization repository;
- missing snapshot or restore script;
- unexpected credential/session path in proposed scope;
- source branch differs from the expected customization overlay without explanation.

## Task 0.2: Capture aggregate pre-change evidence in chat

Report only:

- snapshot count and total bytes;
- pre-update ZIP count and total bytes;
- legacy and canonical root existence;
- customization repository HEAD;
- whether the wrapper still contains all three snapshot call sites.

Do not create an inventory file and do not hash or inspect raw session/config content.

**Approval gate 0:** Obtain approval for Phase 1 source/test changes only. No historical snapshot action is included.

---

# Phase 1 — Stop duplicate snapshot creation using TDD

**Repository:** `C:\Users\ACER\.hermes\customizations`

## Task 1.1: Add deterministic snapshot identity tests

**Files:**

- Create: `C:\Users\ACER\.hermes\customizations\tests\test_snapshot_customizations.py`
- Modify later: `C:\Users\ACER\.hermes\customizations\scripts\snapshot_customizations.py`

**RED behaviors:**

1. Equivalent source HEAD, redacted config, approved skill tree, and plugin tree produce the same identity.
2. A changed source HEAD changes identity.
3. A changed redacted config changes identity without storing its raw value.
4. A changed approved skill/plugin tree changes identity.
5. Curator/usage metadata, cache, logs, sessions, Graphify, auth, and credentials do not enter identity or snapshot scope.
6. If the newest verified snapshot has the same identity, `--if-changed` reports `equivalent` and creates no directory.
7. A malformed or missing newest manifest fails closed to creating a new snapshot; it never deletes or overwrites the unknown snapshot.
8. Snapshot creation is atomic: incomplete work remains outside the final timestamped directory and is cleaned or reported on failure.

**Run RED:**

```bash
rtk proxy python -m pytest tests/test_snapshot_customizations.py -q
```

Expected: failures for missing identity and `--if-changed` behavior.

## Task 1.2: Implement privacy-safe identity and atomic creation

**File:**

- Modify: `C:\Users\ACER\.hermes\customizations\scripts\snapshot_customizations.py`

**Required behavior:**

- Introduce a versioned manifest schema.
- Compute a local deterministic identity after allowlisted, secret-filtered selection.
- Persist only aggregate digest and declared artifact classes, not raw secret values.
- Add `--if-changed`.
- Create in a same-filesystem temporary sibling and atomically rename only after bundle/manifest completion.
- Keep backward compatibility with `--vault` until the root migration phase.
- Never inspect session databases, auth stores, raw logs, caches, Graphify output, or private transcripts.

**Run GREEN:**

```bash
rtk proxy python -m pytest tests/test_snapshot_customizations.py -q
rtk proxy python -m py_compile scripts/snapshot_customizations.py
```

Expected: all focused tests pass and compile succeeds.

## Task 1.3: Add wrapper call-count and mutation-boundary tests

**Files:**

- Create: `C:\Users\ACER\.hermes\customizations\tests\test_safe_update_wrapper.py`
- Modify later: `C:\Users\ACER\.hermes\customizations\scripts\hermes-safe-update`

Use temporary fake executables and temporary Git repositories; do not invoke the live updater.

**RED behaviors:**

1. A clean successful transaction requests one pre-mutation snapshot.
2. The final snapshot attempt uses `--if-changed` and creates nothing when state is equivalent, or is omitted if the pre-snapshot already captures the complete recovery contract.
3. A dirty-tree rejection does not create a large snapshot by default; it reports the dirty scope and exact recovery instruction. If policy requires a rejection snapshot, it must use `--if-changed` and be tested separately.
4. Failure before any mutation does not create a snapshot.
5. Failure after mutation leaves the verified pre-mutation snapshot and returns non-zero.
6. `updates.safe_update_guard` compatibility remains intact through the wrapper marker.
7. Generated allowlisted paths remain excluded from the dirty-tree blocker and from snapshots.

**Run RED:**

```bash
rtk proxy python -m pytest tests/test_safe_update_wrapper.py -q
```

## Task 1.4: Implement the smallest wrapper change

**File:**

- Modify: `C:\Users\ACER\.hermes\customizations\scripts\hermes-safe-update`

**Implementation constraints:**

- Keep one pre-mutation snapshot as the recovery anchor.
- Eliminate unconditional duplicate post-verification snapshots.
- Call `--if-changed` when a distinct post-state snapshot is justified.
- Do not weaken dirty-tree fail-closed behavior.
- Do not call direct update outside the existing guarded wrapper marker.
- Do not introduce deletion, quarantine, or legacy migration.

**Run GREEN:**

```bash
rtk proxy python -m pytest tests/test_snapshot_customizations.py tests/test_safe_update_wrapper.py -q
rtk proxy bash -n scripts/hermes-safe-update
rtk proxy python -m py_compile scripts/snapshot_customizations.py
rtk proxy git diff --check
```

## Task 1.5: Isolated wrapper verification

Run against temporary repositories and fake `hermes` commands only. Verify:

- no live backup root changed;
- no active source branch changed;
- no gateway/update command executed;
- one simulated mutation transaction produces one verified snapshot;
- equivalent rerun produces no new snapshot.

**Approval gate 1:** Present diff, focused tests, exact changed paths, and rollback. Commit to the legacy customization repository only after separate approval. Do not push.

**Rollback:**

```bash
rtk proxy git -C 'C:/Users/ACER/.hermes/customizations' revert <approved-commit>
```

Before commit, restore only the reviewed modified files from Git.

---

# Phase 2 — Add read-only snapshot inventory and recovery verification

## Task 2.1: Build an aggregate-only manager

**Files:**

- Create: `C:\Users\ACER\.hermes\customizations\scripts\manage_customization_snapshots.py`
- Create: `C:\Users\ACER\.hermes\customizations\tests\test_manage_customization_snapshots.py`

**Commands:**

```text
inventory
verify
retention-preview
pin
```

`quarantine` and `delete` must not be implemented in this task.

**Output allowlist:**

- aggregate counts and bytes;
- manifest schema state;
- verified/unverified/unknown counts;
- age buckets;
- identity duplicate-group counts;
- pin count;
- retention reason codes.

Do not output:

- config values;
- skill/plugin bodies;
- credentials;
- session IDs/transcripts;
- private absolute paths beyond the approved root;
- raw Git diffs or bundle contents.

## Task 2.2: Verify bundles and manifests read-only

For each candidate selected by bounded sampling or approved full inventory:

- parse manifest;
- verify required fields;
- run `git bundle verify` where a bundle exists;
- validate archive/file presence and sizes without extracting into the active profile;
- classify malformed/missing evidence as `unknown`, not disposable.

**Tests:**

```bash
rtk proxy python -m pytest tests/test_manage_customization_snapshots.py -q
rtk proxy python -m py_compile scripts/manage_customization_snapshots.py
```

## Task 2.3: Run aggregate inventory on the 54 snapshots

This is read-only but still requires explicit approval because it processes a live recovery store.

Produce in chat only:

- total and verified counts;
- duplicate identity groups;
- pinned/unknown counts;
- exact proposed retention rule;
- expected candidate count and bytes;
- no mutation.

**Approval gate 2:** Approve one isolated restore drill candidate. Inventory success alone does not authorize cleanup.

---

# Phase 3 — Prove restore in an isolated temporary environment

## Task 3.1: Create a task-scoped restore workspace

**Temporary root:**

```text
%LOCALAPPDATA%\Temp\hermes-artifact-restore-<random-id>
```

Requirements:

- random, non-existing directory;
- no symlink/junction escape;
- no active `HERMES_HOME` override to production;
- cleanup registered before extraction;
- aggregate result only.

## Task 3.2: Restore one approved customization snapshot

Verify:

1. Git bundle restores the declared local refs into a temporary bare/recovery repository.
2. Redacted config contains no raw secret values.
3. Approved skill/plugin inventory matches the manifest at aggregate level.
4. Restore tooling targets the temporary root, never the active profile.
5. No session database, auth store, cache, logs, or Graphify output is present.
6. Temporary recovery can be removed after checks.

Do not execute restored skill/plugin content.

## Task 3.3: Verify one approved Hermes pre-update ZIP

Use archive integrity checks without importing into the active profile. Record aggregate PASS/FAIL and entry count only.

## Task 3.4: Record recovery evidence

**File, only after approval:**

- Modify: `C:\Users\ACER\AppData\Local\hermes\customization-vault\artifact-lifecycle\decision-register.md`

Record:

- artifact class;
- candidate age bucket;
- bundle/archive verification result;
- isolated restore outcome;
- cleanup of temporary workspace;
- no private names or content.

**Approval gate 3:** Approve the canonical root migration design. No existing snapshot is moved yet.

---

# Phase 4 — Migrate future snapshots to the active canonical root

## Task 4.1: Add canonical root support

**Files:**

- Modify: `C:\Users\ACER\.hermes\customizations\scripts\snapshot_customizations.py`
- Modify: `C:\Users\ACER\.hermes\customizations\scripts\hermes-safe-update`
- Modify: `C:\Users\ACER\.hermes\customizations\scripts\restore-hermes-customizations`
- Modify: `C:\Users\ACER\.hermes\customizations\README.md`
- Modify: focused tests under `C:\Users\ACER\.hermes\customizations\tests\`

**Canonical default:**

```text
C:\Users\ACER\AppData\Local\hermes\backups\customizations
```

Use a dedicated `--snapshot-root` argument. Keep `--vault` as an explicit legacy compatibility path during one migration cycle; emit a non-sensitive deprecation warning but do not silently move data.

## Task 4.2: Verify launchers and references

Read-only locate all references to:

```text
C:\Users\ACER\.hermes\customizations
HERMES_CUSTOMIZATION_VAULT
snapshot_customizations.py
restore-hermes-customizations
```

Update only approved launcher/script references. Do not change unrelated profile files or shell startup files.

## Task 4.3: Run a new-root snapshot pilot

After explicit live-write approval:

- create exactly one snapshot in the canonical root;
- verify manifest and bundle;
- compare aggregate identity with the newest legacy snapshot;
- prove restore in isolation;
- leave the legacy root unchanged.

**Rollback:**

- revert the wrapper/script commit;
- point `HERMES_CUSTOMIZATION_SNAPSHOT_ROOT` to the legacy root if required;
- remove the single pilot snapshot only after separate approval and only if the legacy verified snapshot remains intact.

**Approval gate 4:** Approve retention preview parameters. No historical cleanup yet.

---

# Phase 5 — Retention preview, pinning, and quarantine

## Task 5.1: Implement retention preview

**Files:**

- Modify: `scripts/manage_customization_snapshots.py`
- Modify: `tests/test_manage_customization_snapshots.py`

Required reason codes:

```text
keep-newest
keep-monthly
keep-pinned
keep-unknown
keep-unverified
candidate-equivalent
candidate-expired
candidate-superseded
```

The default command is always dry-run. It must refuse any action if:

- the canonical root is ambiguous;
- a path escapes the root;
- a symlink/junction is encountered;
- recovery verification is stale or failed;
- a snapshot is unknown/unverified;
- candidate count or bytes exceed the approved bound.

## Task 5.2: Add explicit pin metadata

Pinning must be atomic, local to snapshot metadata, and not require renaming the snapshot. Pin/unpin are persistent mutations and each command requires approval.

## Task 5.3: Add quarantine only after preview review

A separate approved implementation may add:

```text
quarantine --manifest <reviewed-manifest> --yes
restore-quarantine --manifest <manifest> --yes
```

Constraints:

- same-filesystem atomic move;
- exact reviewed identity set;
- no wildcard expansion;
- no permanent deletion;
- reversible manifest;
- post-move re-inventory and restore test.

Moving to quarantine does not reclaim disk space and must not be presented as cleanup savings.

## Task 5.4: Permanent deletion is a separate project decision

Only after a quarantine review window and successful restore may a deletion proposal be created. It must state exact paths/count/bytes, remaining verified snapshots, recovery evidence, and the absence of legal/operational retention requirements.

This plan does not authorize or require permanent deletion.

---

# Phase 6 — Normalize plan locations without bulk migration

## Task 6.1: Freeze the plan-location contract

Canonical policy:

```text
chat-only plan                    -> no file
local execution/continuation plan -> <workspace>\.hermes\plans
Durable project implementation doc -> <workspace>\.plans
```

Durable plan frontmatter should include:

```yaml
status: draft
owner: project
created: YYYY-MM-DD
completed: null
supersedes: null
retention: durable
canonical: true
```

Local execution plan frontmatter should include:

```yaml
status: active
owner: local-session
created: YYYY-MM-DD
retention: 30d-after-completion
canonical_durable_record: null
```

## Task 6.2: Inventory the 28 plans read-only

Report aggregate counts by:

- root;
- tracked/ignored/untracked;
- active/completed/superseded/unknown;
- whether a canonical durable record already exists.

Do not infer status from filename or modified time alone. Use current plan text and session history only when needed, without copying raw session transcripts.

## Task 6.3: Propose migration one plan at a time or as a reviewed bounded batch

Rules:

- active continuation plans remain local;
- completed durable plans may be normalized into `.plans/` only after approval;
- avoid duplicate canonical copies;
- update references before retiring old paths;
- preserve unknown plans unchanged;
- deletion of old local copies is separate from creating the canonical record.

No automatic migration script is justified for only 28 files unless manual review proves unmanageable.

---

# Phase 7 — Generated output and runtime storage

## Task 7.1: Graphify recovery review

For `graphify-out/` and `graphify-out-full-backup-20260728/`:

- verify the current rebuild command;
- verify active graph usability;
- compare only aggregate metadata;
- apply the already approved 30-day review trigger to the full backup;
- produce dry-run eligibility only after TTL;
- do not commit, move, or delete in this task.

## Task 7.2: Runtime cache/log/state review

Use supported Hermes commands and aggregate filesystem metadata to classify:

- cache;
- logs;
- state snapshots;
- tool outputs/pastes;
- LSP assets;
- updater backups.

Do not inspect raw logs, state database content, credential stores, or session transcripts merely for storage management. Prefer built-in cleanup/retention commands where documented; do not create a duplicate janitor.

## Task 7.3: Preserve unknown project tool state

`.serena` remains current-project mixed tool state. No content read, move, backup, archive, or delete is authorized until its owner/rebuild semantics are confirmed.

---

# Phase 8 — Optional report-only write-path guard

This phase is optional and begins only if post-policy evidence still shows newly created files outside approved roots.

## Task 8.1: Reproduce a residual scatter case in isolated `HERMES_HOME`

Do not use the live profile. Demonstrate a new file created without a user-requested target or verified operational need after the active instruction policy is loaded.

If no failure is reproduced, close this phase as `not needed`; do not change core.

## Task 8.2: Add report-only warning tests

**Possible files:**

- Modify: `C:\Users\ACER\AppData\Local\hermes\hermes-agent\tools\file_tools.py`
- Modify: `...\tests\tools\test_file_write_safety.py`
- Modify: `...\tests\tools\test_file_tools.py`
- Possible Modify: `...\hermes_cli\config.py` only if a schema-recognized opt-in key is approved.

Required behavior:

- existing file edits remain unchanged;
- user-specified absolute deliverable paths remain allowed;
- a new file outside recognized/user-approved roots receives a structured warning;
- warnings contain no content or private metadata;
- default behavior remains compatible;
- no block/enforcement in the first slice;
- terminal and `execute_code` limitations are documented honestly.

## Task 8.3: Evaluate warning usefulness

Run synthetic isolated cases. Promote to enforce mode only under a new plan and explicit approval after compatibility evidence. A hard write jail is not part of this plan.

**Verification:**

```bash
rtk pytest tests/tools/test_file_write_safety.py tests/tools/test_file_tools.py
rtk ruff check tools/file_tools.py tests/tools/test_file_write_safety.py tests/tools/test_file_tools.py
rtk proxy python -m py_compile tools/file_tools.py
rtk proxy git diff --check
rtk graphify update . --no-cluster
```

Generated graph changes remain excluded from source commit.

---

## 5. Verification matrix

| Area | Required evidence |
|---|---|
| Snapshot dedup | Equivalent rerun creates zero new snapshot directories |
| Mutation boundary | One verified pre-mutation snapshot for a simulated transaction |
| Failure safety | Failed simulated update preserves pre-snapshot and returns non-zero |
| Privacy | No credentials, raw config values, sessions, logs, caches, or transcripts in manifests/reports |
| Atomicity | Interrupted snapshot never appears as a valid final snapshot |
| Bundle recovery | `git bundle verify` and isolated ref restore PASS |
| Profile isolation | No write to active skills/plugins/config/session state during restore drill |
| Canonical migration | New-root pilot PASS while legacy root stays unchanged |
| Retention | Preview is deterministic and unknown/unverified snapshots are protected |
| Quarantine | Exact reviewed set moves and restores; no permanent deletion |
| Plan normalization | Every migrated plan has one canonical record and updated references |
| Core warning | Default-compatible, report-only, user target preserved |

---

## 6. Commit and repository boundaries

### Legacy customization repository

```text
C:\Users\ACER\.hermes\customizations
```

May contain only approved wrapper/snapshot/restore code, tests, README, and verified bundle metadata. The large `backups/` root remains ignored and must never be staged.

Commit approval must state exact paths and no-push constraint.

### Active lifecycle vault

```text
C:\Users\ACER\AppData\Local\hermes\customization-vault
```

May contain aggregate decision records and approved policy/scripts after a separate consolidation decision. Never commit snapshot bodies, credentials, raw sessions, caches, logs, or generated output.

### Hermes source overlay

```text
C:\Users\ACER\AppData\Local\hermes\hermes-agent
```

Only Phase 8 may change source, and only if a residual scatter behavior is reproduced. Preserve on `local/hermes-customizations`; exclude `.hermes/`, Graphify, `.serena`, caches, restored workspaces, and benchmark output.

### This plan

The plan remains untracked until the user separately approves staging/commit. Do not bundle it with Maven, Ponytail, Graphify, or unrelated source changes.

---

## 7. Risks and mitigations

### Risk: Dedup skips a materially different recovery state

Mitigation: versioned identity includes source ref state, redacted config digest, and approved skill/plugin tree state; malformed evidence fails closed to creating a new snapshot.

### Risk: Retention deletes the only useful snapshot

Mitigation: no deletion in initial phases; unknown/unverified/pinned snapshots protected; isolated restore required; quarantine and deletion are separate approvals.

### Risk: Canonical-root migration breaks installed launchers

Mitigation: inventory all references first; retain explicit legacy override; one new-root pilot; revertable Git commit; no legacy move.

### Risk: Snapshot identity leaks private data

Mitigation: persist only digest and aggregate class metadata after allowlisted secret filtering; no raw values or file bodies in reports.

### Risk: Backup reduction weakens update recoverability

Mitigation: retain one verified pre-mutation snapshot, updater ZIP backups, source overlay Git commits, and verified bundles. Remove only redundant snapshots after recovery proof.

### Risk: Plan migration creates duplicate sources of truth

Mitigation: one canonical marker, references updated before retirement, no bulk copy, old-copy cleanup separated.

### Risk: Write-path guard breaks normal development

Mitigation: optional, report-only first, default-compatible, existing edits/user paths allowed, no enforcement without a new approval-gated plan.

### Risk: Quarantine does not free disk

Mitigation: report it as rollback staging only. Do not claim reclaimed space until separately approved deletion is measured.

---

## 8. Final acceptance criteria

The overall work is complete only when all applicable criteria are mapped to fresh evidence:

1. Equivalent safe-update runs no longer create duplicate customization snapshots.
2. A simulated mutation transaction creates no more than one mandatory pre-mutation snapshot unless a distinct post-state is proven necessary.
3. Snapshot creation is atomic, secret-filtered, and has deterministic identity.
4. At least one customization snapshot and one pre-update ZIP pass isolated recovery/integrity verification.
5. Future snapshots use one canonical root under active `HERMES_HOME`; legacy root remains recoverable until separately retired.
6. Retention preview is deterministic and protects pinned, unknown, malformed, and unverified snapshots.
7. No historical snapshot is quarantined or deleted without an exact reviewed manifest and separate approval.
8. Permanent deletion remains a separate approval after quarantine/recovery evidence.
9. Plan-location policy distinguishes durable `.plans` from local `.hermes/plans` and chat-only responses.
10. Existing plans are classified without bulk movement or duplicate canonical copies.
11. Generated/rebuildable output stays out of durable source/customization backups unless explicitly justified.
12. Unknown artifacts such as `.serena` remain untouched pending ownership evidence.
13. Any optional core write warning is evidence-triggered, report-only first, focused-tested, default-compatible, and preserved on the overlay branch.
14. All intended durable changes are committed only after explicit approval; all relevant Git worktrees are clean afterward.
15. No credentials, raw session transcripts, private prompts, raw config values, logs, caches, or generated output are copied into lifecycle evidence.

---

## 9. Approval sequence

Each line is a separate approval boundary:

1. Phase 1: modify/test snapshot and wrapper code; no live snapshot cleanup.
2. Commit Phase 1 in legacy customization repository; local-only, no push.
3. Phase 2: run read-only inventory/verification against live recovery store.
4. Phase 3: restore one approved candidate in temporary isolation.
5. Phase 4: create one canonical-root pilot snapshot; legacy root unchanged.
6. Phase 5: approve retention parameters and preview.
7. Quarantine an exact reviewed candidate set.
8. Permanent deletion after review window and recovery recheck.
9. Normalize a reviewed set of plans.
10. Review generated/runtime storage separately.
11. Optional report-only core warning after residual-scatter evidence.

Approval of one step never implies approval of the next.

---

## 10. Immediate execution handoff

When implementation is requested, start only with Phase 0 and Phase 1. The first deliverable must be:

```text
- focused tests in the legacy customization repository;
- deterministic secret-safe snapshot identity;
- atomic --if-changed snapshot behavior;
- wrapper no longer creating an unconditional duplicate post-run snapshot;
- simulated verification only;
- no live snapshot move/delete;
- no canonical-root migration yet;
- exact diff and rollback presented for commit approval.
```

Do not begin by cleaning 54 snapshots. Stop their growth first, prove recovery second, and ask separately before every lifecycle mutation.
