# Proof Workflow review

Detect an ordered map that moves surviving entries after removal

**Primary outcome — the change was observed as predicted, on the parent and on the merge.** The finite histories do not exhaust the general public domain.

| Subject | Consumer | Selected method |
|---|---|---|
| published-test-tooling | downstream suite authors | artifact-check |

Parent yields `[pass, absent, absent, absent]`. Landed yields `[pass, pass, assertion failure, pass]`. Middle removal returns b and leaves keys `[A,C]` against expected `[C,A]`.

- parent · `{"return": "pass,absent,absent,absent|c=[B, A]/b=[A, C]/a=[C, B]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)
- fix · `{"return": "pass,pass,assertion,pass|c=[B, A]/b=[A, C]/a=[C, B]"}`. [Original observation](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/observations.json)

[Source routing](routing.json) · [Registration](plan.json) · [Predecessor](../../review.md)

## Registered evidence

| Population and question | Evidence | Paired verdict | Strict proof |
|---|---|---|---|
| original · q1 | published test oracle | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/925f8f1a427e945350e06d78b5d466225bb4b65d32c930c6a3a9a7e8f866c492.json) | — |
| original · q2 | published test oracle | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/198439a5fae139cf41c96a382d37665a3a74ebf8b4b67494d9537a273a35db7a.json) | — |
| original · q3 | published test oracle | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/51b71a4f20539340367b47c3b47b75ecc1ccc168c67b4d540d5c3797db29843a.json) | — |
| original · q4 | published test oracle | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/5b155638ac3868138956ce6d0c32c3981f4a526880e98f5da7f5359934eab1d5.json) | — |
| supplemental · q5 | published test oracle | [established](../../runs/20261201-180000-java-pr-intake-2026-guava-8919-259528ae/change-plan/receipts/b1ec58c266a243993d76d5d17c6b957b64dd043723c85ff688c442bbffac8301.json) | — |
| general · general | unmeasured | open | — |

## Fresh measurements

- q1 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8919-248c5937/observations.json)
- q2 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8919-248c5937/observations.json)
- q3 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8919-248c5937/observations.json)
- q4 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8919-248c5937/observations.json)
- q5 · matched on the two registered inputs. [Original JVM observations](runs/20261202-210500-pr-intake-routing-ob-guava-8919-248c5937/observations.json)

This assessment reopened 2 original job receipts. The parent is `16a9447acdc549fd23866bb1af2d2077f03c7e7b` and the landed revision is `0934bda08fa75a2d3bfb30ba721904b436dd82d3`.

[Scope and remaining obligations](evidence-notes.md)
