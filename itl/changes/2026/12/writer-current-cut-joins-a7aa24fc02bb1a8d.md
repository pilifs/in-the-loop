# Apply the admitted cut rule to full session and subagent references

The inventory could reconcile two cuts of identical public bytes while full current log references still conflicted. With an admitted cut the writer now resolves that reference in either parent order, retaining strict checks of stream, generation and all other descriptions. It reuses the pinned parent manifest instead of looking up the line for every session. A digest from a legacy archive still needs its first segmented cut verified.

- [test_capture_store.py](../../../../llm-dlc/tools/test_capture_store.py)
- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)
- [test_writer_private.py](../../../../llm-dlc/tools/test_writer_private.py)
- [trace_publication.py](../../../../llm-dlc/tools/trace_publication.py)
- [writer_checks.py](../../../../llm-dlc/tools/writer_checks.py)
- [writer_commit.py](../../../../llm-dlc/tools/writer_commit.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_capture_store.py": "2d11e6913bca91e0105ea78f2307103391f1453e3f23b858827ac8bd5a4e5ef2",
    "llm-dlc/tools/test_writer_merges.py": "f751e9aa663ae5360e841bbe797e13e2d29b711f8c2b162db225870361f7b1fa",
    "llm-dlc/tools/test_writer_private.py": "85e748ea17b6288f5f97b4cadb866acd5445ad526b7944565561a11a03d4ff68",
    "llm-dlc/tools/trace_publication.py": "2ef70d6be90d51c4a0f014409c3a5d5d5cb1f966fcc34ec149fd80d8e2174d07",
    "llm-dlc/tools/writer_checks.py": "fb5e081eb61094e80cbc6445c3c30897573be964043a2f0be3f0255871f829dd",
    "llm-dlc/tools/writer_commit.py": "f3a8774e45d068cc09222c7ef77c4ae5255ba18fed402cf06fb55603d2ab4141"
  },
  "id": "writer-current-cut-joins",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The inventory could reconcile two cuts of identical public bytes while full current log references still conflicted. With an admitted cut the writer now resolves that reference in either parent order, retaining strict checks of stream, generation and all other descriptions. It reuses the pinned parent manifest instead of looking up the line for every session. A digest from a legacy archive still needs its first segmented cut verified.",
  "title": "Apply the admitted cut rule to full session and subagent references"
}
```
