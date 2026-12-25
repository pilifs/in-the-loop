# A common divisor found by subtracting and halving no longer needs its loop

The checker runs one round of such a loop on numbers that can be anything, and the solver has to show that it is a step of the binary algorithm for all of them. Then the loop ends at the largest number that divides both. One of the two may have at most 16 values. It proves that the old Fraction.divideBy of Commons Lang is right over 48 small choices, and decides four of seven new questions about Commons Numbers, whose code is written in another way. A round that does anything else is followed as before.

- [rounds.rs](../../../../lib/src/bmc/rounds.rs)
- [Halves.java](../../../../lib/tests/fixtures/arithmetic/Halves.java)
- [proof-01-arithmetic-results.md](../../../../llm-dlc/loops/proof-01-arithmetic-results.md)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/rounds.rs": "69796af6fb442c8a0e94c30e8aba067a82562ae565119acd78f789b1cde2ac75",
    "lib/tests/fixtures/arithmetic/Halves.java": "fd96407ed53167b4bbb51444ca41858109ce55af6f42f500acec986d73097dfe",
    "llm-dlc/loops/proof-01-arithmetic-results.md": "acc5654b8e4b8eee24fffa09bf93f8ea6000fe31ca12e509b8e1b88ad9af08e5"
  },
  "id": "a-common-divisor-by-halves-without-its-loop",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The checker runs one round of such a loop on numbers that can be anything, and the solver has to show that it is a step of the binary algorithm for all of them. Then the loop ends at the largest number that divides both. One of the two may have at most 16 values. It proves that the old Fraction.divideBy of Commons Lang is right over 48 small choices, and decides four of seven new questions about Commons Numbers, whose code is written in another way. A round that does anything else is followed as before.",
  "title": "A common divisor found by subtracting and halving no longer needs its loop"
}
```
