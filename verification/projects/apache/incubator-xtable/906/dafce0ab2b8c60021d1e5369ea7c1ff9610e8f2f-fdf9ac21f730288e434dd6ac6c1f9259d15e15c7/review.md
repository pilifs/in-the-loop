# Proof Workflow review

The landed shaded utilities bundle advertises the Delta provider while retaining an existing Spark provider.

**Primary intent — open on both revisions.** Artifact membership and successfully observed runtime selection have separate verdicts.

| Subject | Registered method |
|---|---|
| ci-build | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `dafce0ab2b8c`.** Open. Read the concrete descriptor in the specific bundled classifier archive.

**Landed revision `fdf9ac21f730`.** Open. Read the concrete descriptor in the specific bundled classifier archive.

[Landed comparison](https://github.com/apache/incubator-xtable/compare/dafce0ab2b8c60021d1e5369ea7c1ff9610e8f2f...fdf9ac21f730288e434dd6ac6c1f9259d15e15c7) · [Submitted PR](https://github.com/apache/incubator-xtable/pull/906) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)

## Caller claims

### Intent · descriptor

Only the landed bundled service descriptor advertises Delta.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · open · open. Read the concrete descriptor in the specific bundled classifier archive.
- **fix** · open · open. Read the concrete descriptor in the specific bundled classifier archive.

### Intent · runtime

The isolated ServiceLoader can enumerate Delta from the landed bundle.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · open · open. Observe enumeration, short name and class origin separately.
- **fix** · open · open. Observe enumeration, short name and class origin separately.

### Control · baseline

An existing child-loaded Spark provider remains selectable.

The two original utility bundles, one service and a loader excluding loose Delta providers.

Compare the physical service descriptors and enumerate providers from a clean loader with separately identified Spark prerequisites.

Falsifier — Delta comes from a loose JAR, a known provider disappears, or enumeration fails before the readback.

Independent control — baseline

- **parent** · open · open. Inspect the CSV and Hudi provider candidates from their respective upstream components.
- **fix** · open · open. Inspect the CSV and Hudi provider candidates from their respective upstream components.

## Preservation and coverage

Registered controls include baseline.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Qualify each registered observation using the original collector receipts and case-owned readbacks.

- [Original two-revision setup record](../../../../../setups/guided-java-pr-calibration-10/setup-record.json)
- [Original upstream build or test job](../../../../../results/2026/12/03/20261203-170600-guided-java-pr-calib-xtable-906-landed-te-de560ad0/result.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
