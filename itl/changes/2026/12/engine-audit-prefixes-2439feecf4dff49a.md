# Audit a growing series without hashing every common prefix again

Retain the running digest only through ordered, identical literal positions and check each file at its own boundary. The 15-prefix audit including transport verification fell from 392 ms to 49 ms. A separate recovery exercise reopened 113 writable journal versions with all pending effects intact.

- [README.md](../../../../engine/README.md)
- [series.rs](../../../../engine/examples/series.rs)
- [series.rs](../../../../engine/src/series.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "c611783a44eb467a96430aab2bdbe4e20d82770b49d34dacbe332a8639a01335",
    "engine/examples/series.rs": "15df5bcb2d09e53422e098b7f4585595677e462bcf178c307c06100ae71ca9da",
    "engine/src/series.rs": "53bc57c32fbf49ec1e319c178a55f04403d0ca5385a91c0cad490006f7478f3b",
    "lib/tests/event_engine.rs": "6b2c44855edd6ca4452734192e044cd4970eae0938fd84a1434fe403bb30f488",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "cf201e28b75dcf43c4c2ec5519c0d7ff51ab852c506101a4ce925a51158beb6c"
  },
  "id": "engine-audit-prefixes",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Retain the running digest only through ordered, identical literal positions and check each file at its own boundary. The 15-prefix audit including transport verification fell from 392 ms to 49 ms. A separate recovery exercise reopened 113 writable journal versions with all pending effects intact.",
  "title": "Audit a growing series without hashing every common prefix again"
}
```
