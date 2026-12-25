# Prove what a stream reads for a text and a buffer of any size

The Java checker follows a slice that a loop lays down in the caller's array. With arrays of any length it also states relations between three numbers and what the code asks of two, and it answers questions about numbers by exact arithmetic before it asks the solver. Recorded answers of the checker before this one cover 110 of 129 laws for a text of any length and 48 of 101 for buffers of any size. The new rules rest on tests and on tries, which decide 22 more and keep all 457 earlier answers. They are still to be asked in a recorded batch.

- [fills.rs](../../../../lib/src/bmc/fills.rs)
- [linear.rs](../../../../lib/src/bmc/linear.rs)
- [loops.rs](../../../../lib/src/bmc/loops.rs)
- [loops.rs](../../../../lib/tests/loops.rs)
- [random_programs.rs](../../../../lib/tests/random_programs.rs)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/fills.rs": "9f7b33be335baada758653120f77c1108af7a24f76dffc338ed0122cd142fd56",
    "lib/src/bmc/linear.rs": "1d3645aec8a0b317c34e9f832288b454307d8d3cbefe42b6fd20a60e7aff6220",
    "lib/src/bmc/loops.rs": "4a618ffaaa6078eb1e7bf2500c67285c1fedae3a53c2fbe68e3d99b88280877c",
    "lib/tests/loops.rs": "f030c4ef23c6d88771c1fcdb8fa266c2c9e3e6c94eb4f41b1b976eeb37e617bd",
    "lib/tests/random_programs.rs": "6e73dce236c459fff6b008ee11a6143c52d299ddacd89080ac348a357fc081a8",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "cbf6a92dbfe422dd7aea232db0006b1c64597b7b482ddcf3156d8c5ceb55dc81"
  },
  "id": "arrays-of-any-length",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Java checker follows a slice that a loop lays down in the caller's array. With arrays of any length it also states relations between three numbers and what the code asks of two, and it answers questions about numbers by exact arithmetic before it asks the solver. Recorded answers of the checker before this one cover 110 of 129 laws for a text of any length and 48 of 101 for buffers of any size. The new rules rest on tests and on tries, which decide 22 more and keep all 457 earlier answers. They are still to be asked in a recorded batch.",
  "title": "Prove what a stream reads for a text and a buffer of any size"
}
```
