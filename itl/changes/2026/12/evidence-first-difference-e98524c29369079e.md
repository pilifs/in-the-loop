# Verify the first unequal observation in two ordered histories

Find the first difference in two prepared evidence indexes in logarithmic time. Verify both observations and their entire shared prefix from two compact paths, including truncation and exact equality. A Python reader checks the same receipt offline.

- [README.md](../../../../engine/README.md)
- [evidence.rs](../../../../engine/bridge/src/evidence.rs)
- [lib.rs](../../../../engine/bridge/src/lib.rs)
- [review_benchmark.py](../../../../engine/review_benchmark.py)
- [evidence.rs](../../../../engine/src/evidence.rs)
- [event_engine.rs](../../../../lib/tests/event_engine.rs)
- [corpus.py](../../../../llm-dlc/tools/loop_review/corpus.py)
- [merkle.py](../../../../llm-dlc/tools/loop_review/merkle.py)
- [test_loop_selection.py](../../../../llm-dlc/tools/test_loop_selection.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "engine/README.md": "aed84c299e253e3bf4bb05bb890cd91119ed0913ebc51a7f1bbfc511ef5e7736",
    "engine/bridge/src/evidence.rs": "3df614b002d44284caec1bb62054de86b06802cca1e8f63039a98f95e46ce4f0",
    "engine/bridge/src/lib.rs": "62ed90f6070d4e40e14958f70c1b5d3d98b440308c5cd1806aaf6871486bbe5e",
    "engine/review_benchmark.py": "b0c592a7cd83ee8d32495511b5ef21f0b46e967664e3e17ad248131d069422e3",
    "engine/src/evidence.rs": "e4842496e576f5ad3ce54e59cc3430485e626c948bcc02dfa1ffb038e371aa41",
    "lib/tests/event_engine.rs": "3989f07703666af4f0c30421f70572b769d0fdae0b5c43d90dc7f3631d2a6b15",
    "llm-dlc/tools/loop_review/corpus.py": "b923e344b6fb162862cfbe4fc4776746f8be1e6985677b6277d43f65fb921568",
    "llm-dlc/tools/loop_review/merkle.py": "fb804b1a285caebee355db914e19551753285077b681867dea8b4f28adedd8ba",
    "llm-dlc/tools/test_loop_selection.py": "50c94cb144ff0ab9b68ea6bcfc1f11e6d920d795e5681f68cb0bed39a20b4355"
  },
  "id": "evidence-first-difference",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Find the first difference in two prepared evidence indexes in logarithmic time. Verify both observations and their entire shared prefix from two compact paths, including truncation and exact equality. A Python reader checks the same receipt offline.",
  "title": "Verify the first unequal observation in two ordered histories"
}
```
