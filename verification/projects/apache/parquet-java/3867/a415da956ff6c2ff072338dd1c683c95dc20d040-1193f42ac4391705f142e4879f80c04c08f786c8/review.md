# Proof Workflow review

Read V1 double values when their level streams are absent

**Parent `a415da956ff6`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

**Landed revision `1193f42ac439`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file. The exact-source projection has separately registered support dependencies.

[Landed comparison](https://github.com/apache/parquet-java/compare/a415da956ff6c2ff072338dd1c683c95dc20d040...1193f42ac4391705f142e4879f80c04c08f786c8) · [Submitted PR](https://github.com/apache/parquet-java/pull/3867) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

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

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q102

The parent still fails at its first omitted level. Merge returns (0,0) with each value 14.5, 15.5, 12.5, 13.5 in that order.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Reverse only the order of the two complete pages.

Reordering whole pages preserves internal order and their metadata but changes which two doubles lead the column.

Falsifier — A page is skipped, read twice, or retains its original position.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Control · q103

Both return the original four triples exactly.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Change only the original pages’ unused repetition-level header from PLAIN to RLE.

The pinned regression uses the conventional RLE/RLE header as the required-column control.

Falsifier — Either reader consumes a byte from a value to find a zero level.

Independent control — Independent expected readback: The pinned regression uses the conventional RLE/RLE header as the required-column control.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Narrower obligation · q104

Both must return [(0,1,12.5),(1,1,13.5),(0,1,14.5),(1,1,15.5)] in page order.

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. Use a repeated double column and two V1 pages written in memory with RLE repetition and definition levels. Store the original four doubles with repetition levels 0,1,0,1 and definition level 1 throughout.

Both maxima are now positive, so the encoded level streams carry real structure that the reader must honor.

Falsifier — A value is recovered but its row/definition level is zeroed or the second page is misaligned.

Independent control — q103

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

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

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-6b0d345f/result.json)

Exact changed Java sources compiled at each locked revision with the declared checksum-bound released support JARs. The original setup stop and its receipts are retained below. The original-build questions remain separate from the qualified projection.

[Job states, qualified conclusions and reproduction details](review.json)
