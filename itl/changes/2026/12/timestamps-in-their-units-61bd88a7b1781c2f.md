# A claim about any timestamp is decided in its own units

The day of a calendar claim may be computed: from an int, from seconds, milliseconds or microseconds, and in a time zone given by a constant or another parameter. The native checker writes the input as cycles, a position and a part for each unit. Every long of milliseconds comes back from LocalDateTime in about a second, and Avro's date and timestamp conversions (#2520) are decided for every value of their integers, as are whole weeks between any two dates and offsets in ThreeTen-Extra #433. What depends on the positions of two dates at once is left to the solver.

- [bounds.rs](../../../../lib/src/bmc/bits/bounds.rs)
- [choices.rs](../../../../lib/src/bmc/bits/choices.rs)
- [cycles.rs](../../../../lib/src/bmc/bits/cycles.rs)
- [cycles.rs](../../../../lib/src/bmc/cycles.rs)
- [quotients.rs](../../../../lib/src/bmc/quotients.rs)
- [arithmetic.rs](../../../../lib/tests/arithmetic.rs)
- [Stamps.java](../../../../lib/tests/fixtures/arithmetic/Stamps.java)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits/bounds.rs": "352c6f82ccae9a875d5dfbbd653535962821c13ee81a80dbe439ccf2c785997a",
    "lib/src/bmc/bits/choices.rs": "e7f445b605a4c0a771f1eadefdcc056e8f43a2806feba6301714a2329b5030ba",
    "lib/src/bmc/bits/cycles.rs": "7c530fe55ac79f3b438879f324a73416ddd72f0ba54c219d388bae0f107191dc",
    "lib/src/bmc/cycles.rs": "a4b42b9ddf16000649dd738bf91d53ba56582f715147a222e2396cc36f9c050d",
    "lib/src/bmc/quotients.rs": "9bac2262477ef58bf3f3e8e3798fa73bbbf28165e9d432dab38104d96519dbfe",
    "lib/tests/arithmetic.rs": "ef380ac051021d4355dc06f73c254207ab13e09b7b32ef3d77770d6243a874a6",
    "lib/tests/fixtures/arithmetic/Stamps.java": "214023f3ace2cf6a392e3b67b567414f5435476d581666002c63e8e589f1e4e6"
  },
  "id": "timestamps-in-their-units",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The day of a calendar claim may be computed: from an int, from seconds, milliseconds or microseconds, and in a time zone given by a constant or another parameter. The native checker writes the input as cycles, a position and a part for each unit. Every long of milliseconds comes back from LocalDateTime in about a second, and Avro's date and timestamp conversions (#2520) are decided for every value of their integers, as are whole weeks between any two dates and offsets in ThreeTen-Extra #433. What depends on the positions of two dates at once is left to the solver.",
  "title": "A claim about any timestamp is decided in its own units"
}
```
