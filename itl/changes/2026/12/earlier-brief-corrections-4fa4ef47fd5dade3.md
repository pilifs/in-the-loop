# Respect corrections in the first durable brief records

A delayed landing could change a corrected failure to a success in a brief written before the ledger started tracking each field separately. The reader now respects the original correction time until a field has an order of its own. Starting from a record made by the first v1 writer, all 120 orders of five deliveries produce the same bytes as the reader before the retirement.

- [durable_brief.py](../../../../llm-dlc/tools/durable_brief.py)
- [test_durable_brief.py](../../../../llm-dlc/tools/test_durable_brief.py)

```json
{
  "evidence": {
    "llm-dlc/tools/durable_brief.py": "fc8782e65388bd80b179a2462487e96a1b508b0719de378a4dfbb0ced5ec91d9",
    "llm-dlc/tools/test_durable_brief.py": "30d9c32380aa8129585b8af0406d6c5cd3130984a71e8917bc9e12f6661d2add"
  },
  "id": "earlier-brief-corrections",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A delayed landing could change a corrected failure to a success in a brief written before the ledger started tracking each field separately. The reader now respects the original correction time until a field has an order of its own. Starting from a record made by the first v1 writer, all 120 orders of five deliveries produce the same bytes as the reader before the retirement.",
  "title": "Respect corrections in the first durable brief records"
}
```
