# Proof Workflow review

Scope the preferred-election regression to the partition whose ISR is ready

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `a6615d4a795f`.** The original JVM observation was `{"return": "[PREFERRED:all]|[success:T, error:U]|[1]"}`.

**Landed revision `fdad93e630bf`.** The original JVM observation was `{"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"}`.

[Landed comparison](https://github.com/apache/kafka/compare/a6615d4a795f1e5c4525bce20c871e9e86a17c88...fdad93e630bf00062b36bbee5c6f94d87eac15e4) · [Submitted PR](https://github.com/apache/kafka/pull/24444) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent requests PREFERRED on all partitions, reports T's election then U's error and fails. Landed requests PREFERRED on T alone, reports T's election and succeeds.

Use the checked-in selector, with U unavailable

Only T's ISR has been awaited. U is outside the named target but inside the all-partitions domain.

Falsifier — A request for U from the landed arguments, a missing T, or success despite the requested U failing.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/receipts/a369424ed8aa5b0c516579706ef0dd094524083025d7efffe12c6dc2eecef7cb.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[PREFERRED:all]|[success:T, error:U]|[1]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)
- **fix** · finite original JVM · matched. {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)

### Variation · q2

Parent still passes null, prints T's success before U's error, and exits 1. Landed still passes the singleton T, prints only T's success and exits 0.

Reverse only the mock response's source insertion order to U then T, filtering by the same selector

Diagnostic category order is independent of the iteration order of the response. Each nonempty category has one member.

Falsifier — Parent prints U's error before T's success, or either status or scope changes on reversal.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/receipts/f06a5376af5dcadc6f49f4472fb888d67f689273c658a7ba14b77d28900214c6.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[PREFERRED:all]|[success:T, error:U]|[1]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)
- **fix** · finite original JVM · matched. {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)

### Control · q3

Both request exactly T once, report T and succeed.

Supply the same explicit T selector on both pins with U unavailable

There is no production-file delta. Scope follows the argument vector even on the parent.

Falsifier — The parent requests all, U appears in either response, or either command fails.

Independent control — Independent expected readback: There is no production-file delta. Scope follows the argument vector even on the parent.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/receipts/3afde45a6d7eddf7463f839ca6522606f78630fc9d3020ec59fcf9471bbbb3a2.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)
- **fix** · finite original JVM · matched. {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)

### Challenge · q4

Parent reports T's successful election, then U's already-elected diagnostic and exits 0. Landed again reports only T and exits 0.

Keep the intent fixture and selectors. Give U an ElectionNotNeededException, indicating its preferred leader is already elected

A legitimately unchanged partition is a successful no-op with a distinct diagnostic. It is visible only within the requested scope.

Falsifier — Failure on the no-op, U printed for the targeted invocation, or missing or reversed categories on the all-partitions call.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/receipts/7862533762c2fbac9266b076e4ef9ee12e43bb21d19eab614c7ea735f1286471.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[PREFERRED:all]|[success:T, noop:U]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)
- **fix** · finite original JVM · matched. {"return": "[PREFERRED:[preferred-topic-0]]|[success:T]|[0]"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/observations.json)

### Formal obligation · general

Scope the preferred-election regression to the partition whose ISR is ready

All supported public inputs, configurations and operation histories at this entry.

The PR attributes the intermittent parent failure to unsynchronized internal partitions after a restart. The upstream integration test orders the target leader checks as broker ID 1, then 2 after stopping 1, then 1 after restarting 1, waiting for its target ISR membership and running the election. The in-process observations isolate command scope and classify responses. They do not measure flake frequency or show an actual controller movement.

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
The first useful job result arrived 50.2 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95.json)

## Setup limitation

Bind the offline Gradle runtime by whole-JAR digest to the independently rebuilt consumer inventory. The two archives differ. The retained-runtime task verifies and reuses the exact offline bytes.

- [First differing archive, both inventory receipts and the retained runtime](runtime-binding.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-kafka-24444-fdb40e95/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
