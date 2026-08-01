# Independent File Operations MCP Implementation Plan

> **Status:** Draft implementation plan only. No source, dependency, build, benchmark, config, commit, or rollout phase is authorized by this document.
>
> **For Hermes:** Execute one approval gate at a time. Before implementation, reload `subagent-driven-development`, `test-driven-development`, `code-verification`, `hermes-agent`, `hermes-customization-lifecycle`, and the production skill for the user-approved language. Review each code slice first for specification compliance and then for code quality.

**Goal:** Build and validate an independent native MCP server that is behaviorally compatible with Hermes built-in `read_file`, `write_file`, `patch`, and `search_files`, improves measured local/co-located file-operation performance, preserves the original Python implementation untouched, and can be activated or rolled back using Hermes configuration only.

**Architecture:** Production code lives in a separate Git repository under `C:\Users\ACER\AppData\Local\hermes\optional-mcps\file-operations-mcp`, a sibling of the update-managed `hermes-agent` source tree. The server exposes four stdio MCP tools and operates as a long-lived process. During validation, both implementations remain enabled and an external parity harness invokes each against equivalent isolated fixtures. Cutover occurs only after schema, behavior, security, benchmark, update-survival, and rollback gates pass.

**Tech Stack:** Language and MCP library are intentionally unresolved pending Phase 1 approval. Candidates are Rust, Go, and C. Tests may use a small Python reference adapter outside Hermes core to invoke the unchanged Python implementation; Python is not part of the production MCP runtime.

**Repository roots:**

- Read-only reference core: `C:\Users\ACER\AppData\Local\hermes\hermes-agent`
- New independent repository: `C:\Users\ACER\AppData\Local\hermes\optional-mcps\file-operations-mcp`
- Durable plan: `C:\Users\ACER\AppData\Local\hermes\hermes-agent\.plans\2026-07-31_085817-file-operations-mcp.md`

---

## 1. Current decision ledger

| ID | Decision / constraint | Current state | Owner / gate |
|---|---|---|---|
| D-01 | Candidate boundary | Entire built-in `file` toolset: `read_file`, `write_file`, `patch`, `search_files` | Fixed by Step 1 evidence |
| D-02 | Core mutation | No edit, deletion, patch, dead branch, or compatibility shim in Python core | Fixed |
| D-03 | Production location | Separate repository under `%LOCALAPPDATA%\hermes\optional-mcps\file-operations-mcp` | Proposed; verify in Phase 0 |
| D-04 | Language | Rust, Go, or C | User decision after Phase 1 report |
| D-05 | MCP transport | stdio preferred; HTTP only if measured lifecycle/backend evidence requires it | Phase 1 |
| D-06 | First supported backend | Local/co-located filesystem only unless remote backend parity is explicitly funded | User decision before implementation |
| D-07 | Python reference | Unchanged source is the oracle; external test adapter may import/call it read-only | Fixed |
| D-08 | Config cutover unit | All four tools, because Hermes disables built-ins at toolset granularity | Fixed |
| D-09 | Cold-start/RAM claim | No assumed core saving: Python discovery still imports the old module | Fixed by Step 1 evidence |
| D-10 | Promotion | Requires behavioral parity and direct runtime value; safety failure overrides speed | Fixed |
| D-11 | Commit/release | Separate explicit approval after focused evidence | Fixed |
| D-12 | Durable recovery | Own Git history plus separately approved, secret-filtered Git bundle/snapshot | Required before activation |

## 2. Scope

### In scope

1. Exact public input schemas and output contracts for the four file tools.
2. Plain-text and supported structured-document reads.
3. Paginated line-numbered output, truncation metadata, and bounded result rendering.
4. Symbol-scoped reads where the selected language/library can match the current supported-language contract.
5. Full-file writes with parent creation, empty-content support, safety checks, and post-write validation.
6. Replace-mode patching, all current fuzzy strategies, V4A multi-file patches, unified diffs, locking/staleness guards, and syntax checks.
7. Literal content search, filename search, structural search, pagination, context, output modes, and limits.
8. Windows native paths, MSYS paths, POSIX paths in co-located Linux containers, Unicode, CRLF/LF, BOM, binary files, and symlink/junction boundaries.
9. MCP stdio lifecycle, discovery, cancellation, bounded output, error classification, and graceful shutdown.
10. Parallel compatibility tests, cold/warm benchmarks, config-only activation, config-only rollback, and update-survival proof.

