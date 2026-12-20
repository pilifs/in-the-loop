# Restore a saved inventory with one encoding

History.restore in engine/python/itl.py encoded the restored history a second time to compare it with the given bytes. The bytes already have the expected digest and the history's pin is the digest of its canonical form, so it now compares the pin. Same results and refusals on three inventories; the contract check_queries.py gains the refusal of non-canonical bytes under their own digest, which no test held. A restore takes 14 to 23% less.

- [check_queries.py](../../../../engine/python/check_queries.py)
- [itl.py](../../../../engine/python/itl.py)
- [events-review-refactor-results.md](../../../../llm-dlc/loops/events-review-refactor-results.md)

```json
{
  "evidence": {
    "engine/python/check_queries.py": "2158d04c37854d737ebc21a39c243529ed14069f06aded9fb75ac93caa1e58a5",
    "engine/python/itl.py": "0237f84964d241e55a5abb52e8adaaf9a92edfd2b139e066a2217caee119b258",
    "llm-dlc/loops/events-review-refactor-results.md": "7e512161e9fdcf4c45fa7d4845a36322498fe27839c5e027829b5d73152128ef"
  },
  "id": "client-restore-one-encoding",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "History.restore in engine/python/itl.py encoded the restored history a second time to compare it with the given bytes. The bytes already have the expected digest and the history's pin is the digest of its canonical form, so it now compares the pin. Same results and refusals on three inventories; the contract check_queries.py gains the refusal of non-canonical bytes under their own digest, which no test held. A restore takes 14 to 23% less.",
  "title": "Restore a saved inventory with one encoding"
}
```
