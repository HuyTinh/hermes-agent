---
name: bounded-maven-verification
description: Use for Maven/Spring tests. Keep raw logs out of context.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [maven, spring-boot, java, verification, token-efficiency]
    related_skills: [java-springboot-production, code-verification]
---

# Bounded Maven Verification

## Overview

Use the local bounded verifier for Maven/Spring Boot test execution so the model receives a compact, truthful verification envelope instead of raw Maven/Surefire console logs. The verifier retains a full secret-redacted log for follow-up debugging.

## When to Use

- Running `mvnw test`, `mvn test`, or Maven-focused Spring Boot tests.
- Verifying Java changes where Maven output could be large.

Do not use it for Maven goals other than `test`; run those normally with bounded terminal output where possible.

## Required Command

First select exact direct test classes from the git diff:

```bash
python C:/Users/ACER/AppData/Local/hermes/hermes-agent/scripts/select_maven_tests.py \
  --project "<absolute Spring Boot project path>"
```

- If `SELECTOR` is a class list, run the bounded verifier with that exact value.
- If `SELECTOR: NONE`, do **not** expand to the full suite automatically. Report that no direct Java test was identified and request a manual selector only if verification is still needed.

Run the selected tests through this script, never direct `./mvnw test`:

```bash
python C:/Users/ACER/AppData/Local/hermes/hermes-agent/scripts/bounded_maven_verify.py \
  --project "<absolute Spring Boot project path>" \
  --test "<selector returned above>" \
  --log-dir "C:/Users/ACER/AppData/Local/Temp/hermes-maven-verify" \
  --max-chars 1800
```

For a user-specified selector, pass it directly:

```bash
--test "ClassOneTest,ClassTwoTest"
```

The tool returns only:
- `VERIFY: PASS|FAIL` and elapsed time;
- total tests, failures, errors, skipped;
- at most 12 failed tests;
- path to a full redacted log; and
- a short diagnostic preview.

## Execution Rules

1. **Focused first.** For a narrow change, identify and run only directly related tests with `--test`.
2. **One canonical lane.** For Maven `test`, run only `select_maven_tests.py` followed by `bounded_maven_verify.py`; never substitute raw `mvn`, `mvnw`, `mvn.cmd`, `mvnw.cmd`, `mvnd`, or `rtk test mvn`. The verifier invokes the Windows wrapper directly, so Git-Bash/MSYS quoting experiments are out of scope.
3. **One fresh result per unchanged revision.** After a PASS, immediately run only `git diff --check` and report completion. Do not create an ad-hoc verifier, repeat the selector/test, inspect Maven launchers, or try alternate wrappers when source, tests, Maven configuration, and selector are unchanged.
4. **Full suite only when justified.** Use it before merge/release or for cross-module changes.
5. **Failure triage.** A timeout or nonzero envelope is a failure. Read the saved redacted log, identify the cause, change the relevant source/configuration, then rerun the same canonical command once. Do not try alternate launch commands.
6. **Preserve evidence.** Report the envelope values and full-log path. Never claim a pass when the verifier exit status is nonzero.

## Known Baseline

For `D:\work\pap\projects\pap-cmms-be`, the initial pilot verified a focused Import Receipt suite with 102 passing tests. A full suite observed 709 tests with 9 failures and 3 errors in Asset, Material Request, and Work Order tests; treat this only as a historical baseline and re-check it after relevant changes.

## Verification Checklist

- [ ] Used `bounded_maven_verify.py`, not raw `mvnw test`.
- [ ] Included the exact focused selector or stated why a full suite ran.
- [ ] Reported exit status, elapsed time, totals, and the full-log path.
- [ ] Opened full logs selectively only when debugging a relevant failure.
