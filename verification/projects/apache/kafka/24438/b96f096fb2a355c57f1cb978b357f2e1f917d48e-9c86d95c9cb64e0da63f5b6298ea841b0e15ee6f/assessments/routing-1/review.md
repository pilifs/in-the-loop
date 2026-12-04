# Proof Workflow review

Keep the build-scan key out of JUnit's Gradle setup

## What this review found

**Left in place by the pull request — 1.** The plan registered each as a defect, and the original JVM observed the same on both revisions.

- `q5` · Both pins are predicted to list just the page-one scan. The completion job never creates a row for the page-two scan. Both revisions returned `pages=1|[build-scan-25-noflaky-nonew]`. [Evidence](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json) · candidate [`RC-4a4c86c25e`](../../../../../../../review-candidates.md#rc-4a4c86c25e)

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** The finite histories do not exhaust the general public domain.

| Subject | Consumer | Selected method |
|---|---|---|
| ci-build | build and CI users | artifact-check |

Parent binds the access-key input to the repository's DEVELOCITY_ACCESS_KEY expression. Landed omits the input entirely. Both pass Java 25.

- parent · `{"return": "DEVELOCITY_ACCESS_KEY|25"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)
- fix · `{"return": "absent|25"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | configuration check | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/f18c797d4205896cc436c5caac38676d8bfe37c702e1c078f1371f6cc42cb677.json) | — |
| original · q2 | configuration check | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/479afd745bcac59722f8e6d9513d111d33517b40b6c1e1d2363cb11592577f9b.json) | — |
| original · q3 | configuration check | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/24aeebefa74203e6c21a9be91546211c98a1696174125d2cd176581c21755995.json) | — |
| original · q4 | configuration check | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/9bcde7703f6dfb76e997c7e9ae00367441f7fe9a0fa1cdc5f31a28df957d8998.json) | — |
| original · q5 | configuration check | [established](../../runs/20261201-180000-java-pr-intake-2026-kafka-24438-00dbb9af/change-plan/receipts/3425b317d090d93aa33ddf35663dc14d9ac3e8fa538bc74600860790dd053740.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24438-6f80a23c/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24438-6f80a23c/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24438-6f80a23c/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24438-6f80a23c/observations.json)
- q5 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-kafka-24438-6f80a23c/observations.json)

This assessment reopened 1 original job receipts. The parent is `b96f096fb2a355c57f1cb978b357f2e1f917d48e` and the landed revision is `9c86d95c9cb64e0da63f5b6298ea841b0e15ee6f`.

[Scope and remaining obligations](evidence-notes.md)
