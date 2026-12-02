# Proof Workflow review

Keep a replacement share session when the old connection disconnects

**Primary outcome — open.** The callback history, partition accounting, exceptional completion and generation-bound ownership remain open.

| Subject | Consumer | Selected method |
|---|---|---|
| repository-test | upstream test authors | pinned-source |
| shipped-runtime | callers of the shipped API | controlled-schedule |

**Monitor eligibility — unsupported.** Determine whether the existing two-thread monitor explorer accepts the implemented disconnect callback on each original server artifact.

Admission of the compiled callback to the existing counter and synchronized-map models. Proposed bounds are two platform threads, one call each, and sequential consistency. Eligibility is checked before any schedule is generated.

Independent control — The original cache size method accepts zero arguments, returns int and passes the counter receiver and entry gate on each revision.

- parent · counter requires entry descriptor ()I, found (Ljava/lang/String;)V. synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found (Ljava/lang/String;)V.
- fix · counter requires entry descriptor ()I, found (Ljava/lang/String;)V. synchronized-map requires entry descriptor (Ljava/lang/String;Ljava/lang/String;)Z, found (Ljava/lang/String;)V.

[Registered question](bytecode-question.json) · [Class-file result](inspections/20261202-220400-pr-intake-routing-by-disconnect-monitor-a-b6928ef2/result.json)

**Registered prediction (open).** The parent loses the replacement ownership and reports an empty group. Landed retains the new owner, one member and five partitions.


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
