---
name: java-springboot-production
description: Use when creating, modifying, reviewing, debugging, or verifying a Java Spring Boot service. Apply production-oriented architecture, API, persistence, security, and evidence-based build/test gates without silently changing dependencies, infrastructure, or data.
version: 1.2.0
author: Hermes Agent
license: MIT
platforms: [windows, linux, macos]
metadata:
  hermes:
    tags: [java, spring-boot, maven, gradle, testing, jpa, security]
    related_skills: [test-driven-development, code-verification, evidence-first-qa, database-recoverability-integration]
    provenance: references/provenance.md
---

# Production Java Spring Boot

## Overview

Deliver Spring Boot changes as a vertical slice with explicit architecture and executable verification. Preserve the project's actual Java, Spring Boot, build, testing, database, and deployment conventions; never replace them with generic defaults.

The default is safe and bounded: inspect first, make the smallest compatible change, then run the applicable project wrapper command. Do not claim a service builds, tests, migrates, or is production-ready without the corresponding real evidence.

## When to Use

Use when the requested work concerns a Java Spring Boot application, including new endpoints, business services, JPA persistence, configuration, tests, security, incident fixes, or code review.

Do not use for Java without Spring Boot, Android, Quarkus, Micronaut, infrastructure-only work, or database migrations without an approved application change. Load the specialized database/recovery workflow for restore or migration operations.

## Discovery Before Editing

1. Identify the build surface before changing code. Inspect only project files needed to establish:
   - Maven wrapper (`mvnw`/`mvnw.cmd`) or Gradle wrapper (`gradlew`/`gradlew.bat`);
   - declared Java and Spring Boot versions;
   - modules, existing test conventions, active profiles, database migration tooling, and CI commands.
   Prefer wrappers over globally installed Maven or Gradle.
2. Find the closest feature and test precedent. Preserve its package, error contract, authorization model, persistence style, and naming conventions unless the user approved a design change.
3. Classify the change boundary: API, business logic, persistence, configuration, security, migration, or an external integration. A cross-boundary change needs tests at every affected boundary.

Completion criterion: the actual project toolchain, precedent, and affected boundaries are named before implementation starts.

### Small-change execution lane

Use this lane when the change is limited to at most four production/test files and does not add a dependency, migration, authorization change, external integration, or cross-module contract:

1. Batch the targeted diff, symbol search, and closest test lookup once.
2. Do not delegate implementation or independent review unless the user explicitly asks for it or discovery identifies a listed excluded boundary.
3. Make the smallest compatible edit.
4. For Maven tests, load and follow `bounded-maven-verification`: select exact direct tests, run its bounded verifier once, then run `git diff --check`.
5. Stop after the focused PASS and diff check. Repeat verification only after a material edit or changed test/build input.

Completion criterion: the task has one discovery batch, one edit sequence, and one fresh focused verification result; no duplicated inspection, ad-hoc scripts, or alternate Maven launch attempts remain.

## NFR, Architecture, and Performance Decision Gates

For an API, persistence, cache, queue, external integration, or module-boundary change, identify the relevant non-functional contract before selecting an implementation: latency/throughput, availability, consistency, security/privacy, compatibility, maintainability, or operational cost. State only the objectives the project can actually support; do not label a design "optimized", "scalable", or "highly available" without a workload, metric, and acceptance boundary.

- Treat static analysis, lint, and coverage as review leads, not quality verdicts. Review them with the affected boundary, a representative complex test, and the stated business invariant.
- For a new framework, cross-service protocol, persistence model, cache topology, or external integration, use research/plan or an explicitly approved bounded spike/reference component before broad adoption. The spike must name compatibility, failure behavior, test seam, expected evidence, and rollback.
- Do not add a cache, database index, queue, batching, fetch strategy, pool adjustment, or async parallelism merely as a generic improvement. First establish a representative workload and baseline; change one variable; measure the same metric again; record downstream assumptions and rollback.
- Prefer the existing project architecture and smallest vertical slice that proves the uncertain boundary. Do not split a service into microservices, add distributed infrastructure, or alter a deployment model without explicit approval and operational evidence.

