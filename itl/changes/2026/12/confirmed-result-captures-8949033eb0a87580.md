# Keep each capture tied to the binding its result confirmed

A completed client attempt retains its outcome and provider binding when later records conflict. A malformed tool observation produces a warning and leaves an independent capture import usable.

- [turns.rs](../../../../engine/cli/src/events/turns.rs)
- [adoption.rs](../../../../engine/cli/tests/adoption.rs)
- [client_events.py](../../../../llm-dlc/tools/client_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_capture_store.py](../../../../llm-dlc/tools/test_capture_store.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/cli/src/events/turns.rs": "09260d4bfbc909c82877a3097940d179eb3e765f9c29ee6acdefc0c93394abcd",
    "engine/cli/tests/adoption.rs": "cd69b7b28523af8210204ecd40783d7d6ac382c80f1af31ccee9cc69fe1ea9a7",
    "llm-dlc/tools/client_events.py": "60a706c2e333ba851d3c5e2134053e0795ce2f5c7deecec95c7b5d69954360cf",
    "llm-dlc/tools/factory_events.py": "d7dc9778912fefedc0e350e3712d5b9bfcead9b2bbc3beded66c0f2c7e63d294",
    "llm-dlc/tools/test_capture_store.py": "623e9a6406cdb1781b48e82326a486a82a9d49efacf33dceac74e38a65ca3239"
  },
  "id": "confirmed-result-captures",
  "kind": "correction",
  "schema": "itl-change/v1",
  "scope": "A completed client attempt retains its outcome and provider binding when later records conflict. A malformed tool observation produces a warning and leaves an independent capture import usable.",
  "title": "Keep each capture tied to the binding its result confirmed"
}
```
