# Distinguish review receipts and explain only linked omissions

Two receipts for one job can trigger separate reviews. A review present only in the ledger is accounted for by its landing only when that landing shows the missing evidence. The journal also preserves the difference between a missing caller comparison and a missing case. A journal without review decisions reports the gap.

- [dark.py](../../../../factory/commands/dark.py)
- [dark_run.py](../../../../factory/services/dark_run.py)
- [test_dark_run.py](../../../../factory/test_dark_run.py)
- [component.py](../../../../replays/landings/component.py)
- [component.py](../../../../replays/reviews/component.py)

```json
{
  "evidence": {
    "factory/commands/dark.py": "eb60a8e974ae61566d3f59dc12b45dc25c864456b2ab24237aa7378a2b9b29be",
    "factory/services/dark_run.py": "fa79fc280d41e6812e722d55af21f447deb8a0510e1f312cf1d7d545baf5e55a",
    "factory/test_dark_run.py": "a47d8a6a4818c6f5cde89824de538640e0b3dac0f6f6f74baa0b8d19d1c6800d",
    "replays/landings/component.py": "cb361296ad14a87efad0c12966182ffc00652b4c7831e1e955ef7b366f41c5f4",
    "replays/reviews/component.py": "a4544bee67064c1a9851d7e99d7f5bb65aa794c51496993de1f8ec958dee3cc2"
  },
  "id": "dark-run-review-evidence",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Two receipts for one job can trigger separate reviews. A review present only in the ledger is accounted for by its landing only when that landing shows the missing evidence. The journal also preserves the difference between a missing caller comparison and a missing case. A journal without review decisions reports the gap.",
  "title": "Distinguish review receipts and explain only linked omissions"
}
```
