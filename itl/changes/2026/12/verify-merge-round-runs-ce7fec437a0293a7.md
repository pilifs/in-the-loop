# Check the runs behind each merge round result

Keep the queue entry that reported the outcome separate from the one admitted. Compare the run list with assembly starts, finishes and effort decisions, including phases that never reached review.

- [factory-events.md](../../../../llm-dlc/factory-events.md)
- [merge_wave_view.py](../../../../llm-dlc/tools/merge_wave_view.py)
- [round_events.py](../../../../llm-dlc/tools/round_events.py)
- [round_work.py](../../../../llm-dlc/tools/round_work.py)
- [test_round_events.py](../../../../llm-dlc/tools/test_round_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "llm-dlc/factory-events.md": "9f37008e3b0169b14027d3dc7e67e847d4e69395c5db2e19c4f576e4761307aa",
    "llm-dlc/tools/merge_wave_view.py": "b385ef9e3720dad91d41a6674c40aee114a8cd1f843da7d72d9aade8550373f2",
    "llm-dlc/tools/round_events.py": "7b2ca46082ab85b9258c7a25e493df202d7b7d4b377406b50a76abc5d257eabb",
    "llm-dlc/tools/round_work.py": "a4cc42514d1fa66eddb0791cc4f76cf8c0da7cdd0578a6c78ce8cb7c71f929ef",
    "llm-dlc/tools/test_round_events.py": "25c70a56ef3699b1875d3686d8b6494a65b8899a3773fad5aac5cafcca4bfb28"
  },
  "id": "verify-merge-round-runs",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Keep the queue entry that reported the outcome separate from the one admitted. Compare the run list with assembly starts, finishes and effort decisions, including phases that never reached review.",
  "title": "Check the runs behind each merge round result"
}
```
