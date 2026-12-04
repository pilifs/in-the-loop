# Proof Workflow review

Mutate the registered logger configuration and respect dotted name boundaries

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `3b80d405578a`.** The original JVM observation was `{"return": "[true, true]"}`.

**Landed revision `37374d9facd9`.** The original JVM observation was `{"return": "[false, true]"}`.

The additional runtime on both original revisions passed its offline setup operation `8a7e51801967`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/logging-log4j2/compare/3b80d405578ac732cbc28aca3cc21491acc07fe7...37374d9facd9460a7c3eb0954fa9dbee3942572b) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4419) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent keeps the registered object's state [true,true]. Merge gives [false,true]. Both retain the same mapped object and config count.

Set additivity false, then true through the mismatched registration key.

A successful change must reach the logger's registered configuration. The original code mutates a candidate which loses putIfAbsent.

Falsifier — Either state trace differs, or a replacement object hides the mutation.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/receipts/3f8363c42607fbd298986d2b7c13dfaf007e5bd612e6b250e443e572139e1a08.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[true, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)

### Variation · q2

Parent remains [true,true]. Merge yields [true,false] on the same registered object.

Reverse only the setter order to true, then false.

The last supplied setting determines the final flag, and the first read exposes each transition.

Falsifier — A stale final flag or a second config appears.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/receipts/15e61c5506104e8160f15d4b884f439c241a26d318a1a8c8bdf4bc42ca968fa5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[true, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[true, false]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)

### Control · q3

Both give [false,true], unchanged identity and count.

Change the registered object's name to match its key, leaving the original false-then-true calls fixed.

Exact-name registration goes through the direct update on both pins.

Falsifier — The ordinary logger fails to track either setter.

Independent control — Independent expected readback: Exact-name registration goes through the direct update on both pins.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/receipts/51bd9a57db09de400422ad95f7e2d21779df430512fb1e93a46d545f0d83e9f3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[false, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[false, true]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)

### Challenge · q4

Parent returns four TRACE values. Merge returns [TRACE,TRACE,INFO,INFO].

In the caller-classloader LoggerContext configure four exact names at INFO: com.foo, com.foo.child, com.foobar and com.foobar.child. Call Configurator.setAllLevels("com.foo", TRACE), then read Logger.getLevel() in that stated order.

Logger ancestry requires a dot boundary. The reported second bug and pinned LoggerTest distinguish a sibling whose characters share a prefix.

Falsifier — Either true descendant stays INFO, or a sibling changes on the merge.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/receipts/ee5015e693ab0d5aa1dc84d750de9a6c3f9aa41d7b6fa217d92e9dd16dd02bdf.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[TRACE, TRACE, TRACE, TRACE]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)
- **fix** · finite original JVM · matched. {"return": "[TRACE, TRACE, INFO, INFO]"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/observations.json)

### Formal obligation · general

Mutate the registered logger configuration and respect dotted name boundaries

All supported public inputs, configurations and operation histories at this entry.

The new AbstractConfigurationTest exercises mismatched registration for addAppender, addFilter and setAdditive, null guards, and duplicate appender names. In the latter fixture the logger must receive the supplied appender even when its name is already registered to another object. The distinct LoggerTest exercises name boundaries, including root and a trailing dot. Looking only at map size or checking only the parent logger misses both failures.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 38.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4419-0ba38f8f/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
