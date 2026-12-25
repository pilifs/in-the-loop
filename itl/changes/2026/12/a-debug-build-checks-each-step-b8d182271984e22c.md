# A debug build of the checker stops at a wrong step behind a right answer

It evaluates what a rule gives on a path at the inputs that were listed or drawn for the claim, and what is noted for later paths at all of them, and stops at the first value that a JVM would not compute. A proof has no replay, so a wrong rule was seen only where an answer came out wrong. The tests of the checker always have these checks.

- [README.md](../../../../lib/README.md)
- [notes.rs](../../../../lib/src/bmc/bits/notes.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/README.md": "a61597f34dcbdb1b9cbd111d290b19d364d24c3b2308f2b4f4bc525e2e9e2053",
    "lib/src/bmc/bits/notes.rs": "e5bb985ff85caffbc64437ef3af978097784a8219f267e6d2ccb216ccdde91cd"
  },
  "id": "a-debug-build-checks-each-step",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "It evaluates what a rule gives on a path at the inputs that were listed or drawn for the claim, and what is noted for later paths at all of them, and stops at the first value that a JVM would not compute. A proof has no replay, so a wrong rule was seen only where an answer came out wrong. The tests of the checker always have these checks.",
  "title": "A debug build of the checker stops at a wrong step behind a right answer"
}
```
