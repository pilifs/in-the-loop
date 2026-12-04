# Proof Workflow review

Keep binary bounds and skip work on repeated bound instances

**Primary intent — open on both revisions.**

**Parent `e6079db9ab9c`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `7b7840097ea5`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/e6079db9ab9cded591550b9d5953043b41872061...7b7840097ea5d26332d4290a07479d2c23c1ce54) · [Submitted PR](https://github.com/apache/parquet-java/pull/3915) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent calls into the value spies during comparison. Merge records zero calls during these two updates. Both retain the exact L and H objects as min and max with bytes [10] and [30].

Update the already-established bounds in order L, H.

Reusing the identical bound cannot improve either extremum. The regression checks no interactions before readback.

Falsifier — A call on the merge, no calls on the parent, or a changed bound identity or value.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Variation · q2

Both retain the same ordered min/max pair (L,H); positive comparison interactions before become zero after.

Reverse only the two measured updates to H, L.

The extrema of the fixed values do not depend on which bound was repeated first.

Falsifier — Either order changes a bound or only one ordering eliminates calls.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Control · q3

Both retain L and H by identity and continue to examine value bytes through the comparison path.

Pass one new constant Binary instance with content [10], distinct from L.

Byte equality does not replace an existing equal extremum under the strict comparison.

Falsifier — The new equal instance displaces L, or the equal bytes produce a higher maximum.

Independent control — Independent expected readback: Byte equality does not replace an existing equal extremum under the strict comparison.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Both read [10]/[30] in that order on both reads.

On fresh statistics use a reused one-byte backing array holding 10, update once, mutate its storage to 30 and update the same reused Binary again. Read min/max, then mutate the array to 20 without another update and read again.

Reusable storage is copied into the bounds. The second update represents a new value and subsequent caller writes cannot alter either snapshot.

Falsifier — One bound tracks a later caller write or the second maximum stays at 10.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

Parent calls into the value spies during comparison. Merge records zero calls during these two updates. Both retain the exact L and H objects as min and max with bytes [10] and [30].

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Update the already-established bounds in order L, H.

Reusing the identical bound cannot improve either extremum. The regression checks no interactions before readback.

Falsifier — A call on the merge, no calls on the parent, or a changed bound identity or value.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/receipts/70d0a59910e6340c4fcd5a809dd698202bdffbe15dd671b95abf940214b02993.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)

### Narrower obligation · q102

Both retain the same ordered min/max pair (L,H); positive comparison interactions before become zero after.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two measured updates to H, L.

The extrema of the fixed values do not depend on which bound was repeated first.

Falsifier — Either order changes a bound or only one ordering eliminates calls.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/receipts/4050063d30f17b7c4fb9bee24f667cf262a1380df33035033de1ab972d77a312.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)
- **fix** · finite original JVM · matched. {"return": "false|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)

### Control · q103

Both retain L and H by identity and continue to examine value bytes through the comparison path.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Pass one new constant Binary instance with content [10], distinct from L.

Byte equality does not replace an existing equal extremum under the strict comparison.

Falsifier — The new equal instance displaces L, or the equal bytes produce a higher maximum.

Independent control — Independent expected readback: Byte equality does not replace an existing equal extremum under the strict comparison.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/receipts/e480d355e90fbfb724c9a45a20e6e6fdfaafa39549c7d7ad91425f9a019de8f1.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "true|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)
- **fix** · finite original JVM · matched. {"return": "true|true|true|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)

### Narrower obligation · q104

Both read [10]/[30] in that order on both reads.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. On fresh statistics use a reused one-byte backing array holding 10, update once, mutate its storage to 30 and update the same reused Binary again. Read min/max, then mutate the array to 20 without another update and read again.

Reusable storage is copied into the bounds. The second update represents a new value and subsequent caller writes cannot alter either snapshot.

Falsifier — One bound tracks a later caller write or the second maximum stays at 10.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/receipts/f308d201e2286c18213a4fd3d3366e27a43051e65f936a0eeb191ab7866b579b.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "10,30|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)
- **fix** · finite original JVM · matched. {"return": "10,30|10,30"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/observations.json)

### Formal obligation · general

Keep binary bounds and skip work on repeated bound instances

All supported public inputs, configurations and operation histories at this entry.

The added tests spy on constant Binary values and inspect both bounds. The reused-storage check follows the public input through a second read after a caller mutation. Min/max values alone would miss the comparison work on equal instances. No local runtime call or timing was made.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q103.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 82.0 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38.json)

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-016e988c/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-parquet-java-3915-349d7e38/execution.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
