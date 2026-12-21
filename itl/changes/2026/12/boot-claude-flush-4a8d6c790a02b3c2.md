# Coalesce Claude results when the reader can see the stream end

Start the 60 ms result window after synchronous cost accounting and the result write. End of input still wakes the writer immediately. Tool activity and compaction boundaries retain their earlier timing.

- [loop-common.sh](../../../../llm-dlc/tools/loop-common.sh)
- [loop_events.py](../../../../llm-dlc/tools/loop_events.py)
- [test_feature_loop.py](../../../../llm-dlc/tools/test_feature_loop.py)

```json
{
  "evidence": {
    "llm-dlc/tools/loop-common.sh": "ab925859cfe48a15d002d74f173ac7725c7f56d4943d2fdfd500f3b24be9d3cb",
    "llm-dlc/tools/loop_events.py": "15e64ace3774d92b131974bd9d010fc384f1938718c7e568f200d046be40e09e",
    "llm-dlc/tools/test_feature_loop.py": "912b9db39c33c3da0fe66c6706947b43ed792133fa8d97def8d4ae91e3051cf7"
  },
  "id": "boot-claude-flush",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "Start the 60 ms result window after synchronous cost accounting and the result write. End of input still wakes the writer immediately. Tool activity and compaction boundaries retain their earlier timing.",
  "title": "Coalesce Claude results when the reader can see the stream end"
}
```
