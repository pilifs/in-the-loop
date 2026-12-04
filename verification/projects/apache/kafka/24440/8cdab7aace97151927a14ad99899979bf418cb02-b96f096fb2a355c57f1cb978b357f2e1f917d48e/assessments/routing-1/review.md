# Proof Workflow review

Preserve epochs, assignments and protocol preference during classic-group conversion

## What this review found

**Left in place by the pull request — 2.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both are predicted to throw IllegalStateException naming T's UUID, partition 0 and the already-held epoch 10. No converted group returns. Both revisions returned `IllegalStateException|Cannot set the epoch of T-0 to 10 because the partition is still owned at epoch 10`. [Evidence](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json) · candidate [`RC-fb2635c92b`](../../../../../../../review-candidates.md#rc-fb2635c92b)
- `q6` · Both are predicted to report [500,777] even though the coordinator received no update. The source classic member should still report 500. Both revisions returned `500|777|500`. [Evidence](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json) · candidate [`RC-634238dbe7`](../../../../../../../review-candidates.md#rc-634238dbe7)

**Primary outcome — the property holds on the parent and on the merge.** The finite histories do not exhaust the general public domain.

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |
| repository-test | upstream test authors | pinned-source |

Both give epochs [10,10,10], membership [true,false,false], current epochs [10,−1,−1], names [range,roundrobin]. M's current assignment contains T/0 at epoch 10 and has no T/1 or T/2.

- parent · `{"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)
- fix · `{"return": "[10, 10, 10]|[true, false, false]|[10, -1, -1]|[10, -1, -1]|[range, roundrobin]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/9983733ec8f938409b38cb0d28ebf080bda81a07a67d9230d42773e8c78816b3.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/faa10b2be5cd95185e9580da540e694d135d70ee9bbc8916eec74e576e66c765.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/07782cae4e6a36f0feca535347b55341f921588cb832e272b57ce2f9bb395d02.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/8aa21c64d6013f65ac734217ba1425adba898e1fa6d36c164b7ba3cef090e537.json) | — |
| original · q5 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/aa1fcdd27dae09fea7b926384c03b18b42878c056c74d4c7c428a53a4bf157d0.json) | — |
| original · q6 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/2e53e43fefcace53f4ddbb204b10bb2268b4d19f268f3eaba0a1cde8c12cbe58.json) | — |
| supplemental · q7 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24440-db81b3e7/change-plan/receipts/3ed17733e7db7ecf49ec89fc081111c3a3103c971118b3b44484a9461be58e0f.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q5 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q6 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)
- q7 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24440-8abbd25d/observations.json)

This assessment reopened 2 original job receipts. The parent is `8cdab7aace97151927a14ad99899979bf418cb02` and the landed revision is `b96f096fb2a355c57f1cb978b357f2e1f917d48e`.

[Scope and remaining obligations](evidence-notes.md)
