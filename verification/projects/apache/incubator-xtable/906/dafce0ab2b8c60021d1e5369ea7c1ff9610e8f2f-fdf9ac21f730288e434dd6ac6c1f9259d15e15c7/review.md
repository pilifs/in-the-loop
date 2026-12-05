# Proof Workflow review

The landed shaded utilities bundle advertises the Delta provider while retaining an existing Spark provider.

## Consumer observations

### Original assessment

- Parent `dafce0ab2b8c` — delta absent from the descriptor and ServiceLoader enumeration. csv instantiated from xtable-utilities_2.12-0.5.0-SNAPSHOT-bundled.jar
- Fix `fdf9ac21f730` — delta declared, enumerated and instantiated. csv instantiated from xtable-utilities_2.12-0.5.0-SNAPSHOT-bundled.jar

| Frozen question and observed field | Parent prediction and result | Landed prediction and result | Independent control |
|---|---|---|---|
| descriptor · advertised | predicted `false`, observed `false` (matched) | predicted `true`, observed `true` (matched) | baseline |
| runtime · instantiated | predicted `false`, observed `false` (matched) | predicted `true`, observed `true` (matched) | baseline |
| baseline · control | predicted `true`, observed `true` (matched) | predicted `true`, observed `true` (matched) | baseline |

[Plan](plan.json) · [Registration](observer-inputs.json) · [Deployment](../../../../../readiness/receipts/9620d4ce5e56631fb28f2a6f07d326b98973b9b33c58e320bd4fe9e8dd8317ce.json) · [Setup](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-xtable-906-landed-te-de560ad0/result.json) · [Receipt](../../../../../results/2026/12/03/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json) · [Observer](observer/Providers.java) · [Measurement](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Artifact membership and successfully observed runtime selection have separate verdicts.

| Subject | Registered method |
|---|---|
| ci-build | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `dafce0ab2b8c`.** The original JVM observation was `false`.

**Landed revision `fdf9ac21f730`.** The original JVM observation was `true`.

[Landed comparison](https://github.com/apache/incubator-xtable/compare/dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f...fdf9ac21f730288e434dd6ac6c1f9259d15e15c7) · [Submitted PR](https://github.com/apache/incubator-xtable/pull/906) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)

## Caller claims

### Intent · descriptor

Only the landed bundled service descriptor advertises Delta.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · original consumer observation · matched. false [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)

### Intent · runtime

The isolated ServiceLoader can enumerate Delta from the landed bundle.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · original consumer observation · matched. false [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)

### Control · baseline

An existing child-loaded Spark provider remains selectable.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)
- **fix** · original consumer observation · matched. true [Evidence](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)

## Preservation and coverage

Registered controls include baseline.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).
The first useful job result arrived 24.3 minutes after submission.

[Execution record and original classpath](measurements/20261203-203600-guided-java-pr-calib-xtable-906-87e34054/result.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
