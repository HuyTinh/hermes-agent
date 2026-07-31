# java-springboot-production: Java/Maven token-efficiency candidate

Scope: Phase 1 workflow guidance only; no source, Maven script, config, plugin, or tool-schema change.

Evidence type: deterministic structural validation, not runtime token telemetry.

Changed behavior: final verification runs once per unchanged revision; normal Maven tests use the bounded verifier directly; raw/alternate Maven launchers are reserved for failure triage; Windows/MSYS discovery starts narrow.

Hard boundaries retained: direct selectors, bounded verifier, scoped `git diff --check`, focused tests, full-log handle, and no fabricated PASS.

Rollback: restore the pre-adoption backup stored in this proposal, or commit `b852fd6`.
