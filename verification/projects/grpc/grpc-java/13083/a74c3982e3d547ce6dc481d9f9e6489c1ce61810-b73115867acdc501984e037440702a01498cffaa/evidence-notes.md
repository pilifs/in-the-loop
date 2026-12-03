# grpc-java-13083 calibration review

**Partial.** All 60 landed recorder tests passed. Three named transplanted histories stopped on the parent at a NullPointerException. Landed assertions establish empty fixture membership, no new substream and one terminal close in those histories.

RetriableStream in grpc-core as observed by the upstream registry fixture and listener. [Upstream pull request](https://github.com/grpc/grpc-java/pull/13083)

Parent `a74c3982e3d547ce6dc481d9f9e6489c1ce61810` and landed `b73115867acdc501984e037440702a01498cffaa`.

**Remaining obligation.** The parent stopped before its final readbacks. The fixture checks final membership and callback counts. The full ordered event transcript, production channel termination and unrestricted scheduling remain open.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Inspect existing two-revision upstream recorder receipts for callback order, membership, number of substreams and terminal close.

Reopened the collected upstream test outcomes. Preserved the original assertion boundary.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Original upstream evidence

| Stage | Tests | Failures | Errors | Receipt |
|---|---:|---:|---:|---|
| parent | 57 | 0 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-grpc-java-13083-land-ca7274c0/logs/2-parent.log) |
| fix | 60 | 0 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-grpc-java-13083-land-ca7274c0/logs/1-fix.log) |
| transplant | 60 | 3 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-grpc-java-13083-land-ca7274c0/logs/3-transplant.log) |

## Readbacks

- [Original upstream job receipt](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-grpc-java-13083-land-ca7274c0/result.json)

[Proof Workflow report](review.md)

## Suggested refinement

Keep an upstream test’s actual assertions and first failing operation separate from any production lifecycle invariant.