### Out of scope unless separately approved

1. Editing any file under `tools/`, `toolsets.py`, `model_tools.py`, `hermes_cli/`, or core tests to enable the MCP.
2. Deleting or renaming the built-in Python tools.
3. Preventing Python core from importing `tools.file_tools`; that requires a core architecture change and is explicitly excluded.
4. Reimplementing Hermes terminal backend routing for SSH, Docker, Modal, or Daytona in the first release.
5. Running the MCP locally while pretending it can access a different remote workspace.
6. Adding network exposure, authentication, telemetry, an auto-updater, daemon/service installation, or a privileged filesystem helper.
7. Persisting file contents, patch bodies, search queries, credentials, session transcripts, or raw benchmark trajectories.
8. Committing build output, target directories, caches, raw benchmark samples, Graphify output, or credentials.
9. Changing live Hermes config before parallel validation and rollback evidence pass.
10. Committing, pushing, releasing, or deleting artifacts without separate approval.

## 3. Acceptance criteria

### Behavioral acceptance

- AC-B1: The MCP advertises exactly four production tools with field names, required/optional status, defaults, enum values, and numeric bounds equivalent to the pinned Python contracts.
- AC-B2: Every approved golden case returns semantically equal JSON after normalization of implementation-specific absolute temporary roots, elapsed metadata, and nondeterministic diagnostic ordering.
- AC-B3: Byte-sensitive file results, replacement counts, diffs, error classes, pagination, truncation, and hints are not loosely normalized; they must match exactly where the Python contract is deterministic.
- AC-B4: Mutation cases run in separate mirrored temporary trees; neither implementation consumes the other implementation's output.
- AC-B5: All safety denials are fail-closed and occur before mutation.
- AC-B6: Unsupported backend or document/symbol formats return a clear structured error; they never silently fall back to different semantics.

### Performance acceptance — proposed thresholds to approve before measurement

- AC-P1: On the representative local/co-located cohort, median end-to-end wall time improves by at least 25% and p95 does not regress.
- AC-P2: Plain `read_file` median improves by at least 30% for 4 KiB, 256 KiB, and 2 MiB fixtures.
- AC-P3: `patch` fuzzy-fallback CPU time improves by at least 50% for 512 KiB and 2.5 MiB fixtures.
- AC-P4: Exact-match patch latency does not regress by more than 10% or 2 ms, whichever allowance is larger.
- AC-P5: `write_file` and native-backed searches may be neutral but may not regress by more than 10% at p95.
- AC-P6: Time from process spawn to successful MCP `tools/list` is measured, not inferred. Its pass threshold is selected in Phase 1 after language/runtime evidence.
- AC-P7: Idle RSS and peak RSS are reported for Python-only, MCP-only, and parallel modes. No RAM saving is claimed unless measured; an explicit maximum additional idle RSS is selected in Phase 1.
- AC-P8: Results must include cold and warm trials, median, p95, sample count, environment, source revision, binary hash, and failures. No fabricated percentage or transferred benchmark is accepted.

### Operational acceptance

- AC-O1: Built-in Python `file` remains enabled throughout development and parallel testing.
- AC-O2: Activation changes only Hermes MCP/tool configuration and starts a fresh Hermes session.
- AC-O3: Rollback first re-enables built-in `file`, then disables the four MCP tools, and proves Python behavior in a fresh session.
- AC-O4: `hermes update` dry-run/real approved update scope does not include the sibling MCP repository.
- AC-O5: Production source and rollback evidence are versioned and secret-filtered before activation.

---

# Phase 0 — Reconfirm boundaries and freeze the reference

## Task 0.1: Read-only repository and profile preflight

**Objective:** Prevent work in the wrong repository/profile and preserve unrelated changes.

**Read-only commands:**

```bash
rtk git -C 'C:/Users/ACER/AppData/Local/hermes/hermes-agent' status --short --branch
rtk hermes --version
rtk hermes tools list
rtk hermes mcp list
rtk hermes config get toolsets
rtk proxy python -c "from hermes_constants import get_hermes_home; print(get_hermes_home())"
```

**Record:** core revision, branch, Hermes version, active profile, current `file` toolset state, configured MCP server names, and unrelated dirty paths. Do not record config values beyond the named non-secret toolset state.

