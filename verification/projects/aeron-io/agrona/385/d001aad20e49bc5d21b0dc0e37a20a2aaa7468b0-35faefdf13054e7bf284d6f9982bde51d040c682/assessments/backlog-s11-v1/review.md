# Proof Workflow review

S11 · Check rejected Java copies before any further receiver operation

[Previous assessment](../backlog-13-v1/review.md)

**Primary intent — the change was observed as predicted, on the parent and on the merge.** The evidence covers the registered inputs and environments.

| Subject | Registered method |
|---|---|
| shipped-runtime | original-jvm |
| repository-test | pinned-source |

[Pinned source and consumers](routing.json)

**Plan in force: revision 1** of the plan the generate stage froze. [Plan in force](plan.json) · [Plan as frozen](plan-revisions/frozen.json)

- Revision 1, by the domain phase (`proof-backlog-stages-2-3`), 2026-12-15T14:49:06Z: Bind the extended public caller to its observed class digest for all 16 histories, leaving both provider inventories and all predictions unchanged. Why: Collected job 20261215-095519-pr-agrona-385-99503f-review-dedde2d1 withheld all 32 rows. It compiled the extended caller with reverse and no-growth cases, but the initial registration still named the predecessor caller. Retain the first attempt and repeat the finite comparison only. Changes: control, prediction. **Made after results were collected** for what it registers (`20261215-095519-pr-agrona-385-99503f-review-dedde2d1`): an attempt made under an earlier plan is listed under Execution, graded against the plan it ran under where it recorded finite observations. [Record](plan-revisions/1.json)

**Parent `d001aad20e49`.** The original JVM observation was `{"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33] -> [31, 32, 33]"}`.

**Landed revision `35faefdf1305`.** The original JVM observation was `{"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"}`.

[Landed comparison](https://github.com/aeron-io/agrona/compare/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0...35faefdf13054e7bf284d6f9982bde51d040c682) · [Submitted PR](https://github.com/aeron-io/agrona/pull/385) · [Registered plan](plan.json) · [Setup and original bytes](handoff.json)

## Caller claims

### Intent · S11.1-array

putBytes(int, byte[], offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled. Compare the complete registered return or exception.

Independent control — S11.3-array

Independent control — S11.3-array

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Control · S11.3-array

putBytes(int, byte[], offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Same receiver and length, valid source index 0. Compare the complete registered return or exception.

Independent control — S11.3-array

Independent control — S11.3-array

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Intent · S11.1-absolute

putBytes(int, ByteBuffer, offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled. Compare the complete registered return or exception.

Independent control — S11.3-absolute

Independent control — S11.3-absolute

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Control · S11.3-absolute

putBytes(int, ByteBuffer, offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Same receiver and length, valid source index 0. Compare the complete registered return or exception.

Independent control — S11.3-absolute

Independent control — S11.3-absolute

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Intent · S11.1-relative

putBytes(int, ByteBuffer, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled. Compare the complete registered return or exception.

Independent control — S11.3-relative

Independent control — S11.3-relative

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Control · S11.3-relative

putBytes(int, ByteBuffer, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Same receiver and length, valid source index 0. Compare the complete registered return or exception.

Independent control — S11.3-relative

Independent control — S11.3-relative

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Intent · S11.1-agrona

putBytes(int, DirectBuffer, offset, length) rejects the invalid source. The parent expands, while the fix preserves the complete receiver.

Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Copy length 3 from index 1 of 3 into index 3 of capacity 4 with bounds checks enabled. Compare the complete registered return or exception.

Independent control — S11.3-agrona

Independent control — S11.3-agrona

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Control · S11.3-agrona

putBytes(int, DirectBuffer, offset, length) expands and writes three bytes in order on both revisions.

Same receiver and length, valid source index 0.

Three prefix bytes survive, then 31, 32, 33. Only the relative NIO cursor advances.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Same receiver and length, valid source index 0. Compare the complete registered return or exception.

Independent control — S11.3-agrona

Independent control — S11.3-agrona

- **parent** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Variation · S11.2-array

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31] -> [33, 32, 31]'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31] -> [33, 32, 31]'}}

Reverse only source order.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Reverse only source order. Compare the complete registered return or exception.

Independent control — S11.3-array

Independent control — S11.3-array

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31] -> [33, 32, 31]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31] -> [33, 32, 31]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Challenge · S11.4-array

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]'}}

Move only the destination index to zero.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Move only the destination index to zero. Compare the complete registered return or exception.

Independent control — S11.3-array

Independent control — S11.3-array

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Variation · S11.2-absolute

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3'}}

Reverse only source order.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Reverse only source order. Compare the complete registered return or exception.

Independent control — S11.3-absolute

Independent control — S11.3-absolute

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Challenge · S11.4-absolute

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3'}}

Move only the destination index to zero.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Move only the destination index to zero. Compare the complete registered return or exception.

Independent control — S11.3-absolute

Independent control — S11.3-absolute

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Variation · S11.2-relative

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3'}}

Reverse only source order.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Reverse only source order. Compare the complete registered return or exception.

Independent control — S11.3-relative

Independent control — S11.3-relative

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Challenge · S11.4-relative

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3'}}

Move only the destination index to zero.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Move only the destination index to zero. Compare the complete registered return or exception.

Independent control — S11.3-relative

Independent control — S11.3-relative

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Variation · S11.2-agrona

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[33, 32, 31] -> 3:[33, 32, 31]'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[33, 32, 31] -> 3:[33, 32, 31]'}}

