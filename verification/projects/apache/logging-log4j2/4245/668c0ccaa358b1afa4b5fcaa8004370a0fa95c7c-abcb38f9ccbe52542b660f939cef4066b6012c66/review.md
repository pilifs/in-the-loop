# Proof Workflow review

Render an empty CSV row for a message with null parameters

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `668c0ccaa358`.** The original JVM observation was `{"return": "NullPointerException"}`.

**Landed revision `abcb38f9ccbe`.** The original JVM observation was `{"return": "true|0d0a"}`.

The additional runtime on both original revisions passed its offline setup operation `4549534d361f`. [Runtime setup and artifact digests](runtime-setup.json)

[Landed comparison](https://github.com/apache/logging-log4j2/compare/668c0ccaa358b1afa4b5fcaa8004370a0fa95c7c...abcb38f9ccbe52542b660f939cef4066b6012c66) · [Submitted PR](https://github.com/apache/logging-log4j2/pull/4245) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent throws NullPointerException. Landed returns exactly R.

Message returns null parameters and text plain.

A parameter layout emits fields from the parameters. With none, only the record terminator remains.

Falsifier — Empty output, a literal null field, formatted message text, or an exception on the landed revision.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/receipts/f7cb013a6f2ea0e655028df109a7d7f67d2796f33c23eae27a8ee32da83d70b1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|0d0a"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)

### Variation · q2

Both return exactly R.

Change only the parameters result from null to new Object[0].

The empty array denotes the same arity through a different representation.

Falsifier — Different record terminators or an added field.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/receipts/6f7e7f7acf9628ecf4b1b4cc0580ea2e280d5dd5fb4aad61eb859a6a6e2f872b.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|0d0a"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|0d0a"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)

### Control · q3

Both return A,B followed by R, with A first.

Return a two-element array [A,B].

Commons CSV writes fields in input order.

Falsifier — Reversal, dropped field, or unquoted additional delimiter.

Independent control — Independent expected readback: Commons CSV writes fields in input order.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/receipts/b305ed69774af42d1c1562b415677754df149546ef70a3020a26a1530cc056f5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|412c420d0a"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|412c420d0a"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)

### Challenge · q4

Parent throws NullPointerException. Landed returns the single character ~.

Use the intent event with CsvParameterLayout.createLayout(CSVFormat.DEFAULT.withRecordSeparator("~")).

Empty rows must honor the caller’s configured terminator.

Falsifier — A hard-coded newline, dropped row, or an escaped terminator.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/receipts/49637b259d8723dd2b8037d1dce8a27664359623b68dab73d32563fdd4cc3a64.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)
- **fix** · finite original JVM · matched. {"return": "~"} [Evidence](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/observations.json)

### Formal obligation · general

Render an empty CSV row for a message with null parameters

All supported public inputs, configurations and operation histories at this entry.

Issue #4243 reports the exception and missing appender output. The landed test asserts the plain SimpleMessage result directly. Merely checking for successful logging can hide an omitted row.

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
The first useful job result arrived 38.9 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-logging-log4j2-4245-13a3ab5c/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
