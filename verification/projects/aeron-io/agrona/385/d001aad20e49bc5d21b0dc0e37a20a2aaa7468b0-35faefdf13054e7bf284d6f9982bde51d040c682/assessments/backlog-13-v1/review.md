# Proof Workflow review

Check rejected Java copies before any further receiver operation

[Previous assessment](../../review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** Bounds checks on. The whole-array convenience overload has no source slice to reject. Off-heap and JNI behavior require their own deployment and remain open.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Parent `d001aad20e49`.** The original JVM observation was `{"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33] -> [31, 32, 33]"}`.

**Landed revision `35faefdf1305`.** The original JVM observation was `{"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"}`.

[Landed comparison](https://github.com/aeron-io/agrona/compare/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0...35faefdf13054e7bf284d6f9982bde51d040c682) · [Submitted PR](https://github.com/aeron-io/agrona/pull/385) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · array-reject

putBytes(int, byte[], offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Alternative implementation — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

Independent control — putBytes(int, byte[], offset, length) expands and writes three bytes in order on both revisions.

Independent control — array-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Control · array-copy

putBytes(int, byte[], offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — Missing expansion, wrong bytes or unintended cursor movement.

Alternative implementation — Missing expansion, wrong bytes or unintended cursor movement.

Distinguishing public observation — Same receiver and length, valid source index 0.

Independent control — putBytes(int, byte[], offset, length) expands and writes three bytes in order on both revisions.

Independent control — array-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Intent · absolute-reject

putBytes(int, ByteBuffer, offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Alternative implementation — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

Independent control — putBytes(int, ByteBuffer, offset, length) expands and writes three bytes in order on both revisions.

Independent control — absolute-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Control · absolute-copy

putBytes(int, ByteBuffer, offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — Missing expansion, wrong bytes or unintended cursor movement.

Alternative implementation — Missing expansion, wrong bytes or unintended cursor movement.

Distinguishing public observation — Same receiver and length, valid source index 0.

Independent control — putBytes(int, ByteBuffer, offset, length) expands and writes three bytes in order on both revisions.

Independent control — absolute-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Intent · relative-reject

putBytes(int, ByteBuffer, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Alternative implementation — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

Independent control — putBytes(int, ByteBuffer, length) expands and writes three bytes in order on both revisions.

Independent control — relative-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Control · relative-copy

putBytes(int, ByteBuffer, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — Missing expansion, wrong bytes or unintended cursor movement.

Alternative implementation — Missing expansion, wrong bytes or unintended cursor movement.

Distinguishing public observation — Same receiver and length, valid source index 0.

Independent control — putBytes(int, ByteBuffer, length) expands and writes three bytes in order on both revisions.

Independent control — relative-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Intent · agrona-reject

putBytes(int, DirectBuffer, offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Alternative implementation — The call succeeds, mutates the source, or either receiver has different capacity or bytes than predicted.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

Independent control — putBytes(int, DirectBuffer, offset, length) expands and writes three bytes in order on both revisions.

Independent control — agrona-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

### Control · agrona-copy

putBytes(int, DirectBuffer, offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — Missing expansion, wrong bytes or unintended cursor movement.

Alternative implementation — Missing expansion, wrong bytes or unintended cursor movement.

Distinguishing public observation — Same receiver and length, valid source index 0.

Independent control — putBytes(int, DirectBuffer, offset, length) expands and writes three bytes in order on both revisions.

Independent control — agrona-copy

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261213-144200-backlog-13-retained-385-145b861e/observations.json)

## Preservation and coverage

Registered controls include array-copy, absolute-copy, relative-copy, agrona-copy.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

1 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 34.7 minutes after submission.

[`20261213-144200-backlog-13-retained-385-145b861e` job specification](../../../../../../../jobs/2026/12/13/20261213-144200-backlog-13-retained-385-145b861e.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261213-144200-backlog-13-retained-385-145b861e/fresh-builds.json)

- fix agrona-2.7.0-SNAPSHOT.jar: changed org/agrona/UnsafeApi.class
- parent agrona-2.7.0-SNAPSHOT.jar: changed org/agrona/UnsafeApi.class

[Execution record and original classpath](runs/20261213-144200-backlog-13-retained-385-145b861e/execution.json)

Transfer-20 exercised only a successful expanding copy. The resolution JARs are selected exactly because the setup repeats differ in UnsafeApi.class.

[Original obligations, independent controls and supporting receipts](evidence-notes.md)

[Job states, qualified conclusions and reproduction details](review.json)