**Stop conditions:** wrong profile, unknown core revision, existing MCP name collision, unreviewed source changes in any proposed scope, or inability to identify a clean rollback config.

## Task 0.2: Verify the independent location

**Objective:** Prove the new source tree is outside the update-managed core.

**Checks:**

1. Resolve both paths with filesystem APIs.
2. Assert neither path is a descendant of the other.
3. Check for symlink/junction redirection.
4. Inspect Hermes updater source/docs to identify the exact replacement root.
5. Confirm `%LOCALAPPDATA%\hermes\optional-mcps` is not a generated/cache/session/credential root.

**Expected:** `...\optional-mcps\file-operations-mcp` is a sibling of `...\hermes-agent`, not under it.

## Task 0.3: Freeze public contracts without editing core

**Inspect only:**

- `toolsets.py`
- `tools/file_tools.py`
- `tools/file_operations.py`
- `tools/fuzzy_match.py`
- `tools/patch_parser.py`
- `tools/read_extract.py`
- `tools/repo_symbol_index.py`
- `tools/secret_redaction.py`
- `tools/environments/`
- `tests/tools/test_file_tools.py`
- `tests/tools/test_file_operations.py`
- `tests/tools/test_file_operations_edge_cases.py`
- `tests/tools/test_fuzzy_match.py`
- `tests/tools/test_file_tools_container_config.py`
- `tests/tools/test_file_tools_cwd_resolution.py`
- `tests/tools/test_file_tools_tilde_profile.py`

**Output in chat:** schema digests, behavior matrix count, dependency matrix, and unsupported/open behavior count. Do not create generated contract files yet.

**Gate 0:** Present source/profile/path evidence and exact first-backend scope. Approval authorizes Phase 1 research only, not repository creation or dependency installation.

---

# Phase 1 — Language, SDK, and backend decision

## Task 1.1: Compare Rust, Go, and C using primary sources

**Decision table fields:**

- supported official/community MCP SDK and protocol coverage;
- stdio lifecycle and cancellation support;
- release build time on this Windows host;
- cross-compilation for Windows x86-64 and Linux x86-64;
- stripped binary size from a minimal `tools/list` probe;
- process startup-to-`tools/list` time;
- idle RSS;
- regex/Unicode/diff/JSON/path/filesystem libraries;
- ZIP/XML support for `.docx`/`.xlsx` and JSON support for `.ipynb`;
- tree-sitter/ast-grep integration options;
- maintainability, unsafe-code footprint, dependency count, licenses, and security update burden.

Do not install a toolchain or create a repository in this task. Use installed toolchain/version discovery and primary documentation only.

## Task 1.2: Decide MCP transport

Compare:

- stdio: lower exposure and natural Hermes process ownership;
- localhost HTTP: easier independent supervision but introduces port/auth/lifecycle surface.

**Default recommendation:** stdio unless a measured platform constraint blocks it. Record command framing, stdout purity, stderr logging, cancellation, shutdown, max message size, and reconnect behavior.

## Task 1.3: Decide first supported execution boundary

Choose one explicitly:

1. `local/co-located only` — MCP accesses the same filesystem namespace as Hermes;
2. `all Hermes terminal backends` — requires separate design/funding for task/backend routing;
3. `defer` — no implementation until Modal/Daytona parity can be specified.

The plan recommends option 1 for the first bounded release. It must reject or clearly document non-co-located use rather than misroute file operations.

## Task 1.4: Approve measurable promotion thresholds

Freeze AC-P1 through AC-P5 before repository creation. P6 and P7 require a measured release-binary/protocol-shell baseline, so they remain explicitly undecided until Gate 2a. Do not view production file-operation benchmark results before all AC-P1 through AC-P8 thresholds are frozen.

**Gate 1:** User selects language, MCP library/protocol approach, first backend scope, and AC-P1 through AC-P5 thresholds. Only this explicit decision may authorize Phase 2 Tasks 2.1–2.3 and Gate 2a; it does not authorize production file-operation logic, config changes, commits, or rollout.

---

# Phase 2 — Create the independent repository and protocol shell

## Task 2.1: Create the separate repository

**Create only after Gate 1 approval:**

