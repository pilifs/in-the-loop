# Reject superseded writers even at the current journal head

The disposable three-peer store checks the connection grant in the same transaction as the record position. A prior writer and an observer must both fail to append while the new writer recovers through loss of a leader and a majority.

- [ARCHITECTURE.md](../../../../ARCHITECTURE.md)
- [getintheloop-north-star-2-results.md](../../../../llm-dlc/loops/getintheloop-north-star-2-results.md)
- [Journal.java](../../../../llm-dlc/tools/loop_review/quorum/Journal.java)
- [driver.py](../../../../llm-dlc/tools/loop_review/quorum/driver.py)
- [peers.py](../../../../llm-dlc/tools/loop_review/quorum/peers.py)
- [recovery.md](../../../../llm-dlc/tools/loop_review/recovery.md)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "ARCHITECTURE.md": "08e8b404e4a904979826ee29394ac7665e39b782ca3b39259a5a3c8eeae3de10",
    "llm-dlc/loops/getintheloop-north-star-2-results.md": "027716c031695eafc96131534af60230d9537e5ed4db256ac2c63f0a354a7357",
    "llm-dlc/tools/loop_review/quorum/Journal.java": "8a9c5b89595b7921b67738847fa51848469bbe3ccaab126dbf2911fb1946be69",
    "llm-dlc/tools/loop_review/quorum/driver.py": "eaefe86b2573f4a0514997f98a07a813d72390032f771fb036736e2fa032ecc6",
    "llm-dlc/tools/loop_review/quorum/peers.py": "9ad6603a17ea581add01c276989c6fc183556c5faf63566466293b97b473156a",
    "llm-dlc/tools/loop_review/recovery.md": "a413477cfab29cc4d00a0ae8dfc26a4804ae8862236ee5bff10746db7f2fb9e3"
  },
  "id": "fence-replaced-journal-writers",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The disposable three-peer store checks the connection grant in the same transaction as the record position. A prior writer and an observer must both fail to append while the new writer recovers through loss of a leader and a majority.",
  "title": "Reject superseded writers even at the current journal head"
}
```