Reverse only source order.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Reverse only source order. Compare the complete registered return or exception.

Independent control — S11.3-agrona

Independent control — S11.3-agrona

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[33, 32, 31] -> 3:[33, 32, 31]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[33, 32, 31] -> 3:[33, 32, 31]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

### Challenge · S11.4-agrona

{'parent': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]'}, 'fix': {'return': 'bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]'}}

Move only the destination index to zero.

A failed source-range check must precede receiver growth to leave capacity unchanged. Compare all bytes, source state and cursor when applicable.

Falsifier — A different result, exception phase or post-state on either side.

Alternative implementation — Grow before checking the invalid slice.

Distinguishing public observation — Move only the destination index to zero. Compare the complete registered return or exception.

Independent control — S11.3-agrona

Independent control — S11.3-agrona

- **parent** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)
- **fix** · finite original JVM · matched. {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"} [Evidence](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/observations.json)

## Preservation and coverage

Registered controls include S11.3-array, S11.3-absolute, S11.3-relative, S11.3-agrona.

The finite observations recorded 0 unexpected differences.

The changed-method denominator is unknown.

## Execution

2 job attempt(s). 0 maintainer question(s).

[Setup-bound original artifacts in launch order, JDK and task receipt](original-deployment.json)
The first useful job result arrived 283.8 minutes after submission.

Attempt `20261215-095519-pr-agrona-385-99503f-review-dedde2d1` used an earlier registration. [Original execution](runs/20261215-095519-pr-agrona-385-99503f-review-dedde2d1/execution.json)

Attempt `20261215-095519-pr-agrona-385-99503f-review-dedde2d1` ran under the plan as frozen, and is graded against it: `S11.1-array` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33] -> [31, 32, 33]"}); `S11.3-array` at the parent: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"}); `S11.1-absolute` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.3-absolute` at the parent: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.1-relative` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"}); `S11.3-relative` at the parent: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"}); `S11.1-agrona` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); `S11.3-agrona` at the parent: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); `S11.2-array` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31] -> [33, 32, 31]"}); `S11.4-array` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"}); `S11.2-absolute` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3"}); `S11.4-absolute` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.2-relative` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3"}); `S11.4-relative` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"}); `S11.2-agrona` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 4, 0, 0] src 3:[33, 32, 31] -> 3:[33, 32, 31]"}); `S11.4-agrona` at the parent: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); `S11.1-array` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"}); `S11.3-array` at the fix: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33] -> [31, 32, 33]"}); `S11.1-absolute` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.3-absolute` at the fix: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.1-relative` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"}); `S11.3-relative` at the fix: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src [31, 32, 33]@0/3 -> [31, 32, 33]@3/3"}); `S11.1-agrona` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); `S11.3-agrona` at the fix: open (observed {"return": "bounds=true copied dst 4:[1, 2, 3, 4] -> 6:[1, 2, 3, 31, 32, 33] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); `S11.2-array` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31] -> [33, 32, 31]"}); `S11.4-array` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33] -> [31, 32, 33]"}); `S11.2-absolute` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@0/3 -> [33, 32, 31]@0/3"}); `S11.4-absolute` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@0/3 -> [31, 32, 33]@0/3"}); `S11.2-relative` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [33, 32, 31]@1/3 -> [33, 32, 31]@1/3"}); `S11.4-relative` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src [31, 32, 33]@1/3 -> [31, 32, 33]@1/3"}); `S11.2-agrona` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[33, 32, 31] -> 3:[33, 32, 31]"}); `S11.4-agrona` at the fix: open (observed {"return": "bounds=true java.lang.IndexOutOfBoundsException dst 4:[1, 2, 3, 4] -> 4:[1, 2, 3, 4] src 3:[31, 32, 33] -> 3:[31, 32, 33]"}); the other 0 of its 32 finite observation(s) do not contradict that plan. This grades the attempt's own collected outcomes, held to the predictions of the plan it ran under; its artifacts' binding to the setup is not checked again here.

[`20261215-095519-pr-agrona-385-99503f-review-dedde2d1` job specification](../../../../../../../jobs/2026/12/15/20261215-095519-pr-agrona-385-99503f-review-dedde2d1.json)

[`20261215-095519-pr-agrona-385-99503f-review-56301ecc` job specification](../../../../../../../jobs/2026/12/15/20261215-095519-pr-agrona-385-99503f-review-56301ecc.json)

The rerun recorded the exact rebuilt archives used by the caller and checked their changed classes. [Build differences](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/fresh-builds.json)

- fix agrona-2.7.0-SNAPSHOT.jar: changed org/agrona/UnsafeApi.class
- parent agrona-2.7.0-SNAPSHOT.jar: changed org/agrona/UnsafeApi.class

[Execution record and original classpath](runs/20261215-095519-pr-agrona-385-99503f-review-56301ecc/execution.json)

verification/projects/aeron-io/agrona/385/d001aad20e49bc5d21b0dc0e37a20a2aaa7468b0-35faefdf13054e7bf284d6f9982bde51d040c682/assessments/backlog-13-v1/review.md supplies the original histories. Only the registered child domain is in scope.

[Job states, qualified conclusions and reproduction details](review.json)
