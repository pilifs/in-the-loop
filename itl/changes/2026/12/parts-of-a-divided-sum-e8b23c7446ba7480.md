# A sum divided by a constant gives its parts back without a divider

A number put together from parts, such as seconds and milliseconds or a cycle of 400 years and a year in it, is taken apart by division without a divider circuit in the native checker, for every value that fits the word. The path has to prove that the sum does not wrap, and a negative one is rounded toward zero as the JVM does. The next value past the bound is refuted. Dividing in steps gives the same quotient as dividing once. The statistics now count the solver's conflicts, which do not depend on the machine's load. A sum with no multiple of the divisor in it still needs its divider.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [quotients.rs](../../../../lib/src/bmc/quotients.rs)
- [sums.rs](../../../../lib/src/bmc/sums.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Quotients.java](../../../../lib/tests/fixtures/arithmetic/Quotients.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits.rs": "048e31d968be4c02d0eb42d89319bf08b24eb19ed77443a2e7816b2d6cb56131",
    "lib/src/bmc/quotients.rs": "6cbc57d7d87ecfce63416389034a471c2955a95534a2540a41319ba8e72b64c2",
    "lib/src/bmc/sums.rs": "ec9607f22c71119123981286e2e984c1f381f6f9748200474e6ce16fea6b984a",
    "lib/tests/arithmetic.rs": "95a513587a10cfe84835c1ac5b0cda23b5dcd9e6386f2e404f1e7737fffa57b6",
    "lib/tests/fixtures/arithmetic/Quotients.java": "be080b451520eba0c7b33ad0f0d38b11227f1cb1324e31c96df916e76c9acbb4"
  },
  "id": "parts-of-a-divided-sum",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A number put together from parts, such as seconds and milliseconds or a cycle of 400 years and a year in it, is taken apart by division without a divider circuit in the native checker, for every value that fits the word. The path has to prove that the sum does not wrap, and a negative one is rounded toward zero as the JVM does. The next value past the bound is refuted. Dividing in steps gives the same quotient as dividing once. The statistics now count the solver's conflicts, which do not depend on the machine's load. A sum with no multiple of the divisor in it still needs its divider.",
  "title": "A sum divided by a constant gives its parts back without a divider"
}
```
