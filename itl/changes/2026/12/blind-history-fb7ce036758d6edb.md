# Keep earlier assessment notes out of blind worker checkouts

A narrowed worker can see only explicitly pinned change records and editorial stories. That keeps an earlier verdict out of a blind reassessment even when the note predates its snapshot.

- [test_worker_view.py](../../../../llm-dlc/tools/test_worker_view.py)
- [worker_view.py](../../../../llm-dlc/tools/worker_view.py)

```json
{
  "evidence": {
    "llm-dlc/tools/test_worker_view.py": "a79e9e6517825f2bccb01a859ae2f53fbcc0c18c3e0587718f8425f4d0f9f1c1",
    "llm-dlc/tools/worker_view.py": "d6d5feac5dabbff5d6e5ef4fd05426cfbdb43bc68ce9572892d56422c9207a7c"
  },
  "id": "blind-history",
  "kind": "regression",
  "schema": "itl-change/v1",
  "scope": "A narrowed worker can see only explicitly pinned change records and editorial stories. That keeps an earlier verdict out of a blind reassessment even when the note predates its snapshot.",
  "title": "Keep earlier assessment notes out of blind worker checkouts"
}
```
