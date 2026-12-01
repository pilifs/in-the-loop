# Proof Workflow review

Keep column metadata when a Parquet field changes name

**Parent `0902b0105b62`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `14475eb186af`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/0902b0105b62fdc43d80abe3d3a059b0e8369010...14475eb186aff42b9f2154d86e74587c82d2f0f3) · [Submitted PR](https://github.com/apache/parquet-java/pull/3950) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

## Caller claims

### Intent · q1

Parent lookup of withName(String) fails with NoSuchMethodException. Landed returns a PrimitiveType named total with repetition OPTIONAL, length 4, DECIMAL(8,2), undefined column order and ID 17. Original remains amount.

Request the name total.

A rename changes exactly the caller-supplied name.

Falsifier — Missing attributes, different original name or a changed concrete type.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Variation · q2

Parent still lacks the member. Landed yields the same metadata tuple under gross.

Change only the new-name argument to gross.

Metadata describes the values independently of the spelling of their column.

Falsifier — A second name changes length, annotation, order or ID.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Control · q3

Both expose the initial tuple and the name amount.

Read the source field on both revisions with no rename.

The builder explicitly set each attribute.

Falsifier — A difference in the control would invalidate a rename comparison.

Independent control — Independent expected readback: The builder explicitly set each attribute.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Parent is predicted to expose [t,n] with t unannotated BINARY. Landed must expose [t,n] with t annotated STRING. Read the two physical values in order as hi and 7.

Through RewriteOptions.renameColumns and ParquetRewriter rename a top-level optional BINARY(STRING) field s to t, leaving a second int field n in place. Write one row ("hi",7) and reopen the output with ParquetFileReader.

This uses the pre-existing consumer API and an independent footer reader, where #3949 reports the loss.

Falsifier — Landed loses STRING, moves n or changes either value.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Remaining defect · q5

Parent lacks withName. Landed is predicted to report count 2 and names [a,b] while containsField("b") is false.

Construct a plain GroupType using a mutable ArrayList with child a. Rename the group and append a new child b to that caller-owned list. Read the renamed group's field count, names and containsField("b").

The landed copy shares the original list and name index. A field visible by position should also be visible by name.

Falsifier — The renamed group has a consistent snapshot, or lookup agrees with its enumerated names.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

Parent lookup of withName(String) fails with NoSuchMethodException. Landed returns a PrimitiveType named total with repetition OPTIONAL, length 4, DECIMAL(8,2), undefined column order and ID 17. Original remains amount.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Request the name total.

A rename changes exactly the caller-supplied name.

Falsifier — Missing attributes, different original name or a changed concrete type.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q102

Parent still lacks the member. Landed yields the same metadata tuple under gross.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the new-name argument to gross.

Metadata describes the values independently of the spelling of their column.

Falsifier — A second name changes length, annotation, order or ID.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Control · q103

Both expose the initial tuple and the name amount.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Read the source field on both revisions with no rename.

The builder explicitly set each attribute.

Falsifier — A difference in the control would invalidate a rename comparison.

Independent control — Independent expected readback: The builder explicitly set each attribute.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q104

Parent is predicted to expose [t,n] with t unannotated BINARY. Landed must expose [t,n] with t annotated STRING. Read the two physical values in order as hi and 7.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Through RewriteOptions.renameColumns and ParquetRewriter rename a top-level optional BINARY(STRING) field s to t, leaving a second int field n in place. Write one row ("hi",7) and reopen the output with ParquetFileReader.

This uses the pre-existing consumer API and an independent footer reader, where #3949 reports the loss.

Falsifier — Landed loses STRING, moves n or changes either value.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q105

Parent lacks withName. Landed is predicted to report count 2 and names [a,b] while containsField("b") is false.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Construct a plain GroupType using a mutable ArrayList with child a. Rename the group and append a new child b to that caller-owned list. Read the renamed group's field count, names and containsField("b").

The landed copy shares the original list and name index. A field visible by position should also be visible by name.

Falsifier — The renamed group has a consistent snapshot, or lookup agrees with its enumerated names.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Formal obligation · general

Keep column metadata when a Parquet field changes name

All supported public inputs, configurations and operation histories at this entry.

TestTypeWithName asserts schema equality for primitive, group and message types. The Hadoop regression reads both the footer and data. Calling the newly added method alone cannot determine how files written via the old public entry changed.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3, q103.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-b9c0b4e0/result.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-7937f45f/result.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