```text
C:\Users\ACER\AppData\Local\hermes\optional-mcps\file-operations-mcp\
├── README.md
├── LICENSES.md
├── SECURITY.md
├── contracts\
│   ├── hermes-source.json
│   ├── read_file.schema.json
│   ├── write_file.schema.json
│   ├── patch.schema.json
│   └── search_files.schema.json
├── docs\
│   ├── compatibility.md
│   ├── operations.md
│   └── rollback.md
├── tests\
│   ├── fixtures\
│   ├── parity\
│   ├── security\
│   └── benchmark\
└── <language-specific source and manifest files>
```

**Language-specific production layout — create only the selected branch:**

- Rust: `Cargo.toml`, `Cargo.lock`, `src/main.rs`, `src/server.rs`, `src/file_ops/`
- Go: `go.mod`, `go.sum`, `cmd/file-operations-mcp/main.go`, `internal/fileops/`
- C: `CMakeLists.txt`, locked dependency manifest, `src/main.c`, `src/file_ops/`

Initialize a dedicated Git repository. Do not add a remote, commit, or bundle yet.

## Task 2.2: Add a four-tool MCP shell using TDD

**RED tests:**

- initialize handshake succeeds;
- `tools/list` returns exactly four tools;
- schemas match the reviewed contracts;
- stdout contains only MCP frames;
- logs go to stderr without file content or credentials;
- unknown tool and invalid argument errors are structured;
- cancellation and shutdown terminate cleanly.

**GREEN implementation:** minimal dispatcher with unimplemented handlers returning a deterministic `not_implemented` error.

**Verification commands:** use the selected language's focused formatter, linter, unit test, dependency/license audit, and release build. Record exact commands in `README.md` after Gate 1 selects the stack.

## Task 2.3: Add an external reference adapter

**Create:** `tests/parity/python_reference.py`

Requirements:

- imports the pinned core checkout read-only;
- invokes unchanged public handlers or `FileOperations` seams;
- accepts JSON Lines on stdin and emits normalized JSON Lines on stdout;
- uses only temporary fixture roots;
- never modifies core/config/profile files;
- records source revision and schema digest, not source contents.

This file is test-only and excluded from the production binary/package.

## Task 2.4: Gate 2a — measure and freeze P6/P7 before production file logic

After Tasks 2.1–2.3 pass, build the selected release binary and run a pre-registered protocol-shell probe. Do not implement any `read_file`, `write_file`, `patch`, or `search_files` behavior beyond deterministic `not_implemented` handlers before this gate passes.

For at least 10 independent cold trials:

- start a fresh local stdio MCP process;
- measure monotonic parent-spawn to a valid `tools/list` response;
- sample idle RSS after successful initialization and peak RSS through the probe;
- record only aggregate min/median/p95, host/target architecture, selected dependency versions, binary hash, and probe command; never retain credentials, source content, or session data.

Use the results to select exact AC-P6 startup and AC-P7 idle/peak-RSS limits. The user must approve those values before viewing any production file-operation benchmark result or beginning Phase 3.

**Gate 2a:** Review the aggregate protocol-shell measurement evidence and freeze AC-P6/AC-P7. This gate does not authorize config changes, commits, or rollout.

**Gate 2:** Review repository location, dependency/license inventory, protocol tests, Gate 2a threshold evidence, and Git scope. Approval for Task 3 does not authorize config changes or commits.

---

# Phase 3 — Characterization and parity harness before production logic

## Task 3.1: Build a behavior matrix

**Create:**

- `tests/parity/cases/read_file.json`
- `tests/parity/cases/write_file.json`
- `tests/parity/cases/patch.json`
- `tests/parity/cases/search_files.json`
- `tests/parity/normalization.json`

Cover at minimum:

- success, validation error, missing path, permission denial, binary/image handling;
- empty, one-line, final-newline/no-final-newline, Unicode, invalid UTF-8, BOM, CRLF/LF;
- 0-byte, 4 KiB, 256 KiB, 2 MiB, and over-limit files;
- relative, absolute Windows, MSYS, POSIX co-located, tilde, spaces, symlink/junction, traversal;
- pagination boundaries, exact truncation and next-offset hints;
- `.ipynb`, `.docx`, `.xlsx`, and unsupported structured formats;
- symbol success, ambiguity, missing symbol, unsupported language, stale index;
- write empty content, nested parents, line-number contamination guard, syntax-valid/invalid output;
- patch exact/replace-all, duplicate match, every fuzzy strategy, V4A add/update/delete/move, malformed patch, multi-file atomicity, stale read, sensitive paths;
- search content/files/ast, regex errors, file globs, output modes, context, offset/limit, hidden/ignored/binary files, `rg`/`ast-grep` missing.

