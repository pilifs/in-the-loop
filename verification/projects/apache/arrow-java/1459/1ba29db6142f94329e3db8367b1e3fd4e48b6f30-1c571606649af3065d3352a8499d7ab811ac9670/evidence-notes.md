# arrow-java-1459 calibration review

**Partial.** The retained failed-handoff tests passed on landed. On parent the two assertions observed 512 and 49,156 bytes outstanding. The independent successful handoff retained the value on both pins and returned both allocators to baseline after close.

AvaticaParameterBinder in the Flight SQL JDBC driver as observed by a statement and its allocator. [Upstream pull request](https://github.com/apache/arrow-java/pull/1459)

Parent `1ba29db6142f94329e3db8367b1e3fd4e48b6f30` and landed `1c571606649af3065d3352a8499d7ab811ac9670`.

**Remaining obligation.** The upstream rejecting-statement case reads the root allocator after its statement scope. Its pre-teardown child-allocator observation remains open.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Read the recorded upstream binder tests at each pin and the named allocator/statement observations they assert.

Reused the original upstream tests and registered an ordinary successful statement handoff.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Original upstream evidence

| Stage | Tests | Failures | Errors | Receipt |
|---|---:|---:|---:|---|
| parent | 3 | 0 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-arrow-java-1459-land-2de0db3c/logs/2-parent.log) |
| fix | 5 | 0 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-arrow-java-1459-land-2de0db3c/logs/1-fix.log) |
| transplant | 5 | 2 | 0 | [Original log](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-arrow-java-1459-land-2de0db3c/logs/3-transplant.log) |

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-203600-guided-java-pr-calib-arrow-java-1459-4be5ba43](../../../../../jobs/2026/12/03/20261203-203600-guided-java-pr-calib-arrow-java-1459-4be5ba43.json) | passed | 2.8 |

## Readbacks

- [Original artifact observer receipt](measurements/20261203-203600-guided-java-pr-calib-arrow-java-1459-4be5ba43/result.json)
- [Original upstream job receipt](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-arrow-java-1459-land-2de0db3c/result.json)

[Proof Workflow report](review.md)

## Suggested refinement

Record allocator identity, exact observation time and a positive value read before teardown.
