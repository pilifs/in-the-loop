# Proof Workflow review

Read the finalized Parquet size after its output stream closes

**Primary intent — open on both revisions.**

**Parent `f045e39bcf7c`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `b8cd05b7a832`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/f045e39bcf7c5f36ee63b20c367b4b101f8734d4...b8cd05b7a83200b9412ca87bf94463a47e57b6bb) · [Submitted PR](https://github.com/apache/parquet-java/pull/3805) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Parent is predicted to throw NullPointerException on the released column store. Landed returns N exactly, including the footer. Both snapshots yield [3,8].

After a successful close, call getDataSize()

The completed output's byte length is an independent size oracle. Parquet preserves row order within the file. The linked issue reports the parent symptom.

Falsifier — Landed consults the closed stream, omits the footer or returns a different count.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Variation · q2

Parent throws again. Landed equals the independently measured byte length for this reversed file. Both snapshots yield [8,3].

Reverse only the two input rows to 8 then 3

Metadata and encodings can affect the file length. Each writer must account for its own physical output.

Falsifier — The returned length describes the other file or only its pages, or the readback retains the original order.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Control · q3

Both return 0.

Inspect getDataSize immediately after constructing an otherwise identical writer, before writing any row

The open writer's buffered-data estimate is initially zero, even though the container may already have a header.

Falsifier — A positive initial estimate or an exception.

Independent control — Independent expected readback: The open writer's buffered-data estimate is initially zero, even though the container may already have a header.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Second close succeeds on both. Parent size remains unavailable, landed size stays N. Both footers account for exactly two rows, and the frozen bytes are unchanged.

Close the original writer a second time and repeat getDataSize; expose the frozen bytes through a seekable in-memory InputFile to ParquetFileReader.open, and read its public getRecordCount()

The reader independently interprets the footer while the stream can no longer report a position.

Falsifier — A different size after second close, a changed snapshot or an unreadable/inconsistent footer.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

Parent is predicted to throw NullPointerException on the released column store. Landed returns N exactly, including the footer. Both snapshots yield [3,8].

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. After a successful close, call getDataSize()

The completed output's byte length is an independent size oracle. Parquet preserves row order within the file. The linked issue reports the parent symptom.

Falsifier — Landed consults the closed stream, omits the footer or returns a different count.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/receipts/839baa8cd7122f4b57794c9ff10854ccc4caf105906e95c2ea0981c3186d7bb5.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|[3, 8]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)
- **fix** · finite original JVM · matched. {"return": "exact|[3, 8]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)

### Narrower obligation · q102

Parent throws again. Landed equals the independently measured byte length for this reversed file. Both snapshots yield [8,3].

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the two input rows to 8 then 3

Metadata and encodings can affect the file length. Each writer must account for its own physical output.

Falsifier — The returned length describes the other file or only its pages, or the readback retains the original order.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/receipts/ecd535b2498495bfc46b70921e4eebbb992bcfbb8652e338996655618806578f.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|[8, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)
- **fix** · finite original JVM · matched. {"return": "exact|[8, 3]"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)

### Control · q103

Both return 0.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Inspect getDataSize immediately after constructing an otherwise identical writer, before writing any row

The open writer's buffered-data estimate is initially zero, even though the container may already have a header.

Falsifier — A positive initial estimate or an exception.

Independent control — Independent expected readback: The open writer's buffered-data estimate is initially zero, even though the container may already have a header.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/receipts/a3687e0c23999e3a79d08b5cda7043a74fdd30cdc570973b818702c8682523bc.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)
- **fix** · finite original JVM · matched. {"return": "0"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)

### Narrower obligation · q104

Second close succeeds on both. Parent size remains unavailable, landed size stays N. Both footers account for exactly two rows, and the frozen bytes are unchanged.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Close the original writer a second time and repeat getDataSize; expose the frozen bytes through a seekable in-memory InputFile to ParquetFileReader.open, and read its public getRecordCount()

The reader independently interprets the footer while the stream can no longer report a position.

Falsifier — A different size after second close, a changed snapshot or an unreadable/inconsistent footer.

Independent control — q103

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/receipts/1e3da8b36f07e84b411b42fa5077f4f3cd5da46f4a820a85236487ddb7ca8244.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "NullPointerException|[3, 8]|NullPointerException|2|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)
- **fix** · finite original JVM · matched. {"return": "exact|[3, 8]|exact|2|true"} [Evidence](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/observations.json)

### Formal obligation · general

Read the finalized Parquet size after its output stream closes

All supported public inputs, configurations and operation histories at this entry.

The PR and issue report the exception after close. The landed test uses local and channel-backed files, checks the physical length and reads the original records. A successful close or positive size alone cannot establish byte-accurate footer accounting.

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
The first useful job result arrived 81.8 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd.json)

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-662df132/result.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-dc19b940/result.json)

The supplemental build uses the same revision pair as the [original input lock](../../../../../setups/java-pr-project-depth/input-lock.json). [Original setup record](../../../../../setups/java-pr-project-depth/setup-record.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-parquet-java-3805-7923adfd/execution.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
