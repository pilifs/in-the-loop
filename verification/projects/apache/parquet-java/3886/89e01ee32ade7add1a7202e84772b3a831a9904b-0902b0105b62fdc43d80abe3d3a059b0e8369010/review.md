# Proof Workflow review

Propagate non-strict merging into nested Parquet groups

**Parent `89e01ee32ade`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `0902b0105b62`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/89e01ee32ade7add1a7202e84772b3a831a9904b...0902b0105b62fdc43d80abe3d3a059b0e8369010) · [Submitted PR](https://github.com/apache/parquet-java/pull/3886) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

## Caller claims

### Intent · q1

Parent throws IncompatibleSchemaModificationException. Landed gives root L, g children [g1,b], leaf a=BINARY and b=BINARY.

L.union(R,false)

Receiver fields retain position, a matching primitive adopts the receiver physical type, and right-only b appends.

Falsifier — Landed throws, adopts INT32, or changes a field's position.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Variation · q2

Parent throws the same exception class. Landed gives root R, children [g1,b], leaf a=INT32 and b=BINARY.

Reverse only the ordered pair of input schemas.

The receiver changes and supplies the conflicting physical type.

Falsifier — A left-biased hard-coded result, missing b, or reordered children.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Control · q3

Both throw IncompatibleSchemaModificationException.

Set strict=true for L.union(R,true).

Strict merging requires matching primitive types.

Falsifier — A schema is returned on either pin.

Independent control — Independent expected readback: Strict merging requires matching primitive types.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Challenge · q4

Both inputs retain their names, field order and types. The merged schema's two b lookups yield the same optional binary field.

For the original call re-read both input schemas after completion or failure. On the merge also look up b by its name and by its position in g.

Union constructs a result. Consumers can navigate it through name and position independently.

Falsifier — Mutation of L/R or disagreement between named and indexed access.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

### Narrower obligation · q101

Parent throws IncompatibleSchemaModificationException. Landed gives root L, g children [g1,b], leaf a=BINARY and b=BINARY.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. L.union(R,false)

Receiver fields retain position, a matching primitive adopts the receiver physical type, and right-only b appends.

Falsifier — Landed throws, adopts INT32, or changes a field's position.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q102

Parent throws the same exception class. Landed gives root R, children [g1,b], leaf a=INT32 and b=BINARY.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the ordered pair of input schemas.

The receiver changes and supplies the conflicting physical type.

Falsifier — A left-biased hard-coded result, missing b, or reordered children.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Control · q103

Both throw IncompatibleSchemaModificationException.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Set strict=true for L.union(R,true).

Strict merging requires matching primitive types.

Falsifier — A schema is returned on either pin.

Independent control — Independent expected readback: Strict merging requires matching primitive types.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q104

Both inputs retain their names, field order and types. The merged schema's two b lookups yield the same optional binary field.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. For the original call re-read both input schemas after completion or failure. On the merge also look up b by its name and by its position in g.

Union constructs a result. Consumers can navigate it through name and position independently.

Falsifier — Mutation of L/R or disagreement between named and indexed access.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Formal obligation · general

Propagate non-strict merging into nested Parquet groups

All supported public inputs, configurations and operation histories at this entry.

The PR reports its two-level regression failed before and passed after. The changed GroupType passes strict through recursive merges. Checking only a top-level conflict never enters that recursion.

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
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-df95159e/result.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-109eff0a/result.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
