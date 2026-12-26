# Prove reader histories of any length by relating counters

Past the loop bound the checker relates two counters by a fixed distance or an order, also with an excuse such as the end of the source. Commons IO 860 is proved for any number of reads and skips over a source of any length. Commons IO 932 was held back until the checker was frozen, and is proved for any number of reads, skips, marks and resets over texts of up to six characters.

- [loops.rs](../../../../lib/src/bmc/loops.rs)
- [loops.rs](../../../../lib/tests/loops.rs)
- [proof-03-stateful-io-results.md](../../../../llm-dlc/loops/proof-03-stateful-io-results.md)
- [registration.json](../../../../verification/experiments/proof-03-stateful-io/registration.json)

```json
{
  "brief": "proof-03-stateful-io",
  "evidence": {
    "lib/src/bmc/loops.rs": "f0fed1ad81b2365e0280dde1a18e4c1ff139ec4a02a90955daff3f32856c4f07",
    "lib/tests/loops.rs": "2408dc373743ad221ed0ca984eda4ac4b13168cedef5344a845cf74df845b76e",
    "llm-dlc/loops/proof-03-stateful-io-results.md": "b540ba35025807f62f177087449c39c284de2a226f51870296c1e8cf18c5af84",
    "verification/experiments/proof-03-stateful-io/registration.json": "09d50e5f2358dd690ea53d91a8fe6e3e735390acea23d519e65d60883a73aef9"
  },
  "id": "counters-that-move-together",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Past the loop bound the checker relates two counters by a fixed distance or an order, also with an excuse such as the end of the source. Commons IO 860 is proved for any number of reads and skips over a source of any length. Commons IO 932 was held back until the checker was frozen, and is proved for any number of reads, skips, marks and resets over texts of up to six characters.",
  "title": "Prove reader histories of any length by relating counters"
}
```
