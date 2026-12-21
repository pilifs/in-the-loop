# Continue merge discovery across multi-batch imports

The Python client imports ordered batches without dispatching handlers. Discovery verifies linked pages of 64 receipts and commits its progress with the closing receipt. A 4,112-receipt export added zero events on retry. Earlier snapshots and their existing export identities remain readable.

- [events.md](../../../../engine/python/events.md)
- [itl_events.py](../../../../engine/python/itl_events.py)
- [test_events.py](../../../../engine/python/test_events.py)
- [discovery_events.py](../../../../llm-dlc/tools/discovery_events.py)
- [factory_events.py](../../../../llm-dlc/tools/factory_events.py)
- [test_factory_events.py](../../../../llm-dlc/tools/test_factory_events.py)
- [writer_events.py](../../../../llm-dlc/tools/writer_events.py)

```json
{
  "brief": "getintheloop-events-north-star",
  "evidence": {
    "engine/python/events.md": "6d9a447b5a35bf93770237794386eab7bfbe4062c4fceecdba78e1da69fb9ac1",
    "engine/python/itl_events.py": "7b54be0ea1efcb6fb51bb4e03316ed5cffa18a7d0c4f43580797f10c1db919fa",
    "engine/python/test_events.py": "0255be93dccdf5b4a622dc1fbb21476f25a8123e77ef3f83f31ec45f5c2fed6a",
    "llm-dlc/tools/discovery_events.py": "d5e1d0aa9bc4a72da292dab97c5ae765078b862e828f570791d212517541e896",
    "llm-dlc/tools/factory_events.py": "fd79b6c2b0333cdfbe8db2e65324137a318fca491d963bf270c09014b5bcba71",
    "llm-dlc/tools/test_factory_events.py": "8a6e653c6fde46178a255fcf4344f7254f0969325e7c47ddade47c14876dcf8d",
    "llm-dlc/tools/writer_events.py": "776945043cdf50ee7420efb1b8b4c3367bc520356b35c64702d0aa26aa6f7b5c"
  },
  "id": "discovery-import-batches",
  "kind": "capability",
  "schema": "itl-change/v1",
  "scope": "The Python client imports ordered batches without dispatching handlers. Discovery verifies linked pages of 64 receipts and commits its progress with the closing receipt. A 4,112-receipt export added zero events on retry. Earlier snapshots and their existing export identities remain readable.",
  "title": "Continue merge discovery across multi-batch imports"
}
```
