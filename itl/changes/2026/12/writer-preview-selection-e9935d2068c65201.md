# Recheck the selected producer and writer after a landing preview

A preview could return success while intake was paused or after a producer advanced during the checks. The preview now checks intake, ownership, the producer head and writer generation. If the canonical line advances it drops the disposable merge and retries on the new tip, with the same limit as a landing.

- [test_writer_merges.py](../../../../llm-dlc/tools/test_writer_merges.py)
- [writer_workspace.py](../../../../llm-dlc/tools/writer_workspace.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_writer_merges.py": "a829faf9707a363bfca69a5581875683b20b3739f394cf06d5f55eae9f932f76",
    "llm-dlc/tools/writer_workspace.py": "6427679db4b623ff088d3ae81769b04ecbb3327be63fb5b9f8a3d7db1dee0724"
  },
  "id": "writer-preview-selection",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A preview could return success while intake was paused or after a producer advanced during the checks. The preview now checks intake, ownership, the producer head and writer generation. If the canonical line advances it drops the disposable merge and retries on the new tip, with the same limit as a landing.",
  "title": "Recheck the selected producer and writer after a landing preview"
}
```
