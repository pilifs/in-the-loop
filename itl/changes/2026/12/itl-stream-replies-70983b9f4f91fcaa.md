# Keep streaming writes within their timeout

The Python clients send large requests while reading both output pipes. A stalled send now counts against the same timeout as its reply. An incomplete refusal or one that names another work request leaves the outcome unknown, so the caller can retry with the original ID.

- [itl_events.py](../../../../engine/python/itl_events.py)
- [itl_work.py](../../../../engine/python/itl_work.py)
- [test_events.py](../../../../engine/python/test_events.py)
- [test_work.py](../../../../engine/python/test_work.py)

```json
{
  "evidence": {
    "engine/python/itl_events.py": "c84b1600d46877c5b86f52d0e9c294adbd7c7e5d240b23911c88400b5327a06d",
    "engine/python/itl_work.py": "8ba91df6e1323f63868220bb52ce5341162dd9482b0e31b67c9c6a3fd0a139b6",
    "engine/python/test_events.py": "aab12df257d04b06fc1de0881f981a823532142bf572956cf5a063373d638693",
    "engine/python/test_work.py": "0f21213578c4786c93c4dfe4e5ac5195254a514f669ab77373e410b15126fba7"
  },
  "id": "itl-stream-replies",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "The Python clients send large requests while reading both output pipes. A stalled send now counts against the same timeout as its reply. An incomplete refusal or one that names another work request leaves the outcome unknown, so the caller can retry with the original ID.",
  "title": "Keep streaming writes within their timeout"
}
```
