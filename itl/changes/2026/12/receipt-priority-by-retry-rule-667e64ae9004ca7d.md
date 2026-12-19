# Which setup receipts matter most depends on how retries count

On the five preservation tasks, losing earlier receipts costs three answers when each submission counts, compared with one for losing current receipts. Counting only the first submission per registered work ID changes that to zero and four respectively. Task 538 already lacks a receipt. The check tries both possible statuses for every unknown slot. Nothing was withdrawn or resubmitted.

- [README.md](../../../../engine/cli/README.md)
- [itl_catalog.py](../../../../engine/python/itl_catalog.py)
- [getintheloop-questions-north-star-results.md](../../../../llm-dlc/loops/getintheloop-questions-north-star-results.md)
- [preservation-bytecode.json](../../../../verification/batches/preservation-bytecode.json)
- [index.json](../../../../verification/results/2026/11/29/index.json)

```json
{
  "brief": "getintheloop-questions-north-star",
  "evidence": {
    "engine/cli/README.md": "38c051c27feeacdd594e29c19e57c1ade45c6f3fdde3d2c9a733eea5025a20e8",
    "engine/python/itl_catalog.py": "9a6012a22b605146ee7239c2928ce0c7ce50bbb47a9f8097a347784d93305235",
    "llm-dlc/loops/getintheloop-questions-north-star-results.md": "3bbfc4ddded4260231ee59ac0e40a62b25df58e1a764102d99f106301d99de0d",
    "verification/batches/preservation-bytecode.json": "b7daf3281841b7fb3066e3f78fc1f96e66a44d47dbaa5ff1e1f0128c81233c52",
    "verification/results/2026/11/29/index.json": "011b5d8709e2ea1d5066d56d9995108cfdddb83f1553326837b8d1edf0adfa8d"
  },
  "id": "receipt-priority-by-retry-rule",
  "kind": "finding",
  "schema": "itl-change/v1",
  "scope": "On the five preservation tasks, losing earlier receipts costs three answers when each submission counts, compared with one for losing current receipts. Counting only the first submission per registered work ID changes that to zero and four respectively. Task 538 already lacks a receipt. The check tries both possible statuses for every unknown slot. Nothing was withdrawn or resubmitted.",
  "title": "Which setup receipts matter most depends on how retries count"
}
```
