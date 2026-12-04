# Proof Workflow review

Read V1 double values when their level streams are absent

**Primary intent — open on both revisions.**

**Parent `a415da956ff6`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `1193f42ac439`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/a415da956ff6c2ff072338dd1c683c95dc20d040...1193f42ac4391705f142e4879f80c04c08f786c8) · [Submitted PR](https://github.com/apache/parquet-java/pull/3867) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

The parent is predicted to fail reading the absent level before producing the first value. The merge yields (0,0,12.5), (0,0,13.5), (0,0,14.5), (0,0,15.5) in order.

Read the two pages in the given order.

The two reader levels are identically zero. At eight bytes per double all 16 bytes on each page belong to values. The original report identifies an unsupported level read.

Falsifier — Either pin disagrees, including a merge that reads four values with any wrong level or switched byte boundary.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Variation · q2

The parent still fails at its first omitted level. Merge returns (0,0) with each value 14.5, 15.5, 12.5, 13.5 in that order.

Reverse only the order of the two complete pages.

Reordering whole pages preserves internal order and their metadata but changes which two doubles lead the column.

Falsifier — A page is skipped, read twice, or retains its original position.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Control · q3

Both return the original four triples exactly.

Change only the original pages’ unused repetition-level header from PLAIN to RLE.

The pinned regression uses the conventional RLE/RLE header as the required-column control.

Falsifier — Either reader consumes a byte from a value to find a zero level.

Independent control — Independent expected readback: The pinned regression uses the conventional RLE/RLE header as the required-column control.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Both must return [(0,1,12.5),(1,1,13.5),(0,1,14.5),(1,1,15.5)] in page order.

Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout.

Both maxima are now positive, so the encoded level streams carry real structure that the reader must honor.

Falsifier — A value is recovered but its row/definition level is zeroed or the second page is misaligned.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

The parent is predicted to fail reading the absent level before producing the first value. The merge yields (0,0,12.5), (0,0,13.5), (0,0,14.5), (0,0,15.5) in order.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the two pages in the given order.

The two reader levels are identically zero. At eight bytes per double all 16 bytes on each page belong to values. The original report identifies an unsupported level read.

Falsifier — Either pin disagrees, including a merge that reads four values with any wrong level or switched byte boundary.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/receipts/2ae96cf0b873435346f0c20eb18896d90b3c5be93e5ea38f5a47b76899ba0d9d.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "level-read|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)

### Narrower obligation · q102

The parent still fails at its first omitted level. Merge returns (0,0) with each value 14.5, 15.5, 12.5, 13.5 in that order.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the order of the two complete pages.

Reordering whole pages preserves internal order and their metadata but changes which two doubles lead the column.

Falsifier — A page is skipped, read twice, or retains its original position.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/receipts/d2b930c1ba49e3c11ef75fc9b118f4a1ea181b3ed9d507163f1282fb17744b4e.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "level-read|[]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0,0,14.5, 0,0,15.5, 0,0,12.5, 0,0,13.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)

### Control · q103

Both return the original four triples exactly.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the original pages’ unused repetition-level header from PLAIN to RLE.

The pinned regression uses the conventional RLE/RLE header as the required-column control.

Falsifier — Either reader consumes a byte from a value to find a zero level.

Independent control — Independent expected readback: The pinned regression uses the conventional RLE/RLE header as the required-column control.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/receipts/df528765c1e57e93c18a64abb76575349901445f544c8f9cb0605b2fa0f93117.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0,0,12.5, 0,0,13.5, 0,0,14.5, 0,0,15.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)

### Narrower obligation · q104

Both must return [(0,1,12.5),(1,1,13.5),(0,1,14.5),(1,1,15.5)] in page order.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout.

Both maxima are now positive, so the encoded level streams carry real structure that the reader must honor.

Falsifier — A value is recovered but its row/definition level is zeroed or the second page is misaligned.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/receipts/7a37397c9e8a88a9a286d3d78fa2a2e5aa476767a596c5b78245a4a6164171c6.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[0,1,12.5, 1,1,13.5, 0,1,14.5, 1,1,15.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)
- **fix** · finite original JVM · matched. {"return": "[0,1,12.5, 1,1,13.5, 0,1,14.5, 1,1,15.5]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/observations.json)

### Formal obligation · general

Read V1 double values when their level streams are absent

All supported public inputs, configurations and operation histories at this entry.

The PR reports four failures on the unchanged code in its parameterized suite and all 13 tests passing after the fix. The attached nanoparquet file was a separate upstream check. Counting rows alone would miss value-byte consumption or flattened repeated fields. The reversed-page trace is a prediction.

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
The first useful job result arrived 81.5 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957.json)

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-6b0d345f/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-parquet-java-3867-d34e9957/execution.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
