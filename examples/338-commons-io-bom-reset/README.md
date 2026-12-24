# A BOM stream rewinds its prefetched bytes

The wrapper and its delegate can have different positions after a one-byte preview. Reset must restore the correct remaining bytes and EOF.

For 36 fixed histories of calls the [registered claim](claims/bytes.json) is refuted [before the fix](receipts/bytes-parent/20261120T195050Z-e78d3bc3/result.json): after a reset without a mark, a stream holding the single byte 65 returned it twice. It is established [after the fix](receipts/bytes-fix/20261120T195057Z-abe53116/result.json). [How to follow a claim to its verdict](../../loops/java-formal-verification/README.md#follow-a-claim-to-a-verdict).

[Input table and independent expectations](controls/table.json) · [Public verification tasks](target.json) · [Required outcomes](milestones.json)
