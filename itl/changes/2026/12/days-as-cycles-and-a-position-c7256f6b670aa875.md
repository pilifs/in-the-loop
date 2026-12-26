# A claim about any day is decided by the calendar's cycle

Where code takes a long parameter apart by a cycle, as java.time does with a day, the native checker writes it as whole cycles and a position in one. The cycles cancel as sums. What is left is tried at every position. ThreeTen-Extra #433 is decided for every two dates of LocalDate and every two offsets in 7 to 10 seconds, both sides open at 1,200 seconds before: the landing counts whole days, the parent does not. A cycle has at most 1,048,576 positions, and the day has to be a long parameter. A run that records a proof goes without the rule.

- [bounds.rs](../../../../lib/src/bmc/bits/bounds.rs)
- [choices.rs](../../../../lib/src/bmc/bits/choices.rs)
- [cycles.rs](../../../../lib/src/bmc/bits/cycles.rs)
- [cycles.rs](../../../../lib/src/bmc/cycles.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Cycles.java](../../../../lib/tests/fixtures/arithmetic/Cycles.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/bounds.rs": "b8c82fa509f8457b1508e2654485645d5f5d21fb20c057d995a24e0f0419f645",
    "lib/src/bmc/bits/choices.rs": "de9b64213a262b11401a3f6691e58f7250cdf84a4ac6cf12dc56147eb4e9c225",
    "lib/src/bmc/bits/cycles.rs": "87810852e065920b5bae13efb811509fd4d7731b2a767b2196a7ce136110e688",
    "lib/src/bmc/cycles.rs": "ba767f0db67e44feb5e2dc9aa264c6f1aa09b5deaaa3cdf256ce63443130ab61",
    "lib/tests/arithmetic.rs": "f4fc0fd3854674ce7facd097cffe7ca201a1be84e6338f2d3bf6acf3f805b57e",
    "lib/tests/fixtures/arithmetic/Cycles.java": "f7fd45d0cd8dc93e054a4f529be570e5c091995d49bb6829179a8284d90b494f"
  },
  "id": "days-as-cycles-and-a-position",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Where code takes a long parameter apart by a cycle, as java.time does with a day, the native checker writes it as whole cycles and a position in one. The cycles cancel as sums. What is left is tried at every position. ThreeTen-Extra #433 is decided for every two dates of LocalDate and every two offsets in 7 to 10 seconds, both sides open at 1,200 seconds before: the landing counts whole days, the parent does not. A cycle has at most 1,048,576 positions, and the day has to be a long parameter. A run that records a proof goes without the rule.",
  "title": "A claim about any day is decided by the calendar's cycle"
}
```
