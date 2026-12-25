# Proof Workflow review

S01 · Reading a bit field that includes the sign bit should return its unsigned field value where the return type can represent it.

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| published-test-tooling | artifact-check |

[Pinned source and consumers](routing.json)

**Parent `1a7ffb62400e`.** The original JVM observation was `{"return": "-1"}`.

**Landed revision `98dc24990bf9`.** The original JVM observation was `{"return": "255"}`.

[Landed comparison](https://github.com/apache/commons-lang/compare/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c...98dc24990bf93234cf63ed5c5dd43a4f07847baa) · [Submitted PR](https://github.com/apache/commons-lang/pull/1749) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S01.1

Before, `-1`. After, `255`.

Use holder `0xFF123456`.

The selected bit string is eight ones. Its magnitude is 255 independent of the other 24 bits.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Always return 255 even after clearing the top bit.

Distinguishing public observation — Use holder `0xFF123456`. Compare the complete registered return or exception.

Independent control — S01.3

Independent control — S01.3

- **parent** · finite original JVM · matched. {"return": "-1"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)

### Variation · S01.2

Both return `127`.

Change only the holder’s top bit from 1 to 0 (`0x7F123456`).

The seven surviving ones give 127, and the sign bit is clear.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Always return 255 even after clearing the top bit.

Distinguishing public observation — Change only the holder’s top bit from 1 to 0 (`0x7F123456`). Compare the complete registered return or exception.

Independent control — S01.3

Independent control — S01.3

- **parent** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)
- **fix** · finite original JVM · matched. {"return": "127"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)

### Control · S01.3

Both return `255L`.

Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver.

The int-mask constructor zero-extends the mask to `long`. The selected field is below bit 63.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Always return 255 even after clearing the top bit.

Distinguishing public observation — Use the corresponding positive `long` holder `0xFF123456L` with the original int-mask receiver. Compare the complete registered return or exception.

Independent control — S01.3

Independent control — S01.3

- **parent** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)
- **fix** · finite original JVM · matched. {"return": "255"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)

### Challenge · S01.4

Both produce holder `0xF000000000001234L`. The parent reads `-1L`. The merge reads `15L`.

With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`.

Packing four ones cannot change the low bits. Extracting the selected nibble should undo the write.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Always return 255 even after clearing the top bit.

Distinguishing public observation — With `new BitField(0xF000000000000000L)`, write `15L` using `setValue(0x1234L,15L)`, then read `getValue(long)`. Compare the complete registered return or exception.

Independent control — S01.3

Independent control — S01.3

- **parent** · finite original JVM · matched. {"return": "f000000000001234,-1"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)
- **fix** · finite original JVM · matched. {"return": "f000000000001234,15"} [Evidence](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/observations.json)

## Preservation and coverage

Registered controls include S01.3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 260.4 minutes after submission.

[`20261215-095515-pr-commons-lang-1749-review-137e5677` job specification](../../../../../../../jobs/2026/12/15/20261215-095515-pr-commons-lang-1749-review-137e5677.json)

[Execution record and original classpath](runs/20261215-095515-pr-commons-lang-1749-review-137e5677/execution.json)

verification/projects/apache/commons-lang/1749/1a7ffb62400e6d7a666943de7f0c81d218ea7d0c-98dc24990bf93234cf63ed5c5dd43a4f07847baa/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
