# Proof Workflow review

Preserve grouped key and value order in the Android sized multimap builder

**Primary outcome — the property holds on the parent and on the merge.** The finite histories do not exhaust the general public domain.

| Subject | Consumer | Selected method |
|---|---|---|
| shipped-runtime | callers of the shipped API | original-jvm |

Both yield keys `[A,B,C]` and entries `[A=1,A=3,B=2,C=4]`.

- parent · `{"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)
- fix · `{"return": "[A, B, C]|[A=1, A=3, B=2, C=4]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/89ce25a974f78ff5e2941ee45b555fae28784bb59e712be2ec0c90d6da9505c6.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/887286a6f386f4b80e4559cd7cb839c784cdf8a2f22d9e9c1a6b77ad5a2f7df3.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/1a4340da8e56e0a803c23c8a242a794fa843077c179149d57d65fc8347dd7896.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8920-ae690092/change-plan/receipts/57d9566858937030c1a989b269b690ba20d323a12467f93bcb822b635e2ab19d.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/observations.json)
- parent · `com/google/common/collect/Maps#newLinkedHashMapWithExpectedSize(I)Ljava/util/LinkedHashMap;`, `com/google/common/collect/Platform#preservesInsertionOrderOnPutsMapWithExpectedSize(I)Ljava/util/Map;`. [Plain and instrumented executions](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/measurement.json)
- fix · `com/google/common/collect/CompactHashMap#createWithExpectedSize(I)Lcom/google/common/collect/CompactHashMap;`, `com/google/common/collect/Platform#preservesInsertionOrderOnPutsMapWithExpectedSize(I)Ljava/util/Map;`. [Plain and instrumented executions](runs/20261202-210500-pr-intake-routing-ob-guava-8920-9bc2fcce/measurement.json)
- Job `20261202-210500-pr-intake-routing-ob-guava-8920-7d58df0f` · {'operation': 'bind actual method entry to loaded original bytes and compare the uninstrumented result', 'reason': 'the traced and plain JVM caller returned different values'}

This assessment reopened 1 original job receipts. The parent is `cdb3863e02e9e728848727b3c132f94f8c22cd26` and the landed revision is `16a9447acdc549fd23866bb1af2d2077f03c7e7b`.

[Scope and remaining obligations](evidence-notes.md)