## Task 3.2: Implement a mirrored-fixture comparator

**Create:** selected-language harness or `tests/parity/compare.py`.

For each mutation case:

1. Create two byte-identical temporary trees.
2. Run Python against tree A.
3. Run MCP against tree B.
4. Compare returned JSON using only reviewed normalization.
5. Compare resulting directory manifests and file hashes.
6. Retain only failing synthetic fixture IDs and diffs; remove temporary trees.

Normalization may replace temporary root prefixes and unordered diagnostic collections. It may not hide byte, newline, count, diff, error-class, mutation, or safety differences.

## Task 3.3: Capture RED baseline

Run parity against the protocol shell. Expected: schema/protocol tests pass; behavior cases fail as `not_implemented`. Record counts only.

**Gate 3:** Review the complete behavior matrix and normalization policy before implementing file mutations.

---

# Phase 4 — Implement `read_file` with TDD

## Task 4.1: Plain bounded reader

Implement path resolution, binary/image detection, line counting, pagination, line numbering, bounded output, truncation hints, Unicode/error handling, and large-file streaming without reading whole files unnecessarily.

Run the focused read parity subset after each behavior slice.

## Task 4.2: Structured document extraction

Implement reviewed parity for `.ipynb`, `.docx`, and `.xlsx`. Apply ZIP bomb protections: maximum entries, expanded bytes, nesting depth, and compression ratio. Unsupported behavior must fail clearly.

## Task 4.3: Symbol-scoped reads

Implement only the Gate 1 approved language set. Match ambiguity, missing-symbol, line-range, cache invalidation, and stale-source behavior. Keep index/cache under an explicit generated cache root; never put it in source control or durable backup.

## Task 4.4: Read security and memory tests

Require bounded peak memory, symlink/junction checks, sensitive-content redaction contract, malformed archive handling, and cancellation on large reads.

**Gate 4:** `read_file` parity/security tests pass. Present mismatches and benchmark eligibility; do not waive mismatches for speed.

---

# Phase 5 — Implement `search_files` with TDD

## Task 5.1: Literal content and filename search

Use native filesystem traversal only where behavior matches; otherwise execute pinned/discovered `rg` with argument arrays, never shell interpolation. Match include/exclude, hidden/binary behavior, pagination, context, count/files-only/content output, and limits.

## Task 5.2: Structural search

Use pinned/discovered `ast-grep` or an approved embedded library. Require `language` for AST mode and match current validation/error semantics.

## Task 5.3: Search safety and bounded rendering

Test regex denial/errors, argument injection, huge result sets, Unicode filenames, symlink loops, cancellation, stdout/stderr separation, and redaction.

**Gate 5:** Search parity passes with no command-injection or unbounded-output gap.

---

# Phase 6 — Implement `write_file` with TDD

## Task 6.1: Validation and path safety

Match required fields, string-only content, explicit empty content, parent creation, protected Hermes config/profile paths, cross-profile guard, symlink/junction behavior, and line-number contamination guard.

## Task 6.2: Safe write and result contract

Use same-filesystem temporary sibling plus atomic replace where the Python contract permits. Preserve requested newline/encoding bytes. Return the reviewed status/path/byte fields without leaking sensitive content.

## Task 6.3: Post-write validation

Match supported syntax checks and available LSP/linter behavior using argument arrays and bounded output. A failed validation must report the correct file state and recovery instruction; do not falsely claim rollback if bytes remain changed.

**Gate 6:** Write parity and crash/interruption tests pass in temporary roots. No live profile/repository write is part of this gate.

---

# Phase 7 — Implement `patch` with TDD

## Task 7.1: Exact replace path

Implement unique-match enforcement, `replace_all`, zero/duplicate match errors, exact replacement counts, newline preservation, stale-read guard, and unified diff output.

## Task 7.2: Fuzzy strategies in current order

Port each current strategy independently and lock its precedence with golden tests. Include whitespace, indentation, Unicode punctuation, escape drift, multiline, CRLF/BOM, and adversarial worst cases. Do not replace nine defined strategies with a single approximate matcher unless parity evidence and user approval change the contract.

## Task 7.3: V4A parser and multi-file transaction

Implement add/update/delete/move headers, no-space header variants, traversal/sensitive-path rejection, malformed input, duplicate targets, lock ordering, preflight validation, and all-or-nothing commit where promised.

