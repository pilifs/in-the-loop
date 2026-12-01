# Original evidence and open obligations

Parent `9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f` and landed revision `23d53d245fbabf46a820258f6c0245e5a047c08d`.

[Frozen statements, domains, independent controls and falsifiers](plan.json) · [Original ordered deployment](original-deployment.json)

## Recovered upstream tests

Collector job `20261201-170000-java-pr-intake-2026-kafka-24425-landed-t-05735ddf` supplies these original summaries. The project caller’s verdict for each question is recorded separately in the review.

| Test source and runtime | Executed | Failures | Errors | Build exit | Receipt |
|---|---:|---:|---:|---:|---|
| Landed tests on landed | 74 | 0 | 0 | 0 | [Original summary](upstream-tests/tests-fix.json) |
| Parent tests on parent | 69 | 0 | 0 | 0 | [Original summary](upstream-tests/tests-parent.json) |
| Landed tests on parent | 0 | 0 | 0 | 1 | [does-not-build](upstream-tests/tests-transplant.json) |

The landed log records passing ownership-guard and manager notification regressions. The parent transplant stopped at compilation. The logs supply test outcomes. The original questions additionally require their registered event, ownership and accounting readbacks.

[Named regression results, log line numbers and collector digests](../../../../../experiments/java-pr-intake-2026-11-30/recovery.json)

## Outstanding scope

### q1 · Intent

Ownership of a replacement when disconnect and replacement overlap.

The original input, prediction, independent basis and falsifier are in [apache/kafka#24425.1](../../../../../../llm-dlc/loops/java-pr-intake-2026-11-30-brief.md#L80).

Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json)

### q4 · Challenge

Accounting after overlapping ownership transitions.

The original input, prediction, independent basis and falsifier are in [apache/kafka#24425.4](../../../../../../llm-dlc/loops/java-pr-intake-2026-11-30-brief.md#L83).

Bind the partition-count changes to each ownership transition during the callback. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json)

### q5 · Remaining defect

Availability following a failed observer notification.

The original input, prediction, independent basis and falsifier are in [apache/kafka#24425.5](../../../../../../llm-dlc/loops/java-pr-intake-2026-11-30-brief.md#L84).

Read ownership and retry state at exceptional notification completion. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json)

### q6 · Remaining defect

Exclusive record ownership during overlapping updates.

The original input, prediction, independent basis and falsifier are in [apache/kafka#24425.6](../../../../../../llm-dlc/loops/java-pr-intake-2026-11-30-brief.md#L85).

Associate a partition lease with a particular session generation. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json)

### general · Formal obligation

All supported public inputs, configurations and operation histories at this entry.

The finite histories do not exhaust the general public domain.
Associate the notification, ownership generation and partition accounting in a single observation. The serial cache recorder supplies completed departures.

Registered control q3. [Independent control receipt](runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json)
