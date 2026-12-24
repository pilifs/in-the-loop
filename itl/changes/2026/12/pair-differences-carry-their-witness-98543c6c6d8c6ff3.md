# A difference between two versions over integers carries its input and both outcomes

A regression check with an assumption or an allowed change reported a difference in its text and left the machine-readable counterexample empty. Both original versions now run once on a JVM on the confirmed input, and the answer has the input and what each version returned or threw. Where the JVM shows no difference, no violation is reported.

- [pairing.rs](../../../../lib/src/pairing.rs)
- [replay.rs](../../../../lib/src/pairing/replay.rs)
- [pairing.rs](../../../../lib/tests/pairing.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/pairing.rs": "d7489c95e54553cf0727d8bca28f515183e52c8bca454d5aa9ee47da64f4c3f3",
    "lib/src/pairing/replay.rs": "09d576d93e93cb3f77bf9757b4ff336cf20d09a3a2b95320a11b8e28373ea603",
    "lib/tests/pairing.rs": "08ef4a6a5477ea9c67418cfef943dd65a7231755ff27894c624422987006a8f5"
  },
  "id": "pair-differences-carry-their-witness",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A regression check with an assumption or an allowed change reported a difference in its text and left the machine-readable counterexample empty. Both original versions now run once on a JVM on the confirmed input, and the answer has the input and what each version returned or threw. Where the JVM shows no difference, no violation is reported.",
  "title": "A difference between two versions over integers carries its input and both outcomes"
}
```