## Task 7.4: Syntax checks and interruption recovery

Match post-patch checks. Test process kill between temporary write and rename, lock timeout, read-after-patch state, concurrent mutations, and cleanup of temporary siblings.

**Gate 7:** All patch characterization, security, concurrency, and crash tests pass. The Python source remains untouched and enabled.

---

# Phase 8 — Parallel compatibility verification

## Task 8.1: Run the complete parity suite

Run both implementations on the same case IDs and mirrored fixtures. Required report fields:

- source revision and schema digest;
- binary revision/hash;
- total/pass/fail/unsupported counts per tool;
- exact mismatch categories;
- platform and backend;
- no raw private contents.

Any mismatch in mutation, safety, output contract, error class, path handling, or supported format blocks promotion.

## Task 8.2: Run existing core tests read-only

Execute focused Python tests without modifying them:

```bash
rtk pytest tests/tools/test_file_tools.py tests/tools/test_file_operations.py tests/tools/test_file_operations_edge_cases.py tests/tools/test_fuzzy_match.py tests/tools/test_file_tools_container_config.py tests/tools/test_file_tools_cwd_resolution.py tests/tools/test_file_tools_tilde_profile.py -q
```

This proves the fallback remains healthy; it does not prove MCP parity by itself.

## Task 8.3: MCP integration verification in an isolated profile

Create a temporary `HERMES_HOME` and register the release binary there. Run focused existing MCP/config tests and probes, including discovery, cancellation, reconnect, disabled tools, and clean shutdown. Do not change the default profile.

**Gate 8:** Require zero blocking parity/security mismatches. Unsupported remote backends must match the approved scope declaration.

---

# Phase 9 — Benchmark practical value

## Task 9.1: Build a release binary and record provenance

Record selected compiler version, lockfile digest, source revision, binary SHA-256, binary bytes, dependency/license audit, and reproducible build command. Do not commit the binary by default.

## Task 9.2: Run isolated cold-start/resource benchmarks

Measure at least 10 cold trials per mode:

1. Python reference process to ready;
2. MCP process to successful `tools/list`;
3. parallel mode required during migration.

Measure wall time, CPU time, idle RSS, peak RSS, exit behavior, and failed starts. Use OS-reported metrics. Do not sum overlapping module-import measurements as if they were independent.

## Task 9.3: Run warm per-call benchmarks

Use fixed synthetic fixtures and at least 30 warm trials per case after warmups. Include:

- plain reads at 4 KiB, 256 KiB, 2 MiB;
- paginated and structured reads;
- content/files/AST search with fixed match counts;
- write of 4 KiB and 2 MiB;
- exact and fuzzy patch at 512 KiB and 2.5 MiB;
- V4A one-file and multi-file patches;
- success and bounded error paths.

Report median, p95, CPU, peak RSS, throughput, output bytes, success count, and parity result. Keep raw benchmark samples temporary; retain only reviewed aggregate reports.

## Task 9.4: Apply the frozen promotion gate

- **GO:** every behavioral/security criterion passes and all mandatory performance/resource thresholds pass.
- **NO-GO:** parity passes but practical runtime gate fails; keep Python active and do not register in default profile.
- **BLOCKED:** measurement/backend evidence is incomplete; state the smallest missing probe.

Do not tune fixtures or thresholds after seeing results without a new approved benchmark phase.

**Gate 9:** User reviews the benchmark report and chooses GO/NO-GO. GO authorizes only recovery preparation, not live config cutover.

---

# Phase 10 — Versioning, recovery, and update-survival proof

## Task 10.1: Secret/privacy and repository-scope review

Verify the independent repository contains only source, contracts, tests, reviewed docs, lockfiles, and license notices. Exclude build output, caches, fixture temp trees, raw benchmark data, user files, credentials, config dumps, sessions, and Graphify output.

## Task 10.2: Approval-gated commit

After presenting exact paths and diff, request separate approval to commit only the independent MCP repository. Do not push.

Post-commit verification:

```bash
rtk proxy git diff --cached --check
rtk git status --short
rtk git show --stat --oneline HEAD
rtk git show --check HEAD
```

## Task 10.3: Create a recoverable customization snapshot

After separate approval, create a secret-filtered Git bundle or approved snapshot in the established customization recovery system. Verify clone/restore into a temporary directory and rebuild/test from the restored source. A dirty tree or stash is not recovery evidence.

