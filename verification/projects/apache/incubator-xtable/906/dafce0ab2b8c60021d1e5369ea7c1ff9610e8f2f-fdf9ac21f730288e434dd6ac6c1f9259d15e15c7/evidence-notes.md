# xtable-906 calibration review

**Covered.** The original bundled descriptors declare Delta on parent=False and landed=True. Landed selection with bundle origin=True. Common selected controls=org.apache.spark.sql.execution.datasources.v2.csv.CSVDataSourceV2.

Parent `dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f` and landed `fdf9ac21f730288e434dd6ac6c1f9259d15e15c7`.

**Remaining obligation.** The loader held only the original bundle and the JDK. Cloud conversion and unrelated filesystem providers remain open.

[First assessment](first-assessment.md) · [Registered claims, controls and falsifiers](plan.json) · [Source classification](routing.json)

## Method and assistance

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Recovered both archived inventories, selected the bundled classifier and excluded the loose Delta dependency.

The caller author saw the evaluator notes before registration. The source classifier saw the pinned files and packaging alone.

## Registered attempts

| Job | Queue or result | Measured step seconds |
|---|---|---:|
| [20261203-203600-guided-java-pr-calib-xtable-906-87e34054](../../../../../jobs/2026/12/03/20261203-203600-guided-java-pr-calib-xtable-906-87e34054.json) | passed | 6.0 |

## Readbacks

- [result.json](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)
- [providers-parent.txt](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/providers-parent.txt)
- [providers-fix.txt](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/providers-fix.txt)

## Suggested refinement

For changes to shade transformers, identify the runtime service consumer and run a loose-provider masking control independently.
