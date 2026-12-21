# Replay the writer’s receipt decision without a running writer

The v1 fact can be reconstructed from a projection and the original blob digest. The Python notify handler keeps one transaction per receipt. The Java control checks all 17 receipts including five needed indirectly.

- [test_writer_attention.py](../../../../llm-dlc/tools/test_writer_attention.py)
- [writer_attention.py](../../../../llm-dlc/tools/writer_attention.py)
- [writer_ledger.py](../../../../llm-dlc/tools/writer_ledger.py)
- [test_writer_receipts.py](../../../../loops/java-formal-verification/test_writer_receipts.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_attention.py": "8ae8af12d04eff8dc2ffb5e38972d36c7653a00e0decabcedef30b748b544d32",
    "llm-dlc/tools/writer_attention.py": "d889e90b34f8d3b5ed0a0f92aa18e6a14f0acd315440ab1511e8c731651b4fce",
    "llm-dlc/tools/writer_ledger.py": "423dff047893e1a68e61a6faa88044a8dfd4aa49a5c6cff303bbc15cb17ce83a",
    "loops/java-formal-verification/test_writer_receipts.py": "6e6666bfcf122e60354b24b2b8742bd5c3a736708c3ad7d926c386e1906e2365"
  },
  "id": "writer-receipt-replay",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The v1 fact can be reconstructed from a projection and the original blob digest. The Python notify handler keeps one transaction per receipt. The Java control checks all 17 receipts including five needed indirectly.",
  "title": "Replay the writer’s receipt decision without a running writer"
}
```