## Task 10.4: Prove update isolation

Use updater source/dry-run evidence first. If a real Hermes update is separately approved later:

1. record MCP repository HEAD and aggregate file count/hash manifest;
2. run the supported safe update workflow;
3. verify the sibling MCP repository HEAD/content manifest is unchanged;
4. rebuild/test or run the existing binary;
5. keep core Python file tools available.

**Gate 10:** No activation until versioned source, verified restore, and update-isolation evidence exist.

---

# Phase 11 — Parallel registration in the default profile

## Task 11.1: Register without disabling Python

After explicit default-profile config approval, use the selected release binary path:

```bash
rtk hermes mcp add file_operations_native --command 'C:/Users/ACER/AppData/Local/hermes/optional-mcps/file-operations-mcp/<release-binary>' --args --stdio
rtk hermes mcp test file_operations_native
rtk hermes mcp list
```

Exact binary name and arguments are filled after Gate 1. Do not place credentials in `--env` or command arguments.

## Task 11.2: Enable the four MCP tools while keeping built-ins enabled

```bash
rtk hermes tools enable file_operations_native:read_file file_operations_native:write_file file_operations_native:patch file_operations_native:search_files --platform cli
rtk hermes tools list
```

Start a fresh Hermes session. Verify both native MCP names and built-in Python file tools are discoverable. Run only synthetic/temp-root smoke cases.

## Task 11.3: Observe the bounded parallel pilot

For an approved number of local/co-located tasks, record aggregate calls, success/failure, latency, MCP restarts, and rollback events. Do not capture paths, contents, patches, search queries, transcripts, or credentials.

**Gate 11:** Review the parallel pilot. Separate approval is required to disable the built-in `file` toolset.

---

# Phase 12 — Config-only cutover and rollback drill

## Task 12.1: Capture targeted pre-change config evidence

Record only whether built-in `file` and the four MCP tools are enabled. Do not copy the whole config or secret-bearing MCP environment.

## Task 12.2: Disable built-in file tools through config

Only after explicit cutover approval:

```bash
rtk hermes tools disable file --platform cli
rtk hermes tools list
```

Start a fresh session and verify the four MCP tools operate on a temporary workspace. Do not remove the Python source or its dependencies.

## Task 12.3: Exercise config-only rollback

Rollback order prevents a tool-availability gap:

```bash
rtk hermes tools enable file --platform cli
rtk hermes tools disable file_operations_native:read_file file_operations_native:write_file file_operations_native:patch file_operations_native:search_files --platform cli
rtk hermes tools list
```

Start a fresh session. Verify built-in `read_file`, `write_file`, `patch`, and `search_files` on temporary fixtures. Keep the MCP server registered but disabled for diagnosis; removing it is a separate decision:

```bash
rtk hermes mcp remove file_operations_native
```

## Task 12.4: Choose the final state after rollback proof

- If pilot and rollback pass: re-enable MCP tools and disable built-in `file` using the same reviewed config-only sequence.
- If any fault remains: leave built-in `file` enabled and MCP tools disabled.

**Gate 12:** User approves final opt-in state. No global default change, source deletion, or MCP removal is implicit.

---

# Phase 13 — Documentation and closure

## Task 13.1: Complete internal operations documentation

**Modify in independent repository:**

- `README.md`
- `docs/compatibility.md`
- `docs/operations.md`
- `docs/rollback.md`

Document:

- supported Hermes revision/schema digest;
- supported OS/backend boundaries;
- build and test commands;
- MCP registration and tool enable/disable commands;
- parallel mode, cutover, rollback, fresh-session requirement;
- binary/source provenance and recovery procedure;
- known unsupported behavior;
- benchmark result and limitations;
- update-survival verification.

Do not add a second active copy of these instructions inside core.

## Task 13.2: Update Graphify only where applicable

Do not run Graphify against unchanged core. If the independent repository is intentionally Graphify-enabled later, keep generated output ignored and rebuildable. Never commit generated graph output by default.

## Task 13.3: Final verification bundle

Run:

1. selected-language format/lint/unit/security/dependency/license gates;
2. full MCP parity suite;
3. focused unchanged Python fallback tests;
4. isolated-profile MCP/config integration tests;
5. release build and binary hash;
6. aggregate cold/warm benchmark check against frozen thresholds;
7. independent repository `git diff --check` and status;
8. default-profile targeted tool/MCP state check;
9. restore/rebuild smoke test from approved bundle;
10. config-only rollback smoke test in a fresh session.

