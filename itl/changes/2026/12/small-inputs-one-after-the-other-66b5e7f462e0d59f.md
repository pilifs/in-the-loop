# An input with a few values is taken one value at a time

Where a claim is about any number beside at most 64 choices of small inputs, the checker asks about all of them for a third of its time, and then about each with constants in place of the small inputs, and about what none of them has. Each part has to be proved for the claim to be proved.

- [one_by_one.rs](../../../../lib/src/bmc/one_by_one.rs)
- [Choices.java](../../../../lib/tests/fixtures/arithmetic/Choices.java)
- [proof-01-arithmetic-results.md](../../../../llm-dlc/loops/proof-01-arithmetic-results.md)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/one_by_one.rs": "586969b32681a4e1b8e174b4aade4e754dfea3e880b430761b162e4a85a1ee8b",
    "lib/tests/fixtures/arithmetic/Choices.java": "23019719c22be9329a5f4a2c9f04768df4dc48179f897bcab54569358eeacf05",
    "llm-dlc/loops/proof-01-arithmetic-results.md": "acc5654b8e4b8eee24fffa09bf93f8ea6000fe31ca12e509b8e1b88ad9af08e5"
  },
  "id": "small-inputs-one-after-the-other",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Where a claim is about any number beside at most 64 choices of small inputs, the checker asks about all of them for a third of its time, and then about each with constants in place of the small inputs, and about what none of them has. Each part has to be proved for the claim to be proved.",
  "title": "An input with a few values is taken one value at a time"
}
```
