# Proof Workflow review

Report the first duplicate in a fresh Android map builder

## What this review found

**Changed by the merge, and registered as a defect — 1.** The plan registered each as a defect, and the original JVM observed a different result on the merge than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `q5` · Parent iterates and returns [a=1,b=2]. Landed is predicted to return an empty map without obtaining the iterator. The parent `9d7e29c251d8` returned `[a=1, b=2]|iterated=true`. The merge `616f95b51edc` returned `[]|iterated=false`. [Evidence](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json) · candidate [`RC-a570a45d55`](../../../../../../../review-candidates.md#rc-a570a45d55)

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q6` · Both are predicted to identify the last collision (b=4 and b=3) in the later exception, even on landed. Both revisions returned `IllegalArgumentException|[b=4, b=3]`. [Evidence](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json) · candidate [`RC-61aad75aab`](../../../../../../../review-candidates.md#rc-61aad75aab)

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** The finite histories do not exhaust the general public domain.

| Subject | Consumer | Selected method |
|---|---|---|
| repository-test | upstream test authors | pinned-source |
| shipped-runtime | callers of the shipped API | original-jvm |

Both throw IllegalArgumentException. Parent identifies b=4 and b=3. Landed identifies a=2 and a=1.

- parent · `{"return": "IllegalArgumentException|[b=4, b=3]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)
- fix · `{"return": "IllegalArgumentException|[a=2, a=1]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/c199c20fd94eb71f70b03b3181dc93b13f4cb75cf4675dc8000f5db184e370fc.json) | — |
| original · q2 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/fe04a63e71b2f02a75130d5121f4f5a989eae6ffb766c576a58a4254aa9259e0.json) | — |
| original · q3 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/235b5a9ee4dea14a1dc82a350ffdc6d2a509385d0d74e36b94ecc338daec3502.json) | — |
| original · q4 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/35de6d48dc2c397d79dd7b620e7403f83698ddcf4241b31bd35f4713355eb3be.json) | — |
| original · q5 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/d74b7ab7d59d0724129d3e26ce3207d932de0cc340a876061822dc1bc9e94d83.json) | — |
| original · q6 | finite original JVM | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8882-6c823b05/change-plan/receipts/3f50fe7befdcb36c22eaa3e3bddc0a53a5882ead2235e4152ca2b11fd5c1852a.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)
- q5 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)
- q6 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8882-9eb1b4d6/observations.json)

This assessment reopened 1 original job receipts. The parent is `9d7e29c251d8ad9ae0401a5b21f795409661c99c` and the landed revision is `616f95b51edc6814c33d2d9e465049bd605f9327`.

[Scope and remaining obligations](evidence-notes.md)
