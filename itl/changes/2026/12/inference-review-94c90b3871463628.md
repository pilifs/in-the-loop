# Compare observed attempts and find where replay needs another observation

A local journal comparison separates unknown model inputs from observed changes. The native index follows multiple edits through shared calculations and reports the first unsupported step on each path.

- [inference.rs](../../../../engine/cli/src/inference.rs)
- [inference.rs](../../../../engine/src/inference.rs)
- [consequences.rs](../../../../engine/tests/consequences.rs)

```json
{
  "brief": "getintheloop-discovery-north-star",
  "evidence": {
    "engine/cli/src/inference.rs": "a3e48452b6e7e9c46ed4dd3e10db854435a79d88beb6d8c5a35c72e4ac6e8b9c",
    "engine/src/inference.rs": "f14dc22a2ac85fb7464dd79bb2846e906b01cd78a2b841752b1e0727474c0143",
    "engine/tests/consequences.rs": "25a6853ac7a6e2bf57cf4d31d130eb1bcc95eca0277837de2ca8f2a5e484f83b"
  },
  "id": "inference-review",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "A local journal comparison separates unknown model inputs from observed changes. The native index follows multiple edits through shared calculations and reports the first unsupported step on each path.",
  "title": "Compare observed attempts and find where replay needs another observation"
}
```
