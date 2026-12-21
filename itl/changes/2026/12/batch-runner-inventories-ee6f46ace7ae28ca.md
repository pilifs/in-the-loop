# Rebuild runner code identities once per source inventory

Admission, capacity and time audits share one bounded local reader. Across 299 runner commits all three projections matched their earlier versions. Rebuilding worker identities took 333 Git calls instead of 2,413. The original admission report, capacity proposal and counterproposal reproduced.

- [admission_capture.py](../../../../llm-dlc/tools/loop_review/admission_capture.py)
- [audit_capture.py](../../../../llm-dlc/tools/loop_review/audit_capture.py)
- [runner_inventory.py](../../../../llm-dlc/tools/loop_review/runner_inventory.py)
- [test_loop_inventory.py](../../../../llm-dlc/tools/test_loop_inventory.py)

```json
{
  "brief": "getintheloop-north-star-2",
  "evidence": {
    "llm-dlc/tools/loop_review/admission_capture.py": "ea663b28bc5631f32864cc55092fc223841c8c9adfa4c7a2094c991d151994e1",
    "llm-dlc/tools/loop_review/audit_capture.py": "992eae49f8dce11579680f185aebc3f030478f1e0893a40a639930eab0507658",
    "llm-dlc/tools/loop_review/runner_inventory.py": "5fb502a7e4f71374bab49f2e5ca711324b89c01b8a92fea6417ac6b57d231f46",
    "llm-dlc/tools/test_loop_inventory.py": "893dc89211f7118c6973dcd64b0ad48642fa713014ab667de36f414eae553271"
  },
  "id": "batch-runner-inventories",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "Admission, capacity and time audits share one bounded local reader. Across 299 runner commits all three projections matched their earlier versions. Rebuilding worker identities took 333 Git calls instead of 2,413. The original admission report, capacity proposal and counterproposal reproduced.",
  "title": "Rebuild runner code identities once per source inventory"
}
```
