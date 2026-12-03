# hop-9538 calibration review

**Covered.** The same external client raised IllegalAccessError on parent and read legacy|2 on landed. The original public factory returned factory|2 on both.

The hop-core ValueMetaBase constructor as invoked by an existing external binary. [Upstream pull request](https://github.com/apache/hop/pull/9538)

Parent `bd9aed9af4ed272216d198495b50122d58ced3b1` and landed `e4602eca94bec2a89788b90252ec2c0903402449`.

**Remaining obligation.** One external binary client and one metadata type. Fresh source compatibility is separate.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Compile once against landed, hash the external class, observe invocation and class origin in each original JVM.

Compiled the external client once against landed and initialized the real string-plugin factory.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

External client class SHA-256 `f368eb649ebd633d331bc0d434860babe733a541d44a079ebe5feae2ff6d0107`.

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-202000-guided-java-pr-calib-hop-9538-42a8244f](../../../../../jobs/2026/12/03/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f.json) | passed | 103.9 |

## Readbacks

- [observations.json](runs/20261203-202000-guided-java-pr-calib-hop-9538-42a8244f/observations.json)

[Proof Workflow report](review.md)

## Suggested refinement

A binary-compatibility regression should check identical caller class bytes and distinguish access errors from a failed factory.
