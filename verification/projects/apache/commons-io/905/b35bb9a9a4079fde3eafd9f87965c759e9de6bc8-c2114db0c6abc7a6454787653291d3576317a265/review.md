# Proof Workflow review

Count delegate reads once during BOM detection and single-byte reads

**Primary intent — the change was observed as predicted, on the parent and on the merge.**

**Parent `b35bb9a9a407`.** The original JVM observation was `{"return": "[65, 66, 67]|[65, 66, 67, 68, -1]|[65, 66, 67]"}`.

**Landed revision `c2114db0c6ab`.** The original JVM observation was `{"return": "[1, 1, 1]|[65, 66, 67, 68, -1]|[1, 1, 1, 1, -1]"}`.

[Landed comparison](https://github.com/apache/commons-io/compare/b35bb9a9a4079fde3eafd9f87965c759e9de6bc8...c2114db0c6abc7a6454787653291d3576317a265) · [Submitted PR](https://github.com/apache/commons-io/pull/905) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · q1

Both return [65,66,67,68,−1]. Parent callback trace [65,66,67] → landed [1,1,1,1,−1]. The first three events occur during get().

Use the four bytes A,B,C,D.

BOM detection consumes three actual bytes. Replaying that prefix does not consume the delegate again.

Falsifier — Correct payload with byte values, duplicates, a missing fourth count, or a missing EOF in the landed trace.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/receipts/e53073aece2c0761a37c9d22402d2967ccea725735ce4b12918023e543764bc4.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[65, 66, 67]|[65, 66, 67, 68, -1]|[65, 66, 67]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 1, 1]|[65, 66, 67, 68, -1]|[1, 1, 1, 1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)

### Variation · q2

Both return [68,67,66,65,−1]. Parent callbacks [68,67,66] → landed [1,1,1,1,−1].

Reverse only the four input bytes to D,C,B,A.

Byte identity changes the payload order while the number and order of delegate operations stay fixed.

Falsifier — A count follows the payload value or the replay returns the old byte order.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/receipts/56b52a86fa7e05fdf77577815d53e03cb1bbef28d963cca67ca143da541751cc.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[68, 67, 66]|[68, 67, 66, 65, -1]|[68, 67, 66]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 1, 1]|[68, 67, 66, 65, -1]|[1, 1, 1, 1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)

### Control · q3

Both return 0 and issue no callback. The next read still returns A.

After construction clear calls, then read(dst,0,0).

A zero-length request need not consume any input.

Falsifier — A callback, nonzero length, or an advanced cursor.

Independent control — Independent expected readback: A zero-length request need not consume any input.

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/receipts/993015065b6024ab68abd8fbeed841a467cac5debbe3f397046f9f07d92cf3a3.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "0|[]|65"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)
- **fix** · finite original JVM · matched. {"return": "0|[]|65"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)

### Challenge · q4

Both return 4 with ABCD and then −1. Including construction, parent callbacks [65,66,67,1,−1] → landed [1,1,1,1,−1].

On the same four-byte input use a four-byte bulk destination, then a second bulk read at EOF.

Only D came from the delegate during the first bulk call.

Falsifier — A count of four at bulk delivery double-counts the buffered prefix, or payload differs between the public read APIs.

Independent control — q3

The change plan reports **established** for this enumerated pair of caller histories. [Qualification receipt](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/receipts/9d44699e62d0f8bdc03d4e689dc74b461968ad6c888f940845282338ce580b45.json) · [Change plan](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/result.json)

- **parent** · finite original JVM · matched. {"return": "[65, 66, 67]|4|[65, 66, 67, 68]|-1|[65, 66, 67, 1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)
- **fix** · finite original JVM · matched. {"return": "[1, 1, 1]|4|[65, 66, 67, 68]|-1|[1, 1, 1, 1, -1]"} [Evidence](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/observations.json)

### Formal obligation · general

Count delegate reads once during BOM detection and single-byte reads

All supported public inputs, configurations and operation histories at this entry.

BOMInputStreamTest pins the probe count, buffered replay, bulk crossing and EOF. The earlier readBom passed byte values and read() omitted its delegate callback. Payload-only assertions cannot distinguish the two revisions.

Falsifier — An in-domain caller observation contradicting the public contract.

Independent control — q3

- **parent** · open · open. The finite histories do not exhaust the general public domain.
- **fix** · open · open. The finite histories do not exhaust the general public domain.

## Preservation and coverage

Registered controls include q3.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 33.7 minutes after submission.

[Change-plan attempt 20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/change-plan/result.json)

[`20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73` job specification](../../../../../jobs/2026/12/01/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73.json)

[Execution record and original classpath](runs/20261201-142000-java-pr-project-dept-commons-io-905-ff3e6f73/execution.json)

[Job states, qualified conclusions and reproduction details](review.json)
