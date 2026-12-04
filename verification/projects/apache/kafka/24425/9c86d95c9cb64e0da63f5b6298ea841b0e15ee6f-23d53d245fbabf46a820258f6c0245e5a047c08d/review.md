# Proof Workflow review

Keep a replacement share session when the old connection disconnects

**Primary intent — open on both revisions.**

**Parent `9c86d95c9cb6`.** Open. Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

**Landed revision `23d53d245fba`.** Open. Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

[Landed comparison](https://github.com/apache/kafka/compare/9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f...23d53d245fbabf46a820258f6c0245e5a047c08d) · [Submitted PR](https://github.com/apache/kafka/pull/24425) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The parent loses the replacement ownership and reports an empty group. Landed retains the new owner, one member and five partitions.

Ownership of a replacement when disconnect and replacement overlap.

Ownership belongs to the currently registered connection.

Falsifier — Either observed owner or notification sequence disagrees.

Independent control — q3

- **parent** · open · open. Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.
- **fix** · open · open. Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

### Variation · q2

Both emit [leave, empty] in that order, then hold the new connection with cache size 1, member count 1 and total partitions 5.

Reverse only the order of replacement and completion of the old disconnect. Log leave but perform the identical replacement immediately after disconnect returns.

The old session has genuinely left before the replacement arrives. Removing an absent key within replacement is a no-op.

Falsifier — A missing or late empty event, a missing new session or an incorrect count on either pin.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/c5e8faae7ddf30fea65909a756fe39925a6c0b7c1a8e5367deeb30f5c0608a1b.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[leave, empty]|new|1|1|5"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)
- **fix** · finite original JVM · matched. {"return": "[leave, empty]|new|1|1|5"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)

### Control · q3

Both emit no events. Lookup returns the original session, size 1, member count 1 and total partitions 1.

Start with the same old session, disconnect an unknown ID and make no replacement

An unknown connection has no registration for G/M.

Falsifier — Any event, changed owner or changed count.

Independent control — Independent expected readback: An unknown connection has no registration for G/M.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[]|old|1|1|1|same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)
- **fix** · finite original JVM · matched. {"return": "[]|old|1|1|1|same=true"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)

### Challenge · q4

The brief predicts four counted partitions and zero sessions on the parent after both lifetimes. Landed ends with zero partitions and zero sessions.

Accounting after overlapping ownership transitions.

All retained partitions must belong to a live session.

Falsifier — The observed ownership, totals or callback sequence differs.

Independent control — q3

- **parent** · open · open. Bind the partition-count changes to each ownership transition during the callback. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.
- **fix** · open · open. Bind the partition-count changes to each ownership transition during the callback. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

### Remaining defect · q5

The brief predicts both revisions propagate the observer exception and retain the prior session after retry.

Availability following a failed observer notification.

Notification delivery and resulting ownership need separate observations.

Falsifier — The exception identity, retry notification or subsequent ownership differs.

Independent control — q3

- **parent** · open · open. Read ownership and retry state at exceptional notification completion. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.
- **fix** · open · open. Read ownership and retry state at exceptional notification completion. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

### Remaining defect · q6

The brief predicts both revisions can lose exclusive record ownership across overlapping updates. The landed session still belongs to the new connection.

Exclusive record ownership during overlapping updates.

A cache ownership readback cannot attest partition-level acquisition.

Falsifier — An unexpired ownership remains exclusive throughout the registered history.

Independent control — q3

- **parent** · open · open. Associate a partition lease with a particular session generation. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.
- **fix** · open · open. Associate a partition lease with a particular session generation. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

### Narrower obligation · q7

Both completed ownership lifetimes deliver leave then empty and finish with zero sessions and partitions.

Disconnect old, install new after return, then disconnect new after its successful installation.

The first completed disconnect has released its owner before the second one is admitted. The independent unknown-connection control starts with one live partition.

Falsifier — A missing notification, surviving member, or nonzero count after the two completed lifetimes.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/6044a138423cf0be736eac7a3cadf10fb8f06adea5b3ad23a4deab760283ad26.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[leave, empty, leave, empty]|absent|0|null|0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)
- **fix** · finite original JVM · matched. {"return": "[leave, empty, leave, empty]|absent|0|null|0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)

### Narrower obligation · q8

The old listener receives group and member. The landed method also receives connection ID. Each serial departure leaves the group empty.

After a completed ordinary departure, inspect the public listener method and the recorded notifications and totals.

The public method parameter list identifies what the callback can receive. Membership and partition totals independently check completion.

Falsifier — A different method signature, event order or nonempty cache.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/968b00daeae3011acd7ae4e44885b3f02046a909e7585472ca84657529d3482d.json) · [Change plan](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "onMemberLeave[class java.lang.String, class java.lang.String]|[leave, empty]|0|0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)
- **fix** · finite original JVM · matched. {"return": "onMemberLeave[class java.lang.String, class java.lang.String, class java.lang.String]|[leave, empty]|0|0"} [Evidence](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/observations.json)

### Formal obligation · general

Keep a replacement share session when the old connection disconnects

All supported public inputs, configurations and operation histories at this entry.

Serial ownership and accounting have independent public readbacks. A general claim also needs exceptional and overlapping transitions.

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
The first useful job result arrived 49.7 minutes after submission.

[Change-plan attempt 20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/result.json)

[`20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11` job specification](../../../../../jobs/2026/12/01/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11.json)

## Setup limitation

Bind the offline Gradle runtime by whole-JAR digest to the independently rebuilt consumer inventory. The two archives differ. The retained-runtime task verifies and reuses the exact offline bytes.

- [First differing archive, both inventory receipts and the retained runtime](runtime-binding.json)

[Execution record and original classpath](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
