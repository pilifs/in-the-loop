# A NaN result is decided for every encoding a platform may give it

The strict native checker no longer stops at a sum, difference, product, quotient, remainder, root, negation, absolute value, conversion or raw read that can give a NaN. A proof holds for every encoding and a counterexample must fail for each. A claim that one encoding decides stays open.

- [floating.rs](../../../../lib/src/bmc/floating.rs)
- [FloatingChecks.java](../../../../lib/tests/fixtures/floating/FloatingChecks.java)
- [integration.rs](../../../../lib/tests/integration.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/floating.rs": "b075ed4e77f2aa384e7223188a14cdf08888e268b0602cd282e18be968ba3b25",
    "lib/tests/fixtures/floating/FloatingChecks.java": "3e2433be0cdc833242139bbe8d1a1ee3986a30f3eff7ee0ae55e1fa8715ff91e",
    "lib/tests/integration.rs": "3dc47d399de3c61be19054c96d056dbd4e3699f40fcb534d3492d0792dbfb383"
  },
  "id": "nan-results-of-any-encoding",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The strict native checker no longer stops at a sum, difference, product, quotient, remainder, root, negation, absolute value, conversion or raw read that can give a NaN. A proof holds for every encoding and a counterexample must fail for each. A claim that one encoding decides stays open.",
  "title": "A NaN result is decided for every encoding a platform may give it"
}
```
