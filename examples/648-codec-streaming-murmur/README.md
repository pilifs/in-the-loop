# Streaming MurmurHash3 across updates and restart

The public caller compares two updates and a three-way partition after restart with the released one-shot hash. Its inputs include arbitrary bytes, all Java integer seeds and arrays through eight bytes. The two-update caller also checks the entire input frame. The numbered tasks use the signed Commons Codec 1.14 and 1.15 archives. The compiled caller and releases have separate identities.

[Registered comparison and controls](../../verification/experiments/formal-verification-opportunities/registration.json)

## Result

The released state-transition proofs cover the original two-update and restart callers on Codec 1.14 and 1.15, with arbitrary byte contents and Java int seeds through array length eight. The pinned solver, Lean bridge and a fresh original-entry audit retain their separate receipts.

[Release comparison](../../verification/projects/apache/commons-codec/releases/af7b94750e2178b8437d9812b28e36ac87a455f2-c89d2af770f05457fbefa5fb4713c888bf177fb2/assessments/stream-partitions/review.md) · [Checked receipts and costs](../../llm-dlc/loops/formal-verification-opportunities-brief-results.md)
