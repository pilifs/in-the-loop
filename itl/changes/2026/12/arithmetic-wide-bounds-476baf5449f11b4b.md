# Keep every long in range when a proof needs wider arithmetic

The cycle encoding of a long divided into units of two at a large offset could exclude zero. A cycle now counts from zero if its bounds or the sum used to reconstruct it cannot be represented. Four products of minimum longs also exceeded the bound used to size the overflow check. Give them room for the carry and stop combining remainders before their common multiple overflows. Unit tests reproduced the missing input and both arithmetic panics.

- [bits.rs](../../../../lib/src/bmc/bits.rs)
- [cycles.rs](../../../../lib/src/bmc/bits/cycles.rs)
- [remainders.rs](../../../../lib/src/bmc/bits/remainders.rs)
- [sums.rs](../../../../lib/src/bmc/sums.rs)

```json
{
  "brief": "proof-01-arithmetic",
  "evidence": {
    "lib/src/bmc/bits.rs": "1d4944dea95bded3e8b96f9428d87107638827fab44fafbcaa1a84c75f7aac44",
    "lib/src/bmc/bits/cycles.rs": "89be4b84b2d7aab487ed59881ba6a0870c40e8c49b63dfd095a8a368c22d37bb",
    "lib/src/bmc/bits/remainders.rs": "99b547709d04e6aa30ed92679f7ca880e08f09504f0929012efe881f9150f128",
    "lib/src/bmc/sums.rs": "94027d468240f611fec30fc37b535c189396e072ec588c4d35b7caba9b983965"
  },
  "id": "arithmetic-wide-bounds",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The cycle encoding of a long divided into units of two at a large offset could exclude zero. A cycle now counts from zero if its bounds or the sum used to reconstruct it cannot be represented. Four products of minimum longs also exceeded the bound used to size the overflow check. Give them room for the carry and stop combining remainders before their common multiple overflows. Unit tests reproduced the missing input and both arithmetic panics.",
  "title": "Keep every long in range when a proof needs wider arithmetic"
}
```
