# Proof Workflow review

Append into a partially filled ByteBuffer without losing its cursor

**Parent `567c0ec92533`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

**Landed revision `eb6bfcfe314b`.** Open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

[Landed comparison](https://github.com/apache/parquet-java/compare/567c0ec92533ef34f87b8bd9005f10e3c9fdc83d...eb6bfcfe314b7ca786b04cebbd2ed3b0eb48082e) · [Submitted PR](https://github.com/apache/parquet-java/pull/3870) · [Registered plan](plan.json) · [Recorded setup](../../../../../setups/java-pr-project-depth/setup-record.json)

## Caller claims

### Intent · q1

Both return 2 and consume 2. Parent leaves (position,limit)=(0,3), landed (3,8). Absolute bytes 0..2 are [9,1,2] on both.

One source [1,2] at destination position 1

Two bytes of input extend a one-byte prefix. The issue supplies this exact cursor discrepancy.

Falsifier — The count or bytes differ, or the landed limit shrinks.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Variation · q2

Same counts and cursors on each respective revision. Absolute bytes become [9,2,1].

Reverse only the source bytes to [2,1]

The stream copies bytes in encounter order independently of cursor bookkeeping.

Falsifier — Data are reordered or reversing them changes the cursor.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Control · q3

Both return 2 and leave (3,8) with [9,1,2].

Keep the payload [1,2], split into two one-byte sources

The public multi-buffer path already appends. The contract does not vary with physical segmentation.

Falsifier — Either path returns a different count, cursor or prefix.

Independent control — Independent expected readback: The public multi-buffer path already appends. The contract does not vary with physical segmentation.

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Challenge · q4

Parent yields [7], landed [9,1,2,7].

Following the intent read, put byte 7 then flip once and drain via ByteBuffer.get()

Relative put uses the returned cursor and flip bounds the readable interval. A count-only check cannot observe the lost prefix.

Falsifier — The independent consumer sees extra, lost or overwritten bytes on landed.

Independent control — q3

- **parent** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.
- **fix** · open · open. Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

### Formal obligation · general

Append into a partially filled ByteBuffer without losing its cursor

All supported public inputs, configurations and operation histories at this entry.

Issue #3869 and the PR report twelve failing single-buffer cases and twelve passing multi-buffer controls before the fix, then all twenty-four passing. Those are upstream results. Two further public boundaries follow from the source. With unread source bytes and destination position=limit=2, both return 0. The parent flips to (0,2) and landed keeps (2,2). With an exhausted source and a fresh destination at position 1, limit 8, parent returns 0 and flips to (0,1). Landed returns −1 and retains (1,8). The second consumer, boundary states and byte-order reversal remain predictions.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

0 job attempt(s). 0 maintainer question(s).

## Setup limitation

Build the pinned Parquet modules: their build requires the missing Thrift 0.25.0 compiler. The release matcher could not bind every landed production file.

- [First setup stop and release matches](setup-stop.json)
- [match all changed production source files and their binary release](../../../../../results/2026/12/01/20261201-100000-java-pr-project-dept-released-parquet-jav-fc06d523/result.json)

JDK-only transitive source closure compiled directly from each locked Git revision. The original setup stop and its receipts are retained below. Every executed product class in this deployment is compiled from the pinned project sources.

[Job states, qualified conclusions and reproduction details](review.json)
