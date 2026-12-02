# Proof Workflow review

Keep a replacement share session when the old connection disconnects

**Primary outcome — open.** Bind a notification to the replacement ownership at the callback boundary. The first recorder covers completed operations in q2, q3 and q7 and the public notification surface in q8.

| Subject | Consumer | Selected method |
|---|---|---|
| repository-test | upstream test authors | pinned-source |
| shipped-runtime | callers of the shipped API | controlled-schedule |

The parent loses the replacement ownership and reports an empty group. Landed retains the new owner, one member and five partitions.


[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | unmeasured | open | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/c5e8faae7ddf30fea65909a756fe39925a6c0b7c1a8e5367deeb30f5c0608a1b.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/0aeaccf4a8d4e3f2aa24493835d046b1ae43242e904c57d3273fcb5dd2c9fb4f.json) | — |
| original · q4 | unmeasured | open | — |
| original · q5 | unmeasured | open | — |
| original · q6 | unmeasured | open | — |
| supplemental · q7 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/6044a138423cf0be736eac7a3cadf10fb8f06adea5b3ad23a4deab760283ad26.json) | — |
| supplemental · q8 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24425-f2ea1a11/change-plan/receipts/968b00daeae3011acd7ae4e44885b3f02046a909e7585472ca84657529d3482d.json) | — |
| general · general | unmeasured | open | — |

This assessment reopened 1 original job receipts. The parent is `9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f` and the landed revision is `23d53d245fbabf46a820258f6c0245e5a047c08d`.

[Scope and remaining obligations](evidence-notes.md)
