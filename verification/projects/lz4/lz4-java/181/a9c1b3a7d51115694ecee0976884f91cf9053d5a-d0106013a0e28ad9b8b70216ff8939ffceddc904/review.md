# Proof Workflow review

Does the submitted Checksum view expose the unsigned stream value while preserving default block round-trips?

## What this review found

**Changed by the submitted revision, and registered as a defect — 4.** The plan registered each as a defect, and the original JVM observed a different result on the submitted revision than on the parent. Read it as a candidate regression until someone has classified it: the difference may also be the change at work beside a defect it left.

- `round-trip` · The submitted default reader rejects the valid output of its own default writer after one close. The parent `a9c1b3a7d511` returned `0a2acfb9,equal:1`. The submitted revision `d0106013a0e2` returned `0a2acfb9,Stream is corrupted@261`. [Claim](#remaining-defect--round-trip) · [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json) · candidate [`RC-211eda77b2`](../../../../../review-candidates.md#rc-211eda77b2)
- `double-close` · The same valid block fails after closing the writer twice. The parent `a9c1b3a7d511` returned `0a2acfb9,equal:1`. The submitted revision `d0106013a0e2` returned `0a2acfb9,Stream is corrupted@261`. [Claim](#remaining-defect--double-close) · [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json) · candidate [`RC-dbd43d3cf7`](../../../../../review-candidates.md#rc-dbd43d3cf7)
- `concatenated` · The default reader should return the first byte and EOF. It rejects the first stream before reaching the second. The parent `a9c1b3a7d511` returned `0a2acfb9,equal:1`. The submitted revision `d0106013a0e2` returned `0a2acfb9,Stream is corrupted@261`. [Claim](#remaining-defect--concatenated) · [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json) · candidate [`RC-e6be72bb89`](../../../../../review-candidates.md#rc-e6be72bb89)
- `decompressor` · The overload taking a safe decompressor makes the same checksum rejection. The parent `a9c1b3a7d511` returned `0a2acfb9,equal:1`. The submitted revision `d0106013a0e2` returned `0a2acfb9,Stream is corrupted@261`. [Claim](#remaining-defect--decompressor) · [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json) · candidate [`RC-c9f9c9e734`](../../../../../review-candidates.md#rc-c9f9c9e734)

**Primary intent — the change was observed as predicted, on the parent and on the submitted revision.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-follow-ups-2`), 2026-12-13T18:44:29Z: Bind the two isolated view calls to StreamingXXHash32 and XXHashFactory. Keep all five class-origin checks for every block call. Why: Job 20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba stopped before recording observations because the unsigned view does not load LZ4BlockInputStream. The separate file matrix had already run. The caller, five registered providers, jars, arguments, predictions and controls are unchanged. Changes: control, prediction. [Record](plan-revisions/1.json)

**Parent `a9c1b3a7d511`.** The original JVM observation was `{"return": "cf65b03e/0f65b03e,c671e7b8/0671e7b8,02cc5d05/02cc5d05,cf65b03e/0f65b03e,663e9a55/063e9a55,02cc5d05/02cc5d05,cf65b03e/0f65b03e"}`.

**Submitted revision `d0106013a0e2`.** The original JVM observation was `{"return": "cf65b03e/cf65b03e,c671e7b8/c671e7b8,02cc5d05/02cc5d05,cf65b03e/cf65b03e,663e9a55/663e9a55,02cc5d05/02cc5d05,cf65b03e/cf65b03e"}`.

[Proposed comparison](https://github.com/lz4/lz4-java/compare/a9c1b3a7d51115694ecee0976884f91cf9053d5a...d0106013a0e28ad9b8b70216ff8939ffceddc904) · [Submitted PR](https://github.com/lz4/lz4-java/pull/181) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · unsigned

The view should return all 32 bits of the underlying stream as an unsigned long after each operation. The base drops the high nibble.

Seed zero. Through the view update with 0x100, append 01 on the stream, reset the view, append 00 on the stream, append 01 02 through a slice on the view, reset the stream and update the view with a slice containing 00.

Each entry pairs Integer.toUnsignedLong(stream.getValue()) with the view. Example 649 supplies an independent scalar in the companion matrix.

Falsifier — Any change to the stream result or a view value that differs from the unsigned stream on the submitted revision.

Independent control — zero

- **parent** · finite original JVM · matched. {"return": "cf65b03e/0f65b03e,c671e7b8/0671e7b8,02cc5d05/02cc5d05,cf65b03e/0f65b03e,663e9a55/063e9a55,02cc5d05/02cc5d05,cf65b03e/0f65b03e"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "cf65b03e/cf65b03e,c671e7b8/c671e7b8,02cc5d05/02cc5d05,cf65b03e/cf65b03e,663e9a55/663e9a55,02cc5d05/02cc5d05,cf65b03e/cf65b03e"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Control · zero

Both update forms agree on the same low digest.

Seed zero, byte 07 via int, reset underlying stream, repeat via a slice.

The digest begins with zero, so masking four high bits cannot change it.

Falsifier — Either pair differs.

Independent control — zero

- **parent** · finite original JVM · matched. {"return": "002e0d32/002e0d32,002e0d32/002e0d32"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "002e0d32/002e0d32,002e0d32/002e0d32"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Remaining defect · round-trip

The submitted default reader rejects the valid output of its own default writer after one close.

Default writer, one byte 00, single, reader default.

The writer seed is 0x9747b28c. For byte 00 the scalar gives ba2acfb9 and the historical header holds 0a2acfb9. The submitted one-argument reader delegates to the unwrapped decompressor overload.

Falsifier — The base rejects the block, the header changes or the submitted reader returns all expected bytes.

Independent control — explicit-first

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Remaining defect · double-close

The same valid block fails after closing the writer twice.

Default writer, one byte 00, double-close, reader default.

The writer seed is 0x9747b28c. For byte 00 the scalar gives ba2acfb9 and the historical header holds 0a2acfb9. The submitted one-argument reader delegates to the unwrapped decompressor overload.

Falsifier — The base rejects the block, the header changes or the submitted reader returns all expected bytes.

Independent control — explicit-first

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Remaining defect · concatenated

The default reader should return the first byte and EOF. It rejects the first stream before reaching the second.

Default writer, one byte 00, concatenate, reader default. Append an independent stream containing 01.

The writer seed is 0x9747b28c. For byte 00 the scalar gives ba2acfb9 and the historical header holds 0a2acfb9. The submitted one-argument reader delegates to the unwrapped decompressor overload.

Falsifier — The base rejects the block, the header changes or the submitted reader returns all expected bytes.

Independent control — explicit-first

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Remaining defect · decompressor

The overload taking a safe decompressor makes the same checksum rejection.

Default writer, one byte 00, single, reader decompressor.

The writer seed is 0x9747b28c. For byte 00 the scalar gives ba2acfb9 and the historical header holds 0a2acfb9. The submitted one-argument reader delegates to the unwrapped decompressor overload.

Falsifier — The base rejects the block, the header changes or the submitted reader returns all expected bytes.

Independent control — explicit-first

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Control · explicit-first

Explicit stopOnEmptyBlock=true accepts the default output.

Default writer, byte 00, boolean reader set to true.

The boolean overload preserves the 28-bit checksum in both versions.

Falsifier — Any rejection, extra bytes or changed header.

Independent control — explicit-first

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Control · explicit-all

The boolean false overload returns both payloads in order.

Concatenate independent streams containing 00 and 01.

Skipping the first terminator should yield exactly two bytes.

Falsifier — Rejection or any missing or added byte.

Independent control — explicit-all

- **parent** · finite original JVM · matched. {"return": "0a2acfb9,equal:2"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb9,equal:2"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Control · wrong

Both boolean readers detect a wrong low bit.

Flip bit zero at offset 17, then use the boolean true reader.

The checksum now differs even after both sides mask the high nibble.

Falsifier — Any valid read or an error before checksum comparison.

Independent control — wrong

- **parent** · finite original JVM · matched. {"return": "0a2acfb8,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "0a2acfb8,Stream is corrupted@261"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

### Control · low

The default round-trip works with a zero top nibble.

One byte 0c, default writer and reader.

At the writer seed the unsigned and 28-bit words both equal 061f730c.

Falsifier — A rejected block, different bytes or changed header.

Independent control — low

- **parent** · finite original JVM · matched. {"return": "061f730c,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)
- **fix** · finite original JVM · matched. {"return": "061f730c,equal:1"} [Evidence](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/observations.json)

## Preservation and coverage

Registered controls include zero, explicit-first, explicit-all, wrong, low.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 63.0 minutes after submission.

Earlier stop in `20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba`. public parent unsigned: net.jpountz.lz4.LZ4BlockInputStream did not load from lz4-java-base.jar. 

[`20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba` job specification](../../../../../jobs/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-review-8d16c7ba.json)

[`20261213-174430-pr-lz4-java-181-39dc-review-282253d0` job specification](../../../../../jobs/2026/12/13/20261213-174430-pr-lz4-java-181-39dc-review-282253d0.json)

[Execution record and original classpath](runs/20261213-174430-pr-lz4-java-181-39dc-review-282253d0/execution.json)

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
