# Agrona #385

**Partial.** An ordinary expanding copy preserved the prefix, copied the three source bytes and left the source unchanged on both original Java buffers with bounds checks enabled.

Parent `d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0` and merge `35faefdf13054e7bf284d6f9982bde51d040c682`. [Upstream PR](https://github.com/aeron-io/agrona/pull/385)

## Registered question

An ordinary expanding Java buffer copy writes only its declared range.

Domain — new bounds-checked ExpandableArrayBuffer capacity 4, three valid bytes at destination offset 3.

Preservation control — existing prefix survives and input bytes stay unchanged.

Falsifier — independent compare of every destination byte and capacity growth.

## Evidence

- [Original JVM receipt](../../../../../experiments/java-pr-proof-transfer-20/measurements/guided/16/20261205-020000-java-pr-proof-transf-guided-16-f455d9f8/result.json) — passed.

## Remaining obligation

The failure-without-mutation obligation, other source overloads and native buffer behavior remain open. The setup repeat differed in UnsafeApi.class. This measurement used the exact archives from the resolution inventory.

[Study index](../../../../../experiments/java-pr-proof-transfer-20/results.json) · [Original setup record](../../../../../setups/java-pr-proof-transfer-20/setup-record.json)