Completion criterion: the decision names the affected NFRs, observable acceptance evidence, any unverified assumption, and a reversible scope; architecture and performance claims are never inferred from a pattern alone.

## Architecture and Dependency Boundaries

- Organize new code by feature/domain where it matches the repository convention; do not create a horizontal package hierarchy merely for a new feature.
- Use constructor injection for required dependencies and make dependency fields `private final`. Do not introduce field injection.
- Keep controllers as HTTP adapters, services as business/transaction boundaries, and repositories as persistence adapters.
- Services are stateless. Do not store request, transaction, or mutable user state in singleton beans.
- Use utility classes only when a cohesive abstraction is absent; make a pure static utility `final` with a private constructor.
- Do not add starters, libraries, annotation processors, code generators, frameworks, or cloud SDKs without explicit approval and a stated purpose, version compatibility, and rollback.

Completion criterion: ownership of HTTP, business, and persistence behavior is explicit, and no new dependency is implicit.

## HTTP API Contract

- Define clear resource-oriented routes that match local API conventions.
- Use explicit request/response DTOs (records when compatible with the project's Java baseline). Do not return JPA entities directly from controllers.
- Validate public inputs at the DTO boundary with `@Valid` and applicable Bean Validation annotations. Validate path/query input as well when the framework/project precedent requires it.
- Preserve or introduce one consistent error response contract through the project's existing `@ControllerAdvice` / `@ExceptionHandler` boundary. Do not leak exception messages, stack traces, entity internals, or secrets.
- For collection endpoints, follow the repository's pagination, sorting, and filtering contract. Do not return an unbounded collection where an established paginated contract exists.
- Preserve compatibility for existing clients unless a versioning/deprecation change is explicitly approved.

Completion criterion: request schema, response DTO, validation behavior, authorization, status codes, and failure schema each have an implementation location and a test seam.

## Configuration and Secrets

- Bind structured settings through `@ConfigurationProperties` with validation when settings are a cohesive group. Keep environment-specific variation in the project's approved profile/config mechanism.
- Never hard-code passwords, tokens, connection strings, private keys, or production endpoints. Do not read `.env`, secret stores, CI credentials, or cloud credentials to diagnose a task.
- Use safe development/test defaults only when they match project practice; production values must be supplied externally.
- Treat configuration changes as a public operational contract: document required non-secret keys, defaults, profile behavior, and validation failure behavior in the relevant project location.

Completion criterion: no secret value is added or exposed; required configuration is typed, externally supplied, and tested at its boundary when practical.

## Business Logic, Transactions, and Persistence

- Put business rules in services. Keep transactions at the narrowest service-method boundary that maintains the business invariant.
- Do not hold a database transaction while performing slow external I/O unless an established, reviewed project pattern requires it.
- Use Spring Data repositories for ordinary access. For custom queries, use parameter binding; never construct SQL/JPQL by concatenating untrusted values.
- For read-heavy queries, use projections or deliberate fetch strategies when the data contract does not need full entities. Investigate observed N+1 behavior rather than adding fetch joins preemptively.
- Preserve aggregate/invariant rules in the service layer. Do not expose repository entities as API models.
- Database schema changes, destructive data work, backfills, and migration execution require explicit user approval. A source-level migration file is not proof of upgrade, rollback, or recoverability.

Completion criterion: transaction ownership, query parameterization, entity/DTO boundary, and any migration approval state are explicit.

## JPA Aggregate and Query Evidence Gate

For a relationship, lifecycle, projection, or list/search change, make the persistence contract explicit before choosing annotations or query tooling:

- Name the foreign-key owner, aggregate/lifecycle owner, cardinality, optionality, and whether a child can exist or be deleted independently. Use cascade or `orphanRemoval` only when the child lifecycle is exclusively owned and the business deletion rule is explicit; never add either as a convenience default.
- For a bidirectional association, expose one intentional domain helper that makes both in-memory sides consistent. The helper must preserve the aggregate invariant; it is not a public generic setter.
- Relationship persistence evidence must go beyond an in-memory collection assertion: persist, flush, clear, reload, then assert the foreign key, row lifecycle, and invariant using the project's existing persistence-test convention. Do not introduce a database/container solely for this check without approval.
- Public list/search requests must impose a bounded page size, an allowlist of filter and sort fields/directions, and deterministic ordering. Choose `Page`, `Slice`, cursor, or another local contract based on client needs and count-query cost; do not expose unconstrained framework query inputs.
- Use a value object or `@Embeddable` only for a cohesive domain concept with an invariant, equality/immutability semantics, or behavior that belongs with that value. Do not wrap every scalar, expose the embedded representation as the API contract, or put secret-bearing behavior there.
- For changed read/query paths with relationship, projection, fetch-strategy, cardinality, or pagination risk, inspect the generated SQL/query shape or equivalent repository evidence when practical. Investigate observed N+1, over-fetch, unstable ordering, and unexpectedly costly count queries; do not enable `EAGER`, fetch joins, Querydsl, indexes, or query plugins as generic fixes.
- Keep simple access in the local Spring Data repository style. Put genuinely complex read behavior behind a focused repository/query-adapter interface with explicit result shape and repository integration evidence; adding a query library or annotation processor requires separate approval.

Completion criterion: relationship ownership/lifecycle, externally controllable query bounds, result shape, and persistence/query evidence are explicit; no mapping or performance claim is inferred from an annotation alone.

## Security, Logging, and Observability

- Reuse the existing Spring Security configuration and authorization model. New public endpoints require an explicit authentication/authorization decision and tests.
- Store passwords only using the configured strong password encoder; never implement custom password hashing.
- Use SLF4J and parameterized messages. Do not use `System.out`, concrete logging APIs, or string concatenation in log calls.
- Do not log credentials, session identifiers, access tokens, password material, raw sensitive request payloads, or personal data beyond established redaction policy.
- Preserve existing health, metrics, tracing, and correlation-ID conventions. Adding observability infrastructure requires approval; do not claim it is present from a dependency alone.

Completion criterion: endpoint authorization and sensitive-data handling are reviewed; logs are structured/parameterized and do not introduce sensitive output.

## Test and Verification Matrix

Use the repository's existing fast and broad test tiers rather than inventing a new CI schedule or tool. Start with the smallest fast evidence that covers the change (focused unit/slice test, configured lint/static analysis, or compilation); expand to integration, Testcontainers, contract, chain, external-adapter, or load evidence only when the changed boundary requires it. A broad/slow tier is not optional when the public claim depends on that boundary, but it must be reported separately from focused evidence.

Coverage and static-analysis scores do not establish correctness by themselves. A new behavior needs assertions for the applicable happy path, representative failure/invalid path, business invariant, and API/persistence/configuration/security boundary; mock only collaborator boundaries, not internal implementation details merely to raise coverage.

Choose the smallest evidence that covers the change, then broaden only for affected boundaries:

| Change boundary | Minimum evidence |
|---|---|
| Pure service/business rule | JUnit 5 unit tests; mocks only at collaborator boundaries |
| Controller/request contract | `@WebMvcTest` or existing web test style; validation, auth, status/error body |
| Repository/query | `@DataJpaTest` or project equivalent; query/projection semantics |
| Multi-layer application behavior | Existing `@SpringBootTest` convention with focused assertions |
| Database/broker/external adapter | Existing Testcontainers/integration convention; do not introduce Docker or a service runtime without approval |
| Config/profile behavior | Focused context/configuration-properties test or project-established equivalent |
| Schema migration/recovery | Approved live or disposable integration evidence plus recovery workflow; source compilation alone is insufficient |

After the final edit:

1. Run formatter/linter/checker already configured by the project, if any.
2. Run the smallest focused tests covering changed behavior.
3. Run the appropriate project command when the change affects production code or a broad boundary:
   - Maven `test`: use the exact selector and `bounded_maven_verify.py` required by `bounded-maven-verification`; never invoke Maven test commands directly. After the final material edit, run one final bundle only: that verifier plus `git diff --check -- <changed paths>`. Do not create an ad-hoc script or rerun a passing selector unless an input changed or the user explicitly requests a fresh rerun.
   - Maven non-test lifecycle goals (for example `compile`): prefer `mvnw.cmd` on Windows or `./mvnw` elsewhere, using the repository's configured target.
   - Gradle: prefer `./gradlew test` or `gradlew.bat test`; use the repository's configured task rather than assuming `build`.
4. Capture exit status and material output. If a command cannot run, report the concrete missing prerequisite or failure; never synthesize passing results.

Completion criterion: final claims state the exact commands actually run, their result, and whether evidence was focused, affected-module, or full-suite.

## Review Checklist

For a bounded review, use this order: inspect the changed API/business/persistence/security boundary and closest precedent; read configured lint/static-analysis output as triage; trace a representative complex test to reveal collaborators and invariants; then assess contracts, failure modes, authorization, transaction scope, and verification gaps. Do not rewrite solely because a generic guideline prefers another style.

Flag with source evidence rather than silently rewriting when you find:

- field injection or mutable singleton request state;
- controller business logic, JPA entities exposed through API, or missing validation;
- missing/ambiguous error contract;
- hard-coded secrets, credentials in config, or sensitive logs;
- SQL/JPQL built from untrusted string concatenation;
- overly broad or missing transaction boundaries;
- unbounded list reads where the local contract expects pagination;
- newly added dependency without purpose/compatibility evidence;
- missing test coverage for a new public behavior;
- migration/recovery or external-integration claims without executable evidence.

Completion criterion: each finding names a file/location, violated contract, impact, and proportionate verification or remediation.

## Side-Effect Boundary

Do not, without specific user authorization:

- add/upgrade dependencies or build plugins;
- execute schema migrations, data backfills, destructive SQL, or production-like services;
- start containers, access cloud accounts, secret managers, or credential stores;
- change CI, deployment, profile defaults, authentication policy, or production endpoints.

When an approved action has a data or operational side effect, state scope, expected effect, verification, and rollback before execution.

## Common Pitfalls

1. Treating a green compilation as API or database proof. Run contract/integration evidence appropriate to the changed boundary.
2. Returning entities directly because it is faster. Keep API DTOs separate to control serialization, validation, and compatibility.
3. Using `@Transactional` as a blanket annotation. Identify the business invariant and keep the transaction narrow.
4. Loading the full Spring context for every test. Prefer slices/unit tests unless the interaction itself requires application-context evidence.
5. Turning a generic review into an automatic rewrite. Preserve local conventions and ask before material architecture, dependency, or operational changes.
6. Copying commands across operating systems. Prefer wrapper detection and use `.cmd`/`.bat` forms when Windows is the target.

## Verification Checklist

- [ ] Build system, Java/Spring versions, modules, and local precedent were inspected.
- [ ] Dependencies were injected by constructor and boundaries remain controller/service/repository/DTO.
- [ ] Public inputs are validated; errors and authorization follow the local contract.
- [ ] Configuration is externalized and no secret or sensitive log value was added.
- [ ] Queries are parameterized; transaction scope is explicit; migrations have explicit approval.
- [ ] Tests match every changed boundary.
- [ ] Exact wrapper commands and real results are reported without overclaiming scope.
- [ ] Any operational side effect had prior approval, a rollback path, and appropriate live evidence.