## Task 13.4: Close with one bounded outcome

- **GO:** MCP is opt-in active, fallback is config-only and tested, source is independently versioned/recoverable, and practical performance gates pass.
- **NO-GO:** Python remains active, MCP is disabled/not registered, and the benchmark explains why no rollout occurred.
- **BLOCKED:** exact missing parity, backend, resource, or recovery evidence is recorded; no partial cutover remains.

No commit, push, release, permanent deletion, or core cleanup is automatic.

---

## 4. Verification matrix

| Slice | Required proof | Boundary probe | Rollback |
|---|---|---|---|
| Contract freeze | Schema digest + behavior matrix | Pinned core revision | Delete uncommitted contract files |
| Protocol shell | MCP handshake/list/cancel/shutdown tests | stdout purity | Remove independent uncommitted repo |
| `read_file` | Golden parity + bounded memory | Structured/archive/symbol edge cases | Revert independent repo commit |
| `search_files` | Golden parity + injection tests | `rg`/`ast-grep` missing/error cases | Revert independent repo commit |
| `write_file` | Mirrored fixture hashes | protected paths + interrupted write | Restore temporary fixture; revert commit |
| `patch` | Exact/fuzzy/V4A parity | traversal, locks, crash tests | Restore mirrored tree; revert commit |
| Benchmark | Frozen thresholds + aggregate evidence | cold/warm and resource metrics | NO-GO; Python remains active |
| Recovery | Clone/restore/rebuild from bundle | separate temporary root | Keep original repo and bundle |
| Parallel registration | Both implementations visible | fresh session + temp workspace | Disable MCP tools |
| Cutover | MCP-only tool visibility and smoke | default profile, fresh session | Enable `file`, disable four MCP tools |
| Update isolation | sibling repo unchanged | supported safe update boundary | restore from verified bundle |

## 5. Principal risks and controls

| Risk | Control / stop condition |
|---|---|
| MCP cannot see Modal/Daytona workspace | First release is co-located only or stop until backend routing is designed |
| Built-in disable removes all four tools | MCP must pass parity for all four before `hermes tools disable file` |
| Python import/RAM remains | Make no cold-start/RAM-saving claim without full-process evidence |
| Fuzzy port changes precedence | One golden test per strategy and overlap/precedence cases |
| Patch partially mutates files | Preflight all operations, deterministic lock order, temp siblings, crash tests |
| Secret/path leakage | Synthetic fixtures, structured redaction, no content telemetry/logging |
| Symlink/junction escape | Resolve and revalidate at operation boundary; Windows and POSIX tests |
| Search command injection | Argument arrays only; no shell interpolation |
| Archive/document decompression bomb | Entry/size/ratio/depth limits and cancellation |
| Dynamic workspace changes | Explicit co-location/root contract; fresh MCP process when workspace changes |
| Upstream schema drift | Store pinned source revision/digest; block activation on mismatch until parity rerun |
| Update deletes custom server | Sibling repository plus verified source bundle and update-isolation proof |
| Extra process erases runtime value | Frozen end-to-end latency/RSS gate; NO-GO if missed |
| Configuration leaves no file tools | Rollback order always enables Python before disabling MCP |
| Duplicate active implementations confuse the model | Parallel state is temporary and named; final state exposes only approved implementation |

## 6. Open decisions, ordered by impact

1. Select Rust, Go, or C after Phase 1 evidence.
2. Approve local/co-located-only first release or require Modal/Daytona backend parity.
3. Approve exact process-startup and additional-idle-RSS thresholds.
4. Decide whether every current structured-document and symbol language is release-blocking or may be explicitly unsupported in v1; config cutover cannot proceed while any required behavior is unsupported.
5. Decide whether the independent repository gets a private remote in addition to a verified local bundle; no remote is created by default.
6. Approve each separate mutation boundary: repository creation, dependencies, code, commit, bundle, default-profile registration, built-in disable, and final rollout.

## 7. Immediate next approval gate

The next permitted step is **Phase 0 only**: read-only preflight, update-boundary verification, and contract freeze. It creates no repository, installs no dependency, changes no config, invokes no provider, and modifies no core source.

Approval to execute this plan means only Phase 0 unless the user explicitly names a later phase and scope.
